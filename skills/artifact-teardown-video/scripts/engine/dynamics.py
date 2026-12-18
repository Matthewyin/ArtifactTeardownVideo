"""固定步长质点积分。每步保留输入、前态和输出校验。"""
import math
from .common import key, need, local, read, save

def bake(settings,start,end,*,repair=True,steps=2):
    need(0<=start<end and settings["solver"]=="particle-v1","解算器或区间错误")
    src=key([settings,start,end,30,steps])
    root=local("render/simulation/"+src)
    dt=1/30
    pos=settings["position"]
    vel=settings["velocity"]
    gravity=settings["acceleration"]
    drag=settings["drag"]
    need(all(len(v)==3 and all(math.isfinite(x) for x in v) for v in (pos,vel,gravity)) and 0<=drag<30,"无效初值")
    prev=src
    frames={}
    changed=[]
    for f in range(start,end):
        path=root/f"{f}.json"
        try:
            row=read(local(path))
            state=row["state"]
            need(state["source"]==src and state["previous"]==prev and state["frame"]==f and row["sha256"]==key(state),"检查点损坏")
            pos,vel=state["position"],state["velocity"]
        except (OSError,ValueError,KeyError,TypeError):
            need(repair,f"检查点缺帧或失效 {f}")
            if f!=start:
                vel=[v+(a-drag*v)*dt for v,a in zip(vel,gravity)]
                pos=[x+v*dt for x,v in zip(pos,vel)]
            state=dict(source=src,previous=prev,frame=f,position=pos,velocity=vel)
            save(path,dict(sha256=key(state),state=state))
            changed.append(f)
        prev=key(state)
        if f>start:
            old=frames[str(f-1)]
            for i in range(1,steps):
                frames[str(f-1+i/steps)]=[x+(y-x)*i/steps for x,y in zip(old,pos)]
        frames[str(f)]=pos
    index=root/"cache.json"
    doc=dict(source=src,frames=frames,last=prev)
    if repair:
        try:valid=read(index)==doc
        except (ValueError,OSError):valid=False
        if not valid:save(index,doc)
    else:need(read(index)==doc,"烘焙清单与检查点不符")
    return dict(source=src,cache=str(index),changed=changed)
