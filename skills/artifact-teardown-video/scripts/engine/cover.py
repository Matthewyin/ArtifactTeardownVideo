"""确认三层标题与风格后，按指定实物图或渲染帧排版。"""
from pathlib import Path
import subprocess
import sys
import shutil
import numpy as np
from PIL import Image, ImageFont, ImageOps, ImageDraw, ImageFilter, ImageEnhance
from .common import SCRIPTS, config, local, need, approval, read, save, digest, fixture, record, font
from .assets import registered

STYLES=dict(zip("ABCDEFGH","暗场典藏 爆炸全景 新旧对照 内部剖视 微观纹饰 工业蓝图 X光路径 极简产品摄影".split()))
ROUTES=dict(zip("ABCDEFGH","whole explode compare section motif drawing xray product".split()))

def title_font():
    fonts = Path.home() / "Library/Fonts"
    candidates = [fonts / "优设标题黑.ttf", fonts / "YouSheBiaoTiHei.ttf"]
    path = next((p for p in candidates if p.is_file()), None)
    need(path is not None, "缺少封面主标字体优设标题黑，请检查 " + " 或 ".join(map(str,candidates)))
    try:
        face = ImageFont.truetype(str(path.resolve()),32)
    except OSError as exc:
        raise ValueError(f"无法读取封面主标字体 {path}，需要优设标题黑（YouSheBiaoTiHei）") from exc
    family = face.getname()[0]
    need(family=="YouSheBiaoTiHei",f"封面主标需要优设标题黑（YouSheBiaoTiHei），{path} 的字体 family 为 {family}")
    return face


def check_views(style,entries):
    views=[item["view_evidence"] for item in entries]
    for entry,v in zip(entries,views):
        need(v["view"]==ROUTES[style] and v["image_sha256"]==entry["sha256"] and v["source_frame"] and v["basis"],"底图证据与视角不符")
    v=views[0]
    if style=="C":
        need(views[1]["object"]==v["object"] and views[1]["camera"]==v["camera"] and [x["age"] for x in views]==["old","new"],"新旧必须同物同机位")
    elif style=="B":need(len(set(v["parts"]))>=3,"爆炸图缺部件")
    elif style=="D":need(len(v["cut"])==2 and v["object"],"缺剖面记录")
    elif style=="E":need(v["motif"] and v["face"] in range(1,5) and len(v["box"])==4,"缺微观位置")
    elif style=="F":need(v["dimensions"] and v["drawing"]=="geometry","须有工程几何与尺寸")
    elif style=="G":need(len(v["path"])>=2 and v["carrier"],"缺路径依据")
    elif style in ("A","H"):need(v["lighting"]==("low-key" if style=="A" else "high-key"),"灯光方案不匹配")
    return views

