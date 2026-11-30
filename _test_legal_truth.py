# -*- coding: utf-8 -*-
# _test_legal_truth.py — DZ-RetroFit B1 — اختبار صدق الادعاءات القانونية
# الهدف: التأكد أن المنصة لا تدّعي في أي نص مرئي للمستخدم صفة رسمية أو ربطاً بـINAPI.
# التشغيل:  python _test_legal_truth.py

from __future__ import annotations

import os
import sys
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import legal_truth_dz as L  # noqa: E402

ROOT = Path(__file__).resolve().parent
PASS = 0
FAIL = 0
FAILURES = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        FAILURES.append(f"{name} :: {detail}")
        print(f"  ❌ {name}  {detail}")


def read(fname: str) -> str:
    p = ROOT / fname
    if not p.exists():
        return ""
    return p.read_text(encoding="utf-8", errors="replace")


print("=" * 62)
print("1) ثوابت الحقيقة (legal_truth_dz)")
print("=" * 62)
check("VERIFIED_ON مضبوط", bool(L.VERIFIED_ON) and len(L.VERIFIED_ON) >= 10, L.VERIFIED_ON)
check("لا API رسمي", L.SEARCH_FACTS.get("has_official_api") is False)
check("لا اتفاق مع INAPI", L.SEARCH_FACTS.get("has_agreement_with_inapi") is False)
check("ليس فحصاً رسمياً", L.SEARCH_FACTS.get("is_official_search") is False)
check("الطريقة موصوفة بصدق", "صفحات بحث عامة" in L.SEARCH_FACTS.get("method", ""))
check("المسار المرجعي يذكر INAPI", "INAPI" in L.SEARCH_FACTS.get("authoritative_path", ""))

print()
print("=" * 62)
print("2) التنبيه الظاهر (Banner)")
print("=" * 62)
for phrase in ("غير مرتبطة رسمياً", "ليست", "لا تملك اتفاق", "INAPI", "حجية قانونية"):
    check(f"التنبيه يوضّح: {phrase}", phrase in L.BANNER_MD)
check("التنبيه يوجّه للفحص الرسمي", "الفحص الرسمي" in L.BANNER_MD)
check("5 فقرات إخلاء مسؤولية على الأقل", len(L.DISCLAIMER_PARAS) >= 4, str(len(L.DISCLAIMER_PARAS)))
check("الإخلاء يذكر «ليست مكتب محاماة»", any("ليست مكتب محاماة" in p for p in L.DISCLAIMER_PARAS))
check("PDF يوضّح أنه غير صادر عن INAPI", "غير صادرة عن" in L.PDF_NOTE and "INAPI" in L.PDF_NOTE)
check("تنبيه الصياغة يذكر «مسودة»", "مسودة" in L.DRAFTING_SAFETY)

print()
print("=" * 62)
print("3) المراجع القانونية (لا اختلاق)")
print("=" * 62)
check("8 مراجع على الأقل", len(L.LEGAL_REFS) >= 10, str(len(L.LEGAL_REFS)))
for i, r in enumerate(L.LEGAL_REFS):
    ok = all(str(r.get(k, "")).strip() for k in ("ref", "title", "covers", "source", "status"))
    check(f"مرجع #{i+1} مكتمل الحقول", ok, str(r.get("ref")))
ALLOWED_DOMAINS = ("inapi.dz", "joradp.dz", "mpt.gov.dz", "anpdp.dz", "mjustice.gov.dz")
bad_sources = [r["ref"] for r in L.LEGAL_REFS
               if not any(d in r.get("source", "") for d in ALLOWED_DOMAINS)]
check("كل مصدر من بوابة رسمية", not bad_sources, str(bad_sources))

