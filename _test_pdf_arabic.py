# -*- coding: utf-8 -*-
# _test_pdf_arabic.py — اختبار B4: هل العربية تظهر فعلاً في PDF بدل «؟»
# التشغيل: python _test_pdf_arabic.py
import io
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

PASS = 0
FAIL = 0


def check(name, cond, detail=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name}  {detail}")


def ar_chars(text):
    return [c for c in text if "\u0600" <= c <= "\u06FF" or "\uFB50" <= c <= "\uFDFF" or "\uFE70" <= c <= "\uFEFF"]


print("=" * 62)
print("1) الكشف عن العربية")
print("=" * 62)
import pdf_arabic_dz as ar

check("«براءة اختراع» = عربية", ar.has_arabic("براءة اختراع"))
check("«DZ-RetroFit» ليست عربية", not ar.has_arabic("DZ-RetroFit 2026"))
check("النص الفارغ ليس عربية", not ar.has_arabic("") and not ar.has_arabic(None))

print()
print("=" * 62)
print("2) الخط والمكتبات")
print("=" * 62)
font = ar.find_font()
check("خط TrueType عربي موجود", bool(font) and os.path.isfile(font), str(font))
reshaper, bidi, hb = ar.deps_ok()
check("arabic_reshaper مثبّت", reshaper)
check("python-bidi مثبّت", bidi)
check("uharfbuzz مثبّت", hb)
check("الدعم العربي جاهز", ar.shaping_ready())
print("     التشخيص:", ar.status_line())

print()
print("=" * 62)
print("3) إعادة التشكيل والاتجاه")
print("=" * 62)
src = "براءة اختراع"
shaped = ar.shape(src)
check("النص تغيّر بعد التشكيل", shaped != src)
forms = [c for c in shaped if 0xFE70 <= ord(c) <= 0xFEFF]
check("يحتوي صوراً متصلة (U+FE70–FEFF)", len(forms) > 0, f"count={len(forms)}")
lat = ar.prepare("DZ-RetroFit v25.16")
check("اللاتيني لا يتغيّر", lat == "DZ-RetroFit v25.16", lat)

mixed = ar.shape("الاستعلام: مضخة مائية 2026")
check("المزيج عربي+رقم لا يضيع", ar.has_arabic(mixed) and "2026" in mixed)

print()
print("=" * 62)
print("4) توليد PDF فعلي")
print("=" * 62)
import pdf_generator as pg

results = {
    "similar_found": 2,
    "results_count": 7,
    "risk_level": "عالي — يوجد تشابه",
    "search_date": "2026-10-23",
    "modifications": [
        {"title": "تغيير آلية الضخ", "compliance_score": 85},
        {"title": "إضافة صمام ثانوي", "compliance_score": 72},
    ],
    "recommendation": "يُنصح بتعديل آلية الضخ وإضافة عنصر تمييز تقني قبل الإيداع.",
}
data = pg.generate_preliminary_search_report("مضخة مائية ذاتية التشغيل", results, order_id=12)

check("أعاد bytes", isinstance(data, bytes), type(data).__name__)
check("ليس رسالة خطأ", not data.startswith(b"ERROR"), data[:60])
check("يبدأ بـ%PDF", data.startswith(b"%PDF"), data[:8])
check("الحجم معقول (> 3KB)", len(data) > 3000, str(len(data)))
check("الخط العربي مُضمَّن", b"/FontFile2" in data or b"DZArabic" in data)

path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "_proof_b4_arabic.pdf")
with open(path, "wb") as fh:
    fh.write(data)
check("حُفظ ملف PDF للفحص", os.path.isfile(path) and os.path.getsize(path) > 3000, path)

print()
print("=" * 62)
print("5) استخراج النص من الـPDF (هل بقيت العربية؟)")
print("=" * 62)
text = ""
try:
    from PyPDF2 import PdfReader
    reader = PdfReader(io.BytesIO(data))
    text = "\n".join((p.extract_text() or "") for p in reader.pages)
