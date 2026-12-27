"""分段流拷贝，衍生版本独立编码，成片重新解码取证。"""
import os
import csv
import json
import shutil
import subprocess
import sys
from pathlib import Path
import numpy as np
from PIL import Image
from .common import config, local, read, save, digest, key, need, approval, fixture, record, font, SCRIPTS, ff, FF, PROBE
from .plan import frozen, MF
from .render import verified, visual, review_inputs, frames, raw, label, subtitle, qc, ENCODE, view, receipt, size, subtitle_box
from .audio import premix, normalize

def captions(cfg,folder,total):
    from .voice import format_srt_ts
    track=None
    if cfg["audio"] in ("voice","mix"):
        mf=read(local("tts/manifest.json"))
        need(mf["script_sha256"]==digest(local("tts/tts_script.json")),"口播稿已变")
        for name in ("narration.wav","narration.srt"):
            need(digest(local("tts/"+name))==mf["hashes"][name],"旁白或字幕已替换")
        need(mf["total_duration"]<=total/30,"旁白超过动作轴")
        if not fixture(cfg):
            script=read(local("tts/tts_script.json"))
            need(script["source_sha256"]==digest(local(script["source_script"])),"原稿有变")
            approval("script",{"source":script["source_sha256"],"script":mf["script_sha256"],"timeline":digest("timeline.json")})
            approval("voice",mf,("user",))
        track=local("tts/narration.wav")
        rows=[c for seg in mf["segments"] for c in seg["subtitles"]]
        save(folder/"timing.json",dict(segments=mf["segments"]))
    else:
        rows=[dict(start=s["start"]/30,end=s["end"]/30,text=s["text"]) for s in read("timeline.json")["captions"]]
    if cfg["subtitles"]=="none":return track,[]
    need(rows,"缺少字幕")
    srt=folder/"clean.srt"
    srt.write_text("".join(f"{i}\n{format_srt_ts(r['start'])} --> {format_srt_ts(r['end'])}\n{r['text']}\n\n" for i,r in enumerate(rows,1)))
    if track:need(digest(srt)==digest("tts/narration.srt"),"字幕与对齐记录不符")
    subprocess.run([sys.executable,SCRIPTS/"check_subtitles_and_copy.py","subtitles","--srt",srt],check=True)
    return track,rows

def sound(cfg,folder,total,track):
    if cfg["audio"]=="silent":return []
    ref=folder/"reference.wav"
    if track:
        ff("-i",track,"-af","aresample=48000,aformat=channel_layouts=stereo,apad","-t",total/30,ref)
    else:ff("-f","lavfi","-i","anullsrc=r=48000:cl=stereo","-t",total/30,ref)
    if cfg["audio"] in ("music","mix"):
        b=cfg["music"]
        path=Path(b["file"])
        if not fixture(cfg):
            from .remote import music_source
            if path.is_symlink():
                source=music_source(path)
            else:
                need(os.environ.get("TEARDOWN_NODE")=="1","本机配乐须从共享曲库链接")
                source=local(path)
                need(b["sha256"] in local("bgm/AUDIO_CREDITS.md").read_text(),"节点缺配乐台账")
            need(b["content_id"] is False and b["license_checked"] is True and b["url"].startswith("https://pixabay.com/"),"曲目未获核验")
            approval("music-0",b,("user",))
        else:source=local(path)
        copy=folder/("music"+source.suffix)
        shutil.copyfile(source,copy)
        need(digest(copy)==b["sha256"],"曲目摘要不符")
        premix(ref,folder/"mix.wav",[dict(b,file=str(copy))],total)
        ref=folder/"mix.wav"
    audio=normalize(folder,ref)
    return ["-i",audio,"-map","0:v","-map","1:a","-c:a","aac","-b:a","256k","-ac","2","-ar","48000"]

def overlay(master,dest,layers):
    args=["-i",master]
    graph=[]
    for i,(path,expr) in enumerate(layers,1):
        args.extend(["-i",path])
        src=f"v{i-1}" if i>1 else "0:v"
        graph.append(f"[{src}][{i}:v]overlay=0:0:enable='{expr}'[v{i}]")
    ff(*args,"-filter_complex",";".join(graph),"-map",f"[v{len(layers)}]","-map","0:a?","-c:a","copy",*ENCODE,dest)

def hide_ranges(brand,aspect,n):
    ranges=brand.get("hide_"+aspect.replace(":","x"),brand.get("hide",[]))
    first=0
    for a,b in sorted(ranges):
        need(type(a)==type(b)==int and 0<=a<b<=n,"水印避让帧越界")
        if a<=first:first=max(first,b)
    need(first<n,"水印不可全程隐藏")
    return ranges,first


