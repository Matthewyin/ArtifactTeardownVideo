#!/usr/bin/env python3
"""离线核验原生横构图和无裁切竖屏档案装裱。"""
import argparse
import io
import json
from pathlib import Path
import re
import subprocess

import numpy as np
from PIL import Image, ImageColor, ImageOps
from reel_media import need, run


def opaque(image):
    image = ImageOps.exif_transpose(image)
    if "A" in image.getbands() or "transparency" in image.info:
        need(image.convert("RGBA").getchannel("A").getextrema() == (255, 255), "请先合成不透明的完整画面")
    return image.convert("RGB")


def frame_image(source, frame=0):
    need(type(frame) is int and frame >= 0, "帧号必须是非负整数")
    if isinstance(source, Image.Image):
        return opaque(source)
    path = Path(source).resolve(strict=True)
    if path.suffix.lower() in (".mp4", ".mov", ".mkv", ".webm"):
        raw = run("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file",
                  "-i", path, "-map", "0:v:0", "-vf", f"select=eq(n\\,{frame})",
                  "-frames:v", 1, "-f", "image2pipe", "-vcodec", "png", "-")
        need(raw, "指定帧不存在")
        path = io.BytesIO(raw)
    with Image.open(path) as image:
        return opaque(image)


def detail(region):
    # 同时测量颜色跨度和相邻像素的二阶差分，分辨渐变底和有细节的侧翼。
    region = region.astype("float32")
    spread = region.std(axis=(0, 1)).max()
    # 忽略平滑渐变的量化误差，防止模糊后的色阶被误算成细节。
    energy = sum(np.maximum(0, np.abs(np.diff(region, n=2, axis=i))-3).mean() for i in (0, 1))
    return dict(spread=round(float(spread), 4), detail=round(float(energy), 4))


def check_wide(wide, portrait=None, frame=0):
    image = frame_image(wide, frame)
    need(image.size == (1920, 1080), "横版须为 1920×1080")
    result = dict(frame=frame, stretch="未提供同镜竖帧")
    if portrait is not None:
        ref = frame_image(portrait, frame)
        need(ref.size == (1080, 1920), "对照须为 1080×1920")
        # 在同一归一化网格比较整个画面，弱化编码和字幕差异。
        a, b = [np.asarray(i.resize((240, 135)), dtype="float32")[14:115] for i in (image, ref)]
        delta = np.abs(a-b)
        corr = 0
        if min(a.std(), b.std()) > 1:
            corr = np.corrcoef(a.ravel(), b.ravel())[0, 1]
        need(delta.mean() > 5 and (delta < 10).mean() < .93 and corr < .985,
             "与竖帧非等比拉伸结果高度一致")
        result["stretch"] = "已比对同镜竖帧"
    core = np.asarray(image)[108:924]
    middle = detail(core[:, 660:1260])
    wings = [detail(core[:, :420]), detail(core[:, 1500:])]
    need(all(w["spread"] >= 2 for w in wings), "检测到纯黑或纯色侧翼")
    # 9:16 等高居中宽约 608px。排除接缝后比较两侧与中心的锐度。
    sharp = max(w["detail"] for w in wings)
    need(sharp >= .14 and sharp >= middle["detail"] * .075, "两侧疑似模糊填充或无有效构图")
    for boundary in (656, 1264):
        left = core[:, boundary-400:boundary][:, ::-1].astype("float32")
        right = core[:, boundary:boundary+400].astype("float32")
        need(np.abs(left-right).mean() > 3, "检测到居中竖片的镜像侧翼")
    return dict(result, wings=wings, middle=middle, passed=True)


def check_mount(mounted, source, box, background, attribution_on_image=False):
    photo, canvas = frame_image(source), frame_image(mounted)
    need(canvas.size == (1080, 1920), "装裱图须为 1080×1920")
    need(re.fullmatch(r"#[0-9a-fA-F]{6}", background), "须提供本片已批准的画框底色")
    x, y, r, b = box
    need(all(type(n) is int for n in box) and 0 < x < r < 1080 and 0 < y < b < 1920,
         "原照须在画框内完整展示")
    w, h = r-x, b-y
    need(w == round(h*photo.width/photo.height) or h == round(w*photo.height/photo.width),
         "装裱改变了原照比例")
    expected = Image.new("RGB", canvas.size, ImageColor.getrgb(background))
    expected.paste(photo.resize((w, h), Image.Resampling.LANCZOS), (x, y))
    need(expected.tobytes() == canvas.tobytes(), "画框、原照或角落署名有改动，须完整等比装裱")
    return dict(passed=True, box=box, attribution_on_image=attribution_on_image)


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    commands = cli.add_subparsers(dest="action", required=True)
    wide = commands.add_parser("wide")
    wide.add_argument("wide")
    wide.add_argument("--portrait")
    wide.add_argument("--frame", type=int, default=0)
    mount = commands.add_parser("mount")
    mount.add_argument("mounted")
    mount.add_argument("source")
    mount.add_argument("--box", nargs=4, type=int, required=True)
    mount.add_argument("--background", required=True)
    mount.add_argument("--attribution-on-image", action="store_true")
    args = vars(cli.parse_args())
    func = check_wide if args.pop("action") == "wide" else check_mount
    try:
        print(json.dumps(func(**args), ensure_ascii=False))
    except (OSError, ValueError, subprocess.CalledProcessError) as exc:
        cli.error(str(exc))


if __name__ == "__main__":
    main()