def layout(style,images,title,face,views,title_face):
    dark=style!="H"
    bg={"A":"#13100d","B":"#202523","C":"#231f1c","D":"#19272a","E":"#14271e","F":"#113150","G":"#021525","H":"#f1f3ef"}[style]
    ink="#f6ecd6" if dark else "#203239"
    page=Image.new("RGB",(1200,1600),bg)
    if style in ("A","H","G"):
        y,x=np.mgrid[:1600,:1200]
        fall=np.exp(-((x-600)**2/240000+(y-920)**2/380000))
        tone={"A":[68,54,33],"G":[4,37,55],"H":[12,10,14]}[style]
        page=Image.fromarray(np.clip(np.asarray(page)+fall[:,:,None]*tone,0,255).astype("u1"))
    draw=ImageDraw.Draw(page)
    if style=="F":
        for i in range(0,1600,40):
            draw.line((0,i,1200,i),fill="#214263")
            draw.line((i,0,i,1600),fill="#214263")
    for i,(source,view) in enumerate(zip(images,views)):
        im=source.convert("RGBA")
        if style=="E":
            box=view["box"]
            need(0<=box[0]<box[2]<=im.width and 0<=box[1]<box[3]<=im.height,"纹饰框越界")
            im=im.crop(box)
        if style=="G":
            route=view["path"]
            alpha=im.getchannel("A")
            im=ImageOps.colorize(im.convert("L"),"#06304d","#b8edff").convert("RGBA")
            im.putalpha(alpha)
            line=ImageDraw.Draw(im)
            for a,b in zip(route,route[1:]):
                need(all(0<=x<im.width and 0<=y<im.height for x,y in (a,b)),"路径越界")
                line.line([tuple(a),tuple(b)],fill="#fbd677",width=7)
                x,y=b
                u,v=np.subtract(b,a)
                length=np.hypot(u,v)
                need(length>0,"路径点重复")
                u,v=u/length,v/length
                line.polygon([(x,y),(x-24*u+12*v,y-24*v-12*u),(x-24*u-12*v,y-24*v+12*u)],fill="#fff8aa")
        bbox=im.getchannel("A").getbbox()
        need(bbox,"空底图")
        im=im.crop(bbox)
        width,height=(518,970) if style=="C" else (1070,945)
        pic=ImageOps.contain(im,(width,height),method=Image.Resampling.LANCZOS)
        x=(64+i*552 if style=="C" else 65)+(width-pic.width)//2
        y=405+(height-pic.height)//2
        if style in ("H","A"):
            shadow=Image.new("L",page.size)
            ImageDraw.Draw(shadow).ellipse((x+45,y+pic.height-54,x+pic.width-45,y+pic.height+62),fill=125)
            page.paste("#121719" if style=="H" else "#040303",(0,0,*page.size),shadow.filter(ImageFilter.GaussianBlur(36)))
        page.paste(pic,(x,y),pic)
        if style=="C":draw.text((x+pic.width//2,1420),["旧貌示意","初铸示意"][i],fill=ink,font=font(face,56),anchor="mm")
    lines=title.split("/")
    size=min(134,int(1060/max(map(len,lines))))
    need(len(lines)<=2 and size>=84,"请拆为两行以保证缩略可读")
    for j,line in enumerate(lines):
        pos=(600,205+(j-(len(lines)-1)/2)*(size+16))
        f=title_face.font_variant(size=size)
        box=draw.textbbox(pos,line,font=f,anchor="mm")
        need(box[0]>=36 and box[2]<=1164 and box[1]>=24 and box[3]<=396,"封面切字")
        draw.text(pos,line,font=f,fill=ink,anchor="mm")
    if style!="C":
        footer=views[0]["caption"]
        need(1<=len(footer)<=18,"图示说明长度不当")
        draw.text((600,1470),footer,font=font(face,52),fill=ink,anchor="mm")
    thumb=page.resize((300,400),Image.Resampling.LANCZOS)
    top=np.asarray(thumb.convert("L"))[:100]
    need(int(np.percentile(top,99))-int(np.percentile(top,1))>125,"缩略文字反差不足")
    return page,thumb

def main(args):
    cfg=config()
    data=read(local("publish.json"))
    style=data["style"]
    need(style in STYLES and data["view"]==ROUTES[style],"底图视角不适配")
    titles={k:data[k] for k in ("cover_title","channels_title","xhs_title")}
    need(all(t.strip() for t in titles.values()) and all(data[k].strip() for k in ("body_text","source","inference")),"缺少标题、正文、依据或推定说明")
    need(not ({"narration_file","body_file"}&data.keys()),"请在配置内直接写入正文")
    subprocess.run([sys.executable,SCRIPTS/"check_subtitles_and_copy.py","copy","--json","publish.json"],check=True)
    demo=fixture(cfg)
    if not demo:
        from .common import provenance
        provenance(cfg,publishing=True)
        approval("title",titles,("user",))
    sources=[local(p) for p in data["images"]]
    need(len(sources)==(2 if style=="C" else 1) and len({digest(p) for p in sources})==len(sources),"底图数错误或重复")
    views=check_views(style,[registered(p) for p in sources])
    spec=dict(data=data,views=views,images=[record(p) for p in sources])
    if not demo:approval("cover-"+style,spec,("user",))
    title_face=title_font()
    root=local("cover-image/test" if demo else "cover-image")
    v=1
    while (root/f"{style}-v{v}").exists():v+=1
    folder=root/f"{style}-v{v}"
    folder.mkdir(parents=True)
    images=[]
    for i,p in enumerate(sources):
        raw=folder/f"{i}-raw{p.suffix}"
        shutil.copyfile(p,raw)
        need(digest(raw)==spec["images"][i]["sha256"],"底图已替换")
        images.append(Image.open(raw))
    cover,thumb=layout(style,images,titles["cover_title"],cfg["brand"].get("font","NotoSansSC-Bold"),views,title_face)
    cover.save(folder/"cover.png")
    thumb.save(folder/"thumb.png")
    (folder/"发布稿.md").write_text("\n\n".join([*titles.values(),data["body_text"],"依据　"+data["source"],"推定说明　"+data["inference"]]))
    save(folder/"review.json",dict(spec=spec,state="test" if demo else "pending_review",files=[record(p) for p in folder.iterdir()]))
    print(folder)
