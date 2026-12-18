#!/usr/bin/env python3
"""使用本机环境变量 TRIPO_API_KEY 调用 Tripo3D v3 API，从多视角抠图生成高精度 GLB 底模。"""

from __future__ import annotations

import argparse
from contextvars import ContextVar
import tempfile
import hmac
import stat
from engine.common import provenance, registry, external, policy, protected, revalidate_approval
from engine.assets import registered, check_metadata, model_links
import re
import fcntl
import math
import hashlib
from engine.common import key, digest, local, approval, need, config, fixture
import json
import os
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

BASE_V3 = "https://openapi.tripo3d.ai/v3"


# 上传函数先拼接图片字节，可能耗时。把本次核验留到请求组装完毕后再执行一次。
_before_send=ContextVar("tripo_before_send",default=None)


def authorized_post(check,send,*args):
    token=_before_send.set(check)
    try:
        check()
        return send(*args)
    finally:
        _before_send.reset(token)


def api_request(method: str, path: str, api_key: str, data=None, headers=None) -> dict:
    url = f"{BASE_V3}{path}"
    hdrs = {"Authorization": f"Bearer {api_key}"}
    if headers:
        hdrs.update(headers)
    req = urllib.request.Request(url, data=data, headers=hdrs, method=method)
    if method=="POST":
        check=_before_send.get()
        need(check is not None,"缺少本次请求的授权核验")
        check()
    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            return json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as exc:
        print(f"[HTTP {exc.code}] {method}", file=sys.stderr)
        raise


def upload_file(file_path: Path, api_key: str, content: bytes) -> str:
    if not file_path.is_file():
        raise FileNotFoundError(f"输入视图文件不存在：{file_path}")
    boundary = f"----TripoBoundary{int(time.time() * 1000)}"
    mime = "image/png" if file_path.suffix.lower() == ".png" else "image/jpeg"
    body = (
        f"--{boundary}\r\n"
        f'Content-Disposition: form-data; name="file"; filename="{file_path.name}"\r\n'
        f"Content-Type: {mime}\r\n\r\n"
    ).encode("utf-8") + content + f"\r\n--{boundary}--\r\n".encode("utf-8")

    res = api_request(
        "POST",
        "/files",
        api_key,
        data=body,
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}"},
    )
    data = res.get("data", {})
    token = data.get("file_token") or data.get("image_token")
    if not token:
        raise RuntimeError("上传返回缺少文件标识")
    return token


def download(url: str, dest: Path) -> None:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=180) as resp:
        data=resp.read()
        need(data.startswith(b"glTF"),"返回非 GLB")
        with dest.open("xb") as f:f.write(data)
    print(f"[SAVED] {dest} ({dest.stat().st_size / 1024 / 1024:.2f} MB)")


def main() -> int:
    parser = argparse.ArgumentParser(
        description="调用 Tripo3D v3 multiview-to-model 生成写实底模（仅在本机运行，密钥读环境变量 TRIPO_API_KEY）"
    )
    parser.add_argument("--front", help="正面干净抠图路径（必填，除非 --balance-only）")
    parser.add_argument("--left", help="左侧干净抠图路径（可选）")
    parser.add_argument("--right", help="右侧干净抠图路径（可选）")
    parser.add_argument("--back", help="背面干净抠图路径（可选）")
    parser.add_argument("--out-dir", default="assets/3d", help="输出目录（默认 assets/3d）")
    parser.add_argument("--name", default="model_raw", help="输出 GLB 基础文件名（不含后缀）")
    parser.add_argument("--model", default="v3.1-20260211", help="Tripo v3 模型版本")
    parser.add_argument(
        "--geometry-quality",
        choices=("standard", "detailed"),
        default="detailed",
        help="几何精度档位",
    )
    parser.add_argument(
        "--balance-only",
        action="store_true",
        help="仅查询账号余额，不上传图片也不提交生成任务",
    )
    parser.add_argument("--timeout", type=int, default=600, help="任务轮询超时秒数（默认 600）")
    parser.add_argument("--estimate",type=float)
    parser.add_argument("--budget",type=float)
    args=parser.parse_args()
    need(not os.environ.get("SSH_CONNECTION") and not os.environ.get("TEARDOWN_NODE"),"仅允许本机")
    provenance(config())
    api_key=os.environ.get("TRIPO_API_KEY","").strip()
    need(api_key,"缺少本机密钥")
    return execute(args,api_key)


def journal(path,state):
    with tempfile.NamedTemporaryFile(dir=path.parent,delete=False,mode="w") as f:
        json.dump(state,f,sort_keys=True)
        f.flush()
        os.fsync(f.fileno())
    os.replace(f.name,path)


