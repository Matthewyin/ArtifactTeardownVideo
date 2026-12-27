"""多端发布共用的片内路径、版本和发布稿互斥写入。"""
from contextlib import contextmanager
import fcntl
import hashlib
import json
import os
from pathlib import Path
import re
import tempfile

from project import read, sha
from reel_media import need


def encode(data):
    return (json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)+"\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def text(value):
    need(isinstance(value, str) and value.strip() and "<!--" not in value and "-->" not in value,
         "文本为空或含发布稿标记")
    return value.strip()


def local(project, name):
    p = Path(name)
    need(p.parts and not p.is_absolute() and all(not part.startswith(".") for part in p.parts),
         "只接受片内非隐藏相对路径")
    path = project/p
    need(path.resolve().is_relative_to(project) and not path.is_symlink() and path.is_file(),
         f"未找到片内原件 {name}")
    return path


def original(project, record):
    source = local(project, record["path"])
    need(sha(source) == record["sha256"], f"原件摘要不符 {source.name}")
    return source


def load_job(project, name):
    data = read(local(project, name))
    need(data["branch"] in ("scenic", "artifact", "cooking") and re.fullmatch(r"v[1-9]\d*", data["version"]),
         "请核对片种和版本号")
    return data


def folder(project, name, version, identity):
    target = project/name/f"{version}-{digest(encode(identity))[:12]}"
    need(not target.parent.is_symlink() and not target.is_symlink(), "输出目录不能使用符号链接")
    target.mkdir(parents=True, exist_ok=True)
    return target


def atomic(path, data):
    need(not path.is_symlink(), "输出不能是符号链接")
    with tempfile.TemporaryDirectory(dir=path.parent) as tmp:
        dest = Path(tmp)/"output"
        dest.write_bytes(data)
        dest.chmod(path.stat().st_mode & 0o777 if path.exists() else 0o600)
        os.replace(dest, path)


@contextmanager
def locked(path):
    fd = os.open(path, os.O_CREAT | os.O_RDWR | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "r+b") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def update_copy(project, kind, content, package=None):
    markers = {key: (f"<!-- {key}_START -->", f"<!-- {key}_END -->")
               for key in ("WECHAT_ARTICLE", "YOUTUBE")}
    begin, end = markers[kind]
    for key in ("wechat", "archival"):
        markers[key] = tuple(f"<!-- scenic-history-video:{key}:{m} -->" for m in ("start", "end"))
    path = project/"发布稿.md"
    with locked(project/".scenic-publish.lock"):
        need(not path.is_symlink(), "发布稿不能是符号链接")
        previous = path.read_bytes() if path.exists() else None
        old = (previous or b"").decode()
        spans = []
        for key, (a, b) in markers.items():
            prefix = f"<!-- {key}_" if key.isupper() else f"<!-- scenic-history-video:{key}:"
            need(old.count(a) == old.count(b) <= 1 and old.find(a) <= old.find(b)
                 and old.count(prefix) == 2*old.count(a), "发布稿标记损坏")
            if a in old:
                spans.append((old.index(a), old.index(b)+len(b)))
        spans.sort()
        need(all(y <= u for (_, y), (u, _) in zip(spans, spans[1:])), "发布区块嵌套")
        block = f"{begin}\n{text(content)}\n{end}"
        if begin in old:
            new = old.partition(begin)[0]+block+old.partition(end)[2]
        else:
            new = old+("" if not old or old.endswith("\n") else "\n")+block+"\n"
        need((path.read_bytes() if path.exists() else None) == previous, "发布稿被并发修改")
        if package is not None:
            atomic(project/"youtube-drafts.json", encode(package))
        if old != new:
            atomic(path, new.encode())
