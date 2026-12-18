"""本片目录运行，所有工作文件使用相对路径。"""
import hashlib
import json
import os
import re
import subprocess
import stat
import sys
import tempfile
from pathlib import Path

VERSION = "2.1.3"
SCRIPTS = Path(__file__).resolve().parents[1]
PUBLIC = SCRIPTS.parent / "references/video-production"
if not PUBLIC.is_dir():
    PUBLIC = SCRIPTS.parents[2] / "references/video-production"
FF = os.getenv("FFMPEG_BIN", "ffmpeg")
PROBE = os.getenv("FFPROBE_BIN", "ffprobe")


def need(cond, message):
    if not cond:
        raise ValueError(message)


def local(name):
    p = Path(name)
    need(p.parts and not p.is_absolute() and not any(x.startswith(".") for x in p.parts)
         and not any(x.is_symlink() for x in (p, *p.parents)), f"只接受片内普通路径 {name}")
    return p


def digest(p):
    with open(p, "rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def key(data):
    return hashlib.sha256(json.dumps(data, sort_keys=True, default=str).encode()).hexdigest()


def read(p):
    return json.loads(Path(p).read_text(encoding="utf8"))


def save(p, obj):
    p = local(p)
    p.parent.mkdir(exist_ok=True, parents=True)
    with tempfile.NamedTemporaryFile(dir=p.parent, delete=False, mode="w", encoding="utf8") as f:
        json.dump(obj, f, indent=2, ensure_ascii=False)
    os.replace(f.name, p)


def record(path):
    return dict(path=str(path), sha256=digest(path))


def config():
    return read(local("teardown.json"))


def env(names):
    values = {}
    file = Path(os.getenv("TEARDOWN_ENV", "../../.env"))
    if file.is_file():
        for line in file.read_text().splitlines():
            k, _, v = line.removeprefix("export ").partition("=")
            if k.strip() in names:
                values[k.strip()] = re.split(r"\s+#", v)[0].strip().strip("\"'")
    return {n: os.environ.get(n) or values.get(n, "") for n in names}


def check():
    mf=read("render-manifest.json")
    for name,sha in mf["tools"].get("sources",{}).items():
        need(re.fullmatch(r"(?:\.\./)?[A-Za-z_0-9]+\.py",name),"程序清单越界")
        need(digest(Path(__file__).parent/name)==sha,"引擎已变更，先核查返修范围并重新执行 plan --revise")
    subprocess.run([sys.executable, PUBLIC / "scripts/project.py", "check", "."], check=True)


def ff(*args):
    return subprocess.run([FF, "-nostdin", "-v", "error", "-y", *map(str, args)], check=True)


def font(name, size):
    from PIL import ImageFont
    path = Path(name)
    if not path.suffix:
        path = path.with_suffix(".otf")
    for f in (path, Path.home() / "Library/Fonts" / path.name):
        if f.is_file():
            return ImageFont.truetype(str(f), size)
    return ImageFont.truetype(str(path), size)


def explicit_decision(body,role,scope):
    verb={"user":"批准","independent":"独立审核通过"}.get(role)
    if scope.startswith("receipt-"):verb="确认已交付"
    return bool(verb and body.strip()==verb+" "+scope)


# 管理员在工程外单独部署，环境变量只选择已授权的只读镜像。
TRUST_FILE = Path("/private/etc/artifact-teardown-video/trust.json")


def protected(path, *, directory=False):
    need(path.is_absolute() and ".." not in path.parts and os.geteuid()!=0 and os.getuid()==os.geteuid(),
         "须由非特权进程读取独立核验库")
    for part in [*reversed(path.parents),path]:
        info=part.lstat()
        is_dir=directory or part!=path
        need((stat.S_ISDIR(info.st_mode) if is_dir else stat.S_ISREG(info.st_mode) and info.st_nlink==1)
             and info.st_uid==0 and not info.st_mode & 0o022 and not os.access(part,os.W_OK),
             "信任根、核验记录及各级父目录须由系统管理员独立控制")
    if not directory:
        with os.fdopen(os.open(path,os.O_RDONLY|os.O_NOFOLLOW|os.O_NONBLOCK),"rb") as stream:
            need(os.path.samestat(info,os.fstat(stream.fileno())),"读取过程中核验记录被替换")
            content=stream.read()
            end=os.fstat(stream.fileno())
            need(end.st_ctime_ns==info.st_ctime_ns and end.st_nlink==1,"核验记录有并发修改")
            return content


def policy():
    return json.loads(protected(TRUST_FILE))


def registry(trust=None):
    if trust is None:trust=policy()
    root=Path(os.getenv("TEARDOWN_REGISTRY",""))
    need(isinstance(trust["registries"],list) and root.is_absolute() and not root.is_relative_to(Path.cwd())
         and str(root) in trust["registries"],
         "核验库不在独立配置的许可范围内")
    protected(root,directory=True)
    return root


def external(*parts):
    trust=policy()
    root=registry(trust)
    need(parts and all(Path(n).name==n and not n.startswith(".") for n in parts),"核验记录路径越界")
    name="/".join(parts)
    data=protected(root/name)
    need(hashlib.sha256(data).hexdigest()==trust["records"].get(name),"核验记录未独立登记或内容被替换")
    return json.loads(data)


def provenance(cfg,*,publishing=False):
    need(not fixture(cfg),"样件不得联网或进入生产")
    names=["components.json","timeline.json","teardown.json"]
    names.extend(n for n in ("assets/manifest.json","custom.py","tts/tts_script.json") if local(n).exists())
    if publishing:names.append("publish.json")
    for name in names:
        if name.endswith(".json"):
            need(not re.search("自建几何样件|自建定位图案|td-demo-|技术样片|测试样件|fixture_origin",str(read(name))),"样件来源不可转生产")
    identity=key({n:digest(local(n)) for n in names})
    need(re.fullmatch("[a-z0-9-]+",cfg["slug"]) and Path.cwd().name==cfg["slug"],"工程短名不符")
    try:entry=external("origins",cfg["slug"],identity+".json")
    except (ValueError,OSError) as error:raise ValueError(f"请先人工核对工程来源及外部登记 {identity}") from error
    need(entry==dict(slug=cfg["slug"],source="production",sha256=identity),"未核对生产来源")
    return identity


def verify_original(doc,body,expected,slug,scope,role):
    import datetime as dt
    ref=doc["reference"]
    auth=external("principals.json")
    original=external("messages",ref+".json")
    who=original["identity"]
    need(who==doc["identity"] and auth["roles"][who]==role and original["role"]==role,"核验身份错配")
    need(isinstance(auth["verifiers"],list) and original["checked_by"] in auth["verifiers"] and original["checked_by"]!=who,"缺少人工核验")
    need(original["reference"]==ref and original["slug"]==slug and original["scope"]==scope
         and original["signature"]==expected and original["body"]==body and original["sha256"]==doc["sha256"]
         and original["decision"]==doc["decision"],"原件范围、版本或决定不符")
    need(original["issued"]==doc["issued"] and original["expires"]==doc["expires"],"原件日期不符")
    now=dt.datetime.now(dt.timezone.utc)
    need(dt.datetime.fromisoformat(doc["issued"])<=now<dt.datetime.fromisoformat(doc["expires"]),"未生效或已过期")
    return key(original)


def approval(scope, inputs, roles=("independent","user"), *, files=None, project=None):
    """核对独立文件的范围与原件摘要。身份和原始记录由复核人回查。"""
    need(re.fullmatch(r"[A-Za-z0-9_-]+",scope),"审批范围非法")
    # 推送同批包含配置或审批材料时，核对实际待发副本。
    files=files or {}
    project=project or config()
    expected=key([project["slug"],scope,inputs])
    need(not fixture(project),"隔离样本禁止批准")
    evidence={}
    for role in roles:
        name=f"reviews/{scope}-{role}"
        path=files.get(name+".json") or local(name+".json")
        need(path.is_file(),f"缺少 {path}，送审摘要 {expected}")
        doc=read(path)
        result="PASS" if role=="independent" else "APPROVED"
        need(doc.get("scope")==scope and doc.get("role")==role and doc.get("decision")==result
             and doc.get("signature")==expected,f"决定未通过或已过期 {scope} {expected}")
        ref=doc.get("reference","")
        need(isinstance(ref,str) and re.fullmatch(r"[A-Za-z0-9_-]{6,100}",ref)
             and not re.search(r"pending|reject|placeholder|unknown|mock|test|todo|false|denied|example|dummy|^0+$",ref,re.I),
             "须填原始审查或消息编号")
        source=files.get(name+".md") or local(name+".md")
        original=source.read_bytes() if source.is_file() else b""
        need(original and hashlib.sha256(original).hexdigest()==doc.get("sha256"),"决定原文缺失或被替换")
        lines=original.decode("utf8").strip().splitlines()
        need(lines and lines[-1]==f"{ref} {role} {result} {scope} {expected}" and
             explicit_decision("\n".join(lines[:-1]),role,scope),
             "核对原始决定与绑定行")
        seal=verify_original(doc,"\n".join(lines[:-1]),expected,project["slug"],scope,role)
        need(ref not in evidence,"独审与用户确认不能共用编号")
        evidence[ref]=dict(**record(path),original=seal,role=role)
    return evidence


def revalidate_approval(scope, inputs, roles, original):
    """复读本次决定及独立原件，禁止运行中改用另一份批准。"""
    current=approval(scope,inputs,roles)
    need(current and current==original,"本次批准原件已更换")


def fixture(cfg):
    if not cfg.get("fixture"):
        need(not cfg.get("fixture_origin") and not cfg.get("slug","").startswith("td-demo-")
             and not Path("test-origin.json").exists(),"隔离样件不得改变身份")
        return False
    need(cfg["fixture"] is True and cfg["slug"].startswith("td-demo-"),"测试模式限独立小样")
    need(Path.cwd().name==cfg["slug"],"测试短名必须与独立目录一致")
    return True
