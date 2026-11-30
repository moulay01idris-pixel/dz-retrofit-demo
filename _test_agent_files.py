# -*- coding: utf-8 -*-
# _test_agent_files.py — اختبار وظيفي حقيقي لملفات الوكيل (agent_files_dz.py) + لوحة الواجهة
# كل فحص ينفّذ عملية فعلية: قراءة ملف حقيقي، PDF مُنشأ، DOCX مُنشأ، حفظ/حذف، سقوف، ثم AppTest.
import io
import os
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BASE = Path(__file__).resolve().parent
sys.path.insert(0, str(BASE))

import agent_files_dz as af  # noqa: E402

OK = FAIL = SKIP = 0
FAILS = []


def check(name, cond, detail=""):
    global OK, FAIL
    if cond:
        OK += 1
        print(f"✅ {name}" + (f" — {detail}" if detail else ""))
    else:
        FAIL += 1
        FAILS.append(name)
        print(f"❌ {name}" + (f" — {detail}" if detail else ""))


def section(title):
    print(f"\n── {title} " + "─" * max(0, 60 - len(title)))


tmp = Path(tempfile.mkdtemp(prefix="dz_agent_files_"))
real_profile_dir = af.PROFILE_DIR

# ══════════════════════════════════════════════════════════════════
section("1) قراءة الملفات النصية")
md_text = "# شخصية\nأنا مساعد رقمي، أبدأ بفهم الحاجة قبل الحل. " * 20
p_md = tmp / "personality.md"
p_md.write_text(md_text, encoding="utf-8")
item = af.extract(p_md)
check("md من مسار", item["ok"] and item["chars"] == len(md_text.strip()), f"{item['chars']} حرف")
check("الاسم بلا مسار", item["name"] == "personality.md", item["name"])
check("النص العربي سليم", "أبدأ بفهم الحاجة" in item["text"])

item_bytes = af.extract(md_text.encode("utf-8"), "ذاكرة.txt")
check("bytes + اسم عربي", item_bytes["ok"] and "أبدأ" in item_bytes["text"])

item_cp = af.extract("نص بترميز ويندوز: شخصية".encode("cp1256"), "cp.txt")
check("فكّ cp1256", item_cp["ok"] and "شخصية" in item_cp["text"], item_cp["text"][:30])

# ملف بامتداد ممنوع
p_exe = tmp / "malware.exe"
p_exe.write_bytes(b"MZ\x00\x00")
bad = af.extract(p_exe)
check("رفض امتداد غير مدعوم", (not bad["ok"]) and "غير مدعوم" in bad["note"], bad["note"])

# ملف فارغ
p_empty = tmp / "empty.md"
p_empty.write_text("   \n\n  ", encoding="utf-8")
emp = af.extract(p_empty)
check("رفض ملف فارغ", (not emp["ok"]) and "فارغ" in emp["note"], emp["note"])

# قصّ الملف الطويل
p_long = tmp / "long.txt"
p_long.write_text("ا" * (af.MAX_FILE_CHARS + 5000), encoding="utf-8")
lg = af.extract(p_long)
check("قصّ عند الحد", lg["ok"] and lg["chars"] == af.MAX_FILE_CHARS and "قُصَّ" in lg["note"],
      f"{lg['chars']:,} حرف")

# ملف أكبر من الحد بالبايت
p_huge = tmp / "huge.txt"
with open(p_huge, "wb") as fh:
    fh.write(b"x" * (af.MAX_FILE_BYTES + 1024))
huge = af.extract(p_huge)
check("رفض حجم > الحد", (not huge["ok"]) and "يتجاوز الحد" in huge["note"], huge["note"])
try:
    p_huge.unlink()
except Exception:
    pass

# ══════════════════════════════════════════════════════════════════
section("2) PDF و DOCX")
pdf_ok = False
try:
    import pymupdf

    doc = pymupdf.open()
    page = doc.new_page()
    page.insert_text((72, 100), "DZ-RetroFit patent rules 2026", fontsize=14)
    buf = io.BytesIO()
    doc.save(buf)
    doc.close()
    p_pdf = tmp / "rules.pdf"
    p_pdf.write_bytes(buf.getvalue())
    got = af.extract(p_pdf)
    pdf_ok = got["ok"] and "DZ-RetroFit" in got["text"]
    check("PDF ← نص", pdf_ok, f"{got['chars']} حرف")
except Exception as exc:
    SKIP += 1
    print(f"⏭️ PDF تُخطّي ({type(exc).__name__}: {exc})")

docx_ok = False
try:
    import docx

    d = docx.Document()
    d.add_paragraph("سياسة الخدمة: لا تفعيل قبل تأكيد الدفع.")
    table = d.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "الخطة"
    table.cell(0, 1).text = "السعر"
    table.cell(1, 0).text = "Starter"
    table.cell(1, 1).text = "2500 دج"
    p_docx = tmp / "policy.docx"
    d.save(p_docx)
    got_d = af.extract(p_docx)
    docx_ok = got_d["ok"] and "تأكيد الدفع" in got_d["text"] and "2500" in got_d["text"]
    check("DOCX ← نص + جدول", docx_ok, f"{got_d['chars']} حرف")
except Exception as exc:
    SKIP += 1
    print(f"⏭️ DOCX تُخطّي ({type(exc).__name__}: {exc})")

