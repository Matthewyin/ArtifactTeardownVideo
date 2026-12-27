"""按明确文件清单传输，节点内只运行已部署的制作命令。"""
import json
import hashlib
import os
import stat
import contextlib
import shutil
import re
import shlex
import subprocess
import tempfile
import urllib.request
from pathlib import Path
from .common import env, approval, SCRIPTS, PUBLIC, read, config, digest, local, need

STAGES = {"plan","check","preview","render","master","review","approve","deliver"}
NAMES = {"teardown.json", "render-manifest.json", "design-tokens.json", "research/结构考据与分镜计划.md","research/口播.md",
         "components.json","timeline.json","bgm/AUDIO_CREDITS.md","custom.py", "tts/manifest.json","tts/tts_script.json"}
TYPES = {"assets": "png jpg jpeg webp json glb obj blend fbx ttf otf",
         "tts": "wav srt", "bgm": "mp3 wav flac m4a", "render": "png jpg mp4 json npy csv blend exr npz",
         "output": "mp4 srt json jpg png csv wav mp3 flac m4a txt"}


def music_source(path,project=Path("."), *, freeze=None):
    """共享曲目只允许计划中指名的一首，目录及多跳链接不解引用。"""
    need(len(path.parts)==2 and path.parts[0]=="bgm" and not path.name.startswith(".")
         and path.suffix in (".wav",".mp3",".flac",".m4a"),"单曲路径错误")
    link=project/path
    need(link.is_symlink() and not link.parent.is_symlink(),"只允许单曲直属链接")
    setting=env(["BGM_LIBRARY_ROOT"])["BGM_LIBRARY_ROOT"]
    workspace=project.resolve().parents[1]
    roots=([Path(setting)] if setting else [])+[workspace/"bgm-library"]
    git=subprocess.run(["git","-C",workspace,"rev-parse","--path-format=absolute","--git-common-dir"],capture_output=True,text=True)
    if not git.returncode:
        roots.append(Path(git.stdout.strip()).parent/"bgm-library")
    existing=[root for root in roots if root.is_dir()]
    need(existing and (not setting or Path(setting).is_dir()) and all(root.samefile(existing[0]) for root in existing),"共享曲库缺失或分裂")
    root=existing[0].resolve()
    target=link.parent/link.readlink()
    need(not target.is_symlink() and target.parent.resolve()==root and target.is_file() and target.name==path.name,"链接越出曲库或曲名不符")
    track=target.resolve()
    if freeze:
        track=freeze(str(path),track)
    ledger=(root/"AUDIO_CREDITS.md").read_text()
    sha=digest(track)
    need(any(sha in line and track.name in line for line in ledger.splitlines()) and
         any(track.name in line and "可直接商用复用" in line for line in ledger.splitlines()),"共享曲目待核")
    need(any(str(path) in line and sha in line for line in (project/"bgm/AUDIO_CREDITS.md").read_text().splitlines()),"缺少本片分账或曲目摘要")
    return track


def verify_transfer(files,cfg):
    from .assets import registered,check_metadata,model_links
    if any(k.startswith("reviews/") for k in files):
        for k in files:
            if k.startswith("reviews/"):
                stem=k[:-len(Path(k).suffix)]
                need(stem+".json" in files and stem+".md" in files,"决定与原件应同时传输")
                doc=read(files[stem+".json"])
                need(doc["sha256"]==digest(files[stem+".md"]),"审批原件已变")
    if not cfg.get("fixture"):
        from .common import provenance
        provenance(cfg)
        for name in ("components.json","teardown.json","timeline.json","assets/manifest.json","custom.py","tts/tts_script.json"):
            if name in files:need(digest(files[name])==digest(local(name)),"来源核验后输入有变化")
    if "teardown.json" in files:
        need(read(files["teardown.json"])==cfg,"项目配置已变化，重新核对后再推送")
    for name,path in files.items():
        if name.startswith("assets/") and name!="assets/manifest.json":
            need(not name.startswith("assets/refs/"),"原参考素材不得发送")
            registered(path,name=name,ledger=files.get("assets/manifest.json"))
            model_links(path)
            if path.suffix.lower() in (".png",".jpg",".jpeg",".webp"):
                check_metadata(path)
        elif name=="custom.py":
            need(cfg.get("custom")==digest(path),"定制程序未绑定摘要")
        elif name.startswith("bgm/") and name!="bgm/AUDIO_CREDITS.md":
            matches=[(i,b) for i,b in enumerate([cfg["music"]]) if b["file"]==name]
            need(matches and all(b.get("sha256")==digest(path) for i,b in matches),"曲目未确认或摘要错误")
            for i,b in matches:
                approval(f"music-{i}",b,("user",),files=files,project=cfg)
            check_metadata(path)
        elif name.startswith("tts/") and not name.endswith(".json"):
            mf=read(files.get("tts/manifest.json") or local("tts/manifest.json"))
            need(name in ("tts/"+mf["audio_wav"],"tts/"+mf["srt"]),"只传旁白母带与字幕")
            need(mf.get("hashes",{}).get(path.name)==digest(path),"母带或字幕摘要不符")
            if path.suffix==".wav":
                check_metadata(path)


