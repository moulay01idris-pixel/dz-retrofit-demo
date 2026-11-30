# -*- coding: utf-8 -*-
# agent_files_dz.py — DZ-RetroFit v25.26 — ملفات الوكيل (رفع داخل خانة الرسائل + ملفات دائمة)
# الهدف: قراءة ملفات نصية/مستندات بأمان (md · txt · pdf · docx · json · csv) وتحويلها
#        إلى نص يُضاف إلى تعليمات النموذج. كل شيء محلي: لا رفع لأي خدمة سحابية.
# الحدود صريحة: حجم الملف، طول النص، وإجمالي ما يُرسل في الرد الواحد.
from __future__ import annotations

import io
import re
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = Path(__file__).resolve().parent
PROFILE_DIR = BASE_DIR / "agent_profile"

# ── الحدود (كلها صريحة ومقروءة في الواجهة) ──
MAX_FILE_BYTES = 8 * 1024 * 1024      # 8 م.ب للملف الواحد
MAX_FILE_CHARS = 40_000               # أقصى ما يُقرأ من ملف واحد
MAX_TOTAL_CHARS = 45_000              # أقصى ما يُرسل من ملفات الوكيل الدائمة
MAX_ATTACH_CHARS = 30_000             # أقصى ما يُرسل من مرفقات رسالة واحدة

TEXT_EXT = {
    "md", "markdown", "txt", "text", "json", "csv", "tsv", "log", "py",
    "yaml", "yml", "ini", "cfg", "conf", "html", "htm", "xml", "sql",
    "js", "css", "bat", "ps1", "sh", "toml",
}
DOC_EXT = {"pdf", "docx"}
ALLOWED_EXT = TEXT_EXT | DOC_EXT
PROFILE_EXT = {"md", "markdown", "txt"}

_SAFE_NAME = re.compile(r"[^0-9A-Za-z\u0600-\u06FF._ ()\-]+")


# ══════════════════════════════════════════════════════════════════
# 1) قراءة الملفات
# ══════════════════════════════════════════════════════════════════
def _decode(raw: bytes) -> str:
    """فكّ ترميز آمن: UTF-8 أولاً ثم ترميزات عربية/غربية شائعة."""
    for enc in ("utf-8-sig", "utf-8", "cp1256", "cp1252", "latin-1"):
        try:
            return raw.decode(enc)
        except (UnicodeDecodeError, LookupError):
            continue
    return raw.decode("utf-8", errors="replace")


def _raw_bytes(source: Any) -> bytes:
    if isinstance(source, (bytes, bytearray)):
        return bytes(source)
    if isinstance(source, (str, Path)):
        p = Path(source)
        size = p.stat().st_size
        if size > MAX_FILE_BYTES:
            raise ValueError(f"حجم الملف {size / 1048576:.1f} م.ب يتجاوز الحد "
                             f"{MAX_FILE_BYTES / 1048576:.0f} م.ب")
        return p.read_bytes()
    getter = getattr(source, "getvalue", None)
    if callable(getter):
        return getter()
    raise TypeError("مصدر غير مدعوم: مرّر ملف Streamlit أو مساراً أو bytes")


def _name_of(source: Any, name: Optional[str]) -> str:
    if name:
        return Path(str(name)).name
    if isinstance(source, (str, Path)):
        return Path(source).name
    return Path(str(getattr(source, "name", "ملف"))).name


def read_pdf(raw: bytes) -> str:
    """PDF ← نصّ. pypdfium2 أولاً (رخصة متساهلة)، ثم pymupdf كاحتياط."""
    try:
        import pypdfium2 as pdfium

        pdf = pdfium.PdfDocument(raw)
        parts: List[str] = []
        for i in range(len(pdf)):
            page = pdf[i]
            textpage = page.get_textpage()
            parts.append(textpage.get_text_range())
            textpage.close()
            page.close()
        pdf.close()
        text = "\n".join(p for p in parts if p).strip()
        if text:
            return text
    except Exception:
        pass
    try:
        import pymupdf

        with pymupdf.open(stream=raw, filetype="pdf") as doc:
            return "\n".join(page.get_text() for page in doc).strip()
    except Exception:
        return ""


def read_docx(raw: bytes) -> str:
    try:
        import docx

        doc = docx.Document(io.BytesIO(raw))
        parts = [p.text.strip() for p in doc.paragraphs if p.text.strip()]
        for table in doc.tables:
            for row in table.rows:
                cells = [c.text.strip() for c in row.cells]
                if any(cells):
                    parts.append(" | ".join(cells))
        return "\n".join(parts).strip()
    except Exception:
        return ""


