#!/usr/bin/env python3
"""离线制作小红书图卡、YouTube 双语草稿包。"""
import argparse
from fractions import Fraction
import io
import json
from pathlib import Path
import re
import subprocess

from PIL import Image, ImageDraw, ImageFont, ImageOps

from matrix_io import atomic, encode, folder, load_job, local, original, text, update_copy
from project import read, sha
from reel_media import FONT, check_cover_16x9, need, run


def draw_lines(draw, value, rect, size, minimum, color, bold=False):
    x, y, r, b = rect
    name = "NotoSansSC-Bold.otf" if bold else "NotoSansSC-Regular.otf"
    for n in range(size, minimum-1, -2):
        face = ImageFont.truetype(str(FONT/name), n)
        lines = [""]
        for c in text(value):
            if c == "\n" or face.getlength(lines[-1]+c) > r-x:
                lines.append("" if c == "\n" else c)
            else:
                lines[-1] += c
        if len(lines)*round(n*1.38) <= b-y:
            for i, line in enumerate(lines):
                draw.text((x, y+i*round(n*1.38)), line, font=face, fill=color, anchor="lt")
            return
    raise ValueError("卡片文字过长，请精简定稿")


def render_card(source, title, heading, detail, index, total, archival):
    page = Image.new("RGB", (1200, 1600), "#F4F0E5")
    draw = ImageDraw.Draw(page)
    ink, accent = "#243932", "#963F26"
    draw_lines(draw, title, (64, 60, 986, 130), 40, 30, ink, True)
    draw_lines(draw, f"{index:02d} / {total:02d}", (1000, 60, 1150, 130), 34, 28, accent)
    draw.line((64, 140, 1136, 140), fill=accent, width=3)
    with Image.open(source) as raw:
        image = ImageOps.exif_transpose(raw).convert("RGBA")
        photo = ImageOps.contain(image, (1072, 1056), Image.Resampling.LANCZOS)
    point = ((1200-photo.width)//2, 180+(1056-photo.height)//2)
    page.paste(photo, point, photo)
    draw_lines(draw, heading, (64, 1270, 1136, 1376), 46 if archival else 60, 36, accent, True)
    draw_lines(draw, detail, (64, 1390, 1136, 1552), 38, 30, ink)
    data = io.BytesIO()
    page.save(data, format="PNG")
    return data.getvalue(), [*point, point[0]+photo.width, point[1]+photo.height]


def xhs_cards(project, job, archival=False):
    spec = job["archival" if archival else "xhs"]
    cards = spec["cards"]
    title = text(spec["title"])
    topics = spec["topics"]
    need(isinstance(topics, list) and topics and all(text(t) for t in topics), "缺少话题")
    need(isinstance(cards, list) and 6 <= len(cards) <= (18 if archival else 12), "图卡数量不合规")
    rows, copy = [], []
    if archival:
        need(job["branch"] == "scenic", "老照片图文限景点")
        assets = read(local(project, spec["ledger"]))["assets"]
        photos = [p for p in assets if p["category"] == "historical_photo"]
        index = {text(p["photo_id"]): p for p in photos}
        need(len(index) == len(photos), "照片台账编号重复")
        seen = set()
        for card in cards:
            pid = text(card["photo_id"])
            item = index[pid]
            credit = item["credit"]
            need(credit.get("redistribution_ok") is True and item["sha256"] not in seen,
                 "照片重复或未经核准转载")
            seen.add(item["sha256"])
            original(project, item)
            heading = f'{text(credit["time"])} · {text(card["place"])}'
            detail, now = text(card["detail"]), text(card["now"])
            attribution = text(credit.get("attribution") or f'{text(credit["author"])} / {text(credit["source"])}')
            rows.append(dict(photo_id=pid, path=item["path"], sha256=item["sha256"],
                             heading=heading, detail=detail, attribution=attribution))
            copy.append(f"图{len(rows)}｜{heading}\n{detail}\n今天再看，{now}\n图源 · {attribution}")
    else:
        facts = spec["facts"]
        need(facts["approved"] is True, "事实表未通过审核")
        index = {text(f["fact_id"]): text(f["detail"]) for f in facts["rows"]}
        need(len(index) == len(facts["rows"]), "事实编号重复")
        for card in cards:
            fid = text(card["fact_id"])
            need(fid in index, f"未过审的事实编号 {fid}")
            original(project, card)
            heading = text(card["heading"])
            rows.append(dict(fact_id=fid, path=card["path"], sha256=card["sha256"],
                             heading=heading, detail=index[fid]))
            copy.append(f"{heading}｜{index[fid]}")
    package = dict(title=title, body="\n\n".join(copy), topics=topics, cards=rows, branch=job["branch"])
    out = folder(project, "小红书老照片图文" if archival else "小红书主题图文", job["version"], package)
    for i, row in enumerate(rows, 1):
        data, box = render_card(original(project, row), title, row["heading"], row["detail"], i, len(rows), archival)
        dest = out/f"{i:02d}.png"
        atomic(dest, data)
        row.update(file=dest.name, image_box=box, png_sha256=sha(dest))
    atomic(out/"post.json", encode(package))
    return out/"post.json"


def bilingual(value):
    s = text(value)
    need(re.search("[一-鿿]", s) and re.search("[A-Za-z]{2,}", s), "须同时包含中文和英文")
    return s


def chapters(timeline, fps, total):
    if total <= 60*fps and not timeline:
        return []
    need(isinstance(timeline, list) and len(timeline) >= 3, "长片至少三章")
    starts = [row["frame"] for row in timeline]
    need(all(type(f) is int for f in starts) and starts[0] == 0 and
         all(b-a >= 10*fps for a, b in zip(starts, starts[1:]+[total])), "章节须从 00:00 起且每章至少 10 秒")
    lines = []
    for row in timeline:
        minutes, sec = divmod(row["frame"]//fps, 60)
        title = bilingual(row["title"])
        need(len(title.splitlines()) == 1, "章节标题须为单行")
        timestamp = f"{minutes:02d}:{sec:02d}" if minutes < 60 else f"{minutes//60}:{minutes%60:02d}:{sec:02d}"
        lines.append(f"{timestamp} {title}")
    return lines


def video_info(path, wide, fps):
    info = json.loads(run("ffprobe", "-v", "error", "-protocol_whitelist", "file", "-select_streams", "v",
                          "-show_streams", "-of", "json", path))
    v, = info["streams"]
    need((v["width"], v["height"]) == ((1920, 1080) if wide else (1080, 1920))
         and v.get("sample_aspect_ratio", "1:1") in ("1:1", "N/A")
         and all(not s.get("rotation") for s in v.get("side_data_list", []))
         and Fraction(v["avg_frame_rate"]) == fps and int(v["nb_frames"]) > 0, "水印版画幅、方向或帧率错误")
    return int(v["nb_frames"])


def youtube_pack(project, job):
    entries = job["youtube"]
    required = {"main-16x9"}
    if job["branch"] == "scenic":
        required.update(["archival-16x9", "archival-9x16"])
    need(len(entries) == len(required) and {row["id"] for row in entries} == required, "缺少目标版本或含多余画幅")
    drafts, blocks, seen = [], ["## YouTube Studio 草稿"], set()
    fps = 24 if job["branch"] == "cooking" else 30
    for row in entries:
        ident = row["id"]
        wide = ident.endswith("16x9")
        path = local(project, row["video"])
        need(path.name.endswith(f"-{ident.split('-')[-1]}-水印版.mp4"), "仅允许指定画幅的水印版")
        qc = read(local(project, row["qc"]))
        record = qc["watermark_video"]
        need(qc.get("passed") is True and not qc.get("errors") and record["file"] == row["video"]
             and record["sha256"] == sha(path) and record["sha256"] not in seen,
             "机检未通过、水印文件重复或摘要不符")
        seen.add(record["sha256"])
        total = video_info(path, wide, fps)
        title, intro = bilingual(row["title"]), bilingual(row["description"])
        need(len(title) <= 100 and len(title.splitlines()) == 1, "标题须为单行且不超过 100 字符")
        chapter_lines = chapters(row.get("chapters"), fps, total)
        credits = row["credits"]
        credit_lines = [f"{label} · {text(credits[key])}" for key, label in
                        (("collection", "馆藏 / Collection"), ("cc_by", "CC BY"), ("bgm", "音乐 / Music"))]
        description = "\n\n".join(filter(None, (intro, "\n".join(chapter_lines), "\n".join(credit_lines))))
        need(len(description) <= 5000 and not re.search("[<>]", title+description), "标题或简介含非法字符或超长")
        synthetic, reason = row["contains_synthetic_media"], text(row["synthetic_media_reason"])
        need(type(synthetic) is bool, "合成声明必须是布尔值")
        draft = dict(id=ident, video=row["video"], sha256=record["sha256"], qc=row["qc"],
                     title=title, description=description, chapters=chapter_lines, credits=credits,
                     fps=fps, total_frames=total, contains_synthetic_media=synthetic, synthetic_media_reason=reason)
        if wide:
            cover = row["cover"]
            image = local(project, cover["path"])
            base = local(project, cover["raw"])
            need(not image.samefile(base), "请单独提供封面无字原底")
            with Image.open(image) as im, Image.open(base) as raw:
                check_cover_16x9(cover, im, raw)
            draft.update(cover=cover["path"], cover_sha256=sha(image))
            extra = f'封面 · {cover["path"]}'
        else:
            need(row.get("related_video_target") == "archival-16x9", "Short 须指向本片老照片横版")
            draft["related_video_target"] = row["related_video_target"]
            extra = "关联视频 · archival-16x9"
        drafts.append(draft)
        blocks.append(f"### {ident} · {title}\n\n{description}\n\n视频 · {row['video']}\n\n{extra}\n\n"
                      f"合成披露 · {'是' if synthetic else '否'}（{reason}）")
    package = dict(branch=job["branch"], version=job["version"], drafts=drafts)
    update_copy(project, "YOUTUBE", "\n\n".join(blocks), package)
    return project/"youtube-drafts.json"


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("action", choices=("xhs-cards", "xhs-archival-cards", "youtube-pack"))
    cli.add_argument("project", type=Path)
    cli.add_argument("--input", default="matrix.json")
    args = cli.parse_args()
    try:
        project = args.project.resolve(strict=True)
        job = load_job(project, args.input)
        print(youtube_pack(project, job) if args.action == "youtube-pack"
              else xhs_cards(project, job, args.action == "xhs-archival-cards"))
    except (OSError, ValueError, KeyError, TypeError, subprocess.CalledProcessError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
