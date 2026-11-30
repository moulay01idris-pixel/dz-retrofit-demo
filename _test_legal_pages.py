# -*- coding: utf-8 -*-
# _test_legal_pages.py — اختبار P0: الوثائق القانونية + قبول الشروط
# التشغيل: python _test_legal_pages.py
import os
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

# قاعدة مصادقة مؤقتة — لا نلمس قاعدة المستخدم الحقيقية
_TMP = os.path.join(tempfile.gettempdir(), "dz_test_legal_pages.db")
if os.path.exists(_TMP):
    os.remove(_TMP)
os.environ["DZ_AUTH_DB"] = _TMP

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


print("=" * 62)
print("1) محتوى الوثائق (4 وثائق)")
print("=" * 62)
import legal_content_dz as LC

check("أربع وثائق", len(LC.DOCS) == 4, str(list(LC.DOCS)))
for key, doc in LC.DOCS.items():
    check(f"{key}: عنوان", bool(doc["title"]))
    check(f"{key}: عدد أقسام ≥ 5", len(doc["sections"]) >= 5, str(len(doc["sections"])))
    check(f"{key}: كل قسم له عنوان ونص",
          all(s["title"].strip() and len(s["body"].strip()) > 30 for s in doc["sections"]))

check("رقم النسخة بصيغة تاريخ", len(LC.TERMS_VERSION) == 10 and LC.TERMS_VERSION[4] == "-", LC.TERMS_VERSION)
check("تاريخ التحديث مذكور", bool(LC.TERMS_UPDATED_ON))
check("تحذير المسودة موجود", "مراجعة محامٍ" in LC.DRAFT_BANNER)
check("لا عبارة TODO/placeholder", "TODO" not in LC.all_text() and "lorem" not in LC.all_text().lower())

print()
print("=" * 62)
print("2) الصدق القانوني (كاشف B5 على كل النصوص)")
print("=" * 62)
import legal_truth_dz as LT

hits = LT.risky_claims(LC.all_text())
check("لا ادعاء رسمي/شهادة/شراكة في أي وثيقة", not hits, str([(h["phrase"], h["rule"]) for h in hits[:4]]))
check("ينفي صفة مكتب محاماة", "مكتب محاماة" in LC.all_text())
check("ينفي الارتباط بـINAPI", "INAPI" in LC.all_text() and "غير" in LC.all_text())
check("البحث = صفحات عامة", "صفحات بحث عامة" in LC.all_text())
check("المساعد: ليست استشارة", "استشارة قانونية" in LC.all_text())

print()
print("=" * 62)
print("3) الخصوصية: إفصاح صريح عن الواقع الفعلي")
print("=" * 62)
priv = LC.DOCS["privacy"]
ptext = " ".join(s["body"] for s in priv["sections"])
check("يذكر القانون 18-07", "18-07" in ptext)
check("يذكر التعديل 25-11", "25-11" in ptext)
check("يفصح عن رمز الجلسة في الرابط ?s=", "?s=" in ptext)
check("يفصح عن المزوّدين الخارجيين", "Hugging Face" in ptext and "OpenRouter" in ptext)
check("يقول لا نبيع البيانات", "لا نبيع" in ptext)
check("يفصح أن التصريح ANPDP لم يُنجَز", "ANPDP" in ptext and "لم يُنجَز" in ptext)
check("لا يدّعي تشفير القرص", "لا نفعل" in ptext and "تشفير القرص" in ptext)

print()
print("=" * 62)
print("4) بنود غير متحقَّقة معلَّنة (لا تُخفى)")
print("=" * 62)
tags = LC.pending_tags()
check("3 بنود معلَّمة على الأقل", len(tags) >= 3, str(tags))
full = LC.all_text()
check("الاسترجاع معلَّم", "الاسترجاع" in full and LC.PENDING_TAG in full)
check("TVA معلَّمة", "TVA" in full)
check("المراجع = 10 متحقَّقة", len(LC.legal_refs()) == 10, str(len(LC.legal_refs())))
check("بنود التحقق = 4", len(LC.pending_verification()) == 4, str(len(LC.pending_verification())))

