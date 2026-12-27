"""本地分层样本替代 Blender，实跑冻结、合成、压制、机检和分发。"""
from contextlib import chdir
import json
from pathlib import Path
import struct
import subprocess
import sys
import tempfile
from types import SimpleNamespace
from unittest.mock import patch
import unittest

import numpy as np
from PIL import Image, ImageDraw

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"examples")]
import prepare
from engine import layers, master, plan, render
from engine.common import config, digest, read, save, SCRIPTS, PUBLIC
sys.path.insert(0,str(PUBLIC/"scripts"))
from aspect_guard import frame_image
from motion import project


def exr(w,h):
    names=[f"{m} {p}" for m in ("Diffuse","Glossy","Transmission") for p in ("Color","Direct","Indirect")]
    channels=[f"View.{name}.{c}" for name in names+["Emission","Combined"] for c in "RGB"]
    stride=len(channels)*w*4+8
    with open("light.exr","wb") as f:
        f.write(struct.pack("<II",20000630,2))
        def attr(name,kind,body):
            f.write(name+b"\0"+kind+b"\0"+struct.pack("<I",len(body))+body)
        attr(b"compression",b"compression",b"\0")
        attr(b"dataWindow",b"box2i",struct.pack("<4i",0,0,w-1,h-1))
        attr(b"channels",b"chlist",b"".join(n.encode()+b"\0"+struct.pack("<4i",2,0,1,1) for n in channels)+b"\0")
        f.write(b"\0")
        start=f.tell()+8*h
        for y in reversed(range(h)):f.write(struct.pack("<Q",start+y*stride))
        for y in range(h):
            f.seek(start+y*stride)
            f.write(struct.pack("<ii",h-y-1,stride-8))
            f.seek(start+(y+1)*stride-4)
            f.write(struct.pack("<f",y+1))


def layers_fixture(todo,job):
    w,h=job["size"]
    for frame in todo:
        f=frame["f"]
        prefix=frame["prefix"]
        art=Image.new("RGBA",(w,h))
        draw=ImageDraw.Draw(art)
        centers=[(1330+f,480,318),(310,730,127)] if w>h else [(540+f,816,363)]
        mask=Image.new("I",(w,h))
        for i,(x,y,r) in enumerate(centers):
            rect=(x-r,y-r,x+r,y+r)
            ImageDraw.Draw(mask).ellipse(rect,fill=1+10000*i)
            draw.ellipse(rect,fill="#b38345")
            for a in range(r-8,0,-17):
                draw.ellipse((x-a,y-a,x+a,y+a),outline="#f3d497",width=4)
        art.save(prefix+".png")
        np.save(prefix+".npy",np.asarray(mask,dtype="uint16"))
        save(prefix+".json",dict(signature=frame["signature"],mini=w>h,indices={"wheel":1},
             hashes={s:digest(prefix+s) for s in (".npy",".png")}))


