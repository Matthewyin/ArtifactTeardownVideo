"""同次采样后按实际遮挡拆出透明部件层。保留联合照明亮度与颜色残差。"""
import numpy as np
from PIL import Image
from .common import digest,key,save,read,local,need

def lighting(path, size=None):
    # 仅接受本引擎输出的单视图、无压缩、逐行浮点 EXR。
    import struct
    with local(path).open("rb") as f:
        def name():
            value=b""
            while len(value)<256:
                c=f.read(1)
                if c==b"\0":return value
                need(c,"EXR 文件截断")
                value+=c
            raise ValueError("EXR 字段过长")
        need(f.read(4)==b"v/1\x01","EXR 文件头损坏")
        f.read(4)
        attrs={}
        while k:=name():
            name()
            attrs[k]=f.read(struct.unpack("<I",f.read(4))[0])
        x,y,r,b=struct.unpack("<4i",attrs[b"dataWindow"])
        W,H=r+1,b+1
        need(attrs[b"compression"]==b"\0" and x==y==0 and (W,H) in ((1080,1920),(1920,1080))
             and (size is None or (W,H)==tuple(size)),"EXR 尺寸或压缩错误")
        channels=attrs[b"channels"]
        order=[]
        while channels[0]:
            channel,tail=channels.split(b"\0",1)
            need(struct.unpack("<i",tail[:4])[0]==2,"需要32位光照层")
            order.append(channel.decode().split(".",1)[1])
            channels=tail[16:]
        offsets=np.fromfile(f,dtype="<u8",count=H)
    stride=len(order)*W*4+8
    need(len(offsets)==H and np.all(np.diff(np.sort(offsets))==stride),"EXR 行地址不连续")
    raw=np.memmap(path,dtype="u1",offset=int(offsets.min()),shape=(H,stride),mode="r")
    index=raw[:,:8].view("<i4")
    need(np.all(index[:,1]==stride-8) and np.array_equal(np.sort(index[:,0]),np.arange(H)),"EXR 行损坏")
    rows=np.argsort(index[:,0])
    values=raw[:,8:].view("<f4").reshape((H,len(order),W))
    def rgb(label,y,x):
        return np.column_stack([values[rows[y],order.index(label+"."+c),x] for c in "RGB"])
    def sample(y,x):
        result={}
        for name in ("Diffuse","Glossy","Transmission"):
            color=rgb(name+" Color",y,x)
            for part in ("Direct","Indirect"):
                result[(name+"_"+part).lower()]=color*rgb(name+" "+part,y,x)
        result["emission"]=rgb("Emission",y,x)
        result["joint"]=rgb("Combined",y,x)
        result["residual"]=result["joint"]-sum(v for k,v in result.items() if k!="joint")
        need(all(np.isfinite(v).all() for v in result.values()),"光影通道数值异常")
        return result
    return sample


def split(frame,meta,ids,rgba,grading):
    table=meta["indices"]
    need(set(grading)<=set(table),"指定调色构件不存在")
    prefix=local(frame["prefix"])
    art=np.asarray(rgba)
    output=art.copy()
    counts={}
    sample=None
    for name,idx in table.items():
        y,x=np.nonzero(ids==idx)
        if not len(x):continue
        pixels=art[y,x]
        # 亮度与色差可无损还原联合照明后的原始像素。
        rgb=pixels[:,:3].astype(np.int16)
        lum=((rgb.astype(np.int32)@[54,183,19]+128)//256).astype(np.int16)
        signature=key([meta["hashes"],idx])
        path=local(prefix.parent/"parts"/f"{prefix.name}-{idx}.npz")
        path.parent.mkdir(exist_ok=True)
        ticket=path.with_suffix(".json")
        try:
            doc=read(ticket)
            need(doc["signature"]==signature and doc["sha256"]==digest(path),"失效部件层")
        except (OSError,KeyError,ValueError,TypeError):
            channels={}
            if frame.get("passes"):
                if not sample:sample=lighting(str(prefix)+".exr",rgba.size)
                channels=sample(y,x)
            np.savez_compressed(path,**channels,x=x.astype("u2"),y=y.astype("u2"),light=lum.astype("u1"),chroma=rgb-lum[:,None],alpha=pixels[:,3])
            save(ticket,dict(signature=signature,sha256=digest(path)))
        grade=grading.get(name,{})
        factors=grade.get("light",{})
        need(not factors or frame.get("passes"),"需要启用独立光影通道")
        value=key([signature,grade])
        product=path.with_name(path.stem+"-"+value+".png")
        check=product.with_suffix(".json")
        try:
            need(read(check)["sha256"]==digest(product),"缓存失效")
            with Image.open(product) as data:layer=np.asarray(data).reshape(-1,4)[:len(x)]
        except (OSError,KeyError,ValueError,TypeError):
            with np.load(path,allow_pickle=False) as d:
                rgb=d["light"][:,None].astype(float)*grade.get("exposure",1)+d["chroma"]*grade.get("saturation",1)
                if factors:
                    # 在场景线性空间重算光照比例，再调整保留原视图变换的底图。
                    joint=d["joint"]
                    change=np.zeros_like(joint)
                    for channel,factor in factors.items():
                        need(channel in ("diffuse_direct","diffuse_indirect","glossy_direct","glossy_indirect","transmission_direct","transmission_indirect","emission") and 0<=factor<=4,"光影通道或增益无效")
                        change+=d[channel]*(factor-1)
                    rgb*=np.power(np.maximum(0,1+change/np.maximum(.0001,joint)),1/2.2)
                layer=np.column_stack([np.clip(rgb,0,255).astype("u1"),d["alpha"]])
            Image.fromarray(np.pad(layer,((0,(-len(layer))%512),(0,0))).reshape(-1,512,4)).save(product)
            save(check,dict(sha256=digest(product)))
        output[y,x]=layer
        counts[name]=dict(pixels=len(x),source=str(path),processed=str(product),signature=value)
    if not grading:need(np.array_equal(output,art),"联合光影重组不一致")
    save(str(prefix)+".layers.json",counts)
    return Image.fromarray(output)
