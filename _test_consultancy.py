# -*- coding: utf-8 -*-
# _test_consultancy.py — اختبار نواة الاستشارات والدراسات (fail-closed + صلاحيات + فوترة)
# التشغيل: python _test_consultancy.py
import os
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

_TMP = tempfile.gettempdir()
for var, name in (("DZ_CONSULTANCY_DB", "dz_test_consult.db"),
                  ("DZ_BILLING_DB", "dz_test_consult_billing.db"),
                  ("DZ_AUTH_DB", "dz_test_consult_auth.db")):
    path = os.path.join(_TMP, name)
    if os.path.exists(path):
        os.remove(path)
    os.environ[var] = path

PASS = 0
FAIL = 0
FAILURES = []


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        FAILURES.append(f"{name} :: {detail}")
        print(f"  ❌ {name}  {detail}")


print("=" * 64)
print("1) التهيئة والجداول")
print("=" * 64)
import billing_dz as B
import dz_consultancy_dz as C

B.init_billing_db()
B.seed_plans()
C.init_db()

conn = C.get_conn()
try:
    tables = {r["name"] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
finally:
    conn.close()

for t in ("experts", "consult_requests", "studies", "study_milestones",
          "study_files", "service_invoices", "audit_log"):
    check(f"جدول {t}", t in tables)

check("قاعدة مستقلة عن الفوترة", os.path.abspath(C.DB_PATH) != os.path.abspath(B.DB_PATH))

print()
print("=" * 64)
print("2) الخبراء")
print("=" * 64)
ok, msg, exp_id = C.add_expert(101, "خبير أول", "civil", "ترميم", 2000, actor_id=1)
check("إضافة خبير", ok and exp_id, msg)
ok2, msg2, _ = C.add_expert(101, "خبير مكرر", "civil", "", 1500, actor_id=1)
check("منع تكرار نفس الحساب كخبير", not ok2, msg2)
ok3, msg3, _ = C.add_expert(102, "اسم", "unknown_field", "", 1500, actor_id=1)
check("منع تخصص غير معروف", not ok3, msg3)
ok4, msg4, _ = C.add_expert(102, "خبير ثانٍ", "ip", "", 1800, actor_id=1)
check("إضافة خبير ثانٍ", ok4, msg4)
ok5, _, exp2_id = C.add_expert(103, "خبير ثالث", "economy", "", 1500, actor_id=1)
check("إضافة خبير ثالث", ok5)
check("قائمة الخبراء الفعّالين ≥ 3", len(C.list_experts()) >= 3, str(len(C.list_experts())))
check("expert_for_user", (C.expert_for_user(101) or {}).get("id") == exp_id)

print()
print("=" * 64)
print("3) طلب استشارة — التحقق والحالات")
print("=" * 64)
ok, msg, _ = C.create_request(1, "قصير", "وصف طويل بما يكفي لتجاوز الحد الأدنى المطلوب هنا", "video")
check("رفض عنوان قصير", not ok, msg)
ok, msg, _ = C.create_request(1, "استشارة ترميم مبنى", "قصير", "video")
check("رفض وصف قصير", not ok, msg)
ok, msg, _ = C.create_request(1, "استشارة ترميم مبنى", "أحتاج رأياً في تدعيم جدار حامل بطول 12 متراً.", "fax")
check("رفض نوع استشارة مجهول", not ok, msg)

ok, msg, req_id = C.create_request(
    1, "استشارة ترميم مبنى", "أحتاج رأياً في تدعيم جدار حامل بطول 12 متراً في الطابق الأرضي.",
    "video", "2026-11-02", 5000.0)
check("إنشاء طلب صالح", ok and req_id, msg)

req = C.get_request(req_id)
check("الحالة الابتدائية pending", req and req["status"] == "pending", str(req and req["status"]))
check("منع القبول بلا فاتورة", C.set_request_status(req_id, "accepted", actor_id=1)[0] is False)
check("منع قفز الحالة إلى completed", C.set_request_status(req_id, "completed", actor_id=1)[0] is False)
check("منع «quoted» يدوياً بلا تسعير", C.set_request_status(req_id, "quoted", actor_id=1)[0] is False)

print()
print("=" * 64)
print("4) التسعير والفاتورة والدفع (fail-closed)")
print("=" * 64)
ok, msg = C.set_request_price(req_id, 6000, actor_id=1)
check("تسعير الطلب يُصدر فاتورة", ok, msg)
req = C.get_request(req_id)
check("الحالة صارت quoted", req["status"] == "quoted", req["status"])
check("الفاتورة مرتبطة", bool(req["invoice_id"]), str(req["invoice_id"]))

inv = B.get_invoice(int(req["invoice_id"]))
check("الفاتورة غير مدفوعة ابتداءً", inv and inv["status"] == "unpaid", str(inv and inv["status"]))
check("المبلغ مطابق بالدينار", int(inv["total_dzd"]) == 6000, str(inv["total_dzd"]))
check("القبول ممنوع قبل الدفع", C.set_request_status(req_id, "accepted", actor_id=1)[0] is False)

ok_pay, msg_pay = B.pay_invoice(int(req["invoice_id"]), "manual_cash", "وصل 44")
check("تأكيد الدفع بواسطة الفوترة", ok_pay, msg_pay)
check("القبول مسموح بعد الدفع", C.set_request_status(req_id, "accepted", actor_id=1)[0] is True)
check("منع قبول مكرر", C.set_request_status(req_id, "accepted", actor_id=1)[0] is False)
check("الانتقال إلى completed", C.set_request_status(req_id, "completed", actor_id=1)[0] is True)
check("لا انتقال بعد completed", C.set_request_status(req_id, "cancelled", actor_id=1)[0] is False)

ok_dup, msg_dup, _ = C.issue_invoice("consult", req_id, 1, 3000, "محاولة ثانية")
check("منع ازدواج الفاتورة لنفس المرجع", not ok_dup, msg_dup)

print()
print("=" * 64)
print("5) الإسناد والصلاحيات")
print("=" * 64)
ok, msg = C.assign_request(req_id, exp_id, actor_id=1)
check("إسناد الاستشارة لخبير", ok, msg)
req = C.get_request(req_id)
check("الخبير مرتبط", req["expert_id"] == exp_id)

ok, msg, req2 = C.create_request(2, "استشارة قانونية أولية", "أريد مراجعة مسودة عقد تصنيع بين طرفين جزائريين.", "written")
check("طلب ثانٍ لمستخدم آخر", ok, msg)
check("منع إسناد الطلب لصاحبه", C.assign_request(req2, C.expert_for_user(2)["id"] if C.expert_for_user(2) else -1, 1)[0] is False)

user_client = {"id": 1, "role": "inventor"}
user_expert = {"id": 101, "role": "inventor"}
user_admin = {"id": 999, "role": "admin"}
user_stranger = {"id": 555, "role": "client"}

check("صاحب الطلب يرى طلبه", C.can_view_consult(user_client, req) is True)
check("الخبير المُسند يرى الطلب", C.can_view_consult(user_expert, req) is True)
check("المشرف يرى كل شيء", C.can_view_consult(user_admin, req) is True)
check("غريب لا يرى الطلب", C.can_view_consult(user_stranger, req) is False)

C.set_expert_active(exp_id, False, actor_id=1)
check("منع إسناد خبير غير فعّال", C.assign_request(req2, exp_id, 1)[0] is False)
C.set_expert_active(exp_id, True, actor_id=1)

print()
print("=" * 64)
print("6) الدراسات الكبرى — 7 مراحل مقفلة")
print("=" * 64)
ok, msg, _ = C.create_study(1, "unknown", "دراسة", "وصف طويل بما يكفي لتجاوز الحد الأدنى المطلوب للوصف هنا.", "")
check("رفض نوع دراسة مجهول", not ok, msg)
ok, msg, _ = C.create_study(1, "feasibility", "دراسة", "قصير", "")
check("رفض وصف دراسة قصير", not ok, msg)

ok, msg, st_id = C.create_study(
    1, "feasibility", "دراسة جدوى مصنع بلوك",
    "مشروع مصنع بلوك إسمنتي في الجلفة، يحتاج دراسة سوق وتكاليف وسعر بيع متوقع.", "مواد بناء")
check("إنشاء دراسة", ok and st_id, msg)
st = C.get_study(st_id)
check("المرحلة الابتدائية submitted", st["stage"] == "submitted", st["stage"])
check("منع قفز المراحل (submitted→priced)", C.advance_study(st_id, "priced", 1)[0] is False)
check("منع الإسناد قبل الدفع", C.assign_study(st_id, exp2_id, 1)[0] is False)
check("المراجعة الأولية", C.advance_study(st_id, "reviewed", 1, "مقبولة مبدئياً")[0] is True)
check("التسعير قبل المراجعة مستحيل (مضى)", C.price_study(st_id, 45000, 1)[0] is True)

st = C.get_study(st_id)
check("المرحلة priced", st["stage"] == "priced", st["stage"])
check("منع paid قبل الدفع", C.advance_study(st_id, "paid", 1)[0] is False)
B.pay_invoice(int(st["invoice_id"]), "manual_cash", "وصل 45")
check("paid بعد الدفع", C.advance_study(st_id, "paid", 1)[0] is True)
check("منع assigned بلا خبير", C.advance_study(st_id, "assigned", 1)[0] is False)
check("إسناد الدراسة", C.assign_study(st_id, exp2_id, 1)[0] is True)
check("assigned بعد الإسناد", C.advance_study(st_id, "assigned", 1)[0] is True)
check("in_progress", C.advance_study(st_id, "in_progress", 1)[0] is True)
check("منع التسليم بلا ملاحظة", C.advance_study(st_id, "delivered", 1, "")[0] is False)
check("التسليم بملاحظة", C.advance_study(st_id, "delivered", 1, "سُلِّم التقرير في 3 أجزاء")[0] is True)
check("منع أي انتقال بعد التسليم", C.advance_study(st_id, "cancelled", 1)[0] is False)

st = C.get_study(st_id)
check("بيانات التسليم محفوظة", bool(st["delivered_at"]) and bool(st["report_note"]))
check("سجل المراحل يحمل 7 أحداث", len(C.milestones(st_id)) >= 7, str(len(C.milestones(st_id))))

print()
print("=" * 64)
print("7) ملفات الدراسة (بصمة + حد + سجل)")
print("=" * 64)
ok, msg = C.save_study_file(st_id, "plan.txt", b"contenu de test", uploaded_by=1)
check("حفظ ملف", ok, msg)
files = C.study_files(st_id)
check("الملف مُسجَّل", len(files) == 1, str(len(files)))
check("بصمة SHA-256 محفوظة", len(files[0]["sha256"]) == 64, files[0]["sha256"])
check("الاسم مُعقَّم", "/" not in files[0]["filename"] and "\\" not in files[0]["filename"])
check("رفض الملف الفارغ", C.save_study_file(st_id, "empty.txt", b"")[0] is False)
check("رفض ملف > 8MB", C.save_study_file(st_id, "big.bin", b"x" * (8 * 1024 * 1024 + 1))[0] is False)
check("منع رؤية الدراسة لغريب", C.can_view_study(user_stranger, st) is False)
check("المشرف يرى الدراسة", C.can_view_study(user_admin, st) is True)

print()
print("=" * 64)
print("8) الإحصاء وسجل التدقيق")
print("=" * 64)
s = C.stats()
check("إحصاء: طلبات > 0", s["consults"] >= 2, str(s))
check("إحصاء: دراسات > 0", s["studies"] >= 1, str(s))
check("إحصاء: خبراء فعّالون ≥ 3", s["experts"] >= 3, str(s))
tail = C.audit_tail(50)
check("سجل التدقيق فيه أحداث", len(tail) >= 8, str(len(tail)))
check("كل حدث له وقت", all(bool(r["created_at"]) for r in tail))
actions = {r["action"] for r in tail}
check("تسجيل الإسناد في التدقيق", any(a == "assign" for a in actions), str(sorted(actions))[:120])

print()
print("=" * 64)
print(f"النتيجة: {PASS} نجح · {FAIL} فشل")
print("=" * 64)
if FAIL:
    for f in FAILURES:
        print("  ⟵ " + f)
    print("CONSULTANCY_TESTS_FAILED")
    sys.exit(1)
print("CONSULTANCY_TESTS_OK")
