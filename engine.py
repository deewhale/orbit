"""One in-memory project. Review the brand before research, and the plan before production."""

import secrets, subprocess, threading
from datetime import datetime
from concurrent.futures import ThreadPoolExecutor
from research import url, owned, model_progress
from decision import profile, discover, deepen, audit, FIELDS, campaign_scope
from studio import compose, package, numbers

jobs = {}
lock = threading.RLock()
pool = ThreadPoolExecutor(2)


class Cancelled(Exception):
    pass


def update(key, **kw):
    with lock:
        if key not in jobs:
            raise Cancelled()
        jobs[key].update(kw)


def snapshot(key):
    with lock:
        return {
            k: v
            for k, v in jobs[key].items()
            if not k.startswith("_") and k != "assets"
        }


def listing():
    with lock:
        return [
            dict(key=k, status=j["status"], name=j["site"], created=j["created"])
            for k, j in reversed(jobs.items())
        ]


def discard(key):
    with lock:
        jobs.pop(key)


def submit(j, stage):
    j.update(status="working", stage=stage, step="准备处理")
    pool.submit(run, j["key"])


def create(site, goal=""):
    site = url(site)
    if len(site) > 2048 or len(goal) > 600:
        raise ValueError("请输入更短的地址或目标")
    key = secrets.token_hex(12)
    with lock:
        if len(jobs) >= 12:
            raise ValueError("请先移除已完成项目")
        jobs[key] = dict(
            key=key,
            site=site,
            goal=goal,
            created=datetime.now().isoformat(timespec="minutes"),
            assets={},
        )
        submit(jobs[key], "brand")
    return key


def action(key, cmd, body):
    with lock:
        j = jobs[key]
        if j["status"] == "working":
            raise ValueError("当前步骤仍在运行")
        if cmd == "retry" and j["status"] == "error":
            submit(j, j["stage"])
        elif cmd == "confirm":
            p = j["profile"]
            dest = int(body["destination"])
            if not 1 <= dest <= len(p["pages"]):
                raise ValueError("请选择官网页面")
            items = {}
            for k in FIELDS:
                v = body["items"][k].strip()
                if not v or len(v) > 600:
                    raise ValueError("请输入完整的企业档案，每项限600字")
                items[k] = (
                    p["items"][k]
                    if v == p["items"][k]["text"]
                    else dict(text=v, status="本轮指定", source=None)
                )
            extra = [
                dict(kind=row["kind"], url=url(row["url"]))
                for row in body.get("sources", [])[:8]
            ]
            for field in ("_initial", "_external", "_copy", "audit", "campaign"):
                j.pop(field, None)
            j.update(
                profile=dict(p, items=items, destination=dest), _extra=extra, assets={}
            )
            submit(j, "audit")
        elif cmd == "make" and j["audit"]["mode"] != "暂缓":
            budget = numbers(body)
            j.pop("_copy", None)
            j.pop("campaign", None)
            j.update(_budget=budget, assets={})
            submit(j, "campaign")
        else:
            raise ValueError("无法执行该操作")


def run(key):
    def progress(msg):
        update(key, **({"step": msg} if msg else {}))

    token = model_progress.set(progress)
    try:
        with lock:
            j = jobs[key]
        stage = j["stage"]
        if stage == "brand":
            progress("查看官网、产品、价格、交易条款和转化入口")
            docs, failed = j.get("_pages") or owned(j["site"])
            update(key, _pages=(docs, failed), step="核对经营者、推广对象和目标客户")
            b = profile(j["site"], j["goal"], progress, docs)
            update(
                key, profile=dict(b, failed=failed), status="ready", step="待确认档案"
            )
            return
        p = j["profile"]
        brand = {k: r["text"] for k, r in p["items"].items()}
        docs = list(j["_pages"][0])
        docs.insert(0, docs.pop(p["destination"] - 1))
        if stage == "audit":
            progress("围绕购买场景检索替代产品、买家评价、公开广告和地区流量")
            initial = j.get("_initial") or discover(brand, docs, j["_extra"], progress)
            update(key, _initial=initial)
            external = j.get("_external") or deepen(brand, initial, progress)
            update(
                key,
                _external=external,
                step="比较需求、替代方案和履约限制，筛选可行方向",
            )
            a = audit(brand, *external)
            update(key, audit=a, _audit_base=a, status="ready", step="市场调研已完成")
            return
        dest = j["audit"]["destination"]["url"]
        available = [d for d in j["_external"][0] if d["kind"] == "官网"]
        docs = sorted(available, key=lambda d: d["url"] != dest)
        if docs[0]["url"] != dest:
            raise ValueError("未能读取选定目的页")
        x = j.get("_copy") or compose(
            brand, j["audit"], docs, j["_budget"], key, progress
        )
        update(key, _copy=x, audit=campaign_scope(j.get("_audit_base", j["audit"]), x))
        files = package(dict(j, campaign=x), docs[0], progress)
        update(key, campaign=x, assets=files, status="done", step="待审核")
    except Cancelled:
        pass
    except Exception as exc:
        msg = "无法读取网站或取得完整模型结果，请确认网络及本机 Codex 登录状态。"
        if "429" in str(exc):
            msg = "模型服务限流。已保留当前进程内完成的阶段，请稍后继续。"
        elif isinstance(exc, subprocess.TimeoutExpired):
            msg = "生成超时，已保留已完成的阶段。"
        elif isinstance(exc, subprocess.CalledProcessError):
            msg = "广告排版未完成，尚未导出。"
        elif isinstance(exc, ValueError) and str(exc).startswith(
            ("广告文案", "未能", "页面正文", "只支持")
        ):
            msg = str(exc)
        with lock:
            if key in jobs:
                jobs[key].update(status="error", step=msg)
    finally:
        model_progress.reset(token)