def allowed(name, pull=False, *, freeze=None):
    path = Path(name)
    linked=not pull and path.parts[:1]==("bgm",) and path.is_symlink()
    if not linked:
        path=local(name)
    need(str(path)==name and re.fullmatch(r"[\w ./@()-]+",name) and
         not re.search(r"secret|credential|\.env|private|api[_-]?key|password|token(?!s\.json)|id_rsa|auth|cookie",name,re.I),
         "文件名不允许传输")
    root = path.parts[0]
    if not pull and root=="tts":need(name in ("tts/tts_script.json","tts/manifest.json","tts/narration.wav","tts/narration.srt"),"禁止同步音色或句缓存")
    if name not in NAMES and not re.fullmatch(r"reviews/(?:script|receipt-v[0-9]+|C[0-9]+(?:-16x9)?|cuts|final-[\w-]+|visual-[\w-]+|samples-C[0-9]+|C[0-9]+|voice|music-[0-9]+)-(?:independent|user)\.(?:md|json)",name):
        need(root in TYPES and len(path.parts)>1 and path.suffix[1:].lower() in TYPES[root].split(), "路径不在白名单")
    if root=="tts" and not name.endswith(".json"):
        mf=read("tts/manifest.json")
        need(name in ("tts/"+mf["audio_wav"],"tts/"+mf["srt"]),"只传旁白母带与字幕")
    if pull:
        if path.suffix==".txt":need(path.name=="concat.txt","仅回传拼接清单")
        need(root in ("render","output","assets") or name=="render-manifest.json", "只回传生产结果")

    else:
        need(root not in ("output","render"), "不可推送产物")
        if root=="bgm" and name!="bgm/AUDIO_CREDITS.md":need(linked,"曲目必须来自共享库")
        if linked:
            path=music_source(path,freeze=freeze)
        elif freeze:
            path=freeze(name,path)
        need(path.is_file(), f"缺少 {path}")
        need(path.stat().st_nlink==1,"拒绝多链接输入")
        if path.suffix.lower() in (".json",".md",".py",".srt"):
            text = path.read_text()
            if path.suffix.lower()==".json":
                obj=json.loads(text)
                text=json.dumps(obj,ensure_ascii=False)
            need(not re.search(r"(?i)BEGIN .*PRIVATE KEY|sk-[A-Za-z0-9_-]{16,}|(?:secret|password|token|api.key|authorization|cookie|private.key|passphrase|credentials?)[\"']?\s*[:=]|://[^/\s]+@|[?&](?:token|key|signature)=|/(?:Users|Volumes)/",text), "内容疑含敏感配置")
        else:
            with path.open("rb") as stream:
                head=stream.read(32)
            magic={"png":(b"\x89PNG",),"jpg":(b"\xff\xd8",),"jpeg":(b"\xff\xd8",),"webp":(b"RIFF",),"wav":(b"RIFF",b"RF64"),"mp3":(b"ID3",b"\xff"),"flac":(b"fLaC",),"ttf":(b"\0\1\0\0",),"otf":(b"OTTO",)}
            ext=path.suffix.lower()[1:]
            magic.update(glb=(b"glTF",),fbx=(b"Kaydara FBX Binary",b"; FBX"),blend=(b"BLENDER",b"\x28\xb5\x2f\xfd"),obj=(b"#",b"v ",b"o ",b"mtllib "))
            need(head.startswith(magic[ext]) if ext in magic else head[4:8] in (b"ftyp",b"moov",b"wide"),"文件内容与扩展名不符")

    return path