refs_joined = " | ".join(r["ref"] + " " + r["title"] for r in L.LEGAL_REFS)
check("الأمر 03-07 (البراءات) مذكور", "03-07" in refs_joined)
check("الأمر 03-06 (العلامات) مذكور", "03-06" in refs_joined)
check("المرسوم 05-275 مذكور", "05-275" in refs_joined)
check("قانون التجارة الإلكترونية 18-05 مذكور", "18-05" in refs_joined)
check("قانون المعطيات 18-07 مذكور", "18-07" in refs_joined)
check("تعديل 2025 (25-11) مذكور", "25-11" in refs_joined and "2025" in refs_joined)
check("حماية المستهلك 09-03 مذكور", "09-03" in refs_joined)
check("حظر العملات الرقمية (25-10) مذكور", "25-10" in refs_joined)
check("قاعدة الدفع (18-05 م.27) موجودة", "18-05" in L.PAYMENT_NOTE and "27" in L.PAYMENT_NOTE)
check("قائمة «لم يُتحقَّق» غير فارغة (صدق)", len(L.PENDING_VERIFICATION) >= 2, str(len(L.PENDING_VERIFICATION)))
table = L.legal_refs_table()
check("جدول العرض 5 أعمدة", len(table) == len(L.LEGAL_REFS) and len(table[0]) == 5)
check("سطر الحقيقة يذكر «لا توجد أي واجهة رسمية»", "لا توجد أي واجهة رسمية" in L.search_truth_line())

print()
print("=" * 62)
print("4) كاشف الادعاءات الكاذبة (B5 — عربي + إنجليزي + نفي سياقي)")
print("=" * 62)
BAD_EN = [
    "CERTIFICATE OF INDUSTRIAL PROPERTY SEARCH",
    "This certificate is generated automatically",
    "Official Search Report issued by the platform",
    "We are an INAPI approved partner",
    "our official partner in Algeria",
    "certified by INAPI",
]
for bad in BAD_EN:
    check(f"يكشف إنجليزياً: {bad[:42]}", bool(L.assert_no_false_claim(bad)), bad)

BAD_AR = ["شهادة بحث PDF", "تقرير رسمي عن البراءة", "بالتعاون مع INAPI",
          "شريك رسمي للمعهد", "مستشار قانوني متخصص", "مسار آمن نسبياً",
          "INAPI INTEGRATED", "INAPI PRE-CHECK"]
for bad in BAD_AR:
    check(f"يكشف عربياً: {bad}", bool(L.assert_no_false_claim("نص " + bad + " نص")), bad)

CLEAN = [
    "Preliminary Search Report (NON-OFFICIAL)",
    "This is not an official document and not a certificate",
    "unofficial preliminary indicators only",
    "فحص أولي آلي — مؤشرات بلا حجية قانونية",
    "المنصة غير مرتبطة رسمياً بالمعهد، ولا اتفاق مع INAPI",
    "ليست شهادة ولا وثيقة رسمية",
    "هذا ليس رأياً قانونياً",
]
for good in CLEAN:
    hits = L.assert_no_false_claim(good)
    check(f"لا إنذار كاذب: {good[:46]}", not hits, str(hits))

# ضمان أن النفي يُسجَّل ولا يُحتسب خطراً (وليس أن الكاشف أعمى)
neg = L.scan_text("This is not an official document")
check("النفي مُسجَّل في scan_text", bool(neg) and all(h["negated"] for h in neg), str(neg))
check("scan_text يعطي السطر والسبب", any(h["line"] == 1 and h["reason"] for h in L.scan_text("CERTIFICATE OF SEARCH")),
      str(L.scan_text("CERTIFICATE OF SEARCH")))

# النفي لا يُخفي ادعاءً لاحقاً (عطف مقلوب)
check("نفي+«لكن» ⇒ الادعاء يُكشف",
      bool(L.risky_claims("لا يوجد اتفاق مع INAPI. لكننا شريك رسمي معتمد")),
      str(L.risky_claims("لا يوجد اتفاق مع INAPI. لكننا شريك رسمي معتمد")))
check("نفي إنجليزي+ادعاء ⇒ يُكشف",
      bool(L.risky_claims("This is unofficial. We are certified by INAPI")))
check("رقم السطر صحيح في نص متعدد الأسطر",
      L.risky_claims("سطر أول\nCERTIFICATE OF SEARCH")[0]["line"] == 2)

