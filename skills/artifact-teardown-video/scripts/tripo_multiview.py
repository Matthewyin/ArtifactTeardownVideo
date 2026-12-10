#!/usr/bin/env python3
"""使用本机环境变量 TRIPO_API_KEY 调用 Tripo3D v3 API，从多视角抠图生成高精度 GLB 底模。"""

from __future__ import annotations

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_V3 = "https://openapi.tripo3d.ai/v3"


def api_request(method: str, path: str, api_key: str, data=None, headers=None) -> dict:
    url = f"{BASE_V3}{path}"
    hdrs = {"Authorization": f"Bearer {api_key}"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="replace")
        print(f"[HTTP {exc.code}] {method} {url}\n{body}", file=sys.stderr)
        raise


def upload_file(file_path: Path, api_key: str) -> str:
    if not file_path.is_file():
        raise FileNotFoundError(f"输入视图文件不存在：{file_path}")
    boundary = f"----TripoBoundary{int(time.time() * 1000)}"
    content = file_path.read_bytes()
    mime = "image/png" if file_path.suffix.lower() == ".png" else "image/jpeg"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode("utf-8")

    res = api_request(
        "POST",
        "/files",
        api_key,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    data = res.get("data", {})
    token = data.get("file_token") or data.get("image_token")
    if not token:
        raise RuntimeError(f"上传返回缺少 file_token：{res}")
    print(f"[UPLOAD] {file_path.name} -> {token}")
    return token


def download(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        dest.write_bytes(resp.read())
    print(f"[SAVED] {dest} ({dest.stat().st_size / 1024 / 1024:.2f} MB)")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="调用 Tripo3D v3 multiview-to-model 生成写实底模（仅在本机运行，密钥读环境变量 TRIPO_API_KEY）"
    )
    parser.add_argument("--front", help="正面干净抠图路径（必填，除非 --balance-only）")
    parser.add_argument("--left", help="左侧干净抠图路径（可选）")
    parser.add_argument("--right", help="右侧干净抠图路径（可选）")
    parser.add_argument("--back", help="背面干净抠图路径（可选）")
    parser.add_argument("--out-dir", default="assets/3d", help="输出目录（默认 assets/3d）")
    parser.add_argument("--name", default="model_raw", help="输出 GLB 基础文件名（不含后缀）")
    parser.add_argument("--model", default="v3.1-20260211", help="Tripo v3 模型版本")
    parser.add_argument(
        "--geometry-quality",
        choices=("standard", "detailed"),
        default="detailed",
        help="几何精度档位",
    )
    parser.add_argument(
        "--balance-only",
        action="store_true",
        help="仅查询账号余额，不上传图片也不提交生成任务",
    )
    parser.add_argument("--timeout", type=int, default=600, help="任务轮询超时秒数（默认 600）")
    args = parser.parse_args()

    api_key = os.environ.get("TRIPO_API_KEY", "").strip()
    if not api_key:
        print("[FAIL] 环境变量 TRIPO_API_KEY 未设置，禁止硬编码密钥。", file=sys.stderr)
        return 1

    bal = api_request("GET", "/account/balance", api_key)
    print("[BALANCE]", json.dumps(bal, ensure_ascii=False))
    if args.balance_only:
        return 0

    views: list[tuple[str, str | None]] = [
        ("front", args.front),
        ("left", args.left),
        ("right", args.right),
        ("back", args.back),
    ]
    provided = [(k, Path(v).expanduser().resolve()) for k, v in views if v]
    if not args.front or len(provided) < 2:
        print(
            "[FAIL] multiview-to-model 至少需要 --front 及另外 1 张视角图（--left/--right/--back）。",
            file=sys.stderr,
        )
        return 1

    out_dir = Path(args.out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    inputs = []
    for side, fpath in provided:
        token = upload_file(fpath, api_key)
        inputs.append({side: token})

    payload = {
        "model": args.model,
        "inputs": inputs,
        "geometry_quality": args.geometry_quality,
        "texture": True,
        "pbr": True,
        "texture_quality": "detailed",
        "texture_alignment": "original_image",
    }

    print("[SUBMIT] multiview-to-model ...")
    res = api_request(
        "POST",
        "/generation/multiview-to-model",
        api_key,
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )
    task_id = res.get("data", {}).get("task_id")
    if not task_id:
        print(f"[FAIL] 创建任务失败：{json.dumps(res, ensure_ascii=False)}", file=sys.stderr)
        return 1
    print(f"[TASK] task_id={task_id}")

    polls = max(1, args.timeout // 5)
    for i in range(polls):
        time.sleep(5)
        st = api_request("GET", f"/tasks/{task_id}", api_key)
        d = st.get("data", {})
        status = d.get("status")
        prog = d.get("progress")
        print(f"[{i * 5:3d}s] status={status} progress={prog}")
        if status == "success":
            (out_dir / f"{args.name}_task.json").write_text(
                json.dumps(st, indent=2, ensure_ascii=False), encoding="utf-8"
            )
            out = d.get("output", {})
            model_url = (
                out.get("pbr_model")
                or out.get("model_url")
                or out.get("model")
                or out.get("base_model")
            )
            preview_url = out.get("rendered_image_url") or out.get("rendered_image")
            if model_url:
                download(model_url, out_dir / f"{args.name}.glb")
            if preview_url:
                download(preview_url, out_dir / f"{args.name}_preview.png")
            bal_after = api_request("GET", "/account/balance", api_key)
            print("[BALANCE_AFTER]", json.dumps(bal_after, ensure_ascii=False))
            return 0
        if status in ("failed", "cancelled", "banned", "expired"):
            print(f"[FAIL] 生成任务终止：{json.dumps(st, ensure_ascii=False)}", file=sys.stderr)
            return 1

    print("[FAIL] 等待 Tripo3D 任务超时。", file=sys.stderr)
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
