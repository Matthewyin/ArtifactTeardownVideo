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
        importlib.import_module("engine."+module).main(args)

if __name__=="__main__":
    try:
        if sys.argv[1:2]==["init"]:
            sys.exit(subprocess.call([sys.executable,SCRIPTS/"init_teardown_project.py",*sys.argv[2:]]))
        main()
    except (OSError,ValueError,KeyError,TypeError,subprocess.CalledProcessError) as e:
        sys.exit(f"[阻断] {e}")
