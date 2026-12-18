"""基于动作帧网格混音与整轨线性校准。"""
import subprocess, re, json
from .common import FF
from pathlib import Path
from .common import need, save, local, ff

def premix(source,out,tracks,total,avoid=()):
    inputs=["-i",source]
    filters=["[0:a]anull[a0]"]
    for i,t in enumerate(tracks,1):
        a,b=t.get("start",0),t.get("end",total)
        need(0<=a<b<=total,"轨道区间错误")
        inputs+=["-i",local(t["file"])]
        length=(b-a)/30
        fade=min(length/2,float(t.get("fade",.15)))
        gain=float(t.get("gain",-20))
        mute="".join(f",volume=0:enable='between(t,{u/30},{v/30})'" for u,v in avoid)
        filters.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,atrim=start={t.get('offset',0)/30}:duration={length},asetpts=PTS-STARTPTS,volume={gain}dB,afade=in:d={fade},afade=out:st={length-fade}:d={fade},adelay={a*1600}S:all=1{mute}[a{i}]")
    graph=";".join(filters)+";"+"".join(f"[a{i}]" for i in range(len(filters)))+f"amix=inputs={len(filters)}:duration=first:normalize=0[out]"
    ff(*inputs,"-filter_complex",graph,"-map","[out]","-c:a","pcm_f32le",out)


def normalize(folder,premix):
    target="loudnorm=I=-14:TP=-1.5:LRA=7"
    def measure(af,args):
        res=subprocess.run([FF,"-nostdin","-nostats","-i",str(premix),"-af",af+":print_format=json",*args],capture_output=True,text=True,check=True)
        return json.loads(re.search(r'\{\s*"input_i".*?\}',res.stderr,re.S)[0])
    first=measure(target,["-f","null","-"])
    gain=-14-float(first["input_i"])
    if gain+float(first["input_tp"])>-1.5:
        ceiling=10**((-gain-1.9)/20)
        need(.0625<=ceiling<=1,"峰值过高，请先复听电平")
        fixed=folder/"limited.wav"
        ff("-i",premix,"-af",f"alimiter=limit={ceiling}:level=0:latency=1","-c:a","pcm_f32le",fixed)
        premix=fixed
        first=measure(target,["-f","null","-"])
    af=(f"{target}:measured_I={first['input_i']}:measured_LRA={first['input_lra']}:"
        f"measured_TP={first['input_tp']}:measured_thresh={first['input_thresh']}:"
        f"offset={first['target_offset']}:linear=true")
    second=measure(af,["-ar","48000","-ac","2","-c:a","pcm_s24le",str(folder/"normalized.wav")])
    save(folder/"loudnorm.json",dict(first=first,second=second))
    need(second["normalization_type"]=="linear","未实现线性归一，请检查原始动态范围")
    return folder/"normalized.wav"