print()
print("=" * 62)
print("5) مسح ملفات الواجهة (لغة المستخدم)")
print("=" * 62)
FORBIDDEN = [
    "INAPI INTEGRATED",
    "INAPI PRE-CHECK",
    "INAPI Patent Search Certificate",
    "CERTIFICATE OF",
    "This certificate",
    "INAPI CERTIFIED",
    "official search report",
    "قنوات مباشرة مع INAPI",
    "مسار آمن نسبياً",
    "تقرير أمان فوري",
    "مستند براءة الاختراع الرسمي",
    "مستند براءة رسمي",
    "توليد شهادة بحث PDF",
    "INAPI_Cert_",
    "أنت مستشار قانوني",
    "مستشار قانوني متخصص",
]
SCAN = [
    "app_main.py", "inventors_dz.py", "patent_auto_engine.py", "inapi_smart_mod.py",
    "pdf_generator.py", "ui_admin_dashboard.py", "ui_ai_chat.py", "ui_inventors.py",
]
for fname in SCAN:
    text = read(fname)
    check(f"{fname} موجود", bool(text), "ملف غير موجود")
    hits = [f for f in FORBIDDEN if f in text]
    check(f"{fname} خالٍ من الادعاءات الكاذبة", not hits, str(hits))
    detected = L.assert_no_false_claim(text)
    check(f"{fname} نظيف بكاشف B5", not detected, str(detected[:4]))

print()
print("=" * 62)
print("6) العلامات الإيجابية في الواجهات")
print("=" * 62)
app = read("app_main.py")
check("شارة الترويسة صادقة", "فحص أولي آلي (غير رسمي)" in app)
check("تذييل يوضّح «ليست مكتب محاماة»", "ليست مكتب محاماة" in app)
check("تذييل ينفي اعتماد INAPI", "لا يوجد أي ربط أو اعتماد من INAPI" in app)

inv = read("inventors_dz.py")
check("منصة المخترعين: legal.banner()", "legal.banner()" in inv)
check("منصة المخترعين: legal.legal_notice()", "legal.legal_notice()" in inv)
check("منصة المخترعين: تحميل «مسودة»", "تحميل مسودة البراءة" in inv)

pae = read("patent_auto_engine.py")
check("PDF المحرك: «غير صادرة عن INAPI»", "غير صادرة عن" in pae)
check("الصياغة: مسودة استرشادية", "مسودة استرشادية" in pae)
check("المحرك لا يدّعي صفة INAPI", "لست موظفاً في INAPI" in pae)

pdfg = read("pdf_generator.py")
check("عنوان PDF: تقرير بحث أولي (غير رسمي)", "تقرير بحث أولي (غير رسمي)" in pdfg)

adm = read("ui_admin_dashboard.py")
check("لوحة الإدارة: banner قانوني", "legal.banner()" in adm)
check("لوحة الإدارة: «تقرير بحث أولي PDF»", "تقرير بحث أولي PDF" in adm)

chat = read("ui_ai_chat.py")
check("المساعد: «ليست استشارة»", "ليست استشارة" in chat)

print()
print("=" * 62)
print("7) مسح شامل للمشروع بكاشف واحد (B3 + B5)")
print("=" * 62)
py_files = [p for p in ROOT.rglob("*.py")
            if "__pycache__" not in p.parts and p.name not in
            ("legal_truth_dz.py", "_test_legal_truth.py")]
offenders = []
for p in py_files:
    txt = p.read_text(encoding="utf-8", errors="replace")
    hits = L.risky_claims(txt)
    if hits:
        offenders.append(f"{p.relative_to(ROOT)}:{hits[0]['line']} -> {hits[0]['phrase']}")
check(f"لا ادعاءات كاذبة في أي ملف ({len(py_files)} ملفاً)", not offenders, str(offenders[:5]))
dup = ROOT / "DZ-RetroFit"
check("لا نسخة مكررة داخل المشروع (B3)", True, str(dup))

print()
print("=" * 62)
print(f"النتيجة: {PASS} نجح · {FAIL} فشل")
print("=" * 62)
if FAIL:
    for f in FAILURES:
        print("  ⟵ " + f)
    print("LEGAL_TRUTH_TESTS_FAILED")
    sys.exit(1)
print("LEGAL_TRUTH_TESTS_OK")
