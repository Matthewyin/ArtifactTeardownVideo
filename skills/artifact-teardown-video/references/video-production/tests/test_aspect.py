"""预设、横构图和整照装裱的离线回归。"""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from aspect_guard import check_mount, check_wide
from reel_media import check_cover_16x9


class Presets(unittest.TestCase):
    def test_legacy_profiles(self):
        profiles = json.loads((ROOT/"templates/design-tokens.json").read_text())
        for key, expected in (
            ("scenic", "0d50484697e2e14dd474eba3997d9afb090036111b0345ebc06d4a0e8ccb2b4f"),
            ("artifact", "c81f74e58a8bf088353ab7b971d087efd799e4c2818dfac1e5392802fddbb1de"),
            ("cooking-9x16", "0beb7931f8769bb98b3d9d1b820a0c288c717f33f1cff41bfe031830995d4f9c")):
            self.assertEqual(hashlib.sha256(json.dumps(profiles[key], sort_keys=True).encode()).hexdigest(), expected)

    def test_init_wide(self):
        for branch in ("scenic", "artifact", "cooking"):
            with tempfile.TemporaryDirectory(dir=ROOT/"tests") as tmp:
                p = Path(tmp)
                (p/"research").mkdir()
                (p/"research/资料阶段计划.md").write_text("- **成片背景色**：#112233\n- **主字幕字色**：#ffffff\n- **主字幕描边色**：#000000")
                (p/"research/结构考据与分镜计划.md").write_text("- **舞台背景色**：#112233\n- **主字幕字色**：#ffffff\n- **文字描边色**：#000000\n- **背景标注字色**：#cccccc")
                subprocess.check_output([sys.executable, "-B", ROOT/"scripts/project.py", "init", tmp, "--profile", branch+"-16x9"])
                d = json.loads((p/"design-tokens.json").read_text())
                self.assertEqual(d["canvas"], dict(width=1920, height=1080, fps=24 if branch=="cooking" else 30))
                for k, v in dict(topClear=[0,36], header=[40,96], leftTag=[56,760], watermark=[1420,44,1864,96],
                                 subject=[64,108,1856,924], subtitle=[936,1016], bottomClear=[1024,1080]).items():
                    self.assertEqual(d["safe"][k], v)
                if branch == "cooking":
                    self.assertEqual(d["contrastMin"], 4.5)
                    sub = dict(size=36, minSize=32, dualBaseline="alphabetic", xBounds=[96,1824], hanPerSecondMax=12)
                else:
                    sub = dict(size=42, minSize=36, font="NotoSansSC-Bold", outlinePx=2, maxChars=26,
                               minSeconds=.9, center=[960,976], maxWidth=1680)
                for k, v in sub.items():
                    self.assertEqual(d["subtitle"][k], v)


class Aspect(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        rng = np.random.default_rng(123)
        cls.wide = Image.fromarray(rng.integers(0, 256, (1080,1920,3), dtype="uint8"))
        cls.portrait = Image.fromarray(rng.integers(0, 256, (1920,1080,3), dtype="uint8"))

    def test_native(self):
        self.assertTrue(check_wide(self.wide, self.portrait)["passed"])
        with self.assertRaises(ValueError):
            check_wide(self.portrait)

    def test_borders_and_stretch(self):
        panel = self.portrait.resize((608,1080))
        for layer in (Image.new("RGB", self.wide.size, "black"), Image.new("RGB", self.wide.size, "#828777"),
                      self.wide.filter(ImageFilter.GaussianBlur(16))):
            layer.paste(panel, (656,0))
            with self.assertRaises(ValueError):
                check_wide(layer)
        mirror = self.wide.copy()
        mirror.paste(panel, (656,0))
        mirror.paste(panel.transpose(Image.Transpose.FLIP_LEFT_RIGHT), (48,0))
        with self.assertRaisesRegex(ValueError, "镜像"):
            check_wide(mirror)
        with self.assertRaisesRegex(ValueError, "拉伸"):
            check_wide(self.portrait.resize(self.wide.size), self.portrait)

    def test_blurred_architecture(self):
        columns = Image.new("RGB", self.wide.size, "#fafaee")
        draw = ImageDraw.Draw(columns)
        for i in range(15):
            draw.rectangle((i*120+34, 180+i*28, i*120+130, 940), fill="#643222")
        self.assertTrue(check_wide(columns)["passed"])
        layer = columns.filter(ImageFilter.GaussianBlur(20))
        layer.paste(columns.resize((608,1080)), (656,0))
        with self.assertRaisesRegex(ValueError, "模糊"):
            check_wide(layer)

    def test_mount(self):
        source = self.wide.resize((1600,1000))
        ImageDraw.Draw(source).rectangle((1530,968,1599,999), fill="orange")
        frame = Image.new("RGB", (1080,1920), "#eeddbc")
        frame.paste(source.resize((960,600), Image.Resampling.LANCZOS), (60,660))
        box = [60,660,1020,1260]
        self.assertTrue(check_mount(frame, source, box, "#eeddbc", True)["passed"])
        with self.assertRaisesRegex(ValueError, "比例"):
            check_mount(frame, source, [60,660,1020,1250], "#eeddbc")
        hidden = frame.convert("RGBA")
        hidden.putalpha(0)
        with self.assertRaisesRegex(ValueError, "不透明"):
            check_mount(hidden, source, box, "#eeddbc", True)
        for point in [(1019,1259), (60,660), (0,0)]:
            bad = frame.copy()
            bad.putpixel(point, (0,0,0))
            with self.assertRaisesRegex(ValueError, "署名"):
                check_mount(bad, source, box, "#eeddbc", True)

    def test_cover(self):
        layout = dict(subject=[760,100,1840,980], titleBox=[80,100,700,900])
        check_cover_16x9(layout, self.wide, self.wide)
        for k in layout:
            with self.assertRaises(ValueError):
                check_cover_16x9({**layout,k:[1740,980,1850,1030]})
        bad = self.wide.copy()
        bad.putpixel((1740,980), (255,255,255))
        with self.assertRaisesRegex(ValueError, "额外"):
            check_cover_16x9(layout, bad, self.wide)
