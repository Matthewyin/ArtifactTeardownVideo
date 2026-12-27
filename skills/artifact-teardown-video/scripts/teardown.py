"""在工程目录按需加载子命令。"""
import argparse
import fcntl
import importlib
import subprocess
import sys
from pathlib import Path

sys.dont_write_bytecode = True
from engine.common import VERSION, SCRIPTS, local

def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--version", action="version", version=VERSION)
    commands=p.add_subparsers(dest="cmd",required=True)
    for name in ("plan","check","preview","render","master","cover","review","approve","deliver"):
        cmd=commands.add_parser(name)
        if name=="plan":
            cmd.add_argument("--revise",action="store_true")
        if name in ("preview","render"):
            cmd.add_argument("--trust",help="本次核对过的 custom.py SHA-256")
    cmd=commands.add_parser("matrix")
    cmd.add_argument("--input",default="matrix.json")
    cmd.add_argument("--draft",action="store_true")
    cmd=commands.add_parser("voice")
    cmd.add_argument("--redo")
    cmd=commands.add_parser("remote")
    cmd.add_argument("action",choices="preflight push run pull status log".split())
    cmd.add_argument("items",nargs=argparse.REMAINDER)
    args=p.parse_args()
    module={"preview":"render","check":"plan","review":"master","approve":"master","deliver":"master"}.get(args.cmd,args.cmd)
    with local("teardown.lock").open("a") as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        if local("tts/transaction.json").exists():
            from engine.voice import recover
            recover()
        if args.cmd=="matrix":
            return matrix(args)
        importlib.import_module("engine."+module).main(args)


def check_wide_report(row):
    from engine.common import need, read, digest
    from qc_video_master import single_wide_project
    report=read(local(row["qc"]))
    wide=report.get("wide")
    frames=report.get("guard_frames")
    need(report.get("passed") is True and not report.get("errors") and report.get("aspect")=="16:9"
         and wide and frames and report["watermark_video"]["file"]==row["video"],"缺少横版机检记录")
    single=report.get("single_wide") is True
    if single:
        need(single_wide_project(),"双幅工程禁止单横屏豁免")
    else:
        ref=report.get("portrait_video")
        need(ref and digest(local(ref["file"]))==ref["sha256"],"同镜竖版机检依据缺失或已变更")
    expected={(path,f) for path in (report["main_video"]["file"],row["video"]) for f in frames}
    need(len(wide)==len(expected)==2*len(frames) and {(r["file"],r["frame"]) for r in wide}==expected
         and all(r.get("passed") is True and (single or
                 (r.get("stretch_checked") is True and r.get("stretch")=="已比对同镜竖帧")) for r in wide),
         "横版母版和水印版的同镜拉伸核验不完整")


def matrix(args):
    from engine.common import PUBLIC, config, need, fixture, read, provenance
    sys.path.insert(0,str(PUBLIC/"scripts"))
    from matrix_io import load_job
    from matrix_content import xhs_cards,youtube_pack
    from wechat_article import build_article
    project=Path.cwd()
    job=load_job(project,args.input)
    cfg=config()
    need(job["branch"]=="artifact","须使用文物分发清单")
    for row in job["youtube"]:check_wide_report(row)
    article=job["article"]
    voice=cfg["audio"] in ("voice","mix")
    need(article["kind"]==("voiceover" if voice else "stages"),"正文来源与配音模式不符")
    if voice:
        script=read(local("tts/tts_script.json"))
        need(article["source"]==dict(path=script["source_script"],sha256=script["source_sha256"]),"口播正文与定稿不符")
    if args.draft:
        need(not fixture(cfg),"禁止上传样片")
        provenance(cfg,publishing=True)
        mf=read(local("render-manifest.json"))
        need(mf["state"] in ("approved","delivered") and mf["version"]==job["version"],"本版尚未获批")
    print(xhs_cards(project,job))
    print(youtube_pack(project,job))
    print(build_article(project,job,draft=args.draft))

if __name__=="__main__":
    try:
        if sys.argv[1:2]==["init"]:
            sys.exit(subprocess.call([sys.executable,SCRIPTS/"init_teardown_project.py",*sys.argv[2:]]))
        main()
    except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as e:
        sys.exit(f"[阻断] {e}")