def extract(source: Any, name: Optional[str] = None) -> Dict[str, Any]:
    """يقرأ ملفاً واحداً ويُعيد قاموساً موحّداً.

    المفاتيح: ok · name · ext · chars · text · note
    لا يرفع استثناء على ملف تالف — يُعيد ok=False مع سبب عربي واضح.
    """
    fname = _name_of(source, name)
    ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else ""
    out: Dict[str, Any] = {"ok": False, "name": fname, "ext": ext,
                           "chars": 0, "text": "", "note": ""}

    if ext not in ALLOWED_EXT:
        out["note"] = f"«{fname}»: امتداد غير مدعوم (.{ext or 'بلا امتداد'})"
        return out
    try:
        raw = _raw_bytes(source)
    except Exception as exc:
        out["note"] = f"«{fname}»: تعذّر قراءة الملف ({exc})"
        return out
    if len(raw) > MAX_FILE_BYTES:
        out["note"] = (f"«{fname}»: {len(raw) / 1048576:.1f} م.ب يتجاوز الحد "
                       f"{MAX_FILE_BYTES / 1048576:.0f} م.ب")
        return out

    if ext in TEXT_EXT:
        text = _decode(raw)
    elif ext == "pdf":
        text = read_pdf(raw)
        if not text:
            out["note"] = f"«{fname}»: PDF بلا نصّ قابل للاستخراج (غالباً صورة ممسوحة)"
            return out
    else:  # docx
        text = read_docx(raw)
        if not text:
            out["note"] = f"«{fname}»: تعذّر استخراج نصّ من word"
            return out

    text = text.replace("\x00", "").replace("\r\n", "\n").replace("\r", "\n").strip()
    if not text:
        out["note"] = f"«{fname}»: الملف فارغ"
        return out

    truncated = len(text) > MAX_FILE_CHARS
    if truncated:
        text = text[:MAX_FILE_CHARS]

    out.update(ok=True, text=text, chars=len(text),
               note=(f"«{fname}»: قُصَّ عند {MAX_FILE_CHARS:,} حرف" if truncated else ""))
    return out


# ══════════════════════════════════════════════════════════════════
# 2) توصيل النص بالنموذج
# ══════════════════════════════════════════════════════════════════
def build_attachment_block(items: List[Dict[str, Any]],
                           budget: int = MAX_ATTACH_CHARS) -> Tuple[str, List[str]]:
    """يبني كتلة «مرفقات الرسالة» مع سقف إجمالي. يُعيد (نص، ملاحظات)."""
    parts: List[str] = []
    notes: List[str] = []
    used = 0
    for item in items:
        if not item.get("ok"):
            if item.get("note"):
                notes.append(item["note"])
            continue
        room = budget - used
        if room <= 200:
            notes.append(f"«{item['name']}» لم يُرسل: تجاوز سقف المرفقات في الرسالة الواحدة")
            continue
        text = item["text"]
        if len(text) > room:
            text = text[:room]
            notes.append(f"«{item['name']}» قُصَّ عند سقف الرسالة ({budget:,} حرف إجمالاً)")
        parts.append(f"### ملف مرفق: {item['name']}\n{text}")
        used += len(text)
    return "\n\n".join(parts), notes


def build_system_prompt(base: str, profile_text: str) -> str:
    """تعليمات النظام = الدور الأساسي + ملفات الوكيل الدائمة (إن وُجدت)."""
    if not profile_text.strip():
        return base
    return (base.rstrip() +
            "\n\n=== ملفات الوكيل الرسمية (مرجع ملزم — اعتمدها حرفياً) ===\n"
            "هذه الملفات حدّدها صاحب المشروع: شخصيته وقاعدة معرفة المنصة وقواعد تشغيلها.\n"
            "التزم بها، ولا تخترع ما ليس فيها، وصرّح بحدود معرفتك عند نقص المعلومة.\n\n"
            + profile_text.strip())


def default_prompt(names: List[str]) -> str:
    if not names:
        return ""
    return ("📎 أرفقت لك ملفاً/ملفات: " + "، ".join(names) +
            ". اقرأها كلها واعتمدها، ثم لخّص في نقاط ما فهمته عن شخصيتي والقواعد التي "
            "ستلتزم بها، وانتظر سؤالي.")


