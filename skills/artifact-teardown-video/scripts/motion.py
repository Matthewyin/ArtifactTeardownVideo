"""烘焙同一动作的原生机位坐标，画幅之间只共用时间与素材。"""
from pathlib import Path
import sys
from engine.common import PUBLIC, need, read
from engine.plan import validate_wide

sys.path.insert(0,str(PUBLIC/"scripts"))
import motion_bake


def project(job):
    tracks=[]
    for t in job["tracks"]:
        wide=t.get("wide")
        need(wide and set(wide)<={"at","anchors","path","stroke","width","radius"},
             "双幅每轨须给出 wide 原生投影")
        need(all((k in t)==(k in wide) for k in ("at","anchors","path","stroke")),
             "横版定位方式与竖版不一致")
        if "anchors" in wide:
            need(len(wide["anchors"])==job["end"]-job["start"],"横机位逐帧锚点不完整")
        tracks.append(dict(t,**wide))
    return dict(job,tracks=tracks)


if __name__=="__main__":
    profile=read("design-tokens.json")["profile"]
    if profile=="artifact-16x9":
        motion_bake.validate_design=validate_wide
    elif Path("teardown.json").exists() and read("teardown.json").get("aspect")=="dual":
        sample=motion_bake.sample
        def both(job,order):
            pack=sample(job,order)
            wide=project(job)
            pack["wide"]=dict(sample(wide,order),job=wide)
            return pack
        motion_bake.sample=both
    motion_bake.main(profile)
