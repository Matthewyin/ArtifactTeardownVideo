"""本地生成图卡和真实短视频样本，网络只使用模拟对象。"""
import copy
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT/"scripts"))
from aspect_guard import check_wide
from matrix_content import chapters, xhs_cards, youtube_pack
from matrix_io import encode, locked, update_copy
from project import read, sha
from wechat_article import build_article, post


class Project(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(dir=ROOT/"tests")
        self.addCleanup(tmp.cleanup)
        self.p = Path(tmp.name)
        self.job = dict(branch="scenic", version="v1")
        self.old = "视频区\r\n<!-- scenic-history-video:wechat:start -->\n贴图原文\n<!-- scenic-history-video:wechat:end -->\n"
        self.publish = self.p/"发布稿.md"
        self.publish.write_bytes(self.old.encode())

    def image(self, i=1):
        image = Image.new("RGB", (800,540), "#839995")
        draw = ImageDraw.Draw(image)
        draw.rectangle((150,120,650,539), fill=(118+i,59,41))
        draw.rectangle((740,510,799,539), fill="orange")
        path = self.p/f"photo{i}.png"
        image.save(path)
        return dict(path=path.name, sha256=sha(path))


class Cards(Project):
    def test_topic(self):
        self.job["xhs"] = dict(title="老城里的城门", topics=["古建"],
                               facts=dict(approved=True, rows=[dict(fact_id="F", detail="门洞两侧仍能看见石槽。")]),
                               cards=[dict(**self.image(i), fact_id="F", heading="城门石槽") for i in range(6)])
        (self.p/"matrix.json").write_bytes(encode(self.job))
        out = Path(subprocess.check_output([sys.executable,"-B",ROOT/"scripts/matrix_content.py","xhs-cards",self.p], text=True).strip())
        self.assertEqual(len(read(out)["cards"]), 6)
        self.assertEqual(len(list(out.parent.glob("*.png"))), 6)
        spec = self.job["xhs"]
        spec["cards"][0]["fact_id"] = "X"
        with self.assertRaisesRegex(ValueError, "事实编号"):
            xhs_cards(self.p, self.job)
        spec["facts"]["approved"] = False
        with self.assertRaisesRegex(ValueError, "审核"):
            xhs_cards(self.p, self.job)
        for n in [5,13,19]:
            with self.assertRaisesRegex(ValueError, "数量"):
                xhs_cards(self.p, dict(self.job, xhs=dict(spec, cards=[{}]*n)))

    def test_archival(self):
        assets = []
        cards = []
        for i in range(6):
            credit = dict(time="1930 年代", author="馆方", source="馆藏", redistribution_ok=True, attribution_on_image=True)
            assets.append(dict(self.image(i), photo_id=str(i), category="historical_photo", credit=credit))
            cards.append(dict(photo_id=str(i), place="城楼", detail="门洞旁可见石槽。", now="原处已有新铺的路面。"))
        ledger = self.p/"ledger.json"
        ledger.write_bytes(encode(dict(assets=assets)))
        self.job["archival"] = dict(ledger=ledger.name, cards=cards, title="城门的昨天", topics=["城市记忆"])
        out = xhs_cards(self.p, self.job, True)
        self.assertIn("今天再看", read(out)["body"])
        for row in read(out)["cards"]:
            with Image.open(out.parent/row["file"]) as page, Image.open(self.p/row["path"]) as image:
                self.assertEqual(page.size, (1200,1600))
                crop = page.crop(row["image_box"])
                self.assertEqual(crop.tobytes(), image.resize(crop.size, Image.Resampling.LANCZOS).tobytes())
        assets[-1]["credit"]["redistribution_ok"] = False
        ledger.write_bytes(encode(dict(assets=assets)))
        with self.assertRaisesRegex(ValueError, "转载"):
            xhs_cards(self.p, self.job, True)
        cards.extend(cards*3)
        with self.assertRaisesRegex(ValueError, "数量"):
            xhs_cards(self.p, self.job, True)


class Youtube(Project):
    def test_chapters(self):
        timeline = [dict(frame=n, title="城门 City Gate") for n in (0, 301, 900)]
        self.assertEqual(chapters(timeline,30,2100), ["00:00 城门 City Gate","00:10 城门 City Gate","00:30 城门 City Gate"])
        self.assertEqual(chapters([],30,1800), [])
        for frames in ((0,300), (1,400,800), (0,280,800), (0,400,1801)):
            with self.assertRaises(ValueError):
                chapters([dict(frame=n, title="城门 Gate") for n in frames], 30, 2100)

    def test_package(self):
        cover = self.p/"cover.png"
        image = Image.new("RGB", (1920,1080), "teal")
        image.save(self.p/"raw.png")
        ImageDraw.Draw(image).rectangle((100,150,520,820), fill="white")
        image.save(cover)
        rows = []
        for i, key in enumerate(("main-16x9","archival-16x9","archival-9x16")):
            size = "1080x1920" if i == 2 else "1920x1080"
            video = self.p/f"城楼-{key}-水印版.mp4"
            subprocess.run(["ffmpeg","-v","error","-f","lavfi","-i",f"testsrc2=s={size}:r=30",
                            "-frames:v",str(i+3),"-c:v","libx264","-preset","ultrafast",video], check=True)
            qc = self.p/f"{key}.json"
            qc.write_bytes(encode(dict(passed=True, errors=[], watermark_video=dict(file=video.name,sha256=sha(video)))))
            row = dict(id=key, title="城门 | City Gate", description="老城墙 The old city walls",
                       credits=dict(collection="市博物馆", cc_by="无", bgm="无"), video=video.name, qc=qc.name,
                       contains_synthetic_media=False, synthetic_media_reason="使用实拍画面")
            if i == 2:
                row["related_video_target"] = "archival-16x9"
            else:
                row["cover"] = dict(path=cover.name, raw="raw.png", subject=[600,100,1800,880], titleBox=[100,150,520,820])
            rows.append(row)
        self.job["youtube"] = rows
        self.assertTrue(check_wide(self.p/rows[0]["video"], frame=1)["passed"])
        drafts = read(youtube_pack(self.p, self.job))["drafts"]
        self.assertEqual(len(drafts), 3)
        self.assertEqual(drafts[2]["related_video_target"],"archival-16x9")
        self.assertIn("市博物馆", drafts[0]["description"])
        self.assertTrue(self.publish.read_bytes().startswith(self.old.encode()))
        for i, fields in ((0, dict(video=cover.name)), (0, dict(video=rows[-1]["video"])),
                          (0, dict(contains_synthetic_media=1)), (0, dict(title="只有中文")),
                          (0, dict(description="Only English")), (0, dict(title="城"+"A"*100)),
                          (0, dict(cover=dict(rows[0]["cover"], subject=[1500,500,1800,1030]))),
                          (2, dict(related_video_target="main-16x9"))):
            changed = copy.deepcopy(self.job)
            changed["youtube"][i].update(fields)
            with self.assertRaises(ValueError):
                youtube_pack(self.p, changed)
        target = self.p/rows[0]["qc"]
        for bad in [dict(read(target), passed=False), dict(read(target), watermark_video=dict(file=rows[0]["video"],sha256="0"*64))]:
            target.write_bytes(encode(bad))
            with self.assertRaisesRegex(ValueError, "机检"):
                youtube_pack(self.p, self.job)


class Article(Project):
    def setUp(self):
        super().setUp()
        script = self.p/"口播稿.md"
        script.write_text("【城门远景】一座城门 & 三条路。\n\n【慢读】细看<门洞>。")
        image = dict(self.image(), category="map", verified=True, caption="城区与河道", after=1)
        self.job.update(article=dict(title="城门往事", approved=True, kind="voiceover", images=[image],
                                     source=dict(path=script.name, sha256=sha(script)),cover=image))

    def test_offline(self):
        with patch("wechat_article.credentials", side_effect=AssertionError):
            html = build_article(self.p, self.job)
            self.assertEqual(build_article(self.p,self.job), html)
        body = html.read_text()
        self.assertNotIn("【", body)
        self.assertIn("一座城门 &amp; 三条路。", body)
        self.assertLess(body.index("一座城门"), body.index("<img"))
        self.assertLess(body.index("<img"), body.index("&lt;门洞&gt;"))
        self.assertTrue(self.publish.read_bytes().startswith(self.old.encode()))
        self.assertEqual(self.publish.read_text().count("WECHAT_ARTICLE_START"),1)
        self.assertEqual(read(html.parent/"manifest.json")["html_sha256"], sha(html))
        self.assertIsNone(build_article(self.p,dict(self.job,branch="cooking")))
        self.assertTrue(build_article(self.p,dict(self.job,branch="cooking"),include_cooking=True).is_file())
        self.job["article"]["kind"] = "stages"
        self.assertTrue(build_article(self.p,dict(self.job,branch="artifact")).is_file())
        self.job["article"]["approved"] = False
        with self.assertRaises(ValueError):
            build_article(self.p,dict(self.job,branch="artifact"))

    def test_lock_and_markers(self):
        update_copy(self.p, "YOUTUBE", "原有油管区")
        old = self.publish.read_bytes()
        with locked(self.p/".scenic-publish.lock"), self.assertRaises(BlockingIOError):
            build_article(self.p, self.job)
        self.assertEqual(self.publish.read_bytes(), old)
        build_article(self.p,self.job)
        self.assertTrue(self.publish.read_bytes().startswith(old))
        for broken in ["<!-- WECHAT_ARTICLE_START -->",
                       "<!-- YOUTUBE_START --><!-- WECHAT_ARTICLE_START --><!-- YOUTUBE_END --><!-- WECHAT_ARTICLE_END -->"]:
            self.publish.write_text(broken)
            with self.assertRaises(ValueError):
                build_article(self.p,self.job)
            self.assertEqual(self.publish.read_text(), broken)

    def test_api(self):
        self.job["scope"] = "production"
        calls = []
        article = {}
        fixture = {k: f"offline_{k}" for k in ("id", "secret", "token")}
        def stub(endpoint, payload, token=None, filename=None):
            calls.append(endpoint)
            if endpoint == "draft/add":
                article.update(payload["articles"][0])
            return {"stable_token":dict(access_token=fixture["token"]),
                    "media/uploadimg":dict(url="https://mmbiz.qpic.cn/abc"),
                    "material/add_material":dict(media_id="cover"),
                    "draft/add":dict(media_id="draft"),
                    "draft/get":dict(news_item=[article.copy()])}[endpoint]
        with patch.dict(os.environ, WECHAT_APP_ID=fixture["id"],WECHAT_APP_SECRET=fixture["secret"]), patch("wechat_article.post", side_effect=stub):
            html = build_article(self.p,self.job,draft=True)
            build_article(self.p,self.job,draft=True)
            receipt = html.parent/"微信回执.json"
            self.assertTrue(read(receipt)["verified"])
            for value in (fixture["secret"],fixture["token"],fixture["id"]):
                self.assertNotIn(value, receipt.read_text())
            self.assertEqual(article["article_type"],"news")
            self.assertIn("https://mmbiz.qpic.cn/abc",article["content"])
            self.assertEqual(calls,["stable_token","media/uploadimg","material/add_material","draft/add","draft/get","stable_token","draft/get"])
            article["title"] = "被改动"
            with self.assertRaisesRegex(ValueError, "回读"):
                build_article(self.p,self.job,draft=True)
            self.assertFalse(read(receipt)["verified"])
            self.assertEqual(calls.count("draft/add"),1)

    def test_pending(self):
        self.job["scope"] = "production"
        with patch("wechat_article.credentials",return_value=["id","secret"]), patch("wechat_article.post",
                side_effect=[dict(access_token=self.p.name),OSError("模拟网络中断")]) as mocked:
            with self.assertRaises(OSError):
                build_article(self.p,self.job,draft=True)
            with self.assertRaisesRegex(ValueError,"待查"):
                build_article(self.p,self.job,draft=True)
            self.assertEqual(mocked.call_count,2)
        with self.assertRaises(ValueError):
            post("forbidden",{})
