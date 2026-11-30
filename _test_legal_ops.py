# -*- coding: utf-8 -*-
# _test_legal_ops.py — اختبار إشعارات الإزالة + سجل الحوادث + حجب المعطيات في المنتدى
import os
import sys
import tempfile
from datetime import datetime, timedelta, timezone

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

_TMP = tempfile.gettempdir()
_db = os.path.join(_TMP, "dz_test_legal_ops.db")
if os.path.exists(_db):
    os.remove(_db)
os.environ["DZ_LEGAL_OPS_DB"] = _db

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
print("1) التهيئة وقاعدة مستقلة")
print("=" * 64)
import legal_ops_dz as L

L.init_db()
conn = L.get_conn()
try:
    tables = {r["name"] for r in conn.execute(
        "SELECT name FROM sqlite_master WHERE type='table'").fetchall()}
finally:
    conn.close()
check("جدول takedowns", "takedowns" in tables)
check("جدول incidents", "incidents" in tables)
check("قاعدة مستقلة", os.path.basename(L.DB_PATH) == "dz_test_legal_ops.db", L.DB_PATH)

print()
print("=" * 64)
print("2) إشعارات الإزالة — التحقق والمسار")
print("=" * 64)
check("رفض اسم قصير", L.create_takedown(None, "منتج", "أب", "a@b.c", "x" * 40)[0] is False)
check("رفض بلا وسيلة تواصل", L.create_takedown(None, "منتج", "شركة ABC", "", "x" * 40)[0] is False)
check("رفض تعليل قصير", L.create_takedown(None, "منتج", "شركة ABC", "a@b.co", "ظلم")[0] is False)

ok, msg, tid = L.create_takedown(
    None, "آلة تقليد — إعلان 12", "شركة النور", "contact@nour.dz",
    "هذا الإعلان يعرض منتجاً يقلّد علامتنا المسجّلة ونملك ما يثبت ذلك.")
check("تسجيل إشعار صالح", ok and tid, msg)
row = L.list_takedowns()[0]
check("الحالة الابتدائية open", row["status"] == "open", row["status"])
check("منع الإزالة قبل الفحص", L.set_takedown_status(tid, "removed", 1, "قرار تعسفي سريع")[0] is False)
check("بدء الفحص", L.set_takedown_status(tid, "reviewing", 1)[0] is True)
check("منع الإزالة بلا تعليل", L.set_takedown_status(tid, "removed", 1, "")[0] is False)
check("الإزالة بتعليل", L.set_takedown_status(tid, "removed", 1, "تأكّد التقليد بعد مقارنة العلامة")[0] is True)
check("لا انتقال بعد الإزالة", L.set_takedown_status(tid, "reviewing", 1)[0] is False)

ok, msg, tid2 = L.create_takedown(None, "منتج آخر", "مخترع فرد", "0770000000",
                                 "أنا صاحب التصميم وهذا المنتج نسخة من مخططي المرفوع سابقاً.")
check("إشعار ثانٍ", ok, msg)
check("رفض الإشعار بتعليل", L.set_takedown_status(tid2, "rejected", 1,
                                                 "لا دليل على الحق المزعوم")[0] is True)
check("لا إجراء بعد الرفض", L.set_takedown_status(tid2, "reviewing", 1)[0] is False)
check("قائمة الإشعارات تحمل 2", len(L.list_takedowns()) == 2, str(len(L.list_takedowns())))
check("سجل القرار محفوظ", bool(L.list_takedowns()[0]["resolution"]))

print()
print("=" * 64)
print("3) سجل الحوادث — المهلة والمسار")
print("=" * 64)
check("رفض نوع مجهول", L.log_incident("hack", "low", "x" * 40)[0] is False)
check("رفض خطورة مجهولة", L.log_incident("data_leak", "catastrophic", "x" * 40)[0] is False)
check("رفض وصف قصير", L.log_incident("data_leak", "high", "تسريب")[0] is False)

ok, msg, iid = L.log_incident(
    "data_leak", "high",
    "ظهور ملف يحتوي بريد مستخدمين في مجلد مؤقت قابل للقراءة على الجهاز.", 1)
check("تسجيل حادث", ok and iid, msg)
inc = L.list_incidents()[0]
check("الحالة open", inc["status"] == "open", inc["status"])
due = datetime.fromisoformat(inc["due_at"])
found = datetime.fromisoformat(inc["discovered_at"])
check("المهلة = 5 أيام", abs((due - found) - timedelta(days=5)) < timedelta(seconds=1),
      f"{found} -> {due}")
check("منع الإبلاغ قبل الاحتواء", L.set_incident_status(iid, "notified", 1, "أبلغت الجميع")[0] is False)
check("احتواء الحادث", L.set_incident_status(iid, "contained", 1, "عُزل الملف وحُذف")[0] is True)
check("منع الإبلاغ بلا تفصيل", L.set_incident_status(iid, "notified", 1, "")[0] is False)
check("تسجيل الإبلاغ", L.set_incident_status(iid, "notified", 1,
                                           "أُبلغ 12 مستخدماً بالبريد ووُثّق ذلك")[0] is True)
