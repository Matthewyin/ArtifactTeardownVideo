"""联合光影层、编号层、短签层与成片分段。"""
import os
import re
import sys
import json
import subprocess
from pathlib import Path
import numpy as np
from PIL import Image,ImageDraw,ImageFilter
from .common import config, local, read, save, digest, key, need, approval, fixture, record, font, SCRIPTS, ff, FF, PROBE
from .plan import frozen, motion_module

ENCODE=["-movie_timescale","90000","-video_track_timescale","90000","-c:v","libx264","-x264-params","colorprim=bt709:transfer=bt709:colormatrix=bt709:range=tv","-preset","fast","-crf","15","-pix_fmt","yuv420p","-colorspace","bt709","-color_range","tv","-color_primaries","bt709","-color_trc","bt709","-flags","+cgop","-g","60","-threads","4"]

def size(design):
    return design["canvas"]["width"],design["canvas"]["height"]


def view(mf,aspect):
    design=mf["views"][aspect]
    chunks=[dict(c,signature=key([c["signature"],design["canvas"]])) for c in mf["chunks"]]
    return dict(mf,aspect=aspect,design=design,chunks=chunks)


def receipt(mf,name):
    return local("render/"+name+("-16x9" if mf["aspect"]=="16:9" else "")+".json")


def qc(path,count,*extra):
    subprocess.run([sys.executable,SCRIPTS/"qc_video_master.py","--video",path,"--expected-frames",str(count),*extra],check=True)

def label(im,pos,text,face,box,color,edge,width=2,anchor="mm"):
    draw=ImageDraw.Draw(im)
    rect=draw.textbbox(pos,text,font=face,anchor=anchor,stroke_width=width)
    need(all(a<=b for a,b in zip([box[0],box[1],rect[2],rect[3]],[rect[0],rect[1],box[2],box[3]])),f"文字越界 {text} {rect}")
    draw.text(pos,text,font=face,anchor=anchor,fill=color,stroke_width=width,stroke_fill=edge)
    return rect

def subtitle_box(d):
    x=d["subtitle"]["center"][0]
    w=d["subtitle"]["maxWidth"]//2
    y,b=d["safe"]["subtitle"]
    return [x-w,y,x+w,b]


def subtitle(im,text,cfg,colors,design):
    spec=design["subtitle"]
    x,y=spec["center"]
    face=font(cfg["brand"].get("font","NotoSansSC-Bold"),spec["size"])
    shadow=Image.new("RGBA",im.size)
    ImageDraw.Draw(shadow).text((x,y+4),text,anchor="mm",font=face,fill=(12,16,24,61))
    im.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(3)))
    label(im,(x,y),text,face,subtitle_box(design),colors["subtitle"],colors["outline"])

def raw(frame):
    prefix=frame["prefix"]
    meta=read(local(prefix+".json"))
    need(meta["signature"]==frame["signature"],"帧版本错误")
    for ext in (".png",".npy"):
        need(digest(local(prefix+ext))==meta["hashes"][ext],"损坏帧")
    if frame.get("passes"):
        exr=local(prefix+".exr")
        need(meta["hashes"][".exr"]==digest(exr),"光影层缺失或失效")
    ids=np.load(local(prefix+".npy"),allow_pickle=False)
    rgba=Image.open(local(prefix+".png"))
    rgba.load()
    need(rgba.size==size(frame["design"]) and rgba.mode=="RGBA" and ids.shape==rgba.size[::-1] and ids.dtype==np.uint16,"编号或图层错误")
    return meta,ids,rgba

