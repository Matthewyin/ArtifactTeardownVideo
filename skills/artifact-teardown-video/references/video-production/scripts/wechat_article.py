#!/usr/bin/env python3
"""把已过审口播或文物阶段解说排成公众号长文，仅显式 --draft 时写草稿。"""
import argparse
from html import escape
import http.client
import json
import os
from pathlib import Path
import re
import secrets
from urllib.parse import urlencode, urlsplit

from PIL import Image

from matrix_io import atomic, digest, encode, folder, load_job, locked, original, text, update_copy
from project import read
from reel_media import need


def paragraphs(source):
    cleaned = re.sub(r"【[^【】]*】", "", source).strip()
    need(cleaned and "【" not in cleaned and "】" not in cleaned, "正文为空或编导标记未闭合")
    return [p.strip() for p in re.split(r"\n\s*\n", cleaned) if p.strip()]


def article_html(parts, figures):
    lines = ['<section style="color:#292c2a;font-size:16px;line-height:1.85;letter-spacing:0.04em;">']
    for n, p in enumerate(parts, 1):
        lines.append('<p style="margin:0 0 18px;">'+escape(p).replace("\n", "<br>")+'</p>')
        for item in figures:
            if item["after"] == n:
                caption = escape(item["caption"])
                lines.append(f'<img style="width:100%;height:auto;" src="{escape(item["src"])}" alt="{caption}">')
                lines.append(f'<p style="text-align:center;color:#676b65;font-size:13px;margin:6px 0 24px;">{caption}</p>')
    return "\n".join(lines+["</section>"])


def checked_image(project, item):
    need(item["verified"] is True, "文章插图或封面未核验")
    if item["category"] == "historical_photo":
        credit = item["credit"]
        need(credit.get("redistribution_ok") is True, "老照片未授权转载")
        if credit.get("attribution") and not credit.get("attribution_on_image"):
            need(credit["attribution"] in item.get("caption", ""), "老照片图注缺少必要署名")
    path = original(project, item)
    with Image.open(path) as im:
        need(im.format in ("JPEG", "PNG"), "插图和封面仅支持 JPEG 或 PNG")
        ext = "jpg" if im.format == "JPEG" else "png"
        im.verify()
    return ext


def credentials(project):
    keys = ("WECHAT_APP_ID", "WECHAT_APP_SECRET")
    values = [os.environ.get(k, "").strip() for k in keys]
    if not any(values):
        for root in dict.fromkeys((project, project.parent, project.parent.parent)):
            path = root/".env"
            if not path.is_file() or path.is_symlink():
                continue
            env = {}
            for line in path.read_text(encoding="utf-8-sig").splitlines():
                match = re.fullmatch(r"\s*(?:export\s+)?(WECHAT_APP_ID|WECHAT_APP_SECRET)\s*=\s*(.*?)\s*", line)
                if match:
                    k, value = match.groups()
                    env[k] = re.split(r"\s+#", value, 1)[0].strip().strip("'\"")
            if env:
                values = [env.get(k) for k in keys]
                break
    need(all(values), "请在同一进程环境或工作区 .env 配齐公众号凭据")
    return values


def post(endpoint, payload, token=None, filename=None):
    need(endpoint in ("stable_token", "media/uploadimg", "material/add_material", "draft/add", "draft/get"),
         "仅允许草稿所需接口")
    query = {"access_token": token} if token else {}
    if filename:
        if endpoint == "material/add_material":
            query["type"] = "image"
        boundary = secrets.token_hex(16)
        mime = "image/jpeg" if filename.endswith(".jpg") else "image/png"
        header = (f'--{boundary}\r\nContent-Disposition: form-data; name="media"; '
                  f'filename="{filename}"\r\nContent-Type: {mime}\r\n\r\n')
        body = header.encode()+payload+f"\r\n--{boundary}--\r\n".encode()
        kind = f"multipart/form-data; boundary={boundary}"
    else:
        body, kind = encode(payload), "application/json; charset=utf-8"
    conn = http.client.HTTPSConnection("api.weixin.qq.com", timeout=60)
    try:
        conn.request("POST", "/cgi-bin/"+endpoint+("?"+urlencode(query) if query else ""),
                     body, {"Content-Type": kind})
        response = conn.getresponse()
        result = json.loads(response.read())
        need(response.status == 200 and isinstance(result, dict), "响应异常")
    except (OSError, ValueError, http.client.HTTPException):
        raise ValueError(f"{endpoint} 结果不明，先核查后台与回执") from None
    finally:
        conn.close()
    need(result.get("errcode", 0) == 0, f"{endpoint} 被拒绝，请核查后台与回执")
    return result


