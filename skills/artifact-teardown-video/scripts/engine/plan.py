"""固定物理帧网格，逐镜计算三维依赖。"""
import re
import math
import os
import subprocess
from pathlib import Path
from .common import config, local, read, save, digest, key, need, approval, fixture, check, record, font, VERSION
from .assets import registered, check_metadata

MF="render-manifest.json"
ACTIONS="explode assemble extract rotate slide focus orbit section xray highlight restore hinge gear linkage screw wheel gait beam smoke fluid baked ignite".split()
PLAN="research/结构考据与分镜计划.md"

def validate(cfg,parts,time):
    need(cfg["audio"] in ("silent","music","voice","mix") and cfg["subtitles"] in ("none","burn","external","switch"),"音轨或字幕模式错误")
    need(cfg["stage"] in ("diagonal","orbit","section","groups"),"舞台模式错误")
    need(re.fullmatch("[a-z0-9-]+",cfg["slug"]) and cfg["slug"]==Path.cwd().name,"目录短名不符")
    demo=fixture(cfg)
    need(demo or not cfg["slug"].startswith("td-demo-"),"示例不得升级为生产")
    need(parts["unit"] in ("m","cm","mm"),"缺尺寸单位")
    ids=set()
    objects=set()
    files=set()
    for p in parts["parts"]:
        name=p["id"]
        need(re.fullmatch(r"[A-Za-z][\w-]*",name) and name not in ids and p["object"] not in objects,"构件或对象重名")
        need(not p["parent"] or p["parent"] in ids,"父件必须先登记")
        need(p["object"].strip() and p["source"].strip().lower() not in ("todo","pending","unknown","待核","占位"),"构件依据未核")
        need(len(p["position"])==3 and all(math.isfinite(x) for x in [*p["size"],*p["position"],*p["limits"],p["gap"],p["tolerance"]]),"构件数值无效")
        need(p["role"] in ("physical","display") and p["confidence"] in ("证实","推定","示意") and p["source"].strip(),"缺构件证据")
        need(p["contact"] and p["order"]>=0 and p["tolerance"]>0 and p["gap"]>=0 and len(p["size"])==3 and min(p["size"])>0,"尺寸或接触参数无效")
        need(len(p["axis"])==3 and math.isclose(math.hypot(*p["axis"]),1,abs_tol=1e-5) and p["limits"][0]<=0<=p["limits"][1],"轴或限位错误")
        ids.add(name)
        objects.add(p["object"])
        for field in ("file","texture","silhouette","wide_silhouette"):
            if p.get(field): files.add(p[field])
        for m in p.get("motifs",[]):
            need(m["face"] in (1,2,3,4) and len(m["uv"])==2 and min(m["uv"])>=0 and max(m["uv"])<=1,"纹饰位置无效")
            files.add(m["image"])
            need(m["id"] not in ids,"纹饰编号重复")
            ids.add(m["id"])
    need(any(p["role"]=="physical" for p in parts["parts"]) and time["shots"],"缺构件或镜头")
    mapping={p["id"]:p for p in parts["parts"]}
    for p in parts["parts"]:
        if p["parent"]:
            need(p["parent"] in mapping and p["order"]>=mapping[p["parent"]]["order"],"子件装配顺序不合法")
        if p.get("motifs"):
            need(len(set((m["face"],*m["uv"]) for m in p["motifs"]))==len(p["motifs"]),"纹饰位置重复")
            for m in p["motifs"]:need(m["sha256"]==digest(local(m["image"])),"纹饰错图或已替换")
    if cfg["stage"]=="section":
        need(any(a["type"]=="section" for s in time["shots"] for a in s["actions"]),"剖视舞台缺少切面")
    need(time["mode"] in ("continuous","multi"),"镜头模式不明")
    if time["mode"]=="multi" and not demo: approval("cuts",time,("user",))
    end=0
    names=set()
    for s in time["shots"]:
        need(s["id"] not in names and re.fullmatch("S[0-9]+",s["id"]) and type(s["start"]) is int and s["start"]==end and type(s["end"]) is int and s["end"]>end,"分镜不连续或重名")
        names.add(s["id"])
        need(type(s.get("substeps",2)) is int and 2<=s.get("substeps",2)<=64,"子帧步数超出范围")
        need(all(type(f) is int and s["start"]<=f<s["end"] for f in s.get("risk",[])),"风险帧越界")
        end=s["end"]
        for a in s["actions"]:
            need(a["type"] in ACTIONS and a["target"] in {p["id"] for p in parts["parts"]},"动作或目标错误")
            need(a.get("basis","示意") in ("示意","实证","烘焙"),"动作依据不明")
            curve=a.get("curve",[[0,0],[1,0]])
            need(curve[0][0]==0 and curve[-1][0]==1 and all(l[0]<r[0] for l,r in zip(curve,curve[1:])),"动作曲线必须连续递增")
            if a["type"]=="gear":
                driver=next((d for d in s["actions"] if d["type"] in ("rotate","hinge") and d["target"]==a.get("driver")),None)
                left=mapping[a["driver"]]
                right=mapping[a["target"]]
                need(s.get("mesh_contact") is True,"传动镜须逐帧核对啮合")
                need(left["module"]==right["module"] and left["pressure"]==right["pressure"] and right["contact_with"]==left["id"],"齿轮参数或接触登记错误")
                center=(left["teeth"]+right["teeth"])*left["module"]/2
                need(abs(math.dist(left["position"],right["position"])-center)<=right["tolerance"],"中心距超差")
                for wheel in (left,right):
                    outer=(wheel["teeth"]+2)*wheel["module"]
                    need(wheel["size"][:2]==[outer,outer] and wheel["teeth"]>=17 and 0<wheel["backlash"]<wheel["module"]*.2,"非标准齿形")
                need(driver and mapping[driver["target"]]["teeth"]==a["driver_teeth"] and driver["amount"]==a["amount"] and driver.get("curve")==a.get("curve"),"齿数、驱动或相位不一致")
            if a["type"] in ("beam","smoke","fluid","gait","linkage"):
                need(a.get("basis","示意")=="示意","解析路径只可用于原理示意")
            if a["type"]=="baked":
                cache=read(local(a["cache"]))
                need(cache["source"]==a["source"] and all(str(f) in cache["frames"] for f in range(s["start"],s["end"])),"烘焙检查点缺帧或失效")
                need(a["basis"]=="烘焙","须登记烘焙")
                if "settings" not in a:raise ValueError("缺少实际解算设置，不能信任自报检查点")
    need(end>=8 and (not demo or end<=600),"总帧数错误")
    for p in parts["parts"]:
        need(set(p["shots"])<=names and p["shots"],"缺出镜镜号")
        if p.get("monolith"):
            need(not any(other["parent"]==p["id"] and other["role"]=="physical" for other in parts["parts"]),"单体不得虚构子件")
            need(not any(a["target"]==p["id"] and a["type"] in ("explode","extract","assemble") for s in time["shots"] for a in s["actions"]),"单体禁拆")
    prev=0
    for c in time["captions"]:
        need(prev<=c["start"]<=c["end"]-27 and c["end"]<=end and 0<len(c["text"])<=16 and len(c["text"].splitlines())==1,"字幕区间或文本错误")
        prev=c["end"]
    return sorted(files)

