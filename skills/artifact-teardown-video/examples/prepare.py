"""从空工作区生成独立参数化技术样本，不含审批或交付许可。"""
import argparse
import hashlib
import json
import math
import subprocess
import sys
from pathlib import Path

def part(k,name,size,z,material,shape="cylinder",x=0,**kw):
    p=dict(id=k,object=name,size=size,role="physical",position=[x,0,z],parent=None,material=material,
           shape=shape,source="自建几何样件",confidence="示意",contact="轴向间隙",order=0,gap=.5,
           axis=[0,0,1],limits=[-180,180],tolerance=.01,shots=["S01","S02"])
    p.update(kw)
    return p

def action(kind,target,amount=1,**kw):
    return dict(type=kind,target=target,amount=amount,basis="示意",**kw)

def prepare(name):
    slug="td-demo-"+name
    path=Path("projects")/slug
    if path.exists():raise FileExistsError(path)
    product=name in ("gear","groups")
    subprocess.run([sys.executable,Path(__file__).resolve().parents[1]/"scripts/teardown.py","init","--slug",slug,"--type","product" if product else "artifact"],check=True)
    cfg=json.loads((path/"teardown.json").read_text())
    (path/"test-origin.json").write_text(json.dumps(dict(fixture_origin=name)))
    cfg["brand"]["watermark"]="技术样片"
    cfg.update(fixture=True,fixture_origin=name,stage={"jade":"orbit","lamp":"diagonal","gear":"diagonal","groups":"groups"}[name])
    if name=="lamp":
        parts=[part("base","灯座",[120,120,18],9,"bronze",age=.82),
               part("stem","灯柱",[29,29,78],48.5,"brass",parent="base",order=1),
               part("tray","灯盘",[135,135,16],47.5,"bronze",parent="stem",order=2,age=.65),
               part("rim","盘沿",[135,135,24],20.5,"bronze","ring",parent="tray",order=3,bore=.85,age=.65)]
        parts.extend([part("wick","灯芯",[6,6,23],20,"rubber",parent="tray",order=4),
                      part("fire","火焰示意",[14,14,32],158,"gold","cone",role="display")])
        for p in parts:p.update(source="自建油灯剖面试件，盘承油、棉芯毛细供油，火焰示意",shots=["S01","S02","S03"])
        a=[]
        for k,start,end,amount in [("rim",0,.15,40),("tray",.15,.27,36),("stem",.27,.4,24)]:
            curve=[[0,0]]+([[start,0]] if start else [])+[[end,1],[1-end,1],[1-start,0]]+([[1,0]] if start else [])
            a.append(action("extract",k,amount,curve=curve))
        b=[action("ignite","fire")]
    elif name=="gear":
        common=dict(module=4,pressure=20,backlash=.16,source="自建标准渐开线，模数4毫米，压力角20度，中心距100毫米")
        parts=[part("drive","主动轮",[88,88,18],9,"brass","gear",-60,teeth=20,**common),
               part("driven","从动轮",[128,128,18],9,"metal","gear",40,teeth=30,phase=math.pi/30,
                    contact_with="drive",contact="外啮合齿面",gap=.075,tolerance=.045,**common)]
        a=[action("extract","driven",42)]
        b=[action("rotate","drive",90),action("gear","driven",90,driver="drive",driver_teeth=20)]
    elif name=="jade":
        parts=[part("jade","玉琮单体",[100,100,75],37.5,"jade","cong",bore=.56,monolith=True)]
        from PIL import Image, ImageDraw
        records=[]
        motifs=[]
        for i in range(8):
            pic=Image.new("RGB",(240,112),"#a4ba92")
            draw=ImageDraw.Draw(pic)
            draw.regular_polygon((120,56,48),n_sides=3+i,outline="#294839",width=6)
            draw.line((18,56,70,56),fill="#375445",width=4)
            draw.line((170,56,222,56),fill="#375445",width=4)
            rel=f"assets/patch-{i}.png"
            pic.save(path/rel)
            sha=hashlib.sha256((path/rel).read_bytes()).hexdigest()
            records.append(dict(path=rel,sha256=sha,credit=dict(source="自建定位图案，非历史纹饰"),license_checked=True,privacy_checked=True))
            motifs.append(dict(id=f"M{i+1}",image=rel,sha256=sha,face=1+i//2,uv=[.5,.72 if i%2==0 else .28],size=[59,26]))
        parts[0]["motifs"]=motifs
        (path/"assets/manifest.json").write_text(json.dumps(dict(assets=records),ensure_ascii=False))
        a=[action("orbit","jade",360,curve=[[0,0],[1,1]])]
        b=[action("section","jade")]
    else:
        parts=[part("case","外壳",[100,72,18],9,"plastic","box"),
               part("board","电路板",[90,60,4],13,"pcb","box",parent="case",order=1),
               part("chip","芯片",[32,28,6],6,"rubber","box",parent="board",order=2)]
        for p in parts:
            p["group_offset"]=-10
            if not p["parent"]:p["position"][0]=-58
        parts.extend([part("housing","电源底座",[84,70,16],8,"metal",x=58,group_offset=10),
                      part("cell","电芯",[69,52,22],20,"brass","box",parent="housing",order=1,group_offset=10)])
        a=[action("explode","board",25),action("explode","chip",22),action("explode","cell",36)]
        b=[action("xray","case"),action("highlight","chip")]
    shots=[]
    programs={"lamp":[(25,a),(12,b),(10,[action("highlight","tray")])],
              "gear":[(15,a),(31,b)],"groups":[(16,a),(14,b)],
              "jade":[(36,a),(36,b),(10,[action("highlight","jade")])]}
    end=0
    for i,(duration,actions) in enumerate(programs[name]):
        shot=dict(id=f"S0{i+1}",start=end,end=end+duration,actions=actions,label=parts[-1]["id"],elevation=64 if name=="gear" else 25)
        if name=="gear":
            shot["mesh_contact"]=i==1
            shot["wide_frame"]=shot["start"]+1
            shot["mini_curve"]=[[0,1],[.3,1],[.7,-1],[1,-1]] if i==0 else [[0,-1],[1,-1]]
        if name=="jade":
            shot["motifs"]=["M"+str(j+1) for j in (range(8) if not i else range(4))]
            parts[0]["shots"]=["S01","S02","S03"]
        if name=="lamp":
            shot["label"]="tray" if i else "rim"
            if i!=1:actions.append(action("ignite","fire",curve=[[0,0],[1,0]]))
        shots.append(shot)
        end+=duration
    time=dict(fixture_origin=name,mode="continuous",shots=shots,captions=[dict(start=0,end=end,text="定位图案为示意" if name=="jade" else "结构原理示意")])
    for key,data in [("teardown",cfg),("components",dict(unit="mm",parts=parts,fixture_origin=name)),("timeline",time)]:
        (path/(key+".json")).write_text(json.dumps(data,ensure_ascii=False,indent=2))
if __name__=="__main__":
    p=argparse.ArgumentParser()
    p.add_argument("name",choices=["lamp","gear","jade","groups"])
    prepare(p.parse_args().name)