# ══════════════════════════════════════════════════════════════════
# 3) الملفات الدائمة (agent_profile/)
# ══════════════════════════════════════════════════════════════════
def _profile_sort_key(name: str) -> Tuple[int, str]:
    low = name.lower()
    if "personality" in low or "شخصي" in low:
        return (0, low)
    if "knowledge" in low or "معرف" in low:
        return (1, low)
    if "system" in low or "نظام" in low or "agent" in low:
        return (2, low)
    return (3, low)


def _safe_filename(name: str) -> str:
    clean = _SAFE_NAME.sub("_", Path(str(name)).name).strip(" .")
    if not clean:
        clean = "ملف"
    if "." not in clean:
        clean += ".md"
    return clean[:120]


def save_profile(source: Any, name: Optional[str] = None) -> Tuple[bool, str]:
    """يحفظ ملفاً في ملفات الوكيل الدائمة. الاسم يُنقّى (لا مسارات ولا ..)."""
    fname = _name_of(source, name)
    ext = fname.rsplit(".", 1)[-1].lower() if "." in fname else ""
    if ext not in PROFILE_EXT:
        return False, f"«{fname}»: الملفات الدائمة تقبل md / txt فقط"
    item = extract(source, fname)
    if not item["ok"]:
        return False, item["note"] or f"تعذّر حفظ «{fname}»"
    try:
        PROFILE_DIR.mkdir(parents=True, exist_ok=True)
        target = PROFILE_DIR / _safe_filename(fname)
        tmp = target.with_suffix(target.suffix + ".tmp")
        tmp.write_text(item["text"], encoding="utf-8", newline="\n")
        tmp.replace(target)
    except Exception as exc:
        return False, f"تعذّر حفظ «{fname}»: {exc}"
    tail = f" — {item['note']}" if item["note"] else ""
    return True, f"✅ حُفظ «{target.name}» ({item['chars']:,} حرف){tail}"


def list_profile() -> List[Dict[str, Any]]:
    if not PROFILE_DIR.is_dir():
        return []
    rows: List[Dict[str, Any]] = []
    for p in PROFILE_DIR.iterdir():
        if not p.is_file() or p.suffix.lower().lstrip(".") not in PROFILE_EXT:
            continue
        try:
            text = p.read_text(encoding="utf-8", errors="replace")
            stat = p.stat()
        except Exception:
            continue
        rows.append({"name": p.name, "chars": len(text.strip()),
                     "size": stat.st_size,
                     "modified": datetime.fromtimestamp(stat.st_mtime).strftime("%Y-%m-%d %H:%M")})
    rows.sort(key=lambda r: _profile_sort_key(r["name"]))
    return rows


def delete_profile(name: str) -> Tuple[bool, str]:
    target = PROFILE_DIR / _safe_filename(name)
    try:
        if target.is_file():
            target.unlink()
            return True, f"🗑️ حُذف «{target.name}»"
        return False, "الملف غير موجود"
    except Exception as exc:
        return False, f"تعذّر الحذف: {exc}"


def load_profile(budget: int = MAX_TOTAL_CHARS) -> Tuple[str, List[str]]:
    """يجمع الملفات الدائمة بترتيب ثابت (شخصية ← معرفة ← نظام) مع سقف إجمالي."""
    rows = list_profile()
    parts: List[str] = []
    notes: List[str] = []
    used = 0
    for row in rows:
        if used >= budget:
            notes.append(f"«{row['name']}» لم يُرسل: تجاوز سقف ملفات الوكيل ({budget:,} حرف)")
            continue
        try:
            text = (PROFILE_DIR / row["name"]).read_text(encoding="utf-8", errors="replace").strip()
        except Exception as exc:
            notes.append(f"«{row['name']}»: تعذّرت القراءة ({exc})")
            continue
        if not text:
            continue
        room = budget - used
        if len(text) > room:
            text = text[:room]
            notes.append(f"«{row['name']}» قُصَّ عند سقف ملفات الوكيل ({budget:,} حرف)")
        parts.append(f"--- بداية «{row['name']}» ---\n{text}\n--- نهاية «{row['name']}» ---")
        used += len(text)
    return "\n\n".join(parts), notes


def profile_summary() -> str:
    rows = list_profile()
    if not rows:
        return "لا ملفات دائمة"
    return f"{len(rows)} ملفاً · {sum(r['chars'] for r in rows):,} حرف"