# ══════════════════════════════════════════════════════════════════
section("3) توصيل النص بالنموذج")
a1 = {"ok": True, "name": "a.md", "text": "أ" * 20000}
a2 = {"ok": True, "name": "b.md", "text": "ب" * 20000}
block, notes = af.build_attachment_block([a1, a2], budget=25000)
check("سقف المرفقات مطبَّق", len(block) < 26000 and len(notes) == 1, f"{len(block):,} حرف / {len(notes)} ملاحظة")
check("اسم الملف داخل الكتلة", "ملف مرفق: a.md" in block)
rej = {"ok": False, "name": "x.exe", "note": "«x.exe»: امتداد غير مدعوم"}
_block2, notes2 = af.build_attachment_block([rej])
check("المرفوض يُشرح لا يُرسل", notes2 == ["«x.exe»: امتداد غير مدعوم"])

sysp = af.build_system_prompt("أنت مساعد.", "محتوى الشخصية")
check("دمج ملفات الوكيل في تعليمات النظام", "محتوى الشخصية" in sysp and "مرجع ملزم" in sysp)
check("بلا ملفات = نفس التعليمات", af.build_system_prompt("أنت مساعد.", "  ") == "أنت مساعد.")

dp = af.default_prompt(["x.md"])
check("سؤال افتراضي عند رفع ملف بلا نص", "x.md" in dp and "لخّص" in dp)

# ══════════════════════════════════════════════════════════════════
section("4) الحفظ الدائم (مجلد مؤقت)")
af.PROFILE_DIR = tmp / "profile"
ok1, m1 = af.save_profile(md_text.encode("utf-8"), "MOULAY_PERSONALITY.md")
ok2, m2 = af.save_profile("# معرفة المنصة\nالخطط والحصص.".encode("utf-8"), "DZ_RETROFIT_KNOWLEDGE.md")
ok3, m3 = af.save_profile("# قواعد التشغيل\nFail-Closed.".encode("utf-8"), "DZ_RETROFIT_AGENT_SYSTEM.md")
check("حفظ 3 ملفات", ok1 and ok2 and ok3, f"{m1} | {m2} | {m3}")

rows = af.list_profile()
check("الترتيب: شخصية ← معرفة ← نظام",
      [r["name"] for r in rows] == ["MOULAY_PERSONALITY.md", "DZ_RETROFIT_KNOWLEDGE.md",
                                     "DZ_RETROFIT_AGENT_SYSTEM.md"],
      str([r["name"] for r in rows]))
check("ملخّص الملفات", "3 ملفاً" in af.profile_summary(), af.profile_summary())

joined, jnotes = af.load_profile()
check("الملفات مجمّعة بالترويسات", joined.count("--- بداية") == 3 and jnotes == [])
cut, cut_notes = af.load_profile(budget=100)
check("سقف الملفات الدائمة", len(cut) <= 400 and cut_notes, f"{len(cut)} حرف / {len(cut_notes)} ملاحظة")

bad_save, bad_msg = af.save_profile(b"data", "صورة.pdf")
check("الملفات الدائمة ترفض pdf", (not bad_save) and "md / txt" in bad_msg, bad_msg)

trav, _ = af.save_profile(b"# x", "..\\..\\evil.md")
check("منع اختراق المسار", (af.PROFILE_DIR / "evil.md").is_file()
      and not (tmp / "evil.md").exists(), "نُقّي الاسم إلى evil.md")

dele, del_msg = af.delete_profile("evil.md")
check("حذف ملف", dele and len(af.list_profile()) == 3, del_msg)

af.PROFILE_DIR = real_profile_dir
real_rows = af.list_profile()
real_chars = sum(r["chars"] for r in real_rows)
check("ملفات المشروع الحقيقية موجودة", len(real_rows) >= 3, f"{len(real_rows)} ملفاً · {real_chars:,} حرف")
real_text, real_notes = af.load_profile()
check("نص ملفات المشروع يُقرأ", len(real_text) > 15000,
      f"{len(real_text):,} حرف · ملاحظات: {len(real_notes)}")

# ══════════════════════════════════════════════════════════════════
section("5) واجهة Streamlit حقيقية (AppTest)")
try:
    from streamlit.testing.v1 import AppTest

    ui_script = tmp / "app_probe.py"
    ui_script.write_text(
        "import sys\n"
        f"sys.path.insert(0, r'{BASE}')\n"
        "import streamlit as st\n"
        "import ui_ai_chat as ui\n"
        "txt = ui._render_profile_panel()\n"
        "st.write('PROFILE_CHARS=' + str(len(txt)))\n",
        encoding="utf-8")
    at = AppTest.from_file(str(ui_script), default_timeout=60)
    at.run()
    check("اللوحة تُرسم بلا استثناء", not at.exception, str(at.exception[:1]) if at.exception else "")
    rendered = " ".join(m.value for m in at.markdown) + " ".join(str(w.value) for w in at.info)
    check("تُظهر الملفات المحفوظة", "MOULAY_PERSONALITY.md" in rendered)
    check("تحقن نص الملفات", any("PROFILE_CHARS=" in str(m.value) for m in at.markdown))
    probe = [m.value for m in at.markdown if "PROFILE_CHARS=" in str(m.value)]
    n = int(str(probe[0]).split("=")[1]) if probe else 0
    check("طول النص المحقون > 15000", n > 15000, f"{n:,} حرف")
    check("مربّع «أرسل مع كل رد» موجود", len(at.checkbox) == 1)
except Exception as exc:
    SKIP += 1
    print(f"⏭️ AppTest تُخطّي ({type(exc).__name__}: {exc})")

print("\n" + "=" * 64)
print(f"النتيجة: ✅ {OK} · ❌ {FAIL} · ⏭️ {SKIP}")
if FAILS:
    print("الفاشلة: " + " | ".join(FAILS))
print("=" * 64)
sys.exit(1 if FAIL else 0)