def save_draft(project, out, manifest, parts):
    appid, secret = credentials(project)
    receipt = out/"微信回执.json"
    account = digest(appid.encode())
    state = read(receipt) if receipt.is_file() else dict(account=account, images={}, verified=False)
    need(state["account"] == account and not state.get("pending"), "账号已变或上次写入待查，禁止重复创建")
    token = post("stable_token", dict(grant_type="client_credential", appid=appid, secret=secret)).get("access_token")
    need(token, "未获取公众号调用凭证")

    def once(key, endpoint, payload, filename=None):
        bucket = state["images"] if filename else state
        if key not in bucket:
            state["pending"] = endpoint
            atomic(receipt, encode(state))
            reply = post(endpoint, payload, token, filename)
            if endpoint == "media/uploadimg":
                value = reply.get("url", "")
                url = urlsplit(value)
                need(url.scheme in ("https", "http") and url.hostname == "mmbiz.qpic.cn"
                     and not url.username and not url.password and "access_token" not in value,
                     "请核对插图返回地址")
            else:
                value = reply.get("media_id")
            need(isinstance(value, str) and value, "微信未返回素材或草稿标识，请核查后台")
            bucket[key] = value
            del state["pending"]
            atomic(receipt, encode(state))
        return bucket[key]

    def upload(item, cover=False):
        content = (out/item["src"]).read_bytes()
        need(digest(content) == item["sha256"], "本地插图已变更")
        endpoint = "material/add_material" if cover else "media/uploadimg"
        return once(endpoint+"/"+item["sha256"], endpoint, content, item["src"])

    figures = [dict(item, src=upload(item)) for item in manifest["images"]]
    thumb = upload(manifest["cover"], True)
    article = dict(article_type="news", title=manifest["title"], thumb_media_id=thumb,
                   content=article_html(parts, figures))
    media_id = once("draft_id", "draft/add", {"articles": [article]})
    state["verified"] = False
    atomic(receipt, encode(state))
    items = post("draft/get", {"media_id": media_id}, token).get("news_item", [])
    state["verified"] = isinstance(items, list) and len(items) == 1 and isinstance(items[0], dict) and all(items[0].get(k) == v for k, v in article.items())
    atomic(receipt, encode(state))
    need(state["verified"], "草稿回读与定稿不一致，请核查后台，禁止重复创建")


def build_article(project, job, include_cooking=False, draft=False):
    if job["branch"] == "cooking" and not include_cooking:
        return None
    spec = job["article"]
    need(spec["approved"] is True and (spec["kind"] == "voiceover" or
         (job["branch"] == "artifact" and spec["kind"] == "stages")), "仅接受过审口播或文物阶段解说")
    title = text(spec["title"])
    need(len(title) <= 64 and len(title.splitlines()) == 1, "请核对长文标题")
    source = original(project, spec["source"])
    parts = paragraphs(source.read_text(encoding="utf-8-sig"))
    images = spec["images"]
    need(isinstance(images, list) and images, "请提供已核验的本片插图")
    figures = []
    for i, item in enumerate(images, 1):
        ext = checked_image(project, item)
        after = item.get("after", max(1, round(i*len(parts)/len(images))))
        need(type(after) is int and 1 <= after <= len(parts), "插图段号越界")
        figures.append(dict(after=after, src=f"{i:02d}.{ext}", caption=text(item["caption"]),
                            path=item["path"], sha256=item["sha256"]))
    cover = spec["cover"]
    ext = checked_image(project, cover)
    html = article_html(parts, figures).encode()
    manifest = dict(title=title, branch=job["branch"], version=job["version"], kind=spec["kind"],
                    source=spec["source"], images=figures, html_sha256=digest(html),
                    cover=dict(src="cover."+ext, path=cover["path"], sha256=cover["sha256"]))
    out = folder(project, "公众号长文", job["version"], manifest)
    with locked(out.parent/".article.lock"):
        for item in [*figures, manifest["cover"]]:
            atomic(out/item["src"], original(project, item).read_bytes())
        atomic(out/"article.html", html)
        atomic(out/"manifest.json", encode(manifest))
        update_copy(project, "WECHAT_ARTICLE", f"## 微信公众号长文\n\n{title}\n\n{out.relative_to(project)}/article.html\n\n"
                    +"\n\n".join(parts))
        if draft:
            need(job.get("fixture") is not True and job.get("scope") == "production",
                 "仅明确标为 production 的正式片可存草稿")
            save_draft(project, out, manifest, parts)
    return out/"article.html"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("project", type=Path)
    cli.add_argument("--input", default="matrix.json")
    cli.add_argument("--draft", action="store_true")
    cli.add_argument("--include-cooking", action="store_true")
    args = cli.parse_args()
    try:
        project = args.project.resolve(strict=True)
        out = build_article(project, load_job(project, args.input), args.include_cooking, args.draft)
        print(out or "烹饪默认不生成公众号长文")
    except (OSError, ValueError, KeyError, TypeError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