print()
print("=" * 62)
print("5) قاعدة قبول الشروط (SQLite مؤقت)")
print("=" * 62)
import auth_dz
import terms_acceptance_dz as TA

TA.init_terms_table()
ok, msg, user = auth_dz.create_user("p0test@example.com", "Str0ng!Pass2026", "مستخدم اختبار", "", "inventor")
check("إنشاء مستخدم اختباري", ok and user is not None, msg)
uid = int(user["id"]) if user else 0

check("قبل القبول: مطلوب", TA.requires_acceptance(uid) is True)
check("قبل القبول: لا سجل", TA.latest_acceptance(uid) is None)

check("تسجيل القبول ينجح", TA.record_acceptance(uid, source="test") is True)
check("بعد القبول: غير مطلوب", TA.requires_acceptance(uid) is False)
last = TA.latest_acceptance(uid) or {}
check("النسخة محفوظة", last.get("terms_version") == LC.TERMS_VERSION, str(last))
check("التاريخ محفوظ", bool(str(last.get("accepted_at", ""))[:10]), str(last))
check("المصدر محفوظ", last.get("source") == "test", str(last))

TA.record_acceptance(uid, source="again")
check("التسجيل المكرّر لا يضاعف", len(TA.history(uid)) == 1, str(TA.history(uid)))

check("نسخة جديدة ⇒ قبول مطلوب", TA.requires_acceptance(uid, version="2099-01-01") is True)
TA.record_acceptance(uid, source="bump", version="2099-01-01")
check("قبول النسخة الجديدة يُسجَّل", TA.requires_acceptance(uid, version="2099-01-01") is False)

st = TA.stats()
check("الإحصاء يحتسب الحالي", st["current"] >= 1, str(st))

# fail-open: قاعدة معطّلة لا تحبس المستخدم
_orig = auth_dz.get_conn


def _boom():
    raise RuntimeError("db down")


auth_dz.get_conn = _boom
try:
    check("خلل القاعدة: لا يحبس المستخدم (fail-open)", TA.requires_acceptance(uid) is False)
    check("خلل القاعدة: التسجيل يُرجع False بلا انهيار", TA.record_acceptance(uid) is False)
finally:
    auth_dz.get_conn = _orig

print()
print("=" * 62)
print("6) الربط الفعلي بالتطبيق")
print("=" * 62)


def read(fname):
    path = os.path.join(BASE, fname)
    return open(path, encoding="utf-8").read() if os.path.exists(path) else ""


app = read("app_main.py")
check("app_main: بوابة القبول", "render_terms_gate(USER)" in app)
check("app_main: تبويب الوثائق", "⚖️ الوثائق القانونية" in app)
check("app_main: رابط مباشر ?v=legal", '"legal"' in app)
check("app_main: تذييل قانوني", "legal_footer_note()" in app)

ua = read("ui_auth.py")
check("ui_auth: يسجّل القبول عند التسجيل", "record_acceptance" in ua)
check("ui_auth: مربّع الموافقة يحمل رقم النسخة", "_TERMS_VERSION" in ua)
check("ui_auth: تبويب شروط قبل الدخول", "⚖️ الشروط والخصوصية" in ua)

for fname in ("legal_content_dz.py", "terms_acceptance_dz.py", "ui_legal_pages.py", "app_main.py", "ui_auth.py"):
    txt = read(fname)
    check(f"{fname}: بلا ادعاءات كاذبة", not LT.risky_claims(txt),
          str([h["phrase"] for h in LT.risky_claims(txt)[:3]]))

print()
print("=" * 62)
print(f"النتيجة: {PASS} نجح · {FAIL} فشل")
print("=" * 62)
if FAIL:
    for f in FAILURES:
        print("  ⟵ " + f)
    print("LEGAL_PAGES_TESTS_FAILED")
    sys.exit(1)
print("LEGAL_PAGES_TESTS_OK")
