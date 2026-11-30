# -*- coding: utf-8 -*-
# dz_worker.py — DZ-RetroFit v25.14 — عامل الطابور للمزامنة عبر GitHub
# ★ يشغّل على جهاز الصديق: يأخذ pending → ينفّذ بالقدرات المتاحة → ينقل إلى done/failed
# ★ يستخدم dz_model_team + image_engines_dz + modules_3d_engine_dz حسب المهمة
# ★ لا يفتح منافذ، يعمل بالقراءة/الكتابة على مجلد jobs/
# استخدام:
#   python dz_worker.py --once    # يفحص ويُنفّذ مهمة واحدة إن وُجدت
#   python dz_worker.py --loop    # يعمل باستمرار كل 30ث (حتى توقف)
import os
import sys
import json
import time
import argparse

BASE = os.path.dirname(os.path.abspath(__file__))
if BASE not in sys.path:
    sys.path.insert(0, BASE)

import dz_tasks as tasks

try:
    import dz_model_team as team
except Exception:
    team = None

try:
    import image_engines_dz as img_engines
except Exception:
    img_engines = None

try:
    import modules_3d_engine_dz as eng3d
except Exception:
    eng3d = None


def get_peer_name() -> str:
    """اسم الجهاز حسب team_peers.json أو اسم الكمبيوتر."""
    try:
        p = os.path.join(BASE, "team_peers.json")
        if os.path.exists(p):
            with open(p, "r", encoding="utf-8-sig") as f:
                lst = json.load(f)
            for it in lst:
                if it.get("id") == "hub":
                    continue
                return it.get("name") or it.get("id") or os.environ.get("COMPUTERNAME", "worker")
    except Exception:
        pass
    return os.environ.get("COMPUTERNAME", "friend-worker")


def run_job(job: Dict) -> Dict:
    """تنفيذ مهمة حسب النوع."""
    jid = job.get("id")
    jtype = (job.get("type") or "").strip()
    payload = job.get("payload") or {}
    peer = get_peer_name()
    t0 = time.time()

    # ── llm_batch / نص ──
    if jtype in ("llm_batch", "text", "code", "vision", "long"):
        if team is None:
            raise RuntimeError("dz_model_team غير متاح")
        prompt = payload.get("prompt") or payload.get("text") or ""
        system = payload.get("system") or "أنت مساعد في مشروع DZ-RetroFit. أجب بالعربية وباختصار وبدقة."
        msgs = [{"role": "system", "content": system}, {"role": "user", "content": prompt}]
        res = team.run(jtype if jtype in ("text", "code", "vision", "long") else "text",
                       messages=msgs, prompt=prompt)
        if not res.get("ok"):
            raise RuntimeError(res.get("error", "فشل الفريق"))
        return {"ok": True, "text": res.get("text", ""), "source": res.get("source", ""),
                "elapsed": round(time.time() - t0, 2), "peer": peer}

    # ── توليد صورة ──
    if jtype in ("image_gen",):
        if img_engines is None:
            raise RuntimeError("image_engines_dz غير متاح")
        prompt = payload.get("prompt") or ""
        w = int(payload.get("width") or 1024)
        h = int(payload.get("height") or 1024)
        res = img_engines.generate_image_unified(prompt, width=w, height=h)
        if not res.get("success"):
            raise RuntimeError(res.get("error", "فشل توليد صورة"))
        return {"ok": True, "image_url": res.get("image_url", ""), "engine": res.get("engine", ""),
                "source": res.get("engine_label", ""), "elapsed": round(time.time() - t0, 2), "peer": peer}

    # ── تحليل مستند ──
    if jtype in ("analyze_doc",):
        if team is None:
            raise RuntimeError("dz_model_team غير متاح")
        text = payload.get("text") or payload.get("doc") or ""
        prompt = "حلّل هذا المستند بدقة وأخرج: ملخّص / نقاط رئيسية / أرقام / تواريخ / ملاحظات.\n\n" + text[:60000]
        res = team.run("long", prompt=prompt)
        if not res.get("ok"):
            raise RuntimeError(res.get("error", "فشل التحليل"))
        return {"ok": True, "text": res.get("text", ""), "source": res.get("source", ""),
                "elapsed": round(time.time() - t0, 2), "peer": peer}

    # ── تحويل CAD ──
    if jtype in ("cad_convert",):
        # يعتمد على ملفات موجودة في المجلد — يُترك للمستخدم/التطبيق
        return {"ok": True, "note": "cad_convert قيد التنفيذ على هذا الجهاز — راجع المجلد",
                "payload": payload, "elapsed": round(time.time() - t0, 2), "peer": peer}

    # ── توليد مجسم 3D ──
    if jtype in ("gen3d",):
        if eng3d is None:
            raise RuntimeError("modules_3d_engine_dz غير متاح")
        img_path = payload.get("image_path") or ""
        if not img_path or not os.path.exists(img_path):
            raise RuntimeError("image_path غير موجود أو غير صالح")
        res = eng3d.generate_from_image(img_path, prompt=payload.get("prompt", ""))
        if not res.get("success"):
            raise RuntimeError(res.get("error", "فشل توليد 3D"))
        return {"ok": True, "glb": res.get("glb_path") or res.get("path") or "",
                "engine": res.get("engine", ""), "colored": bool(res.get("colored")),
                "elapsed": round(time.time() - t0, 2), "peer": peer}

    raise RuntimeError(f"نوع مهمة غير مدعوم: {jtype}")


def work_once() -> bool:
    """ينفّذ مهمة واحدة إن وُجدت."""
    tasks.ensure()
    pending = tasks.list_jobs("pending")
    if not pending:
        return False
    # أولوية أعلى أولاً، ثم الأقدم
    pending.sort(key=lambda x: (-int(x.get("priority", 5)), x.get("created", 0)))
    job = pending[0]
    jid = job["id"]
    peer = get_peer_name()
    if not tasks.claim(jid, peer):
        return False
    print(f"[WORKER:{peer}] أخذت المهمة {jid} نوع={job.get('type')}")
    try:
        res = run_job(job)
        tasks.finish_ok(jid, res)
        print(f"[WORKER:{peer}] أنجزت {jid} بنجاح")
        return True
    except Exception as e:
        tasks.finish_fail(jid, str(e))
        print(f"[WORKER:{peer}] فشلت {jid}: {e}")
        return True


def loop(sleep_sec: int = 30):
    peer = get_peer_name()
    print(f"=== DZ-RetroFit Worker بدأ ({peer}) ===")
    print("يضغط pending/ كل 30ث ويُنفّذ | للمزامنة عبر GitHub Desktop")
    while True:
        try:
            did = work_once()
            if not did:
                time.sleep(sleep_sec)
        except KeyboardInterrupt:
            print("توقّف Worker")
            break
        except Exception as e:
            print("خطأ عامل:", e)
            time.sleep(sleep_sec)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description="DZ-RetroFit Job Worker (pull-based)")
    p.add_argument("--once", action="store_true", help="نفّذ مهمة واحدة فقط")
    p.add_argument("--loop", action="store_true", help="عمل مستمر")
    p.add_argument("--sleep", type=int, default=30)
    args = p.parse_args()
    if args.once:
        work_once()
    elif args.loop:
        loop(args.sleep)
    else:
        # افتراضي: جولة واحدة
        work_once()
        print("— لا توجد مهام الآن (pending/) أو نفّذت واحدة. استخدم --loop للعمل المستمر.")