def account_binding(api_key):
    # 供应商控制台核对结果由独立管理员固定，余额数值不能证明账户身份。
    need(api_key and api_key.isascii() and api_key.isprintable() and not any(c.isspace() for c in api_key),"缺少有效的账户凭据")
    trust=policy()
    registry(trust)
    billing=trust["tripo"]
    fingerprint=hashlib.sha256(api_key.encode()).hexdigest()
    matches=[(account,item) for account,item in billing["accounts"].items()
             if hmac.compare_digest(item["credential_sha256"],fingerprint)]
    need(len(matches)==1,"无法唯一证明调用凭据所属的计费账户")
    account,item=matches[0]
    need(account.strip()==account and account and item["evidence"].strip()
         and time.time()<item["expires"] and 0<item["points"]<math.inf,"账户核验或总额度无效")
    base=Path(billing["ledger_root"])
    protected(base,directory=True)
    root=base/key(account)
    info=root.lstat()
    need(not root.is_relative_to(Path.cwd()) and stat.S_ISDIR(info.st_mode)
         and info.st_uid==billing["uid"]==os.geteuid()!=0 and not info.st_mode & 0o077,
         "须由受控计费进程使用专属账户账本")
    return account,root,item["points"],item["evidence"]


def attempt_path(root,sid):
    # 调用方持有账户独占锁。每次归档重新选空位，旧名即使被占用也不覆盖。
    folder=root/"attempts"
    folder.mkdir(mode=0o700,exist_ok=True)
    need(stat.S_ISDIR(folder.lstat().st_mode),"上传取证目录异常")
    for _ in range(8):
        path=folder/(sid+"-"+os.urandom(12).hex()+".json")
        try:path.lstat()
        except FileNotFoundError:return path
    raise ValueError("回执名称持续冲突，保留原件，请核账")


def legacy_views(account,sid,spec):
    # 2.1.2 回执没有账户校验和。异规格扫描从独立登记的历史报价复原视图，不能用于重新授权。
    if sid==key(spec):return spec["views"]
    for name in policy()["records"]:
        if re.fullmatch(r"quotes/[a-z0-9-]+/"+sid+r"\.json",name):
            quote=external(*name.split("/"))
            if quote["account"]==account and key(quote["spec"])==sid:
                return quote["spec"]["views"]
    raise ValueError("旧回执缺少可核对的历史规格")


def verify_receipt(data,account,sid,spec):
    receipt=dict(data)
    if "check_sha256" in receipt:
        checksum=receipt.pop("check_sha256")
        need(checksum==key([account,receipt]),"账户回执摘要不符")
    need(set(receipt)=={"status","spec_sha256","approval_sha256","uploads"}
         and receipt["spec_sha256"]==sid and re.fullmatch("[0-9a-f]{64}",receipt["approval_sha256"]),
         "未提交回执字段异常")
    items=receipt["uploads"]
    need(isinstance(items,list) and 2<=len(items)<=4,"视图数量异常")
    views={}
    for item in items:
        stamp=item["completed"]
        need(set(item)=={"view","sha256","completed"} and re.fullmatch("[0-9a-f]{64}",item["sha256"])
             and type(stamp) in (float,int) and 0<stamp<math.inf,"上传证据异常")
        views[item["view"]]=item["sha256"]
    need(len(items)==len(views)==len(set(views.values())) and "front" in views
         and list(views)==[v for v in ("front","left","back","right") if v in views],"视角重复或缺失")
    if "check_sha256" not in data or sid==key(spec):
        need(views==legacy_views(account,sid,spec),"回执与规格不符")


def account_jobs(root,account,spec):
    # 在同一把账户锁下统一重读，未确认归档成功前不允许创建新任务。
    def unique(pairs):
        obj=dict(pairs)
        need(len(obj)==len(pairs),"账本字段重复")
        return obj
    jobs={}
    for path in list(root.iterdir()):
        if not path.name.lower().endswith(".json"):continue
        sid=path.stem
        try:
            info=path.lstat()
            need(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.geteuid()
                 and path.suffix==".json" and re.fullmatch("[0-9a-f]{64}",sid),"账本路径异常")
            data=json.loads(path.read_bytes(),object_pairs_hook=unique)
            if data["status"]=="not_submitted":
                verify_receipt(data,account,sid,spec)
                path.rename(attempt_path(root,sid))
                continue
            need(data["account"]==account and key(data["spec"])==sid
                 and type(data["estimate"]) in (float,int) and 0<data["estimate"]<math.inf
                 and re.fullmatch("[a-z0-9-]+",data["slug"]) and isinstance(data["output"],str)
                 and data["status"] in ("queued","running","pending","processing","success","downloaded","done")
                 and re.fullmatch("[a-zA-Z0-9_-]+",data["task_id"]),"任务无法核实")
            if data["status"] in ("downloaded","done"):
                need(re.fullmatch("[0-9a-f]{64}",data["sha256"]) and data["stage"],"模型记录异常")
            jobs[sid]=data
        except (OSError,KeyError,TypeError,ValueError,RecursionError) as exc:
            raise ValueError("账本不明或存在未知扣费，禁止重提，请人工核账") from exc
    return jobs