class Matrix(unittest.TestCase):
    def setUp(self):
        folder=self.enterContext(tempfile.TemporaryDirectory())
        self.enterContext(chdir(folder))

    def test_exr(self):
        for w,h in [(1080,1920),(1920,1080)]:
            exr(w,h)
            with self.assertRaises(ValueError):layers.lighting("light.exr",(h,w))
            for size in (None,(w,h)):
                values=layers.lighting("light.exr",size)([0,h-1],[w-1,w-1])
                np.testing.assert_array_equal(values["joint"][:,2],[h,1])

    def test_motion_projection(self):
        from motion_layer import key, write
        from engine.common import font
        prepare.prepare("lamp")
        with chdir("projects/td-demo-lamp"):
            job=dict(start=0,end=2,shots=["S01"],fps=30,tracks=[
                dict(kind="move",id="dot",start=0,end=2,at=[500,1300],wide=dict(at=[1500,500]))])
            pack=dict(job=job,version=["3.15.0"]*3,frames={"0":[[0,0,0,0]],"1":[[1,0,0,0]]},
                      design=digest("design-tokens.json"),inputs={},wide=dict(job=project(job)))
            path="assets/motion/"+key(pack)+".json"
            write(path,pack)
            for aspect,d in plan.designs(config()).items():
                layer=plan.motion_module(d)
                layer.bind(dict(id="S01",motion=path,start=0,end=2),d["profile"])
                im=Image.new("RGB",render.size(d))
                layer.overlay(im,path,0,font("NotoSansSC-Bold",32))
                anchor=(500,1300) if aspect=="9:16" else (1500,500)
                self.assertNotEqual(im.getpixel(anchor),(0,0,0))

    def test_audio_copy(self):
        from engine.common import ff,FF
        prepare.prepare("lamp")
        with chdir("projects/td-demo-lamp"):
            cfg=dict(config(),subtitles="none")
            folder=Path("render")
            ff("-f","lavfi","-i","color=c=gray:s=1920x1080:r=30:d=0.4","-f","lavfi","-i",
               "anullsrc=r=48000:cl=stereo:d=0.4","-c:a","aac",*render.ENCODE,folder/"clean.mp4")
            wm=master.variants(cfg,folder,[],12,plan.designs(cfg)["16:9"])
            def audio(path):
                return subprocess.check_output([FF,"-v","error","-i",path,"-map","0:a","-c","copy","-f","md5","-"])
            self.assertEqual(audio(wm),audio(folder/"clean.mp4"))

    def test_legacy(self):
        prepare.prepare("gear")
        with chdir("projects/td-demo-gear"):
            cfg=config()
            cfg.pop("aspect")
            save("teardown.json",cfg)
            self.assertEqual(list(plan.build()["views"]),["9:16"])

    def test_reject_stretched_cli(self):
        prepare.prepare("lamp")
        self.enterContext(chdir("projects/td-demo-lamp"))
        cfg=dict(config(),subtitles="none")
        img=Image.fromarray(np.random.default_rng(6).integers(24,222,(192,108,3),dtype="uint8"))
        portrait=img.resize((1080,1920))
        portrait.save("portrait.png")
        portrait.resize((1920,1080)).save("stretch.png")
        render.encode([Path("portrait.png")]*8,"portrait.mp4")
        folder=Path("render")
        render.encode([Path("stretch.png")]*8,folder/"clean.mp4")
        wm=master.variants(cfg,folder,[],8,plan.designs(cfg)["16:9"])
        cmd=[sys.executable,SCRIPTS/"qc_video_master.py","--video",folder/"clean.mp4","--aspect","16:9",
             "--silent-master","--watermark-video",wm,"--json-out","stretch.json"]
        for options,reason in [([],"--portrait"),(["--portrait","portrait.mp4"],"拉伸"),(["--single-wide"],"单横屏")]:
            with self.subTest(options=options):
                result=subprocess.run([*cmd,*options],capture_output=True,text=True)
                self.assertNotEqual(result.returncode,0)
                self.assertIn(reason,result.stderr)
        save("teardown.json",dict(cfg,aspect="16:9"))
        self.assertNotEqual(subprocess.run([*cmd,"--single-wide"],capture_output=True).returncode,0)

    def test_single_wide_requires_explicit_opt_in(self):
        subprocess.run([sys.executable,SCRIPTS/"teardown.py","init","--slug","lamp","--aspect","16:9"],check=True)
        with chdir("projects/lamp"):
            img=Image.fromarray(np.random.default_rng(2).integers(24,222,(135,240,3),dtype="uint8"))
            img.resize((1920,1080)).save("wide.png")
            render.encode([Path("wide.png")]*8,"clean.mp4")
            cmd=[sys.executable,SCRIPTS/"qc_video_master.py","--video","clean.mp4","--aspect","16:9",
                 "--silent-master","--json-out","qc.json"]
            self.assertNotEqual(subprocess.run(cmd,capture_output=True).returncode,0)
            subprocess.run([*cmd,"--single-wide"],check=True)
            report=read("qc.json")
            self.assertTrue(report["passed"] and report["single_wide"])
            self.assertFalse(report["wide"][0]["stretch_checked"])

    def test_master_and_pack(self):
        prepare.prepare("lamp")
        self.enterContext(chdir("projects/td-demo-lamp"))
        cfg=config()
        cfg.update(subtitles="none",brand=dict(watermark="样片",hide=[[0,2]]))
        save("teardown.json",cfg)
        piece=prepare.part("wheel","铜轮",[80,80,5],0,"bronze")
        piece["shots"]=["S01"]
        save("components.json",dict(unit="mm",parts=[piece]))
        save("timeline.json",dict(mode="continuous",shots=[dict(id="S01",start=0,end=8,actions=[],label="wheel")],captions=[]))
        plan.main(SimpleNamespace(cmd="plan",revise=False))
        with patch.object(render,"render",layers_fixture):
            for cmd in ("preview","render"):render.main(SimpleNamespace(cmd=cmd))
        master.main(SimpleNamespace(cmd="master"))
        for fmt,size in (("9x16",(1080,1920)),("16x9",(1920,1080))):
            root=Path("output/test/v1")/fmt
            qc=root/"qc.json"
            report=read(qc)
            self.assertTrue(report["passed"])
            self.assertEqual(report["watermark_frame"],2)
            video=report["watermark_video"]["file"]
            self.assertEqual(digest(video),report["watermark_video"]["sha256"])
            self.assertIsNone(report["watermark_video"]["audio_md5"])
            with Image.open(report["sweetspot_frames"][0]) as im:self.assertEqual(im.size,size)
            box=report["safe"]["watermark"]
            a,b=[np.asarray(frame_image(p).crop(box),dtype="int16") for p in (root/"clean.mp4",video)]
            self.assertLess(np.abs(a-b).mean(),2)
        self.assertEqual(report["wide"][0]["stretch"],"已比对同镜竖帧")
        im=Image.new("RGB",(1920,1080))
        im.paste("#bb9756",(656,0,1264,1080))
        im.save("bad.png")
        render.encode([Path("bad.png")]*8,"bad.mp4")
        result=subprocess.run([sys.executable,SCRIPTS/"qc_video_master.py","--video","bad.mp4",
                               "--portrait",root.parent/"9x16/clean.mp4","--json-out","bad.json","--aspect","16:9","--silent-master"])
        self.assertNotEqual(result.returncode,0)
        self.assertIn("侧翼",str(read("bad.json")["errors"]))
        for fmt in ("9x16","16x9"):
            folder=Path("output/test/v1")/fmt
            subprocess.run(["ffmpeg","-v","error","-stream_loop","119","-i",folder/"clean.mp4",
                            "-c","copy",folder/"long.mp4"],check=True)
        long=root/"长样片-16x9-水印版.mp4"
        subprocess.run(["ffmpeg","-v","error","-stream_loop","119","-i",video,"-c","copy",long],check=True)
        video=str(long)
        qc=root/"long.json"
        render.qc(root/"long.mp4",960,"--silent-master","--aspect","16:9","--portrait",root.parent/"9x16/long.mp4",
                  "--watermark-video",long,"--watermark-frame","2","--json-out",qc)
        base=frame_image(video,3)
        base.save("raw.png")
        ImageDraw.Draw(base).rectangle((100,200,470,250),fill="white")
        base.save("cover.png")
        Path("稿.md").write_text("铜轮转动。\n\n观察轮沿。")
        def item(name):return dict(path=name,sha256=digest(name))
        still=dict(item("raw.png"),verified=True,category="render",caption="轮沿")
        job=dict(branch="artifact",version="v1",fixture=True,
                 article=dict(title="铜轮",approved=True,source=item("稿.md"),images=[still],cover=still),
                 xhs=dict(title="看看铜轮",topics=["拆解"],facts=dict(approved=True,rows=[]),cards=[]),
                 youtube=[dict(id="main-16x9",video=video,qc=str(qc),title="铜轮 Copper Wheel",
                     chapters=[dict(frame=i*300,title="轮 Rim") for i in range(3)],
                     description="观察轮沿。Examine the rim.",credits=dict(collection="样件",bgm="未使用",cc_by="未使用"),
                     contains_synthetic_media=True,synthetic_media_reason="三维演示",
                     cover=dict(path="cover.png",raw="raw.png",subject=[940,108,1810,923],titleBox=[85,150,866,930]))])
        for i,heading in enumerate(["全貌","分件","轮缘","机关剖视","装配","观展看点"]):
            job["xhs"]["facts"]["rows"].append(dict(fact_id=str(i),detail="观察轮缘的纹路。"))
            job["xhs"]["cards"].append(dict(item("raw.png"),fact_id=str(i),heading=heading))
        for mode,kind in (("silent","stages"),("voice","voiceover")):
            save("teardown.json",dict(cfg,audio=mode))
            save("tts/tts_script.json",dict(source_script="稿.md",source_sha256=digest("稿.md")))
            job["article"]["kind"]=kind
            save("matrix.json",job)
            subprocess.run([sys.executable,SCRIPTS/"teardown.py","matrix"],check=True)
        valid=read(qc)
        for checks in ([],valid["wide"][:1],[dict(r,stretch_checked=False) for r in valid["wide"]]):
            save(qc,dict(valid,wide=checks))
            response=subprocess.run([sys.executable,SCRIPTS/"teardown.py","matrix"],capture_output=True,text=True)
            self.assertNotEqual(response.returncode,0)
            self.assertIn("横版",response.stderr)
        save(qc,valid)
        self.assertEqual({read(p)["kind"] for p in Path("公众号长文").glob("*/manifest.json")},{"voiceover","stages"})
        copy=Path("发布稿.md").read_text()
        self.assertEqual(copy.count("WECHAT_ARTICLE_START"),1)
        self.assertIn("YOUTUBE_START",copy)
        cards=list(Path("小红书主题图文").glob("*/*.png"))
        self.assertEqual(len(cards),6)
        with Image.open(cards[0]) as im:self.assertEqual(im.size,(1200,1600))
        draft,=read("youtube-drafts.json")["drafts"]
        self.assertEqual((draft["fps"],draft["sha256"]),(30,digest(video)))
        self.assertEqual(draft["chapters"],["00:00 轮 Rim","00:10 轮 Rim","00:20 轮 Rim"])