def cameras(cfg):
    aspect=cfg.get("aspect","9:16")
    need(aspect in ("9:16","16:9","dual"),"画幅无效")
    return ["9:16","16:9"] if aspect=="dual" else [aspect]


def designs(cfg):
    from .common import PUBLIC
    presets=read(PUBLIC/"templates/design-tokens.json")
    base=read(local("design-tokens.json"))
    result={}
    for aspect in cameras(cfg):
        name="artifact" if aspect=="9:16" else "artifact-16x9"
        preset=presets[name]
        if not result:
            need(base["profile"]==name and base["canvas"]==preset["canvas"],"工程与机位不符")
            result[aspect]=base
        else:
            result[aspect]=dict(preset,profile=name,colors=base["colors"])
    return result


def motion_module(design=None):
    import sys
    from .common import PUBLIC
    if str(PUBLIC/"scripts") not in sys.path:
        sys.path.insert(0,str(PUBLIC/"scripts"))
    import motion_layer
    if not design or design["profile"]=="artifact":
        return motion_layer
    # 公共模块只识别旧竖屏。独立加载一份，避免改变进程里的竖屏校验和缓存。
    import importlib.util
    spec=importlib.util.spec_from_file_location("wide_motion",motion_layer.__file__)
    layer=importlib.util.module_from_spec(spec)
    spec.loader.exec_module(layer)
    layer.read=lambda path: design if str(path)=="design-tokens.json" else motion_layer.read(path)
    layer.validate_design=validate_wide
    def package(path):
        pack=motion_layer.package(path)
        if read("design-tokens.json")["profile"]=="artifact":
            need("wide" in pack,"双幅动效缺横机位投影，请重烘焙")
            return dict(pack,**pack["wide"])
        return pack
    layer.package=package
    return layer


def validate_wide(design,profile):
    from .common import PUBLIC
    preset=read(PUBLIC/"templates/design-tokens.json")["artifact-16x9"]
    need(profile=="artifact-16x9" and design["profile"]==profile and
         all(design[k]==preset[k] for k in ("canvas","safe")),"横版画布或安全区不符")


