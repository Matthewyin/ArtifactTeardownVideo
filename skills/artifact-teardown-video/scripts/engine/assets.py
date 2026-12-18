"""本机核对来源与隐私，视频转码只在生产节点执行。"""
import json
import re
import subprocess
from PIL import Image
from .common import read, local, digest, need, PROBE


def validate_rights(item):
    credit=item.get("credit",{})
    source=credit.get("source","")
    need(item.get("license_checked") is True and isinstance(source,str) and source.strip()
         and not re.search(r"待核|未知|未确认|占位|^unknown$|^pending$|^todo$|^placeholder$",source.strip(),re.I),"未冻结来源及使用许可")
    need(item.get("privacy_checked") is True or item.get("category")=="historical_photo" and
         item.get("photo_id") and item.get("privacy_exempt") is True,"缺少隐私核验")
    need(item.get("status","OK") in ("OK","LOW_RES") and
         not re.search(r"EXCLUDE|NONCOMMERCIAL|RESTORED|CC[- ]?BY[- ]?NC|禁止商用|仅限非商用",str(credit),re.I),"禁止使用该素材")


def registered(path, *, name=None, ledger=None):
    ledger=ledger or local("assets/manifest.json")
    need(ledger.is_file(),"无素材登记表")
    entries=[a for a in read(ledger)["assets"] if a["path"]==(name or str(path))]
    need(len(entries)==1,"素材未登记或路径重复")
    item=entries[0]
    validate_rights(item)
    need(item["sha256"]==digest(path),"登记后素材摘要已改变")
    return item


def check_metadata(path):
    if path.suffix.lower() in (".png",".jpg",".jpeg",".webp"):
        with Image.open(path) as im:
            need(im.format=={".jpg":"JPEG",".jpeg":"JPEG",".png":"PNG",".webp":"WEBP"}[path.suffix.lower()],"伪装的图片")
            im.load()
            need(not im.getexif() and not getattr(im,"text",{}) and
                 not any(k.lower() in ("exif","comment","description","xmp","icc_profile","photoshop") for k in im.info),
                 "请清除图片私有元数据")
        return
    info=json.loads(subprocess.check_output([PROBE,"-v","error","-show_streams","-show_format","-show_chapters","-of","json",path]))
    need(info.get("streams") and not info.get("chapters"),"不允许空轨或章节元数据")
    formats={".mp4":"mp4",".mov":"mov",".m4a":"m4a",".mp3":"mp3",".wav":"wav",".flac":"flac"}
    ext=path.suffix.lower()
    need(formats.get(ext) in info["format"]["format_name"].split(","),"容器和扩展名不符")
    kinds=[s.get("codec_type") for s in info["streams"]]
    need(kinds.count("video")==int(ext in (".mp4",".mov")) and kinds.count("audio")<=1,"音视频流与文件类别不符")
    for stream in info["streams"]:
        need(stream["codec_type"] in ("audio","video") and not stream.get("disposition",{}).get("attached_pic"),"不允许附加流")
    for obj in [info["format"],*info["streams"]]:
        for k,v in obj.get("tags",{}).items():
            allowed={"major_brand":r"[\w ]{1,8}","minor_version":r"\d+","compatible_brands":r"[a-zA-Z0-9 ]{1,64}",
                     "language":r"[a-z]{3}","handler_name":"VideoHandler|SoundHandler","vendor_id":r"(?:\[0\]){4}|appl",
                     "encoder":r"Lav[fFcC][0-9.]+(?: (?:libx264|aac|pcm_[a-z0-9]+))?"}
            need(k in allowed and re.fullmatch(allowed[k],v),"请移除容器或音视频流的非技术标签")



def model_links(path):
    """拒绝常见外部引用，网格导入后统一使用单独登记的贴图。"""
    ext=path.suffix.lower()
    if ext==".obj":
        need(not re.search(r"(?im)^\s*(mtllib|call|csh)\s",path.read_text()),"OBJ 禁止外链")
    if ext==".glb":
        import struct
        with path.open("rb") as f:
            magic,version,length,size,kind=struct.unpack("<4sIII4s",f.read(20))
            need(magic==b"glTF" and version==2 and length==path.stat().st_size and kind==b"JSON" and 0<size<=length-20,"GLB 文件头无效")
            doc=json.loads(f.read(size))
            for item in doc.get("buffers",[])+doc.get("images",[]):
                need("uri" not in item or item["uri"].startswith("data:"),"GLB 包含外链")
            need(not doc.get("extensionsUsed") and not doc.get("extensionsRequired"),"需先展平扩展")
            need(doc.get("meshes") and doc.get("buffers") and not doc.get("animations"),"只接受静态自包含 GLB")
    if ext==".obj":
        lines=[x.split()[0] for x in path.read_text(encoding="utf-8-sig").splitlines() if x.strip() and not x.strip().startswith("#")]
        need("v" in lines and "f" in lines and set(lines)<=set("v vt vn o g s f usemtl".split()),"非独立网格 OBJ")
    if ext==".blend":
        data=path.read_bytes()
        need(data.startswith(b"BLENDER17-01v0502"),"只收未压缩 Blender 5.2 独立网格库")
        i=17
        blocks=[]
        while i+32<=len(data):
            name=data[i:i+4].rstrip(b"\0")
            need(name in b"REND TEST GLOB DATA WM SN WS SC OB ME MA DNA1 ENDB".split(),"Blend 含非网格依赖或代码")
            blocks.append(name)
            i+=32+int.from_bytes(data[i+16:i+24],"little")
        need(i==len(data) and b"ME" in blocks and blocks[-2:]==[b"DNA1",b"ENDB"],"无效 Blend")
    if ext==".fbx":
        data=path.read_bytes()
        need(data.startswith(b"Kaydara FBX Binary  \0\x1a\0"),"只收二进制 FBX")
        version=int.from_bytes(data[23:27],"little")
        need(7100<=version<=7700,"FBX 版本不支持")
        w=8 if version>=7500 else 4
        names=set()
        def scan(i,end,depth):
            need(depth<100,"FBX 嵌套异常")
            while i+3*w+1<=end:
                stop=int.from_bytes(data[i:i+w],"little")
                if stop==0:return
                n=int.from_bytes(data[i+2*w:i+3*w],"little")
                i+=3*w
                length=data[i]
                name=data[i+1:i+1+length].lower()
                need(name and name not in (b"filename",b"relativefilename",b"video",b"texture",b"media",b"content",b"reference",b"script",b"cache",b"filetexture"),f"FBX 引用外部资源 {name}")
                names.add(name)
                start=i+1+length+n
                if name==b"references":need(n==0 and stop-start<=3*w+1,"FBX References 非空")
                need(i<start<=stop<=end,"FBX 块越界")
                scan(start,stop,depth+1)
                i=stop
        scan(27,len(data),0)
        need({b"geometry",b"polygonvertexindex",b"vertices"}<=names,"FBX 无网格")