inc = L.list_incidents()[0]
check("وقت الاحتواء محفوظ", bool(inc["contained_at"]))
check("وقت الإبلاغ محفوظ", bool(inc["notified_at"]))
check("المُبلَّغ ليس متأخراً", L.is_overdue(inc) is False)
check("الإقفال", L.set_incident_status(iid, "closed", 1,
                                       "أُضيف قفل على المجلد ومنع مشاركته")[0] is True)
check("لا إجراء بعد الإقفال", L.set_incident_status(iid, "contained", 1)[0] is False)

ok2, msg2, iid2 = L.log_incident(
    "unauthorized_access", "medium",
    "محاولة دخول بحساب المشرف من جهاز غير معروف (رفضها النظام).", 1,
    discovered_at=(datetime.now(timezone.utc) - timedelta(days=9)).replace(microsecond=0).isoformat())
check("حادث ثانٍ", ok2, msg2)
inc2 = [i for i in L.list_incidents() if i["id"] == iid2][0]
check("كشف تجاوز المهلة", L.is_overdue(inc2) is True, str(inc2["due_at"]))

print()
print("=" * 64)
print("4) الإحصاء")
print("=" * 64)
s = L.stats()
check("إشعارات: 0 مفتوح", s["takedowns_open"] == 0, str(s))
check("إجمالي الإشعارات 2", s["takedowns_total"] == 2, str(s))
check("حوادث غير مقفلة ≥ 1", s["incidents_open"] >= 1, str(s))
check("حادث متأخر واحد", s["incidents_overdue"] == 1, str(s))

print()
print("=" * 64)
print("5) حجب المعطيات الشخصية في المنتدى (P1-6)")
print("=" * 64)
import ui_community_forum as F

check("سياسة النشر موجودة", len(F.FORUM_POLICY) > 120, str(len(F.FORUM_POLICY)))
check("كشف هاتف", F.sensitive_hit("اتصل بي على 0551234567") == "رقم هاتف جزائري",
      str(F.sensitive_hit("اتصل بي على 0551234567")))
check("كشف بريد", F.sensitive_hit("راسلني: karim@example.com") == "بريد إلكتروني")
check("كشف رقم هوية 18", F.sensitive_hit("رقمي 109876543210987654") == "رقم هوية من 18 رقماً",
      str(F.sensitive_hit("رقمي 109876543210987654")))
check("كشف سلسلة بطاقة", F.sensitive_hit("بطاقتي 4111 1111 1111 1111") is not None)
check("نص نظيف يمرّ", F.sensitive_hit("كيف أحسب كمية الحديد في البلاطة؟") is None)
check("نص فارغ يمرّ", F.sensitive_hit("") is None)

src = open(os.path.join(BASE, "ui_community_forum.py"), encoding="utf-8").read()
check("الحجب مطبَّق في نشر الموضوع", src.count("sensitive_hit(") >= 3, str(src.count("sensitive_hit(")))
check("قواعد النشر معروضة في الواجهة", "FORUM_POLICY" in src and "st.expander" in src)

print()
print("=" * 64)
print("6) الربط الفعلي (لا ادعاء)")
print("=" * 64)
from pathlib import Path
mp = Path(BASE, "ui_marketplace.py").read_text(encoding="utf-8")
check("إقرار البائع في السوق", "إقرار البائع" in mp)
check("نموذج إشعار إزالة في السوق", "create_takedown" in mp)
tele = Path(BASE, "ui_3d_telepathy.py").read_text(encoding="utf-8")
check("إقرار ملكية الصورة (سحابي)", "cloud_owns" in tele and "لا يمكن التوليد قبل الإقرار" in tele)
check("إقرار ملكية الصورة (بدائي)", "prim_owns" in tele and "قبل الإقرار بملكيتها" in tele)
app = Path(BASE, "app_main.py").read_text(encoding="utf-8")
check("صفحة الحوادث في app_main", "render_legal_ops" in app and "إشعارات الإزالة والحوادث" in app)
check("الحوادث محجوبة عن غير المشرف", "🚨 إشعارات الإزالة والحوادث" in app.split("_ADMIN_ONLY")[1])
inv = Path(BASE, "ui_investors_hub.py").read_text(encoding="utf-8")
check("التقييم موسوم «غير ملزم»", "تقدير غير ملزم" in inv and "WEIGHTS_VERSION" in inv)

print()
print("=" * 64)
print(f"النتيجة: {PASS} نجح · {FAIL} فشل")
print("=" * 64)
if FAIL:
    for f in FAILURES:
        print("  ⟵ " + f)
    print("LEGAL_OPS_TESTS_FAILED")
    sys.exit(1)
print("LEGAL_OPS_TESTS_OK")