def build():
    cfg=config()
    views=designs(cfg)
    parts=read(local("components.json"))
    time=read(local("timeline.json"))
    for shot in time["shots"]:
        for action in shot["actions"]:
            if action["type"]=="baked" and "settings" in action:
                from .dynamics import bake
                state=bake(action["settings"],shot["start"],shot["end"],steps=shot.get("substeps",2))
                action.update(source=state["source"],cache=state["cache"])
    files=validate(cfg,parts,time)
    if not fixture(cfg):
        from .common import provenance
        provenance(cfg)
    inputs={}
    for path in files:
        f=local(path)
        need(path.startswith("assets/"),"只接受工程素材")
        registered(f)
        from .assets import model_links
        model_links(f)
        if f.suffix.lower() in (".png",".jpg",".jpeg",".webp"):check_metadata(f)
        inputs[path]=record(f)
    if files:inputs["rights"]=record(local("assets/manifest.json"))
    if cfg.get("custom"):
        inputs["custom"]=record(local("custom.py"))
        need(inputs["custom"]["sha256"]==cfg["custom"],"定制摘要不符")
    for name in ["design-tokens.json","components.json",PLAN]:
        inputs["design" if name.startswith("design") else name]=record(local(name))
    engine=Path(__file__).parent
    sources={p.name:digest(p) for p in engine.glob("*.py")}
    for name in ("teardown.py","qc_video_master.py","check_subtitles_and_copy.py"):
        sources["../"+name]=digest(engine.parent/name)
    tools=dict(version=VERSION,sources=sources,font=digest(font(cfg["brand"].get("font","NotoSansSC-Bold"),32).path))
    binary=os.environ.get("BLENDER_BIN")
    tools["blender"]=dict(version=subprocess.check_output([binary,"-v"],text=True).splitlines()[0],binary=digest(binary),device="CPU") if binary else None
    shared=list(inputs)
    if cfg["audio"] in ("voice","mix") and local("tts/manifest.json").exists():
        for path in ("tts/manifest.json","tts/narration.wav","tts/narration.srt","tts/tts_script.json"):
            inputs[path]=record(local(path))
        if not fixture(cfg):
            script=read("tts/tts_script.json")
            inputs["voice_source"]=record(local(script["source_script"]))
    if cfg["audio"] in ("music","mix") and not fixture(cfg):
        inputs["music_ledger"]=record(local("bgm/AUDIO_CREDITS.md"))
    inputs["config"]=record(local("teardown.json"))
    inputs["timeline"]=record(local("timeline.json"))
    chunks=[]
    for i,s in enumerate(time["shots"],1):
        for action in s["actions"]:
            if action["type"]=="baked":
                inputs[action["source"]]=record(local(action["cache"]))
        used={m["image"] for part in parts["parts"] for m in part.get("motifs",[]) if m["id"] in s.get("motifs",[])}
        used.update(part[field] for part in parts["parts"] for field in ("texture","silhouette","wide_silhouette") if part.get(field))
        omitted={m["image"] for part in parts["parts"] for m in part.get("motifs",[]) if "motifs" in s and m["id"] not in s["motifs"]}-used
        relevant=[dict(part,motifs=[m for m in part.get("motifs",[]) if "motifs" not in s or m["id"] in s["motifs"]]) for part in parts["parts"]]
        geom=[inputs[k] for k in shared if k not in (PLAN,"rights","design","components.json") and k not in omitted]
        quality=[s["start"]+(s["end"]-s["start"])//2] if i==1 else []
        geometry=dict(s)
        motion=geometry.pop("motion",None)
        spec=dict(shot=geometry,stage=cfg["stage"],deps=geom,parts=relevant,unit=parts["unit"],demo=fixture(cfg),engine=sources["studio.py"],mode=time["mode"],
                  backend=tools["blender"],samples=4 if fixture(cfg) else 48,quality=quality)
        if cfg.get("lighting_layers",not fixture(cfg)):
            spec.update(passes=sources["passes.py"],quality=list(range(s["start"],s["end"])),samples=48)
        sig=key(spec)
        path=local(f"render/spec/{sig}.json")
        if not path.exists():save(path,spec)
        need(read(path)==spec,"冻结镜头参数被修改")
        inputs[s["id"]]=record(path)
        chunks.append(dict(id=f"C{i:02}",start=s["start"],end=s["end"],depends=shared+[s["id"]],signature=sig,spec=str(path)))
        if "motion" in s:
            layer=motion_module(next(iter(views.values())))
            tools["motion_sha256"]=digest(layer.__file__)
            chunks[-1]["motion"]=motion
            if len(views)>1:motion_module(views["16:9"]).bind(s,"artifact-16x9")
            for file in layer.bind(s,next(iter(views.values()))["profile"]):
                registered(local(file))
                inputs[file]=record(local(file))
                chunks[-1]["depends"].append(file)
            inputs["motion_rights"]=record(local("assets/manifest.json"))
            chunks[-1]["depends"].append("motion_rights")
    return dict(views=views,inputs=inputs,chunks=chunks,total_frames=time["shots"][-1]["end"],tools=tools)

def frozen():
    import runpy
    from .common import PUBLIC
    mf=read(local(MF))
    runpy.run_path(str(PUBLIC/"scripts/motion_transfer.py"))["verify"](mf["profile"],mf)
    current=build()
    need(all(mf.get(k)==v for k,v in current.items()),"输入或程序已变更，核对后 plan --revise")
    check()
    return mf

def main(args):
    if args.cmd=="check":
        frozen()
        return
    mf=read(local(MF))
    data=build()
    mf.setdefault("state","generated")
    if mf["chunks"] and any(mf.get(k)!=v for k,v in data.items()):
        need(args.revise,"已有冻结清单，请使用 --revise")
        save(f"render/history/{key(mf)}.json",mf)
        mf["state"]="generated"
    mf.update(data)
    mf["audio"]["mode"]=config()["audio"]
    save(MF,mf)
    check()
