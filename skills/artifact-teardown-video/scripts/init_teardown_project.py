#!/usr/bin/env python3
"""初始化 artifact-teardown-video 通用实体三维拆解项目的标准目录树与考据计划骨架。"""

from __future__ import annotations

import argparse
import json
import re
import secrets
import subprocess
import sys
from pathlib import Path

SLUG_PATTERN = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")

STAGE_PALETTES = (
    ("城砖青灰", "#254F60", "#F2F7F8", "#CFE1E8", "#142D38"),
    ("墨灰", "#333330", "#F5F3EB", "#DAD8CF", "#1B1B19"),
    ("深茶褐", "#654020", "#FFF1DC", "#EAD6BD", "#352213"),
)

PROJECT_DIRS = (
    "assets/refs/clean",
    "assets/3d",
    "bgm",
    "render/sandbox_3d",
    "render/chunks",
    "research",
    "scripts",
    "cover-image/prompts",
)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="初始化 artifact-teardown-video 项目标准目录树"
    )
    parser.add_argument(
        "--slug",
        required=True,
        help="英文/拼音短名，仅含小写字母、数字和连字符（如 bronze-lamp）",
    )
    parser.add_argument(
        "--type",
        dest="subject_type",
        choices=("artifact", "product"),
        default="artifact",
        help="对象类型：artifact（历史文物/古器物）或 product（现代工业实体产品）",
    )
    parser.add_argument(
        "--workspace",
        default=".",
        help="工作区根目录（默认当前目录）",
    )
    parser.add_argument("--aspect",choices=("dual","9:16","16:9"),help="新片默认双机位，续作保留既有画幅")
    args = parser.parse_args()

    if not SLUG_PATTERN.fullmatch(args.slug):
        print(
            f"[FAIL] 非法项目短名 {args.slug!r}：仅允许小写字母、数字与连字符（如 bronze-lamp）",
            file=sys.stderr,
        )
        return 1

    ws = Path(args.workspace).expanduser().resolve()
    proj = ws / "projects" / args.slug

    helper = Path(__file__).resolve().parents[1] / "references/video-production/scripts/project.py"
    if not helper.is_file():
        print(f"[FAIL] 缺少本机公共规范工具：{helper}", file=sys.stderr)
        return 1
    plan_path = proj / "research" / "结构考据与分镜计划.md"
    if not plan_path.exists() and any((proj / name).exists() for name in ("design-tokens.json", "render-manifest.json")):
        print("[FAIL] 已有冻结参数但缺少原计划，请先恢复计划，不重新抽色", file=sys.stderr)
        return 1

    for rel in PROJECT_DIRS:
        (proj / rel).mkdir(parents=True, exist_ok=True)

    type_label = (
        "历史文物 / 古器物（出土旧貌 PBR 优先，核验发掘报告、铭文与学界争议红线）"
        if args.subject_type == "artifact"
        else "现代工业实体产品（工业 PBR 优先，核验官方规格书、材料与丝印边界）"
    )
    fact_hint = (
        "考古发掘报告 / 馆藏官方尺寸、可拆组件清单、逐字铭文位置、学界争议红线"
        if args.subject_type == "artifact"
        else "官方规格书 / 专利结构图尺寸、组件分层清单、丝印与材料工艺、可验证机理边界"
    )

    created_plan = False
    try:
        plan_file = plan_path.open("x", encoding="utf-8")
    except FileExistsError:
        pass
    else:
        with plan_file:
            name, background, subtitle, annotation, outline = secrets.choice(STAGE_PALETTES)
            plan_file.write(
                f"# 《{args.slug}》结构考据与分镜计划\n\n"
                f"- **项目目录**：`projects/{args.slug}/`\n"
                f"- **对象类型**：{type_label}\n"
                f"- **舞台背景色**：{name} `{background}`\n"
                f"- **主字幕字色**：`{subtitle}`\n"
                f"- **背景标注字色**：`{annotation}`\n"
                f"- **文字描边色**：`{outline}`\n"
                f"- **一手考据核验项**：{fact_hint}\n"
                f"- **默认舞台架构**：完整亮相 → 原地爆炸拆开 → 逐件放大特写（对角稳立完整组合微缩参照）→ 微缩回正并物理套接复原 → 动态机理实演 → 复原定格\n"
                f"- **状态跟踪**：`generated` → `technical_pass` → `visual_pass`（跨 Provider 盲审）→ `approved`（用户拍板）→ `delivered`\n"
                f"\n## 一、结构防错与争议红线清单\n\n"
                f"- （待 Step 1 考据后补全具体组件尺寸、铭文/丝印位置与争议排除项）\n\n"
                f"## 二、组件与装配依据\n\n"
                f"| 组件 ID / 父件 | 尺寸、单位与出处 | 连接面 / 约束方式 | 运动轴、正向和范围依据 | 拆装先后与作用对象 | 材质、铭文或丝印 | 证实 / 存疑 / 仅示意 |\n"
                f"| --- | --- | --- | --- | --- | --- | --- |\n",
            )
        created_plan = True

    previous = proj/"teardown.json"
    aspect = args.aspect or ("dual" if created_plan else "9:16")
    if previous.exists():
        aspect = json.loads(previous.read_text()).get("aspect","9:16")
        if args.aspect and args.aspect != aspect:
            parser.error("已有工程画幅不同，请另建版本")
    profile = "artifact-16x9" if aspect=="16:9" else "artifact"
    result = subprocess.run([sys.executable, str(helper), "init", str(proj), "--profile", profile])
    if result.returncode:
        return result.returncode
    defaults = {
        "teardown.json": dict(slug=args.slug, aspect=aspect, subject=args.subject_type, audio="silent", subtitles="external", stage="diagonal", brand={}),
        "components.json": dict(unit="m", parts=[]),
        "timeline.json": dict(mode="continuous", shots=[], captions=[]),
    }
    for name, value in defaults.items():
        path = proj/name
        if not path.exists():
            with path.open("x") as output:
                json.dump(value, output, ensure_ascii=False, indent=2)
    print(f"[PASS] 项目目录已就绪：{proj}")
    print(f"  - 对象类型：{args.subject_type}")
    print(f"  - 子目录数：{len(PROJECT_DIRS)}")
    print(
        f"  - 计划文档：{'新建' if created_plan else '保留既有文件'} ({plan_path.name})"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
