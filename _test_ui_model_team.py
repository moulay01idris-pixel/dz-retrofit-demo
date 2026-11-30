# -*- coding: utf-8 -*-
"""اختبار لوحة الفريق الموحّدة: دوال مساعدة + طابور حقيقي + AppTest بلا شبكة."""
import json
import os
import shutil
import sys
import tempfile
import time
import types

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import ui_model_team as ui
import dz_tasks as tasks

OK = FAIL = 0


def check(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name} {detail}")


tmp = tempfile.mkdtemp(prefix="dz_team_ui_")
jobs_dir = os.path.join(tmp, "jobs")
orig_jobs = tasks.JOBS_DIR
orig_base = ui.BASE
tasks.JOBS_DIR = jobs_dir
ui.BASE = tmp
tasks.ensure()

print("=== 1) قراءة الأجهزة بأمان ===")
peers = [{"id": "hub", "name": "الجهاز الرئيسي", "role": "hub", "online": True,
          "caps": ["gen3d", "llm_batch"], "note": "جهاز توجيه"}]
with open(os.path.join(tmp, "team_peers.json"), "w", encoding="utf-8") as f:
    json.dump(peers, f, ensure_ascii=False)
check("قائمة peers تُقرأ", ui.read_peers() == peers)
with open(os.path.join(tmp, "team_peers.json"), "w", encoding="utf-8") as f:
    json.dump({"peers": peers}, f, ensure_ascii=False)
check("dict بـ peers يُقرأ", len(ui.read_peers()) == 1)
with open(os.path.join(tmp, "team_peers.json"), "w", encoding="utf-8") as f:
    f.write("{broken")
check("JSON تalf ⇒ قائمة فارغة", ui.read_peers() == [])
with open(os.path.join(tmp, "team_peers.json"), "w", encoding="utf-8") as f:
    json.dump(peers, f, ensure_ascii=False)

print("\n=== 2) الوقت والحالة ===")
check("وقت مفقود ⇒ شرطة", ui.fmt_time(0) == "—")
check("قيمة تالفة ⇒ شرطة", ui.fmt_time("xyz") == "—")
check("وقت حقيقي مقروء", len(ui.fmt_time(time.time())) == 16, ui.fmt_time(time.time()))
check("حالة done", ui.job_status({"status": "done"}) == "✅ تم")
check("حالة failed تظهر السبب", "❌" in ui.job_status({"status": "failed", "error": "سبب"}))
check("حالة pending", ui.job_status({}) == "⏳ في الانتظار")
row = ui.job_view({"id": "abc", "type": "text", "status": "done", "priority": 7,
                   "created": time.time(), "peer": "worker1"})
check("صف الجدول عربي كامل", row["المعرّف"] == "abc" and row["الأولوية"] == 7 and row["الجهاز"] == "worker1")

print("\n=== 3) دورة مهمة حقيقية في الطابور ===")
j = tasks.create("text", {"prompt": "لخّص المشروع"}, priority=6, by="test")
check("مهمة في pending", tasks.stats()["pending"] == 1)
check("الطابور يعيد المهمة", len(tasks.list_jobs("pending")) == 1)
check("claim ينقل إلى running", tasks.claim(j["id"], "test-worker"))
check("running = 1", tasks.stats()["running"] == 1)
check("finish_ok ينقل إلى done", tasks.finish_ok(j["id"], {"ok": True, "text": "ملخّص"}))
check("done = 1", tasks.stats()["done"] == 1)
done = tasks.list_jobs("done")[0]
check("نتيجة محفوظة", done["result"]["text"] == "ملخّص")
check("عرض النتيجة آمن", "ملخّص" not in ui.job_view(done)["الحالة"])

print("\n=== 4) AppTest — رسم اللوحة ===")
APP = f'''
import sys
sys.path.insert(0, r"C:\\Users\\idris\\Desktop\\DZ-RetroFit")
import streamlit as st
st.set_page_config(page_title="team-test", layout="wide")
import ui_model_team as ui
import dz_tasks as tasks
ui.BASE = r"{tmp}"
tasks.JOBS_DIR = r"{jobs_dir}"
ui.render()
'''
from streamlit.testing.v1 import AppTest
at = AppTest.from_string(APP, default_timeout=120)
at.run()
check("لا استثناءات عند الرسم", len(at.exception) == 0,
      [str(e.value)[:200] for e in at.exception])
check("مقاييس الطابور ظهرت", len(at.metric) >= 4, len(at.metric))
check("جدول المهام ظهر", len(at.dataframe) >= 1, len(at.dataframe))
labels = [b.label for b in at.button]
check("زر الإرسال موجود", any("أضف إلى الطابور" in (x or "") for x in labels), labels[:8])
check("زر التنفيذ موجود", any("نفّذ مهمة واحدة" in (x or "") for x in labels))

print("\n=== 5) AppTest — إضافة مهمة ثم تنفيذها محلياً ===")
at.text_area(key="fleet_job_prompt").set_value("اشرح لوحة الفريق")
at.run()  # إعادة الرسم بعد تغيير النص حتى يُفعَّل الزر
btn = [b for b in at.button if "أضف إلى الطابور" in (b.label or "")][0]
btn.click().run()
check("لا استثناء بعد الإضافة", len(at.exception) == 0,
      [str(e.value)[:200] for e in at.exception])
check("رسالة نجاح ظهرت", any("أُضيفت المهمة" in (s.value or "") for s in at.success))
check("المهمة الجديدة في pending", tasks.stats()["pending"] == 1, tasks.stats())

fake_called = {"n": 0}


def fake_once():
    fake_called["n"] += 1
    pending = tasks.list_jobs("pending")
    if not pending:
        return False
    jid = pending[0]["id"]
    if not tasks.claim(jid, "test-worker"):
        return False
    tasks.finish_ok(jid, {"ok": True, "text": "نتيجة اختبار", "peer": "test-worker"})
    return True


if ui.worker is None:
    ui.worker = types.SimpleNamespace(work_once=fake_once)
else:
    ui.worker.work_once = fake_once
run_btn = [b for b in at.button if "نفّذ مهمة واحدة" in (b.label or "")][0]
run_btn.click().run()
check("لا استثناء بعد التنفيذ", len(at.exception) == 0,
      [str(e.value)[:200] for e in at.exception])
check("العامل استُدعي مرة", fake_called["n"] == 1)
check("الطابور فارغ بعد التنفيذ", tasks.stats()["pending"] == 0, tasks.stats())
check("done صار 2", tasks.stats()["done"] == 2, tasks.stats())

tasks.JOBS_DIR = orig_jobs
ui.BASE = orig_base
shutil.rmtree(tmp, ignore_errors=True)

print(f"\nالنتيجة: {OK} ✅ / {FAIL} ❌")
sys.exit(1 if FAIL else 0)