def comparison(cfg,folder,aspect):
    if aspect=="9:16":return []
    if cfg.get("aspect")=="16:9":return ["--single-wide"]
    return ["--portrait",folder.parent/"9x16/clean.mp4"]


def variants(cfg,folder,rows,n,design=None):
    brand=cfg["brand"]
    design=design or read("design-tokens.json")
    aspect="16:9" if design["profile"]=="artifact-16x9" else "9:16"
    col=design["colors"]
    clean=folder/"clean.mp4"
    mode=cfg["subtitles"]
    wm=None
    if cfg.get("aspect")=="dual":
        need(brand.get("watermark","").strip(),"双机位交付须填写已核准的品牌水印")
    if brand.get("watermark"):
        ranges,_=hide_ranges(brand,aspect,n)
        im=Image.new("RGBA",size(design))
        face=font(brand.get("brush","LxgwWenKai-Regular.ttf"),brand.get("watermark_size",33))
        _,a,r,b=design["safe"]["watermark"]
        label(im,(r-3,(a+b)//2),brand["watermark"],face,design["safe"]["watermark"],col["subtitle"]+"AC",col["outline"]+"70",1,"rm")
        im.save(folder/"watermark.png")
        enable="*".join(f"not(between(n,{int(a)},{int(b)-1}))" for a,b in ranges) or "1"
        wm=folder/(cfg["slug"]+"-"+aspect.replace(":","x")+"-水印版.mp4" if cfg.get("aspect") in ("dual","16:9") else "watermark.mp4")
        overlay(clean,wm,[(folder/"watermark.png",enable)])
        save(folder/"brand.json",dict(brand=brand,font=digest(face.path),clean=digest(clean),mask=digest(folder/"watermark.png")))
    if mode=="switch":
        out=folder/"switch.mp4"
        ff("-i",clean,"-i",folder/"clean.srt","-map","0","-map","1:s","-c","copy","-c:s","mov_text","-metadata:s:s:0","language=zho","-movie_timescale",90000,out)
        ff("-i",out,"-map","0:s:0",folder/"decoded.srt")
        need((folder/"decoded.srt").read_text().strip()==(folder/"clean.srt").read_text().strip(),"可切换字幕回读不符")
    elif mode=="burn":
        out=folder/"burn.mp4"
        layers=[]
        for i,r in enumerate(rows):
            im=Image.new("RGBA",size(design))
            subtitle(im,r["text"],cfg,col,design)
            path=folder/f"text-{i}.png"
            im.save(path)
            layers.append((path,f"gte(t,{r['start']})*lt(t,{r['end']})"))
        overlay(clean,out,layers)
    if mode in ("burn","switch"):
        qc(out,n,"--aspect",aspect,*comparison(cfg,folder,aspect),*(["--silent-master"] if cfg["audio"]=="silent" else []))
    return wm

def evidence(mf,folder):
    parts=read("components.json")["parts"]
    required={(item["id"],shot):p for p in parts if p["role"]=="physical" for item in [p,*p.get("motifs",[])] for shot in item.get("shots",p["shots"])}
    best={}
    seq=list(frames(mf))
    visible={frame["shot"]["id"]:frame["shot"].get("motifs") for frame in seq}
    required={(name,shot):p for (name,shot),p in required.items() if p.get("id")==name or visible.get(shot) is None or name in visible[shot]}
    need(all(any(name==m["id"] for name,_ in required) for p in parts for m in p.get("motifs",[])),"纹饰无出镜镜号")
    priority=set()
    for frame in seq:
        meta,ids,rgba=raw(frame)
        shot=frame["shot"]
        f=frame["f"]
        for name,sid in required:
            if shot["id"]!=sid:continue
            idx=meta["indices"][name]
            need(0<idx<10000 and list(meta["indices"].values()).count(idx)==1,"编号冲突")
            count=int(np.count_nonzero(ids==idx))
            if count>best.get((name,sid),(0,))[0]:best[name,sid]=(count,frame,idx)
        for a in shot.get("actions",[]):
            if (a["target"],shot["id"]) not in required:continue
            extrema=a.get("curve",[[.4,1],[.6,1]])
            if f in [shot["start"]+round(t*(shot["end"]-1-shot["start"])) for t,v in extrema if abs(v)>0]:
                priority.add((a["target"],shot["id"],f))
    need(best.keys()==required.keys(),f"主视图缺少 {required.keys()-best.keys()}")
    targets={(name,sid,r[1]["f"]) for (name,sid),r in best.items()}|priority
    rows=[]
    design=mf.get("design") or read("design-tokens.json")
    background=design["colors"]["background"]
    with (folder/"构件出镜.csv").open("w") as handle:
        writer=csv.writer(handle)
        writer.writerow(["构件","对象","镜号","帧","编号","像素","框","解码差","证据图","动作极值"])
        for name,sid,f in sorted(targets):
            frame=seq[f]
            img=folder/f"F{f}.png"
            if not img.exists():
                ff("-ss",f"{f/30:.8f}","-i",folder/"clean.mp4","-frames:v","1",img)
            meta,ids,rgba=raw(frame)
            idx=meta["indices"][name]
            mask=ids==idx
            y,x=np.where(mask)
            count=len(x)
            need(ids.shape==size(design)[::-1] and count>=1024 and np.ptp(x)>=15 and np.ptp(y)>=15,f"原生可见像素不足 {name} F{f} {count}")
            pixels=np.asarray(Image.open(img).convert("RGB"))[mask].astype(float)
            bg=Image.new("RGBA",size(design),background)
            if config().get("grading"):
                from .layers import split
                rgba=split(frame,meta,ids,rgba,config()["grading"])
            bg.alpha_composite(rgba)
            delta=np.abs(pixels-np.asarray(bg)[mask,:3]).mean()
            contrast=np.abs(pixels-np.array(list(bytes.fromhex(background[1:])))).mean(axis=1)
            readable=int((contrast>6).sum())
            need(readable>=1024 and delta<18 and pixels.mean(axis=1).std()>1.2,f"成片可辨性不足 {name} F{f} 可辨 {readable} 差值 {delta}")
            bbox=[int(x.min()),int(y.min()),int(x.max()+1),int(y.max()+1)]
            risk=(name,sid,f) in priority
            writer.writerow([name,required[name,sid]["object"],sid,f,idx,count,bbox,round(delta,3),img.name,risk])
            rows.append(dict(id=name,shot=sid,frame=f,index=idx,pixels=count,decoded_pixels=readable,risk=risk,mask=meta["hashes"][".npy"],decoded=record(img)))
    save(folder/"evidence.json",rows)
    audit_cuts(mf,folder,seq)


def audit_cuts(mf,folder,seq):
    time=read("timeline.json")
    report=[]
    if config()["audio"] in ("voice","mix"):
        time["captions"]=[dict(text=r["text"],start=round(r["start"]*30),end=round(r["end"]*30)) for item in read("tts/manifest.json")["segments"] for r in item["subtitles"]]
    if config()["subtitles"]=="none":time["captions"]=[]
    for c in mf["chunks"][1:]:
        f=c["start"]
        prev=None
        rows=[]
        for j in range(max(0,f-2),min(f+2,len(seq))):
            img=folder/f"cut-{j}.png"
            ff("-ss",f"{j/30:.8f}","-i",folder/"clean.mp4","-frames:v","1",img)
            pic=np.asarray(Image.open(img).crop(mf["design"]["safe"]["subject"]).convert("L")).astype(float)
            change=float(np.abs(pic-prev).mean()) if prev is not None else 0
            prev=pic
            state=read(seq[j]["prefix"]+".json")
            rows.append(dict(frame=j,change=change,image=record(img),camera=state["camera"],lights=state["lights"],
                             mini=state["display"],caption=[s["text"] for s in time["captions"] if s["start"]<=j<s["end"]]))
        if config()["subtitles"]=="burn":
            for row in rows:
                j=row["frame"]
                out=folder/f"caption-cut-{j}.png"
                ff("-ss",f"{j/30:.8f}","-i",folder/"burn.mp4","-frames:v","1",out)
                box=subtitle_box(mf["design"])
                a=np.asarray(Image.open(out).crop(box).convert("RGB")).astype(float)
                b=np.asarray(Image.open(row["image"]["path"]).crop(box).convert("RGB")).astype(float)
                ink=int((abs(a-b).mean(axis=2)>25).sum())
                need((ink>100)==bool(row["caption"]),"接缝主字幕显示异常")
                row.update(burn=record(out),ink=ink)
        if time["mode"]=="continuous":
            d=[x["change"] for x in rows]
            mid=min(2,f)
            need(d[mid]<=max(d[:mid]+d[mid+1:])*2+1.5,"解码接缝突跳")
            left,right=rows[mid-1],rows[mid]
            if left["mini"] and right["mini"]:
                need(all(np.linalg.norm(np.subtract(v,right["mini"][k]))<.06*left["camera"][-1] for k,v in left["mini"].items()),"微缩切点突跳")
        report.append(rows)
    save(folder/"seams.json",report)


def decision(mf,cfg,cmd):
    need(not fixture(cfg),"隔离样片无批准与交付状态")
    for aspect in mf["views"]:review_inputs(view(mf,aspect))
    doc=verified(read(local("output/"+mf["version"]+"/snapshot.json")))
    need(mf["deliverables"] and mf["deliverables"][-1]==record(local("output/"+mf["version"]+"/snapshot.json")),"核准快照被替换")
    need(doc["state"]=="technical_pass" and doc["files"] and doc["inputs"]==key(mf["inputs"]) and doc["tools"]==mf["tools"],"换版后请重新送审")
    before,after={"review":("technical_pass","visual_pass"),"approve":("visual_pass","approved"),
                  "deliver":("approved","delivered")}[cmd]
    need(mf["state"]==before,f"须先完成 {before}")
    scope="final-"+mf["version"]
    roles=("independent",) if cmd=="review" else ("independent","user")
    seals=approval(scope,doc,roles)
    if cmd!="review":
        prior=read(local("output/"+mf["version"]+"/"+before+".json"))
        expected={k:v for k,v in seals.items() if cmd=="deliver" or v["role"]=="independent"}
        need(prior["state"]==before and prior["snapshot"]==mf["deliverables"][-1]
             and prior["seals"]==expected,"审批链原件发生变化")
    if cmd=="deliver":
        seals.update(approval("receipt-"+mf["version"],doc,("user",)))
    mf["state"]=after
    save("output/"+mf["version"]+"/"+mf["state"]+".json",dict(state=mf["state"],snapshot=mf["deliverables"][-1],seals=seals))
    save(MF,mf)

def main(args):
    mf=frozen()
    cfg=config()
    demo=fixture(cfg)
    if args.cmd!="master":return decision(mf,cfg,args.cmd)
    root=local("output/test" if demo else "output")
    v=int(mf["version"][1:])
    while (root/f"v{v}").exists() or list(Path(".").glob(f"*-v{v}*.mp4")):v+=1
    folder=root/f"v{v}"
    for aspect in mf["views"]:
        dest=folder/aspect.replace(":","x") if len(mf["views"])>1 else folder
        assemble(view(mf,aspect),cfg,demo,dest)
    need(frozen()==mf,"总装期间输入改变")
    for aspect in mf["views"]:review_inputs(view(mf,aspect))
    files=[record(p) for p in sorted(folder.rglob("*")) if p.is_file()]
    save(folder/"snapshot.json",dict(inputs=key(mf["inputs"]),tools=mf["tools"],files=files,state="test" if demo else "technical_pass"))
    if not demo:
        mf.update(version=f"v{v}",state="technical_pass")
        mf["deliverables"].append(record(folder/"snapshot.json"))
        save(MF,mf)
    print(folder)


def assemble(mf,cfg,demo,folder):
    review_inputs(mf)
    chunks=verified(read(receipt(mf,"chunks")))
    if not demo and cfg.get("review_chunks"):
        for chunk in chunks["files"]:approval(chunk["id"]+("-16x9" if mf["aspect"]=="16:9" else ""),chunk)
    need(chunks["inputs"]==visual(mf) and [x["signature"] for x in chunks["files"]]==[c["signature"] for c in mf["chunks"]],"分段过期或缺失")
    parts=folder/"chunks"
    parts.mkdir(parents=True)
    save(folder/"before.json",mf)
    n=mf["total_frames"]
    paths=[]
    for i,c in enumerate(chunks["files"],1):
        dest=parts/f"chunk_{i:02}_video.mp4"
        shutil.copyfile(c["path"],dest)
        need(digest(dest)==c["sha256"],"分段复制出现差异")
        paths.append(f"file 'chunks/{dest.name}'")
    playlist=folder/"concat.txt"
    playlist.write_text("\n".join(paths)+"\n")
    track,rows=captions(cfg,folder,n)
    audio=sound(cfg,folder,n,track)
    clean=folder/"clean.mp4"
    ff("-f","concat","-safe","0","-i",playlist,*audio,"-c:v","copy","-movie_timescale",90000,"-video_track_timescale",90000,"-movflags","+faststart",clean)
    wm=variants(cfg,folder,rows,n,mf["design"])
    extra=["--silent-master"] if not audio else ["--no-bgm","--manifest",folder/"timing.json"] if cfg["audio"]=="voice" else []
    aspect=mf["aspect"]
    extra+=["--aspect",aspect]
    if wm:
        _,first=hide_ranges(cfg["brand"],aspect,n)
        extra+=["--watermark-video",wm,"--watermark-frame",str(first)]
    if aspect=="16:9":
        extra+=comparison(cfg,folder,aspect)
        for s in read("timeline.json")["shots"]:
            f=s.get("wide_frame",(s["start"]+s["end"])//2)
            need(s["start"]<=f<s["end"],"横版代表帧越界")
            extra+=["--guard-frame",str(f)]
    qc(clean,n,"--chunks-dir",parts,"--json-out",folder/"qc.json","--sweetspot-dir",folder/"qc",*extra)
    evidence(mf,folder)
