"""隔离的程序回归。无网络、无实付、不创建有效批准。"""
import os
import sys
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"scripts"),str(ROOT/"examples")]
import prepare
import tripo_multiview as tripo
from engine import plan,voice,remote,render,master
from engine.common import key, local, digest, approval, explicit_decision, read, save, config, fixture

class Engine(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.addCleanup(os.chdir,Path.cwd())
        os.chdir(tmp.name)

    def project(self,name="lamp"):
        prepare.prepare(name)
        os.chdir(Path("projects")/("td-demo-"+name))

    def test_missing(self):
        self.project()
        parts=read("components.json")
        parts["parts"].pop()
        save("components.json",parts)
        with self.assertRaisesRegex(ValueError,"动作或目标"):plan.build()

    def test_face(self):
        self.project("jade")
        plan.build()
        a,b=Path("assets/patch-1.png"),Path("assets/patch-3.png")
        a.write_bytes(b.read_bytes())
        with self.assertRaisesRegex(ValueError,"纹饰错图"):plan.build()

    def test_range(self):
        self.project("gear")
        before=plan.build()
        time=read("timeline.json")
        time["shots"][0]["actions"][0]["amount"]=15
        save("timeline.json",time)
        after=plan.build()
        self.assertNotEqual(before["chunks"][0],after["chunks"][0])
        self.assertEqual(before["chunks"][1],after["chunks"][1])
        cfg=config()
        cfg["brand"]["watermark"]="样片"
        cfg["subtitles"]="switch"
        save("teardown.json",cfg)
        self.assertEqual(after["chunks"],plan.build()["chunks"])

    def test_freeze(self):
        self.project()
        args=SimpleNamespace(cmd="plan",revise=False)
        plan.main(args)
        plan.frozen()
        save("teardown.json",dict(config(),stage="groups"))
        with self.assertRaisesRegex(ValueError,"已变更"):plan.frozen()

    def test_custom(self):
        self.project()
        Path("custom.py").write_text('raise RuntimeError("不可执行")')
        save("teardown.json",dict(config(),custom=digest("custom.py")))
        plan.main(SimpleNamespace(cmd="plan",revise=False))
        with self.assertRaisesRegex(ValueError,"信任"):render.main(SimpleNamespace(cmd="preview",trust=None))

    def test_auth(self):
        save("teardown.json",{"slug":"sample"})
        with self.assertRaisesRegex(ValueError,"缺少"):approval("visual-stage",{})
        for bad in ("收到","知道了","通过但请修改","待审批","不同意","同意后再说","PASS"):
            self.assertFalse(explicit_decision(bad,"user","visual-stage"))
        self.assertFalse(explicit_decision("同意","independent","visual-stage"))
        save("reviews/visual-stage-user.json",dict(role="user",decision="APPROVED",scope="visual-stage",signature=key(["sample","visual-stage",{}]),reference="placeholder"))
        with self.assertRaisesRegex(ValueError,"编号"):approval("visual-stage",{},("user",))
        with self.assertRaisesRegex(ValueError,"过期"):approval("visual-stage",{"new":1},("user",))

    def test_isolation(self):
        self.project()
        with self.assertRaisesRegex(ValueError,"隔离"):approval("voice",{})
        with self.assertRaisesRegex(ValueError,"隔离"):master.decision({},config(),"deliver")

    def test_inputs(self):
        self.project("groups")
        for bad in ("../other",".env","assets/key.pem","custom.json","render/test.png"):
            with self.assertRaises(ValueError):remote.allowed(bad)
        Path("ref").symlink_to("components.json")
        with self.assertRaises(ValueError):local("ref")
        before=digest("components.json")
        with remote.push_inputs(["components.json"],config()) as inputs:
            f,sha=inputs["components.json"]
            save("components.json",{})
            import hashlib
            self.assertEqual(sha,before)
            self.assertEqual(hashlib.sha256(f.read()).hexdigest(),before)

    def test_caption(self):
        s=dict(display_text="主动轮转动",subtitle_lines=["主动轮","转动"])
        items=[dict(text="主动轮",start_time=0,end_time=1),dict(text="转动",start_time=1,end_time=2)]
        self.assertEqual(voice.captions(s,s["display_text"],items,2,{})[1]["start"],1)
        items[-1]["text"]="滑动"
        with self.assertRaisesRegex(ValueError,"对齐"):voice.captions(s,s["display_text"],items,2,{})

    def test_rollback(self):
        root=Path("tts")
        stage=root/"stage"
        stage.mkdir(parents=True)
        for name in ("narration.wav","narration.mp3","narration.srt","manifest.json"):
            save(root/name,dict(segments=[],version=1))
            save(stage/name,dict(segments=[],version=2))
        real=os.replace
        def interrupt(a,b):
            real(a,b)
            if b.name=="narration.srt":raise KeyboardInterrupt()
        with patch.object(voice.os,"replace",interrupt),self.assertRaises(KeyboardInterrupt):voice.publish(stage,root,[])
        for name in ("narration.wav","narration.mp3","narration.srt","manifest.json"):
            self.assertEqual(read(root/name)["version"],1)

    def test_retry(self):
        with patch.object(voice.time,"sleep"),patch.object(voice,"call_asr",side_effect=[TimeoutError(),"ok"]):
            self.assertEqual(voice.request(voice.call_asr),"ok")
            self.assertEqual(voice.call_asr.call_count,2)

    def paid_inputs(self):
        self.project("jade")
        args=SimpleNamespace(balance_only=False,name="model",front="assets/patch-1.png",left="assets/patch-2.png",back=None,right=None,
                             out_dir="assets/3d",model="sim",geometry_quality="standard",estimate=20,budget=10,timeout=1)
        root=Path("simulation")
        (root/"tripo").mkdir(parents=True)
        rights=read("assets/manifest.json")
        for i,side in [(1,"front"),(2,"left")]:
            rights["assets"][i].update(destination="Tripo",export_allowed=True,view=side)
        save("assets/manifest.json",rights)
        spec=dict(model=args.model,views={k:digest(getattr(args,k)) for k in ("front","left")},geometry_quality=args.geometry_quality)
        quote=dict(spec=spec,slug=config()["slug"],account="lab",points=20,expires=4102444800)
        def external(kind,*args):
            return quote if kind=="quotes" else dict(quote,points=40)
        return args,root,external

    def test_paid(self):
        args,root,external=self.paid_inputs()
        calls=[]
        def fake(method,path,*rest):
            calls.append(method)
            if method=="POST":return {"data":{"task_id":"sample"}}
            return {"data":{"balance":100,"status":"running"}}
        with patch.object(tripo,"provenance"),patch.object(tripo,"external",external),patch.object(tripo,"account_binding",return_value=("lab",root/"tripo",40,"离线替身")),patch.object(tripo,"api_request",fake),patch.object(tripo,"upload_file",return_value="local"),patch.object(tripo,"approval",return_value={"lab":1}) as gate,patch.object(tripo,"policy",return_value={}),patch("engine.common.approval",return_value={"lab":1}) as live,patch.object(tripo.time,"sleep"):
            with self.assertRaisesRegex(ValueError,"预算"):tripo.execute(args,"")
            gate.assert_not_called()
            args.budget=40
            for _ in range(2):
                with self.assertRaises(TimeoutError):tripo.execute(args,"")
            self.assertEqual(calls.count("POST"),1)
            self.assertEqual(gate.call_count,1)
            self.assertGreaterEqual(live.call_count,3)
            ledger=next((root/"tripo").glob("*.json"))
            state=read(ledger)
            self.assertEqual(state.pop("task_id"),"sample")
            save(ledger,state)
            with self.assertRaisesRegex(ValueError,"不明"):tripo.execute(args,"")
            self.assertEqual(calls.count("POST"),1)

    def test_paid_revocation(self):
        args,root,external=self.paid_inputs()
        args.budget=40
        for boundary,expected in (("首张",1),("末张",2),("末次余额",2)):
            for invalid in ("撤销","过期"):
                folder=root/(boundary+invalid)
                folder.mkdir()
                sent=[]
                live=True
                def upload(*args):
                    nonlocal live
                    self.assertTrue(live)
                    sent.append("上传")
                    if boundary!="末次余额" and len(sent)==expected:live=False
                    return "离线"
                def request(method,*args):
                    nonlocal live
                    self.assertEqual(method,"GET")
                    if boundary=="末次余额" and sent:live=False
                    return {"data":{"balance":100}}
                def verify(*args):
                    if not live:raise ValueError(invalid)
                    return {"lab":1}
                with self.subTest(boundary=boundary,invalid=invalid),patch.object(tripo,"provenance"), \
                     patch.object(tripo,"account_binding",return_value=("lab",folder,40,"离线")), \
                     patch.object(tripo,"policy",return_value={}),patch.object(tripo,"external",external), \
                     patch.object(tripo,"approval",verify),patch("engine.common.approval",verify), \
                     patch.object(tripo,"upload_file",upload),patch.object(tripo,"api_request",request):
                    with self.assertRaisesRegex(ValueError,invalid):tripo.execute(args,"")
                    self.assertEqual(len(sent),expected)
                    self.assertFalse(list(folder.glob("*.json")))
                    receipt=read(next((folder/"attempts").glob("*.json")))
                    self.assertEqual(receipt["status"],"not_submitted")
                    self.assertEqual(len(receipt["uploads"]),expected)

    def test_paid_archive_restart(self):
        args,folder,external=self.paid_inputs()
        args.budget=40
        root=folder/"tripo"
        real_move=Path.rename
        def interrupt(src,dst):
            if dst.parent==root/"attempts":
                self.assertEqual(read(src)["status"],"not_submitted")
                raise InterruptedError("归档中断")
            return real_move(src,dst)
        def live(*args):
            if list(root.glob("*.json")):raise ValueError("发送前撤销")
            return {"lab":1}
        def call(method,*args):
            if method=="POST":return dict(data=dict(task_id="only"))
            return dict(data=dict(balance=100,status="queued"))
        with patch.object(tripo,"provenance"),patch.object(tripo,"external",external), \
             patch.object(tripo,"account_binding",return_value=("lab",root,20,"离线")), \
             patch.object(tripo,"policy",return_value={}),patch.object(tripo.time,"sleep"), \
             patch.object(tripo,"approval",return_value={"lab":1}),patch.object(tripo,"upload_file",return_value="local") as upload, \
             patch.object(tripo,"api_request",side_effect=call) as requests:
            with patch.object(Path,"rename",interrupt),patch("engine.common.approval",live),self.assertRaises(InterruptedError):
                tripo.execute(args,"")
            ledger=next(root.glob("*.json"))
            evidence=ledger.read_bytes()
            self.assertEqual(upload.call_count,2)
            self.assertFalse(any(c.args[0]=="POST" for c in requests.call_args_list))
            with patch("engine.common.approval",return_value={"lab":1}):
                for _ in range(2):
                    with self.assertRaises(TimeoutError):tripo.execute(args,"")
            self.assertEqual(upload.call_count,4)
            self.assertEqual(sum(c.args[0]=="POST" for c in requests.call_args_list),1)
            self.assertEqual(read(ledger)["task_id"],"only")
            self.assertEqual([p.read_bytes() for p in (root/"attempts").iterdir()],[evidence])

    def test_legacy_receipt_conflict(self):
        args,folder,external=self.paid_inputs()
        spec=external("quotes")["spec"]
        sid=key(spec)
        root=folder/"tripo"
        ledger=root/(sid+".json")
        receipt=dict(status="not_submitted",spec_sha256=sid,approval_sha256=key("离线"),
                     uploads=[dict(view=k,sha256=v,completed=1) for k,v in spec["views"].items()])
        save(ledger,receipt)
        attempts=root/"attempts"
        attempts.mkdir()
        conflict=attempts/(sid+"-"+("00"*12)+".json")
        conflict.write_bytes(b"keep")
        registry={"records":{"quotes/alpha/"+ledger.name:"offline"}}
        with patch.object(tripo,"policy",return_value=registry),patch.object(tripo,"external",external), \
             patch.object(os,"urandom",side_effect=[bytes(12),bytes([1])*12]):
            self.assertEqual(tripo.account_jobs(root,"lab",dict(spec,model="other")),{})
        self.assertFalse(ledger.exists())
        self.assertEqual(conflict.read_bytes(),b"keep")
        self.assertEqual([read(p) for p in attempts.iterdir() if p!=conflict],[receipt])
        self.assertFalse(tripo.account_jobs(root,"lab",spec))

    def test_bad_account_ledger(self):
        args,folder,external=self.paid_inputs()
        args.budget=40
        root=folder/"tripo"
        spec=external("quotes")["spec"]
        sid=key(spec)
        ledger=root/(sid+".json")
        rows=[dict(view=k,sha256=v,completed=1) for k,v in spec["views"].items()]
        receipt=dict(status="not_submitted",spec_sha256=sid,approval_sha256=key("离线"),uploads=rows)
        import json
        cases=[dict(receipt,status="unknown"),dict(receipt,task_id="conflict"),dict(receipt,estimate=1),
               dict(receipt,uploads=[]),dict(receipt,uploads=rows[:1]),dict(receipt,uploads=rows[:1]*2),
               dict(receipt,uploads=[rows[0],dict(rows[1],sha256=key("错图"))]),
               dict(receipt,spec_sha256=key("错规格")),dict(receipt,approval_sha256=""),
               dict(receipt,check_sha256=key(["别的账户",receipt])),
               dict(status="unknown",task_id="ambiguous",spec=spec,account="lab",estimate=1,slug="alpha",output="file")]
        with patch.object(tripo,"provenance"),patch.object(tripo,"external",external), \
             patch.object(tripo,"account_binding",return_value=("lab",root,40,"离线")), \
             patch.object(tripo,"policy",return_value={"records":{}}),patch.object(tripo,"api_request") as requests, \
             patch.object(tripo,"upload_file") as upload:
            for raw in [json.dumps(c) for c in cases]+['{','{"status":"unknown",'+json.dumps(receipt)[1:]]:
                ledger.write_text(raw)
                for args.model in ("sim","other"):
                    with self.subTest(raw=raw,model=args.model),self.assertRaisesRegex(ValueError,"核账"):
                        tripo.execute(args,"")
                    self.assertEqual(ledger.read_text(),raw)
            save(ledger,receipt)
            with self.assertRaisesRegex(ValueError,"核账"):tripo.execute(args,"")
            requests.assert_not_called()
            upload.assert_not_called()

    def test_request_boundary(self):
        for url in ("/files","/generation/multiview-to-model"):
            with self.subTest(url=url),patch.object(tripo.urllib.request,"urlopen") as network:
                check=unittest.mock.Mock(side_effect=[None,ValueError("组装期间撤销")])
                with self.assertRaisesRegex(ValueError,"组装期间撤销"):
                    tripo.authorized_post(check,tripo.api_request,"POST",url,"offline",b"{}")
                network.assert_not_called()
                self.assertIsNone(tripo._before_send.get())

    def test_substitute_decision(self):
        save("teardown.json",dict(slug="isolated"))
        d=Path("reviews")
        d.mkdir()
        source=d/"voice-user.md"
        source.write_text("收悉")
        doc=dict(scope="voice",signature=key(["isolated","voice",{}]),role="user",decision="APPROVED",reference="invalid-ack-001",sha256=digest(source))
        save(d/"voice-user.json",doc)
        with self.assertRaisesRegex(ValueError,"绑定行"):approval("voice",{},("user",))
        source.write_text("已替换")
        with self.assertRaisesRegex(ValueError,"原文"):approval("voice",{},("user",))

    def test_occluded(self):
        import numpy as np
        save("components.json",dict(parts=[dict(id="piece",object="示例",role="physical",shots=["S01"])]))
        frame=dict(f=0,shot=dict(id="S01"))
        meta=dict(indices={"piece":1})
        for idx in (0,10001):
            ids=np.full((40,40),idx,dtype=np.uint16)
            with patch.object(master,"frames",return_value=[frame]),patch.object(master,"raw",return_value=(meta,ids,None)):
                with self.assertRaisesRegex(ValueError,"主视图缺少"):master.evidence({},Path("."))

    def test_checkpoint(self):
        self.project("gear")
        t=read("timeline.json")
        t["shots"][0]["actions"]=[dict(type="baked",basis="烘焙",cache="assets/sim.json",source="revision2",target="drive")]
        save("timeline.json",t)
        for source in ("revision1","revision2"):
            save("assets/sim.json",dict(source=source,frames={"0":[0,0,0]}))
            with self.assertRaisesRegex(ValueError,"检查点"):plan.build()

    def test_blocked_glb(self):
        import struct
        from engine.assets import model_links
        data=b'{"images":[{"uri":"file:///untrusted"}]}'
        path=Path("external.glb")
        path.write_bytes(struct.pack("<4sIII4s",b"glTF",2,20+len(data),len(data),b"JSON")+data)
        with self.assertRaisesRegex(ValueError,"外链"):model_links(path)

    def test_modes(self):
        self.project()
        for mode in ("silent","music"):
            save("teardown.json",dict(config(),audio=mode))
            with patch.object(voice,"call_tts") as tts:
                with self.assertRaisesRegex(ValueError,"未选择旁白"):voice.main(SimpleNamespace(redo=None))
                tts.assert_not_called()

    def test_no_network(self):
        self.project("gear")
        save("teardown.json",dict(config(),audio="voice"))
        with patch("socket.socket",side_effect=AssertionError):
            with self.assertRaisesRegex(ValueError,"联网"):voice.main(None)
            with self.assertRaisesRegex(ValueError,"联网"):remote.main(None)
            with self.assertRaisesRegex(ValueError,"联网"):tripo.execute(None,"")

    def test_appearance(self):
        self.project("lamp")
        mf=plan.build()
        t=read("timeline.json")
        t["captions"][0]["text"]="换字幕"
        save("timeline.json",t)
        changed=plan.build()
        self.assertNotEqual(render.visual(mf),render.visual(changed))
        self.assertEqual(mf["chunks"],changed["chunks"])
        d=read("design-tokens.json")
        d["colors"]["background"]="#111923"
        save("design-tokens.json",d)
        self.assertNotEqual(render.visual(changed),render.visual(plan.build()))

    def test_resumable(self):
        import hashlib
        d=Path("output/v1/normalized.wav")
        sha=hashlib.sha256(b"abcdefgh").hexdigest()
        def stop(offset,out):
            out.write(b"abc")
            raise InterruptedError()
        with self.assertRaises(InterruptedError):remote.receive(d,sha,stop)
        self.assertFalse(d.exists())
        def finish(offset,out):
            self.assertEqual(offset,3)
            out.write(b"defgh")
        remote.receive(d,sha,finish)
        self.assertEqual(digest(d),sha)

    def test_checkpoint_repair(self):
        from engine.dynamics import bake
        settings=dict(solver="particle-v1",position=[0,0,0],velocity=[1,0,1],drag=.1,acceleration=[0,0,-1])
        first=bake(settings,0,30)
        sha=digest(first["cache"])
        root=Path(first["cache"]).parent
        (root/"14.json").write_text("broken")
        (root/"16.json").rename(root/"lost")
        with self.assertRaises(ValueError):bake(settings,0,30,repair=False)
        self.assertEqual(bake(settings,0,30)["changed"],[14,16])
        self.assertEqual(digest(first["cache"]),sha)
        self.assertNotEqual(first["source"],bake(dict(settings,drag=.2),0,30)["source"])

    def test_runtime_signature(self):
        self.project('gear')
        with patch.dict(os.environ,BLENDER_BIN=sys.executable):
            with patch.object(plan.subprocess,"check_output",return_value="Blender A"):
                a=plan.build()
            with patch.object(plan.subprocess,"check_output",return_value="Blender B"):
                b=plan.build()
        self.assertTrue(all(x["signature"]!=y["signature"] for x,y in zip(a["chunks"],b["chunks"])))
        paths=["teardown.json"]
        with patch.object(render.subprocess,"check_output",return_value="encoder A"):
            old=render.encode_key(paths)
            with patch.object(render,"ENCODE",["-crf","17"]):self.assertNotEqual(old,render.encode_key(paths))
        with patch.object(render.subprocess,"check_output",return_value="encoder B"):
            self.assertNotEqual(old,render.encode_key(paths))

    def test_motif_scope(self):
        self.project("jade")
        a=plan.build()
        p=read("components.json")
        p["parts"][0]["motifs"][4]["uv"][0]=.60
        save("components.json",p)
        b=plan.build()
        self.assertEqual([x["signature"]==y["signature"] for x,y in zip(a["chunks"],b["chunks"])],[False,True,True])

    def test_source_forgery(self):
        self.project("jade")
        os.chdir("..")
        Path("td-demo-jade").rename("other")
        os.chdir("other")
        cfg=config()
        cfg.pop("fixture_origin")
        save("teardown.json",dict(cfg,slug="other",fixture=False))
        with self.assertRaisesRegex(ValueError,"隔离"):plan.build()
        Path("test-origin.json").rename("saved")
        with self.assertRaisesRegex(ValueError,"样件来源"):plan.build()

    def test_approval_body(self):
        self.assertFalse(explicit_decision("同意","user","final-v1"))
        self.assertFalse(explicit_decision("批准 final-v1","user","final-v2"))
        self.assertFalse(explicit_decision("批准 final-v1","independent","final-v1"))
        self.assertFalse(explicit_decision("收到 receipt-v1","user","receipt-v1"))

    def test_caption_identity(self):
        self.project("groups")
        a=plan.build()
        before=render.visual(a)
        a["inputs"]["tts/manifest.json"]=dict(sha256="changed")
        self.assertNotEqual(render.visual(a),before)

    def test_native_minimum(self):
        import numpy as np
        self.project()
        save("components.json",dict(parts=[dict(id="p",object="组件",role="physical",shots=["S01"])]))
        frame=dict(f=0,shot=dict(id="S01"))
        ids=np.zeros((1920,1080),dtype=np.uint16)
        ids[300:331,60:92]=1
        with patch.object(master,"frames",return_value=[frame]),patch.object(master,"ff"),patch.object(master,"raw",return_value=(dict(indices={"p":1}),ids,None)):
            with self.assertRaisesRegex(ValueError,"原生可见像素不足"):master.evidence({},Path("."))

    def test_mesh_constraint(self):
        self.project('gear')
        parts=read('components.json')
        parts["parts"][1]["position"][0]+=1
        save('components.json',parts)
        with self.assertRaisesRegex(ValueError,'中心距'):plan.build()
        t=read("timeline.json")
        t["shots"][1]["mesh_contact"]=False
        save("timeline.json",t)
        with self.assertRaisesRegex(ValueError,"逐帧核对"):plan.build()

    def test_index(self):
        folder=Path("tts/segments/id")
        folder.mkdir(parents=True)
        index=folder/"valid.json"
        index.write_text("损坏")
        self.assertIsNone(voice.cached_take(index,folder))
        save(index,dict(check="../out",sha256="invalid"))
        self.assertIsNone(voice.cached_take(index,folder))

    def test_bad_model(self):
        from engine.assets import model_links
        for name in ("model.fbx","model.blend","model.obj"):
            file=Path(name)
            file.write_bytes(b"mtllib ../other\n")
            with self.assertRaises(ValueError):model_links(file)

    def test_custom_origin(self):
        self.project()
        Path("custom.py").write_text("raise RuntimeError")
        sha=digest("custom.py")
        save("teardown.json",dict(config(),custom=sha))
        plan.main(SimpleNamespace(cmd="plan",revise=False))
        with self.assertRaisesRegex(ValueError,"隔离样件禁止信任"):
            render.main(SimpleNamespace(cmd="preview",trust=sha))

    def test_operator_controlled_registry(self):
        from engine import common
        path=Path("trust.json").resolve()
        path.write_text("{}")
        with patch.object(common,"TRUST_FILE",path),patch.dict(os.environ,TEARDOWN_REGISTRY=str(path.parent)):
            with self.assertRaises(ValueError):common.registry()

    def test_record_replaced(self):
        from engine import common
        import hashlib
        root=Path.cwd().parent
        trust=dict(registries=[str(root)],records={"principals.json":hashlib.sha256(b"{}").hexdigest()})
        with patch.dict(os.environ,TEARDOWN_REGISTRY=str(root)),patch.object(common,"policy",return_value=trust),patch.object(common,"protected",return_value=b"{}") as protected:
            self.assertEqual(common.external("principals.json"),{})
            protected.return_value=b"{ }"
            with self.assertRaisesRegex(ValueError,"内容被替换"):common.external("principals.json")
            with self.assertRaisesRegex(ValueError,"路径越界"):common.external("../principals.json")

    def test_snapshot_bad_bytes(self):
        import json,hashlib
        sha=lambda b:hashlib.sha256(b).hexdigest()
        path=Path("output/v1/snapshot.json")
        name="output/v1/normalized.wav"
        content=b"0123456789"
        doc=json.dumps(dict(state="test",files=[dict(path=name,sha256=sha(content))])).encode()
        blobs={name:b"1123456789",str(path):doc}
        def get(n,dest,expected):
            remote.receive(dest,expected,lambda offset,out:out.write(blobs[n][offset:]))
        def pull():return remote.pull_snapshot(path,sha(doc),get)
        with self.assertRaisesRegex(ValueError,"回传摘要不符"):pull()
        self.assertFalse(path.exists())
        self.assertEqual(next(Path("incoming/quarantine").rglob("*.bad")).read_bytes(),blobs[name])
        stage=Path("incoming")/sha(doc)
        extra=stage/"unknown.bad-000000000000"
        extra.write_text("未登记")
        blobs[name]=content
        with self.assertRaisesRegex(ValueError,"未核文件"):pull()
        extra.rename("unknown")
        legacy=stage/("normalized.wav-"+sha(content)+".partial.bad-0123456789ab")
        legacy.write_bytes(b"old")
        self.assertEqual(pull(),path.parent)
        self.assertEqual(Path(name).read_bytes(),content)
        self.assertEqual(len(list(Path("incoming/quarantine").rglob("*.bad"))),2)
        self.assertEqual(pull(),path.parent)

    def test_account_identity(self):
        import hashlib
        base=Path.cwd()
        root=base/key("lab")
        root.mkdir(mode=0o700)
        token=key("offline")
        info=dict(credential_sha256=hashlib.sha256(token.encode()).hexdigest(),expires=4102444800,evidence="离线核对",points=30)
        trust=dict(tripo=dict(ledger_root=str(base),accounts={"lab":info},uid=os.geteuid()))
        Path("child").mkdir()
        os.chdir("child")
        with patch.object(tripo,"policy",return_value=trust),patch.object(tripo,"registry"),patch.object(tripo,"protected"):
            with self.assertRaisesRegex(ValueError,"无法唯一"):tripo.account_binding("other")
            self.assertEqual(tripo.account_binding(token)[:2],("lab",root))
            trust["tripo"]["accounts"]["duplicate"]=info
            with self.assertRaisesRegex(ValueError,"无法唯一"):tripo.account_binding(token)

    def test_balance_mismatch(self):
        root=Path("ledger")
        root.mkdir()
        binding=("lab",root,20,"离线核对")
        save("teardown.json",dict(slug="artifact"))
        with patch.object(tripo,"provenance"),patch.object(tripo,"account_binding",return_value=binding),patch.object(tripo,"api_request",return_value=dict(data=dict(account="other",balance=999))) as api,patch.object(tripo,"upload_file") as upload:
            with self.assertRaisesRegex(ValueError,"账户冲突"):tripo.execute(SimpleNamespace(balance_only=True),"offline")
            self.assertEqual([a.args[0] for a in api.call_args_list],["GET"])
            upload.assert_not_called()

if __name__=="__main__":unittest.main()