@contextlib.contextmanager
def push_inputs(items,cfg):
    """先分块冻结整批文件。只把已校验且解除路径关联的只读流交给 SSH。"""
    with tempfile.TemporaryDirectory(prefix="teardown-push-") as directory, contextlib.ExitStack() as stack:
        streams={}
        identities={}

        def freeze(name,source):
            target=Path(directory)/name
            target.parent.mkdir(parents=True,exist_ok=True)
            sha=hashlib.sha256()
            with os.fdopen(os.open(source,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as src:
                info=os.fstat(src.fileno())
                need(stat.S_ISREG(info.st_mode) and info.st_nlink==1,"只接受单链接普通文件")
                with target.open("xb") as out:
                    while block:=src.read(1024*1024):
                        sha.update(block)
                        out.write(block)
                end=os.fstat(src.fileno())
                need((info.st_size,info.st_ctime_ns)==(end.st_size,end.st_ctime_ns),"冻结期间输入已变化")
            target.chmod(0o400)
            stream=stack.enter_context(target.open("rb"))
            streams[name]=(stream,sha.hexdigest())
            identities[name]=os.fstat(stream.fileno())
            return target

        names=dict.fromkeys(items)
        need(sum(name.startswith("bgm/") and name!="bgm/AUDIO_CREDITS.md" for name in names)<=1,"每次只允许单曲实体")
        files={}
        for name in names:
            try:
                files[name]=allowed(name,freeze=freeze)
            except ValueError as error:
                raise ValueError(f"{name} 校验失败：{error}") from error
        project_files=files.copy()
        for name in ["teardown.py","qc_video_master.py","check_subtitles_and_copy.py",*["engine/"+n+".py" for n in ("common","passes","layers","dynamics","studio","plan","assets","render","audio","master","voice","remote","cover")]]:
            need((SCRIPTS/name).is_file(),"引擎文件缺失")
            dest="runtime/skills/teardown/scripts/"+name
            files[dest]=freeze(dest,SCRIPTS/name)
        for name in ("scripts/project.py","scripts/aspect_guard.py","scripts/reel_media.py","scripts/motion_layer.py","scripts/motion_transfer.py","templates/design-tokens.json","templates/render-manifest.json"):
            dest="runtime/references/video-production/"+name
            files[dest]=freeze(dest,PUBLIC/name)
        if "render-manifest.json" in files:
            import runpy
            verify=runpy.run_path(str(PUBLIC/"scripts/motion_transfer.py"))["verify"]
            mf=read(files["render-manifest.json"])
            verify(mf["profile"],mf,files)
        verify_transfer(project_files,cfg)
        for name,path in files.items():
            before=identities[name]
            now=path.lstat()
            need(os.path.samestat(before,now) and before.st_ctime_ns==now.st_ctime_ns
                 and now.st_nlink==1,"待传副本在核验期间发生变化")
            path.unlink()
        yield streams


def main(args):
    cfg = config()
    from .common import provenance
    provenance(cfg)
    slug = cfg["slug"]
    need(re.fullmatch("[a-z0-9][a-z0-9-]{1,70}",slug), "无效短名")
    settings = env("REMOTE_COMPUTE_SSH REMOTE_COMPUTE_WORK_ROOT REMOTE_PYTHON_BIN REMOTE_BLENDER_BIN REMOTE_FFMPEG_BIN REMOTE_FFPROBE_BIN TTS_BASE_URL ASR_BASE_URL".split())
    host, root, py, blender, ff, probe, tts, asr = settings.values()
    need(host and not host.startswith("-") and all(x.startswith("/") for x in (root,py,blender,ff,probe)), "远端参数须为绝对路径")
    q = shlex.quote
    base = root.rstrip("/") + "/projects/" + slug
    ssh = ["ssh","-oBatchMode=yes","-oConnectTimeout=6",host]

    def call(cmd, **kw):
        result=subprocess.run(ssh+[cmd], **kw)
        if result.returncode:
            raise SystemExit(f"远端命令未完成，状态 {result.returncode}。请检查节点日志。")
        return result

    def inside(cmd, **kw):
        return call(f"cd {q(base)} && test \"$(pwd -P)\" = {q(base)} && "+cmd,**kw)

    @contextlib.contextmanager
    def transfer_lock():
        # 持有与制作进程同一把锁，SSH 断开时文件描述符自动释放。
        acquire="import fcntl,sys; f=open('teardown.lock','a'); fcntl.flock(f,6); print('READY',flush=True); sys.stdin.read()"
        cmd=f'cd {q(base)} && test "$(pwd -P)" = {q(base)} && test ! -L teardown.lock && {q(py)} -c {q(acquire)}'
        with subprocess.Popen(ssh+[cmd],stdin=subprocess.PIPE,stdout=subprocess.PIPE) as holder:
            try:
                need(holder.stdout.readline()==b"READY\n","节点正在写入或无法加锁")
                yield
            finally:
                holder.stdin.close()

    action, items = args.action,args.items
    if action == "preflight":
        call(f"set -e; uptime; ps -ax -o pid,%cpu,comm | grep '[B]lender' || true; df -h {q(root)}; {q(py)} -c 'import PIL,numpy; print(PIL.__version__,numpy.__version__)'; {q(blender)} -b --disable-autoexec --factory-startup --python-exit-code 1 --python-expr "+q("import bpy; p=bpy.context.preferences.addons['cycles'].preferences; p.compute_device_type='METAL'; p.get_devices(); assert any(d.type=='METAL' for d in p.devices)") + f"; {q(ff)} -version; {q(probe)} -version; test -f ~/Library/Fonts/NotoSansSC-Bold.otf && test -f ~/Library/Fonts/LxgwWenKai-Regular.ttf")
        for url in ((tts,asr) if cfg["audio"] in ("voice","mix") else ()):
            with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(url.rstrip("/")+"/openapi.json",timeout=5) as r:
                need("paths" in json.load(r), "服务不可用")
        return
    if action == "push":
        need(items,"缺少传输清单")
        with push_inputs(items,cfg) as streams:
            call(f"umask 077; mkdir -p {q(base)}")
            with transfer_lock():
                for name,(stream,sha) in streams.items():
                    parent = str(Path(name).parent)
                    safe = " && ".join("test ! -L "+q(str(x)) for x in [Path(name),*Path(name).parents])
                    cmd = f"umask 077; set -e; {safe} || exit 2; mkdir -p {q(parent)}; "
                    existing = inside("("+cmd+f"if test -f {q(name)}; then shasum -a 256 < {q(name)}; fi)",capture_output=True).stdout
                    if existing.startswith(sha.encode()):
                        continue
                    need(not existing or name!="render-manifest.json", "远端清单不同，先回传核对")
                    if existing:
                        inside("test ! -L versions && mkdir -p versions && cp -n "+q(name)+" versions/"+existing.decode().split()[0])
                    if existing and name=="assets/manifest.json":
                        previous=json.loads(inside("cat assets/manifest.json",capture_output=True).stdout)
                        entries=json.load(stream)["assets"]
                        stream.seek(0)
                        need(all(a in entries for a in previous["assets"]),"请先回传合并旧台账，勿覆盖节点登记")
                    else:
                        need(not existing or not name.startswith(("assets/","bgm/")),"远端素材已存在不同版本，请另取文件名")
                    inside("("+cmd+f"tmp=$(mktemp {q(parent+'/sync.XXXXXX')}); cat > \"$tmp\"; shasum -a 256 < \"$tmp\" | grep -q '^{sha} ' || exit 3; mv \"$tmp\" {q(name)})",stdin=stream)
                    print("已核验",name)
    elif action=="pull":
        def get(name,dest,sha):
            path=allowed(name,True)
            safe=" && ".join("test ! -L "+q(str(x)) for x in [path,*path.parents])
            def fetch(offset,out):
                inside(safe+" && tail -c +"+str(offset+1)+" "+q(name),stdout=out)
            receive(dest,sha,fetch)
        def remote_hash(name):
            path=allowed(name,True)
            safe=" && ".join("test ! -L "+q(str(x)) for x in [path,*path.parents])
            return inside(safe+f" && shasum -a 256 < {q(name)}",capture_output=True).stdout.decode().split()[0]

        with transfer_lock():
            for name in items:
                path=allowed(name,True)
                sha=remote_hash(name)
                if path.name=="snapshot.json":
                    pull_snapshot(path,sha,get)
                else:
                    if path.exists() and digest(path)!=sha:path=local(path.with_name(sha[:12]+"-"+path.name))
                    get(name,path,sha)
                print("已核验",path,sha)
    elif action=="run":
        need(items and items[0] in STAGES and (len(items)==1 or items[1:]==["--revise"] or (len(items)==3 and items[1]=="--trust" and re.fullmatch("[a-f0-9]{64}",items[2]))), "阶段不允许")
        authority=env(["REMOTE_TEARDOWN_REGISTRY"])["REMOTE_TEARDOWN_REGISTRY"]
        need(authority.startswith("/") and not Path(authority).is_relative_to(base),"配置工程外节点核验记录目录")
        cmd=shlex.join(["env","TEARDOWN_REGISTRY="+authority,"PYTHONDONTWRITEBYTECODE=1","TEARDOWN_NODE=1","BLENDER_BIN="+blender,"FFMPEG_BIN="+ff,"FFPROBE_BIN="+probe,py,"-u","runtime/skills/teardown/scripts/teardown.py",*items])
        inside("test ! -L teardown.log && (set -o pipefail; "+cmd+" 2>&1 | tee -a teardown.log)")
    elif action=="log":
        inside("test ! -L teardown.log && tail -50 teardown.log")
    else:
        inside("("+q(py)+" -c "+q("import fcntl; f=open('teardown.lock','a'); fcntl.flock(f,6); print('空闲')")+" || echo 运行中; ls -lt render output 2>/dev/null || true)")

def receive(dest,sha,fetch):
    dest=local(dest)
    need(re.fullmatch("[a-f0-9]{64}",sha),"摘要无效")
    dest.parent.mkdir(parents=True,exist_ok=True)
    temp=local(dest.with_name(dest.name+"-"+sha+".partial"))
    # 仅迁移旧版为该目标及预期摘要生成的已知坏件，不忽略其他暂存文件。
    def quarantine(path):
        bad=local(Path("incoming")/"quarantine"/sha)
        bad.mkdir(parents=True,exist_ok=True)
        path.rename(bad/(digest(path)+"-"+os.urandom(8).hex()+".bad"))
    for item in dest.parent.glob(temp.name+".bad-*"):
        if (re.fullmatch(re.escape(temp.name)+r"\.bad-[0-9a-f]{12}",item.name)
                and local(item).is_file() and item.stat().st_nlink==1 and digest(item)!=sha):
            quarantine(item)
    if dest.exists():
        need(digest(dest)==sha,"回传目标已占用")
        if temp.exists() and temp.samefile(dest) and temp.stat().st_nlink==2:
            temp.unlink()
        return
    with temp.open("ab") as out:
        need(os.fstat(out.fileno()).st_nlink==1,"缓存多链接")
        fetch(out.tell(),out)
        out.flush()
        os.fsync(out.fileno())
    if digest(temp)!=sha:
        quarantine(temp)
        raise ValueError("回传摘要不符")
    os.link(temp,dest)
    temp.unlink()


def pull_snapshot(path,sha,get):
    need(re.fullmatch(r"output/(?:test/)?v[1-9][0-9]*/snapshot.json",str(path)),"快照路径不合法")
    root=path.parent
    stage=local(Path("incoming")/sha)
    stage.mkdir(parents=True,exist_ok=True)
    get(str(path),stage/path.name,sha)
    doc=read(stage/path.name)
    need(doc["files"] and doc["state"] in ("technical_pass","test"),"无效快照")
    entries={}
    for r in doc["files"]:
        src=allowed(r["path"],True)
        rel=src.relative_to(root)
        need(rel not in entries and src!=path,"重复或自引用文件")
        entries[rel]=r["sha256"]
    def same(base):
        return all(local(base/name).is_file() and digest(base/name)==value for name,value in entries.items()) and local(base/path.name).is_file() and digest(base/path.name)==sha
    if root.exists() and same(root):return root
    target=root if not root.exists() else local(Path("versions")/sha/root)
    if target.exists():
        need(same(target),"异版归档已被占用")
        return target
    for rel,value in entries.items():get(str(root/rel),stage/rel,value)
    need(same(stage),"暂存快照不完整")
    expected=set(entries)|{Path(path.name)}
    dirs={parent for item in entries for parent in item.parents}
    for item in stage.rglob("*"):
        rel=item.relative_to(stage)
        need(not item.is_symlink() and (rel in dirs if item.is_dir() else
             item.is_file() and item.stat().st_nlink==1 and rel in expected),"暂存含未核文件")
    target.parent.mkdir(parents=True,exist_ok=True)
    stage.rename(target)
    need(same(target),"回传落盘不一致")
    return target
