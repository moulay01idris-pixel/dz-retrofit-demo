# -*- coding: utf-8 -*-
# dz_tasks.py — DZ-RetroFit v25.14 — نظام الطابور المشترك عبر GitHub
# ★ بسيط جداً: ملفات JSON في jobs/
#   pending/   ← يُنشئها أي جهاز ويرفعها
#   running/   ← يضعها العامل عندما يبدأ
#   done/      ← بعد النجاح
#   failed/    ← بعد الفشل (مع reason)
# ★ الصيغة واحدة للجميع، بلا منافذ، بلا VPN.
import json
import os
import time
import uuid
from typing import Dict, List, Optional


BASE = os.path.dirname(os.path.abspath(__file__))
JOBS_DIR = os.path.join(BASE, "jobs")
DIRS = ["pending", "running", "done", "failed"]


def ensure() -> None:
    """إنشاء هيكل المجلدات إن لم يكن موجوداً."""
    for d in DIRS:
        os.makedirs(os.path.join(JOBS_DIR, d), exist_ok=True)


def _safe_id() -> str:
    return uuid.uuid4().hex[:12]


def _path(state: str, job_id: str) -> str:
    return os.path.join(JOBS_DIR, state, f"{job_id}.json")


def list_jobs(state: str = "pending") -> List[Dict]:
    ensure()
    d = os.path.join(JOBS_DIR, state)
    out = []
    for fn in os.listdir(d):
        if not fn.endswith(".json"):
            continue
        p = os.path.join(d, fn)
        try:
            with open(p, "r", encoding="utf-8-sig") as f:
                j = json.load(f)
            j["_file"] = p
            out.append(j)
        except Exception:
            continue
    out.sort(key=lambda x: x.get("created", 0))
    return out


def create(task_type: str, payload: Dict, priority: int = 5, by: str = "hub") -> Dict:
    """إنشاء مهمة جديدة في pending/"""
    ensure()
    job_id = _safe_id()
    now = time.time()
    job = {
        "id": job_id,
        "type": task_type,
        "payload": payload or {},
        "priority": int(priority),
        "by": by,
        "created": now,
        "status": "pending",
        "peer": "",
        "started": 0,
        "finished": 0,
        "result": None,
        "error": "",
    }
    p = _path("pending", job_id)
    with open(p, "w", encoding="utf-8") as f:
        json.dump(job, f, ensure_ascii=False, indent=2)
    return job


def claim(job_id: str, peer: str = "worker") -> bool:
    """نقل من pending إلى running (عميل واحد يأخذ المهمة)"""
    ensure()
    src = _path("pending", job_id)
    dst = _path("running", job_id)
    if not os.path.exists(src):
        return False
    try:
        with open(src, "r", encoding="utf-8-sig") as f:
            job = json.load(f)
        job["status"] = "running"
        job["peer"] = peer
        job["started"] = time.time()
        with open(dst, "w", encoding="utf-8") as f:
            json.dump(job, f, ensure_ascii=False, indent=2)
        try:
            os.remove(src)
        except Exception:
            pass
        return True
    except Exception:
        return False


def finish_ok(job_id: str, result: Dict) -> bool:
    ensure()
    src = _path("running", job_id)
    dst = _path("done", job_id)
    if not os.path.exists(src):
        return False
    try:
        with open(src, "r", encoding="utf-8-sig") as f:
            job = json.load(f)
        job["status"] = "done"
        job["finished"] = time.time()
        job["result"] = result or {}
        job["error"] = ""
        with open(dst, "w", encoding="utf-8") as f:
            json.dump(job, f, ensure_ascii=False, indent=2)
        try:
            os.remove(src)
        except Exception:
            pass
        return True
    except Exception:
        return False


def finish_fail(job_id: str, error: str) -> bool:
    ensure()
    src = _path("running", job_id)
    dst = _path("failed", job_id)
    if not os.path.exists(src):
        return False
    try:
        with open(src, "r", encoding="utf-8-sig") as f:
            job = json.load(f)
        job["status"] = "failed"
        job["finished"] = time.time()
        job["result"] = None
        job["error"] = str(error)[:500]
        with open(dst, "w", encoding="utf-8") as f:
            json.dump(job, f, ensure_ascii=False, indent=2)
        try:
            os.remove(src)
        except Exception:
            pass
        return True
    except Exception:
        return False


def get(job_id: str) -> Optional[Dict]:
    for st in ["pending", "running", "done", "failed"]:
        p = _path(st, job_id)
        if os.path.exists(p):
            try:
                with open(p, "r", encoding="utf-8-sig") as f:
                    return json.load(f)
            except Exception:
                return None
    return None


def stats() -> Dict:
    ensure()
    s = {}
    for st in DIRS:
        d = os.path.join(JOBS_DIR, st)
        cnt = 0
        for fn in os.listdir(d):
            if fn.endswith(".json"):
                cnt += 1
        s[st] = cnt
    return s
