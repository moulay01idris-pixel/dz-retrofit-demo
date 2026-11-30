# -*- coding: utf-8 -*-
# _tmp_probe4.py — مستخدم فحص مؤقت (مشرف) لفحص مركز الذكاء الاصطناعي ثم يُحذف
import os
import sys

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
import auth_dz as A
import terms_acceptance_dz as T

EMAIL = "probe_ai@dz-local.test"
PASSWORD = "Probe#2026#Ai"
A.init_auth_db()
T.init_terms_table()
u = A.get_user_by_email(EMAIL)
if not u:
    ok, msg, u = A.create_user(EMAIL, PASSWORD, "فحص الذكاء", role="admin")
    if not ok:
        print("FAIL", msg)
        sys.exit(1)
uid = int(u["id"])
T.record_acceptance(uid, source="probe")
print("UID", uid)
print("TOKEN", A.create_session(uid))
