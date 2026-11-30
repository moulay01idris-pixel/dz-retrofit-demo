# -*- coding: utf-8 -*-
# _test_study_pdf.py — التحقق من ملخّص تسليم الدراسة (PDF عربي حقيقي)
import os
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)

_TMP = tempfile.gettempdir()
for var, name in (("DZ_CONSULTANCY_DB", "dz_test_spdf_consult.db"),
                  ("DZ_BILLING_DB", "dz_test_spdf_billing.db")):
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


import billing_dz as B
import dz_consultancy_dz as C
import pdf_arabic_dz as ar
import study_pdf_dz as SP

B.init_billing_db()
B.seed_plans()
C.init_db()

print("=" * 64)
print("1) دراسة مُسلَّمة كاملة (نفس مسار الواجهة)")
print("=" * 64)
ok, msg, sid = C.create_study(
    1, "feasibility", "دراسة جدوى مصنع بلوك",
    "مشروع مصنع بلوك إسمنتي في الجلفة يحتاج دراسة سوق وتكاليف وسعر بيع متوقع.", "مواد بناء")
check("إنشاء الدراسة", ok, msg)
C.advance_study(sid, "reviewed", 3, "مراجعة أولية")
C.price_study(sid, 45000, 3)
st = C.get_study(sid)
B.pay_invoice(int(st["invoice_id"]), "manual_cash", "وصل 90")
C.advance_study(sid, "paid", 3, "دفع مؤكد")
ok_e, msg_e, _ = C.add_expert(3, "خبير الدراسات", "economy", "اقتصاد وتمويل", 2500, 3)
check("إضافة خبير", ok_e, msg_e)
C.assign_study(sid, 1, 3)
C.advance_study(sid, "assigned", 3, "إسناد")
C.advance_study(sid, "in_progress", 3, "بدء")
C.save_study_file(sid, "market.xlsx", b"PK\x03\x04test", 1)
ok_d, msg_d = C.advance_study(sid, "delivered", 3, "سُلِّم التقرير النهائي بثلاثة أجزاء وملف تلخيص.")
check("التسليم", ok_d, msg_d)

study = C.get_study(sid)
print()
print("=" * 64)
print("2) توليد الـPDF")
print("=" * 64)
print("  دعم العربية:", ar.status_line())
blob = SP.delivery_report(
    study, C.milestones(sid), C.study_files(sid),
    client_name="#1", expert_name="خبير الدراسات", invoice_label="DZ-TEST — مدفوعة")
check("PDF غير فارغ", bool(blob) and len(blob) > 5000, str(len(blob or b"")))
check("يبدأ بـ%PDF", (blob or b"")[:4] == b"%PDF", str((blob or b"")[:8]))
check("ينتهي بـ%%EOF", b"%%EOF" in (blob or b"")[-2048:])

try:
    from pypdf import PdfReader
except Exception:  # pragma: no cover
    try:
        from PyPDF2 import PdfReader  # type: ignore
    except Exception:
        PdfReader = None  # type: ignore

if PdfReader is not None:
    import unicodedata

    path = os.path.join(_TMP, "dz_test_study_delivery.pdf")
    with open(path, "wb") as fh:
        fh.write(blob)
    reader = PdfReader(path)
    raw = "\n".join((p.extract_text() or "") for p in reader.pages)

    # الرسم يتم بـ«صور الحروف» (presentation forms)، والنص المستخرج يبقى منطقياً.
    # الفحص: NFKC + حذف التشكيل + إزالة المسافات (لتجاوز فواصل الأسطر).
    def logical_squash(text: str) -> str:
        norm = unicodedata.normalize("NFKC", text)
        norm = "".join(ch for ch in norm if not unicodedata.combining(ch))
        return "".join(ch for ch in norm if ch.isalpha() or ch.isdigit())

    squashed = logical_squash(raw)
    check("صفحة واحدة على الأقل", len(reader.pages) >= 1, str(len(reader.pages)))
    check("عنوان المستند في النص",
          all(w in squashed for w in ("ملخص", "تسليم", "دراسة", "مشروع")), squashed[:80])
    check("بدون علامات استفهام (عربية سليمة)", "?" not in raw, raw[:60])
    check("اسم الخبير ظاهر", "الدراسات" in squashed and "خبير" in squashed, squashed[:80])
    check("ملاحظة التسليم ظاهرة", "ثلاثة" in squashed and "أجزاء" in squashed)
    check("الملف المرفق مذكور", "market.xlsx" in raw)
else:  # pragma: no cover
    print("  ⚠️ لا مكتبة قراءة PDF — تُخطّى فحوص النص")

print()
print("=" * 64)
print(f"النتيجة: {PASS} نجح · {FAIL} فشل")
print("=" * 64)
if FAIL:
    for f in FAILURES:
        print("  ⟵ " + f)
    print("STUDY_PDF_TESTS_FAILED")
    sys.exit(1)
print("STUDY_PDF_TESTS_OK")