def compose(frame,cfg,parts,colors):
    meta,ids,rgba=raw(frame)
    from .layers import split
    rgba=split(frame,meta,ids,rgba,cfg.get("grading",{}))
    design=frame["design"]
    safe=design["safe"]
    left,top,right,bottom=safe["subject"]
    im=Image.new("RGBA",rgba.size,colors["background"])
    im.alpha_composite(rgba)
    shot=frame["shot"]
    y,x=np.where(ids)
    need(len(x)>0 and x.min()>=left and x.max()<right and y.min()>=top and y.max()<bottom,f'主体越界 F{frame["f"]}')
    for p in parts:
        silhouette=p.get("wide_silhouette" if im.width>im.height else "silhouette")
        if silhouette and frame["f"]==p["reference_frame"]:
            with Image.open(local(silhouette)) as ref:
                target=np.asarray(ref.convert("L").resize(im.size))>127
            actual=ids==meta["indices"][p["id"]]
            score=(actual&target).sum()/max(1,(actual|target).sum())
            need(score>=p.get("min_iou",.9),f"轮廓不符 {score:.3f}")
    if meta["mini"]:
        for p in parts:
            if p["role"]=="physical":
                need(np.count_nonzero(ids==10000+meta["indices"][p["id"]])>=196,"微缩缺件 "+p["id"])
    labels=shot.get("labels",[shot["label"]] if shot.get("label") else [])
    names={p["id"]:p["object"] for p in parts}
    occupied=ids!=0
    face=font(cfg["brand"].get("font","NotoSansSC-Bold"),32)
    boxes=[]
    for k in labels:
        yy,xx=np.where(ids==meta["indices"][k])
        need(len(xx)>0,"短签指向不可见构件 "+k)
        text=names[k]
        w=int(face.getlength(text)/2)+12
        cx,cy=int(xx.mean()),int(yy.mean())
        candidates=[(xx.max()+w+14,cy),(xx.min()-w-14,cy),(cx,yy.min()-42),(cx,yy.max()+42)]
        candidates+=sorted(((x,y) for x in range(left+4+w,right-4-w,48) for y in range(top+32,bottom-30,46)),key=lambda a:(a[0]-cx)**2+(a[1]-cy)**2)
        for x,y in candidates:
            x,y=int(x),int(y)
            if left+w<=x<=right-w and top+29<=y<=bottom-29 and not occupied[y-28:y+28,x-w:x+w].any():
                boxes.append(label(im,(x,y),text,face,safe["subject"],colors["annotation"],colors["outline"]))
                occupied[y-28:y+28,x-w:x+w]=True
                break
        else:raise ValueError("短签无法避让")
    uncertain=any(p["confidence"]=="推定" for p in parts)
    if fixture(cfg) or uncertain or any(p["confidence"]=="示意" for p in parts) or any(a.get("basis","示意")=="示意" for a in shot["actions"]):
        tag="技术样片 · 原理示意" if fixture(cfg) else "复原推测" if uncertain else "原理示意"
        u,v=safe["leftTag"]
        a,b=safe["header"]
        label(im,(u+2,(a+b)//2),tag,face,[u,a,v,b],colors["annotation"],colors["outline"],1,"lm")
    if "motion" in shot:
        info=motion_module(design).overlay(im,shot["motion"],frame["f"],face,ids=ids,indices=meta["indices"],avoid=boxes)
        boxes.extend(info["labels"].values())
    return im,boxes

def frames(mf):
    for c in mf["chunks"]:
        spec=read(c["spec"])
        if "motion" in c:
            spec["shot"]["motion"]=c["motion"]
        base=local("render/layers/"+c["signature"])
        base.mkdir(parents=True,exist_ok=True)
        for f in range(c["start"],c["end"]):
            yield dict(f=f,design=mf["design"],prefix=str(base/f"{f:06}"),signature=key([c["signature"],f,mf["total_frames"]==f+1]),shot=spec["shot"],passes=bool(spec.get("passes")))

def verified(doc):
    for r in doc["files"]:
        need(digest(local(r["path"]))==r["sha256"],"送审件被替换")
    return doc

def review_inputs(mf):
    preview=verified(read(receipt(mf,"preview")))
    need(8<=len(preview["frames"])<=12 and len(preview["files"])==len(preview["frames"])+2 and preview["risk"],"预检不完整")
    need(preview["inputs"]==visual(mf),"样张已过期")
    if not fixture(config()):approval("visual-stage"+("-16x9" if mf["aspect"]=="16:9" else ""),preview)

def visual(mf):
    cfg=config()
    return key([mf.get("design"),cfg.get("grading"),mf["inputs"]["design"],mf["inputs"]["timeline"],cfg["subtitles"],mf["inputs"].get("tts/manifest.json"),mf["inputs"].get("tts/narration.srt"),[c["signature"] for c in mf["chunks"]],mf["tools"],cfg["brand"].get("font"),mf["inputs"]["research/结构考据与分镜计划.md"],mf["inputs"].get("rights")])

def render(todo,job):
    if not todo:return
    job["frames"]=todo
    file=local("render/job.json")
    # Blender 只打开重新核过引用、与登记逐字节相同的独立只读模型副本。
    from .assets import model_links,registered
    for part in job["components"]["parts"]:
        if not part.get("file"):continue
        original=local(part["file"])
        entry=registered(original)
        snapshot=local("render/geometry")/(entry["sha256"]+original.suffix.lower())
        snapshot=local(snapshot)
        snapshot.parent.mkdir(parents=True,exist_ok=True)
        if not snapshot.exists():
            import tempfile,shutil
            with tempfile.TemporaryDirectory(dir=snapshot.parent) as temporary:
                target=Path(temporary)/snapshot.name
                shutil.copyfile(original,target)
                need(digest(target)==entry["sha256"],"模型已变更")
                target.chmod(0o400)
                target.rename(snapshot)
        need(snapshot.stat().st_nlink==1 and digest(snapshot)==entry["sha256"],"冻结模型摘要不符")
        model_links(snapshot)
        part["file"]=str(snapshot)
    save(file,job)
    blender=os.environ.get("BLENDER_BIN")
    need(blender,"请在配置的三维节点运行")
    cmd=[blender,"-b","--factory-startup","--disable-autoexec","--python-exit-code","1","-P",Path(__file__).with_name("studio.py"),"--",file]
    if job.get("passes"):
        cmd[cmd.index("-P"):cmd.index("-P")]=["-P",Path(__file__).with_name("passes.py")]
    if sys.platform=="darwin":
        # 离线调度器已封网时沿用继承的沙箱，系统不允许重复套用。
        import ctypes
        probe=ctypes.CDLL(None).sandbox_check
        if not all(probe(os.getpid(),op,0)==1 for op in (b"network-outbound",b"network-inbound")):
            cmd=["sandbox-exec","-p","(version 1)(allow default)(deny network*)",*cmd]
    with local("render/blender.log").open("a") as log:
        subprocess.run(cmd,stdout=log,stderr=subprocess.STDOUT,check=True)

def encode_key(paths):
    encoder=subprocess.check_output([FF,"-version"],text=True)
    return key([encoder,ENCODE,digest(Path(__file__)),[digest(p) for p in paths]])


def encode(paths,dest):
    cmd=[FF,"-v","error","-nostdin","-y","-f","image2pipe","-framerate","30","-vcodec","png","-i","-","-vf","scale=in_range=full:out_color_matrix=bt709:out_range=tv,format=yuv420p,setparams=range=tv:colorspace=bt709:color_trc=bt709:color_primaries=bt709","-an",*ENCODE,dest]
    with subprocess.Popen(cmd,stdin=subprocess.PIPE) as proc:
        for p in paths:proc.stdin.write(local(p).read_bytes())
        proc.stdin.close()
        need(proc.wait()==0,"编码失败")
    data=subprocess.check_output([FF,"-v","error","-i",dest,"-frames:v","1","-c:v","copy","-bsf:v","h264_mp4toannexb","-f","h264","-"])
    need(any(n and n[0]&31==5 for n in re.split(b"\0\0\0?\1",data)),"分段首帧非 IDR")

def continuity(seq,time):
    if time["mode"]!="continuous":return []
    result=[]
    for shot in time["shots"][1:]:
        f=shot["start"]
        rows=[read(seq[j]["prefix"]+".json") for j in range(max(0,f-2),min(len(seq),f+2))]
        vectors=np.array([r["camera"]+r["lights"]+sum(r["pivots"].values(),[])+sum(r["rotations"].values(),[]) for r in rows])
        v=np.abs(np.diff(vectors,axis=0))
        cut=min(1,f-1)
        other=np.delete(v,cut,axis=0)
        need(len(other)>0 and np.all(v[cut]<=other.max(axis=0)*2+1e-5),"连续镜头接缝突跳")
        result.append(dict(frame=f,delta=v.tolist()))
    return result

def main(args):
    original=frozen()
    for aspect in original["views"]:
        render_view(args,original,view(original,aspect))


def render_view(args,original,mf):
    cfg=config()
    design=mf["design"]
    demo=fixture(cfg)
    preview=args.cmd=="preview"
    if not preview:review_inputs(mf)
    custom=cfg.get("custom")
    if custom:need(custom==args.trust==digest(local("custom.py")),"必须显式信任当前定制摘要")
    need(not (demo and custom),"隔离样件禁止信任定制程序")
    components=read("components.json")
    time=read("timeline.json")
    if cfg["audio"] in ("voice","mix"):
        narration=read(local("tts/manifest.json"))
        time["captions"]=[dict(text=c["text"],start=round(30*c["start"]),end=round(30*c["end"])) for r in narration["segments"] for c in r["subtitles"]]
    n=mf["total_frames"]
    seq=list(frames(mf))
    keys=sorted(set(np.linspace(0,n-1,min(n,12),dtype=int).tolist()))
    if "keyframes" in time:
        keys=time["keyframes"]
        need(8<=len(keys)<=12 and sorted(set(keys))==keys and keys[0]==0 and keys[-1]==n-1,"预检须含首尾及8–12帧")
    anchors=set()
    for s in time["shots"]:
        anchors.update([s["start"],s["end"]-1,*s.get("risk",[])])
        if "motion" in s:
            pack=motion_module().package(s["motion"])
            for t in pack["job"]["tracks"]:
                for field in ("start","stop","end"):
                    value=t.get(field)
                    f=pack["job"].get("cues",{}).get(value,value)
                    if f is not None and s["start"]<=f<s["end"]:
                        anchors.add(f)
        for a in s["actions"]:
            for x,_ in a.get("curve",[[.4,1],[.6,1]]):
                anchors.add(s["start"]+round(x*(s["end"]-s["start"]-1)))
    risks=sorted({j for f in anchors for j in range(max(0,f-2),min(n,f+3))})
    windows=[]
    for j,f in enumerate(risks):
        if not j or risks[j-1]+1!=f:windows.append(dict(index=j,first=f,last=f,jump=bool(j)))
        else:windows[-1]["last"]=f
    selection=sorted(set(keys+risks)) if preview else range(n)
    todo=[]
    for i in selection:
        try:raw(seq[i])
        except (OSError,ValueError,TypeError,KeyError,EOFError):todo.append(seq[i])
    print("三维补帧",len(todo),"复用",len(selection)-len(todo),flush=True)
    job=dict(size=size(design),total=n,stage=cfg["stage"],components=components,custom=custom,scale=100,samples=4 if demo else 48,quality=read(mf["chunks"][0]["spec"])["quality"])
    if cfg.get("lighting_layers",not demo):
        job.update(passes=True,quality=list(range(n)),samples=48)
    if job.get("passes") and todo:
        import shutil
        need(shutil.disk_usage("render").free>len(todo)*350*1024**2,"独立光影层空间不足，请按镜分批并保留已有缓存")
    if preview:
        job["blend"]="render/assembly-"+key([c["signature"] for c in mf["chunks"]])+".blend"
        if not local(job["blend"]).is_file() and not todo:todo=[seq[0]]
    if preview and "blend" in job and local(job["blend"]).exists():job.pop("blend")
    render(todo,job)
    if job.get("passes"):
        for frame in todo:
            prefix=frame["prefix"]
            meta=read(prefix+".json")
            meta["hashes"][".exr"]=digest(prefix+".exr")
            save(prefix+".json",meta)
    need(frozen()==original,"渲染期间输入变化")
    colors=design["colors"]
    folder=local("render/"+("preview/" if preview else "composite/")+visual(mf))
    folder.mkdir(parents=True,exist_ok=True)
    paths={}
    layout={}
    for i in selection:
        im,boxes=compose(seq[i],cfg,components["parts"],colors)
        if preview and cfg["subtitles"]!="none":
            for c in time["captions"]:
                if c["start"]<=i<c["end"]:subtitle(im,c["text"],cfg,colors,design)
        layout[i]=boxes
        paths[i]=folder/f"{i:06}.png"
        im.convert("RGB").save(paths[i],compress_level=2)
    save(folder/"layout.json",layout)
    if preview:
        video=folder/"risk.mp4"
        # 仅风险片标明原帧号与跳接，送审静帧和母版保持原样。
        risk_paths=[]
        jumps={w["first"] for w in windows if w["jump"]}
        face=font(cfg["brand"].get("font","NotoSansSC-Bold"),26)
        for f in risks:
            with Image.open(paths[f]) as shot:
                title=("跳接  " if f in jumps else "")+f"F{f}"
                _,a,r,b=design["safe"]["watermark"]
                ImageDraw.Draw(shot).text((r-8,(a+b)//2),title,font=face,anchor="rm",fill=colors["annotation"],stroke_width=1,stroke_fill=colors["outline"])
                path=folder/f"risk-{f}.png"
                shot.save(path)
                risk_paths.append(path)
        encode(risk_paths,video)
        save(receipt(mf,"preview"),dict(inputs=visual(mf),frames=keys,risk=risks,windows=windows,files=[record(p) for p in [*[paths[i] for i in keys],video,folder/"layout.json"]]))
        return
    seams=continuity(seq,time)
    out=[]
    paired={}
    if mf["aspect"]=="16:9" and len(mf["views"])>1:
        portrait=view(original,"9:16")
        chunks=verified(read(receipt(portrait,"chunks")))
        need(chunks["inputs"]==visual(portrait),"竖版分段已过期")
        paired={r["id"]:r["path"] for r in chunks["files"]}
    for c in mf["chunks"]:
        frameset=[paths[i] for i in range(c["start"],c["end"])]
        sig=encode_key(frameset)
        folder=local(f"render/chunks/{sig}")
        folder.mkdir(parents=True,exist_ok=True)
        dest=folder/"video.mp4"
        ticket=folder/"record.json"
        try:valid=ticket.exists() and dest.exists() and read(ticket)==record(dest)
        except (ValueError,OSError):valid=False
        if not valid:
            encode(frameset,dest)
            shot=seq[c["start"]]["shot"]
            representative=shot.get("wide_frame",(c["start"]+c["end"])//2)-c["start"]
            extra=[]
            if mf["aspect"]=="16:9":
                extra=["--portrait",paired[c["id"]]] if len(mf["views"])>1 else ["--single-wide"]
            qc(dest,len(frameset),*extra,"--aspect",mf["aspect"],"--chunk-only","--sweetspot-dir",folder/"qc",
               "--sample-frames","6","--guard-frame",str(representative))
            save(ticket,record(dest))
        out.append(dict(**record(dest),signature=c["signature"],id=c["id"]))
    save(receipt(mf,"chunks"),dict(inputs=visual(mf),files=out,seams=seams))