def execute(args,api_key):
    cfg=config()
    origin=provenance(cfg)
    binding=account_binding(api_key)
    root=binding[1]
    fd=os.open(root/"account.lock",os.O_CREAT|os.O_APPEND|os.O_WRONLY|os.O_NOFOLLOW|os.O_NONBLOCK,0o600)
    with os.fdopen(fd,"ab") as lock:
        info=os.fstat(fd)
        need(stat.S_ISREG(info.st_mode) and info.st_nlink==1 and info.st_uid==os.geteuid(),"账户锁异常")
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        return transact(args,api_key,cfg,binding,origin)


def transact(args,api_key,cfg,binding,origin):
    account,root,limit,evidence=binding
    def check_account():
        need(account_binding(api_key)==binding,"计费账户、凭据或核验记录发生变化")
    check_account()
    slug=cfg["slug"]
    need(re.fullmatch("[a-z0-9-]+",slug),"工程名不合法")
    def balance():
        data=api_request("GET","/account/balance",api_key)["data"]
        # 仅将显式冲突作为否决条件，绝不靠可选字段建立绑定。
        need("account" not in data or data["account"]==account,"余额响应与已核计费账户冲突")
        result=float(data["balance"])
        need(math.isfinite(result) and result>=0,"余额异常")
        return result
    if args.balance_only:
        print("可用点数",balance())
        return 0
    need(re.fullmatch(r"[a-zA-Z0-9_-]+",args.name),"文件名不合法")
    files={side:local(getattr(args,side)) for side in ("front","left","back","right") if getattr(args,side)}
    need("front" in files and len(files)>=2,"至少两个方向")
    frozen={k:f.read_bytes() for k,f in files.items()}
    views={k:hashlib.sha256(b).hexdigest() for k,b in frozen.items()}
    need(len(set(views.values()))==len(files) and all(b.startswith((b"\x89PNG",b"\xff\xd8")) for b in frozen.values()),"视图重复或格式不符")
    folder=local(args.out_dir)
    folder.mkdir(parents=True,exist_ok=True)
    dest=folder/(args.name+".glb")
    spec=dict(model=args.model,views=views,geometry_quality=args.geometry_quality)
    sid=key(spec)
    ledger=root/(sid+".json")
    jobs=account_jobs(root,account,spec)
    if sid in jobs:
        state=jobs[sid]
        need(state["spec"]==spec and state["slug"]==slug and state["output"]==str(dest),"重复任务须在原项目续查")
        if state["status"] in ("downloaded","done"):
            stage=local(state["stage"])
            if not dest.exists():
                need(digest(stage)==state["sha256"],"下载缓存异常")
                os.link(stage,dest)
            need(digest(dest)==state["sha256"],"模型摘要已变")
            if stage.exists():stage.unlink()
            state["status"]="done"
            journal(ledger,state)
            return 0
    else:
        need(not dest.exists(),"禁止覆盖已有模型")
        rights={}
        with tempfile.TemporaryDirectory() as td:
            for side,f in files.items():
                need(f.suffix.lower() in (".png",".jpg",".jpeg") and re.fullmatch(r"[\w.-]+",f.name),"仅允许清洁图片")
                tmp=Path(td)/f.name
                tmp.write_bytes(frozen[side])
                entry=registered(tmp,name=str(f))
                need(entry.get("destination")=="Tripo" and entry.get("export_allowed") is True and entry.get("view")==side,"未授权此视角出境")
                check_metadata(tmp)
                rights[side]=key(entry)
        quote=external("quotes",slug,sid+".json")
        budget=external("budgets",slug+".json")
        need(quote["spec"]==spec and quote["account"]==budget["account"]==account and quote["slug"]==budget["slug"]==slug,"报价范围或计费账户不符")
        need(quote["points"]==args.estimate and budget["points"]==args.budget and args.estimate>0 and math.isfinite(args.budget),"估价或预算与核验记录不符")
        need(min(quote["expires"],budget["expires"])>time.time(),"报价或预算过期")
        reserved=pending=total=0
        for prev in jobs.values():
            total+=prev["estimate"]
            if prev["slug"]==slug:reserved+=prev["estimate"]
            if prev["status"]!="done":pending+=prev["estimate"]
        need(reserved+args.estimate<=args.budget,"超出本片总预算")
        need(total+args.estimate<=limit,"超出跨项目账户总预算")
        state=dict(account=account,account_evidence=evidence,account_limit=limit,spec=spec,slug=slug,output=str(dest),estimate=args.estimate,budget=args.budget,reserved=reserved,
                   quote=key(quote),authority=key(budget),rights=rights)
        scope="tripo-"+sid[:12]
        roles=("user",)
        original=approval(scope,state,roles)

        def recheck():
            # 持有同一账户锁。批准范围始终是尚未加入运行状态的原始预算与视图。
            before=key(policy())
            check_account()
            need(config()==cfg and provenance(cfg)==origin,"工程来源或出境范围已变化")
            for side,path in files.items():
                entry=registered(local(path))
                need(key(entry)==rights[side] and entry["sha256"]==views[side],"出境许可或原图已变化")
            need(quote==external("quotes",slug,sid+".json") and budget==external("budgets",slug+".json"),
                 "报价或预算变化")
            revalidate_approval(scope,state,roles,original)
            need(key(policy())==before and min(quote["expires"],budget["expires"])>time.time(),
                 "核验期间信任配置变化或报价预算过期")

        need(args.estimate+pending<=balance(),"可用余额不足")
        attempt=attempt_path(root,sid)
        receipt=dict(status="not_submitted",spec_sha256=sid,approval_sha256=key(original),uploads=[])
        inputs=[]
        for side,path in files.items():
            token=authorized_post(recheck,upload_file,path,api_key,frozen[side])
            receipt["uploads"].append(dict(view=side,sha256=views[side],completed=time.time()))
            journal(attempt,receipt)
            inputs.append({side:token})
        payload=dict(model=spec["model"],inputs=inputs,geometry_quality=spec["geometry_quality"],texture=True,pbr=True,texture_quality="detailed",texture_alignment="original_image")
        body=json.dumps(payload).encode()
        recheck()
        need(args.estimate+pending<=balance(),"余额变化")
        recheck()
        # 计费前先持久化防重标记。落盘期间也可能撤销，故在实际请求边界再次核验。
        pending_state=dict(state,status="unknown",uploads=receipt["uploads"],approval_sha256=receipt["approval_sha256"])
        journal(attempt,pending_state)
        attempt.rename(ledger)
        def before_charge():
            try:
                recheck()
            except Exception:
                # 只处理请求发出前的核验异常，发送本身的异常一律保留未知。
                journal(ledger,dict(receipt,check_sha256=key([account,receipt])))
                ledger.rename(attempt_path(root,sid))
                raise
        res=authorized_post(before_charge,api_request,"POST","/generation/multiview-to-model",api_key,body,{"Content-Type":"application/json"})
        state=pending_state
        task=res["data"]["task_id"]
        need(re.fullmatch("[a-zA-Z0-9_-]+",task),"任务编号不明，禁止重提")
        state.update(status="queued",task_id=task)
        journal(ledger,state)
    for _ in range(max(1,args.timeout//5)):
        d=api_request("GET","/tasks/"+state["task_id"],api_key)["data"]
        state["status"]=d["status"]
        journal(ledger,state)
        if d["status"]=="success":
            out=d["output"]
            url=next((out[k] for k in ("pbr_model","model_url","model","base_model") if out.get(k)),"")
            need(url.startswith("https://"),"模型下载地址无效")
            stage=local(folder/("download-"+os.urandom(12).hex()+".glb"))
            download(url,stage)
            model_links(stage)
            state.update(status="downloaded",sha256=digest(stage),stage=str(stage))
            journal(ledger,state)
            os.link(stage,dest)
            stage.unlink()
            state["status"]="done"
            journal(ledger,state)
            return 0
        need(d["status"] in ("queued","running","pending","processing"),"任务异常，禁止自动重提")
        time.sleep(5)
    raise TimeoutError("已记录任务号，原命令续查")

if __name__=="__main__":
    try:sys.exit(main())
    except (OSError,ValueError,KeyError,TypeError,RuntimeError) as exc:
        sys.exit("建模未完成，请核对本机参数和任务台账，状态不明禁止重提并须人工核账 "+type(exc).__name__)