except Exception as exc:
    check("قراءة PDF بـPyPDF2", False, repr(exc))

found = ar_chars(text)
check("لا يوجد «؟» مكان العربية", text.count("?") == 0, f"question_marks={text.count('?')}")
check("نص عربي مستخرج (> 40 حرفاً)", len(found) > 40, f"count={len(found)}")
check("عنوان التقرير موجود", "Preliminary Search Report" in text or "DZ-RetroFit" in text)

print()
print("=" * 62)
print("6) التراجع الآمن عند غياب الدعم (بلا انهيار)")
print("=" * 62)
_orig_find, _orig_register = ar.find_font, ar.register
ar.find_font = lambda bold=False: None          # محاكاة جهاز بلا خط عربي
ar.register = lambda pdf, bold_path=None: None
try:
    fallback = pg.generate_preliminary_search_report("مضخة", {"similar_found": 0}, None)
    check("يولّد PDF بلا عربي بلا انهيار", isinstance(fallback, bytes) and fallback.startswith(b"%PDF"))
    try:
        from PyPDF2 import PdfReader
        fb_text = "\n".join((p.extract_text() or "") for p in PdfReader(io.BytesIO(fallback)).pages)
        check("سطر التوضيح يظهر في وضع التراجع", "Arabic text is shown" in fb_text, fb_text[-160:])
    except Exception as exc:
        check("قراءة PDF التراجع", False, repr(exc))
finally:
    ar.find_font, ar.register = _orig_find, _orig_register

print()
print("=" * 62)
print("7) التوافق الخلفي (B-2): الاسم القديم ما زال يعمل")
print("=" * 62)
import warnings

check("الاسم الجديد موجود", hasattr(pg, "generate_preliminary_search_report"))
check("الاسم القديم موجود", hasattr(pg, "generate_patent_search_certificate"))
with warnings.catch_warnings(record=True) as caught:
    warnings.simplefilter("always")
    legacy = pg.generate_patent_search_certificate("مضخة", {"similar_found": 1}, order_id=3)
    dep = [w for w in caught if issubclass(w.category, DeprecationWarning)]
check("الاسم القديم يُصدر تحذير Deprecation", bool(dep))
same_new = pg.generate_preliminary_search_report("مضخة", {"similar_found": 1}, order_id=3)
check("الاسم القديم ينتج PDF صالحاً", isinstance(legacy, bytes) and legacy.startswith(b"%PDF"))


def _strip_timestamps(blob: bytes) -> bytes:
    """يحذف طوابع الوقت والمعرّفات التي يكتبها FPDF تلقائياً.

    `_test_pdf_arabic` قارن سابقاً البايتات مباشرة، وكان يفشل عشوائياً كلما تغيّرت
    الثانية بين النداءين. الفروق الفعلية محصورة في:
      • `/CreationDate (D:...)` — طابع وقت
      • `/ID [<hex> <hex>]` في الـtrailer — معرّف ملف مشتق من الوقت
    المقارنة المنطقية الصحيحة: نفس المدخلات ⇒ نفس المحتوى، بعد تجاهل هذين الحقلين.
    """
    import re as _re
    out = _re.sub(rb"/(CreationDate|ModDate)\s*\([^)]*\)", b"/DATE ()", blob)
    out = _re.sub(rb"/ID\s*\[[^\]]*\]", b"/ID []", out)
    return out


_same_content = _strip_timestamps(legacy) == _strip_timestamps(same_new)
check("النتيجتان متطابقتان بنفس المدخلات (بعد تجاهل طابع الوقت)", _same_content,
      f"{len(legacy)} vs {len(same_new)}")

print()
print("=" * 62)
print(f"النتيجة: {PASS} نجح · {FAIL} فشل")
print("PDF_ARABIC_TESTS_OK" if FAIL == 0 else "PDF_ARABIC_TESTS_FAILED")
print("=" * 62)
sys.exit(0 if FAIL == 0 else 1)
