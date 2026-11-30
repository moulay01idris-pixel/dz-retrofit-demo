# -*- coding: utf-8 -*-
# legal_truth_dz.py — DZ-RetroFit v25.16 — B1: تصحيح ادعاء INAPI + الإشعار القانوني
#
# الغرض: منع أي ادعاء كاذب بأن المنصة «مرتبطة رسمياً بـINAPI» أو أنها تصدر «شهادة رسمية».
# الحقيقة: ما تفعله المنصة هو **قراءة صفحات بحث عامة** على الويب (inapi.org، Google Patents،
# WIPO، بحث ويب عام) واستخلاص مؤشرات أولية — لا أكثر.
#
# ⚠️ المصادر القانونية أدناه تحقّقت من البوابات الرسمية بتاريخ `VERIFIED_ON`
#    (inapi.dz/legal · joradp.dz · mpt.gov.dz · anpdp.dz).
#    هذا **ليس رأياً قانونياً** ولا يُغني عن محامٍ جزائري معتمد.
#
# ⚠️ لا تُضِف أي قانون/مادة إلى هذه القائمة قبل التحقق من نصّه في الجريدة الرسمية.

from __future__ import annotations

from typing import Any, Dict, List

VERIFIED_ON = "2026-10-23"

# ─────────────────────────── ما تفعله المنصة فعلاً ───────────────────────────
SEARCH_FACTS: Dict[str, Any] = {
    "has_official_api": False,
    "has_agreement_with_inapi": False,
    "is_official_search": False,
    "method": "قراءة صفحات بحث عامة على الويب (inapi.org · Google Patents · WIPO · بحث ويب)",
    "output_meaning": "مؤشرات أولية للأسبقية — ليست نتيجة فحص رسمي ولا حجة قانونية",
    "authoritative_path": "الفحص الرسمي لدى INAPI + مراجعة محامي ملكية صناعية معتمد",
}

# ─────────────────────────── نصوص الواجهة (صياغة آمنة) ───────────────────────────

BADGE_TEXT = "🔎 فحص أولي آلي — غير رسمي"

BANNER_TITLE = "نتائج هذا الفحص مؤشرات أولية — وليست فحصاً رسمياً"

BANNER_MD = (
    "### ⚖️ تنبيه قانوني قبل قراءة النتائج\n"
    "المنصة **غير مرتبطة رسمياً** بالمعهد الوطني الجزائري للملكية الصناعية (INAPI)، "
    "ولا تملك اتفاقاً ولا واجهة برمجية (API) معه. ما يحدث هنا: **قراءة صفحات بحث عامة** "
    "على الويب (inapi.org · Google Patents · WIPO · بحث ويب) واستخلاص تشابهات أولية.\n\n"
    "- ✅ النتائج **مؤشرات** تساعدك على تحسين ملفك قبل الإيداع.\n"
    "- ❌ النتائج **ليست** فحصاً رسمياً، ولا تحمل أي حجية قانونية، ولا تُثبت الجدة.\n"
    "- 📌 الفحص الرسمي وحده يُجرى لدى **INAPI**، والقرار النهائي لمحامي ملكية صناعية معتمد."
)

DISCLAIMER_PARAS: List[str] = [
    "DZ-RetroFit منصة تقنية للدعم الهندسي والتوثيق. وهي **ليست مكتب محاماة**، ولا تُقدّم "
    "استشارة قانونية بالمعنى المهني، ولا تنشئ أي علاقة محامٍ–موكّل.",
    "التقارير والوثائق المولَّدة آلياً (بحث الأسبقية، صياغة البراءة، التقييم) **مسودات استرشادية** "
    "تحتاج مراجعة محامٍ جزائري معتمد قبل أي إيداع رسمي.",
    "الذكاء الاصطناعي المستخدم قد يخطئ أو يختلق تفاصيل. لا تُودِع أي وثيقة قبل التحقق اليدوي "
    "من كل بند فيها.",
    "الملكية الصناعية في الجزائر مسؤولية المخترع وحده؛ المنصة لا تتحمل أي ضرر ناتج عن "
    "الاعتماد على مخرجات آلية.",
]

PDF_NOTE = (
    "وثيقة استرشادية مُعدّة آلياً بواسطة DZ-RetroFit — غير صادرة عن المعهد الوطني الجزائري "
    "للملكية الصناعية (INAPI) ولا معتمدة منه. تخضع للمراجعة القانونية النهائية قبل الإيداع الرسمي."
)

DRAFTING_SAFETY = (
    "⚠️ مسودة آلية فقط: النص التالي ليس طلب براءة نظامياً، ولا يُودَع كما هو. "
    "يلزم محامي ملكية صناعية لصياغة الادعاءات ومراجعتها قبل الإيداع لدى INAPI."
)

# ─────────────────────────── الإطار القانوني (مُتحقَّق) ───────────────────────────
# كل بند هنا مقروء من مصدر رسمي. المصدر في `source`.
LEGAL_REFS: List[Dict[str, str]] = [
    {
        "ref": "الأمر رقم 03-07 المؤرخ 19 يوليو 2003",
        "title": "المتعلق ببراءات الاختراع",
        "covers": "البراءات · مدة الحماية 20 سنة · المادة 15: كلمة «شهادة» محجوزة لوثيقة تصدرها INAPI",
        "source": "inapi.dz/legal · joradp.dz",
        "status": "ساري — لم يُلغَ",
    },
    {
        "ref": "الأمر رقم 03-06 المؤرخ 19 يوليو 2003",
        "title": "المتعلق بالعلامات التجارية",
        "covers": "العلامات · البحث في الأسبقية",
        "source": "inapi.dz/legal",
        "status": "ساري",
    },
    {
        "ref": "الأمر رقم 03-08 المؤرخ 19 يوليو 2003",
        "title": "المتعلق بحماية تصاميم الدوائر المتكاملة",
        "covers": "الدوائر المتكاملة",
        "source": "inapi.dz/legal",
        "status": "ساري",
    },
    {
        "ref": "الأمر رقم 66-86 المؤرخ 28 أبريل 1966",
        "title": "المتعلق بالرسوم والنماذج الصناعية",
        "covers": "التصاميم الصناعية (لا يزال معمولاً به وفق موقع INAPI)",
        "source": "inapi.dz/legal",
        "status": "ساري وفق الموقع الرسمي",
    },
    {
        "ref": "المرسوم التنفيذي رقم 05-275 المؤرخ 2 أغسطس 2005",
        "title": "المحدد لكيفيات إيداع براءات الاختراع وتسليمها",
        "covers": "إجراءات الإيداع عملياً",
        "source": "inapi.dz/legal",
        "status": "ساري",
    },
    {
        "ref": "القانون رقم 18-05 المؤرخ 10 مايو 2018",
        "title": "المحدد للقواعد العامة للتجارة الإلكترونية",
        "covers": "البيع عبر الإنترنت · م.8 (السجل التجاري والاستضافة) · م.27 (الدفع عبر البنوك المرخّصة وبريد الجزائر) · م.30 (إشهار إلكتروني غير مضلّل)",
        "source": "joradp.dz · mpt.gov.dz",
        "status": "ساري (توجد مراجعة قيد الإعداد)",
    },
    {
        "ref": "القانون رقم 09-03 المؤرخ 25 فبراير 2009",
        "title": "المتعلق بحماية المستهلك وقمع الغش",
        "covers": "م.68 و69: يُعدّ خداعاً الادعاء الكاذب في «النتائج المتوقعة» أو «الصلاحية للاستعمال» — يشمل الإشهار المضلّل",
        "source": "joradp.dz (ج.ر. 15/2009)",
        "status": "ساري",
    },
    {
        "ref": "القانون رقم 18-07 المؤرخ 10 يونيو 2018",
        "title": "المتعلق بحماية الأشخاص الطبيعيين في معالجة المعطيات ذات الطابع الشخصي",
        "covers": "المعطيات الشخصية · التصريح لدى السلطة · نقل المعطيات للخارج",
        "source": "joradp.dz · droit.mjustice.gov.dz · anpdp.dz",
        "status": "ساري — عُدِّل بالقانون 25-11",
    },
    {
        "ref": "القانون رقم 25-11 المؤرخ 24 يوليو 2025",
        "title": "المعدّل والمتمّم للقانون 18-07 (حماية المعطيات الشخصية)",
        "covers": "تحديث نظام حماية المعطيات · صلاحيات السلطة الوطنية (ANPDP)",
        "source": "anpdp.dz · joradp.dz",
        "status": "ساري — أحدث تعديل",
    },
    {
        "ref": "القانون رقم 25-10 لسنة 2025 (ج.ر. 48/2025)",
        "title": "المعدّل للقانون 05-01 المتعلق بتنظيم النقد والقرض",
        "covers": "المادة 6 مكرر: حظر الأصول الافتراضية والعملات الرقمية — أي دفع بالكريبتو ممنوع",
        "source": "joradp.dz (ج.ر. 48/2025)",
        "status": "ساري",
    },
]

# قاعدة الدفع المسموح بها قانوناً (18-05 م.27) — لا تُخالف عند إضافة أي بوابة دفع
PAYMENT_NOTE = (
    "الدفع الإلكتروني في الجزائر محصور قانوناً في منصات البنوك المرخّصة وبريد الجزائر "
    "(المادة 27 من القانون 18-05)، والعملات الرقمية ممنوعة (المادة 6 مكرر من 05-01 كما عُدّلت بـ25-10). "
    "لذلك نموذج المنصة = فاتورة + تحويل/نقد + تأكيد المشرف، ولا تُضاف بوابة أجنبية (Stripe/PayPal)."
)

# بنود تحتاج تحققاً إضافياً من محامٍ (لا تُعرض كمرجع مؤكد)
PENDING_VERIFICATION: List[str] = [
    "رقم المادة الدقيقة لحق الاسترجاع في البيع عن بُعد داخل القانون 18-05 — لم يُتحقق منه.",
    "أي مرسوم تطبيقي جديد صادر بعد 2025 يمسّ الملكية الصناعية أو التجارة الإلكترونية.",
    "الالتزامات الجبائية (TVA/IFU) المترتبة على بيع اشتراكات رقمية — تُؤكَّد مع محاسب معتمد.",
    "رقم القانون المتعلق بتنظيم مهنة المحاماة (ورد في المذكرة كـ13-07 دون تحقق) — لا يُستند إليه.",
]


def search_truth_line() -> str:
    """سطر واحد صادق يوصف به الفحص — يُستعمل في التقارير."""
    return (
        "المصدر: صفحات بحث عامة على الويب — لا توجد أي واجهة رسمية أو اتفاق مع INAPI. "
        "النتائج مؤشرات أولية بلا حجية قانونية."
    )


def legal_refs_table() -> List[Dict[str, str]]:
    """جدول جاهز للعرض (Streamlit/HTML)."""
    return [
        {
            "المرجع": r["ref"],
            "الموضوع": r["title"],
            "يغطي": r["covers"],
            "الحالة": r["status"],
            "المصدر": r["source"],
        }
        for r in LEGAL_REFS
    ]


# ─────────────────────────── عرض في Streamlit ───────────────────────────

def banner() -> None:
    """تنبيه قانوني ظاهر أعلى أي قسم براءات."""
    try:
        import streamlit as st  # noqa: PLC0415
    except Exception:
        return
    st.warning(BANNER_MD, icon="⚖️")


def legal_notice(expanded: bool = False) -> None:
    """الإشعار القانوني الكامل + جدول المراجع المتحقَّقة."""
    try:
        import streamlit as st  # noqa: PLC0415
    except Exception:
        return
    with st.expander("⚖️ الإشعار القانوني والمراجع الرسمية (اقرأه قبل أي إيداع)", expanded=expanded):
        for p in DISCLAIMER_PARAS:
            st.markdown(f"- {p}")
        st.markdown(
            f"<div style='color:#8B949E; font-size:0.82rem;'>تحقُّق المصادر: {VERIFIED_ON} — "
            "من البوابات الرسمية المذكورة. هذا ليس رأياً قانونياً.</div>",
            unsafe_allow_html=True,
        )
        st.markdown("#### 📚 الإطار القانوني الجزائري (مُتحقَّق من المصادر الرسمية)")
        st.dataframe(legal_refs_table(), use_container_width=True, hide_index=True)
        with st.expander("⏳ بنود لم تُتحقَّق بعد (لا تُعتمد حتى تُؤكَّد من محامٍ)"):
            for item in PENDING_VERIFICATION:
                st.markdown(f"- {item}")


def _line_of(text: str, pos: int) -> int:
    """رقم السطر (1-based) لموضع داخل النص."""
    return text.count("\n", 0, pos) + 1


# ── كلمات النفي: إن سبقت الادعاء فهي **إنكار** لا ادعاء (B5) ──
_NEGATION_MARKERS = (
    "non-", "non ", "un-", "not ", "no ", "never ", "without ", "isn't ", "aren't ", "n't ",
    "غير ", "غير", "ليس ", "ليست ", "لا ", "بلا ", "بدون ", "دون ", "من دون ", "نفي ",
)


def _is_negated(text: str, start: int) -> bool:
    """هل العبارة الخطرة منفيّة في سياقها؟

    يفحص الجملة/المقطع نفسه (حتى 70 حرفاً قبل العبارة) لأن النفي العربي قد يبتعد:
    «لا توجد أي واجهة رسمية **أو اتفاق** مع INAPI». ويقطع عند الفواصل وفواصل العطف
    المقلوبة («لكن» / «but») حتى لا يُعتبر ادعاء لاحق منفيّاً بنفي سابق.
    """
    window = text[max(0, start - 70):start]
    for sep in ("\n", ".", "،", "؛", ";", "؟", "!", "؟"):
        cut = window.rfind(sep)
        if cut >= 0:
            window = window[cut + 1:]
    low = window.lower()
    for flip in ("لكن", "إلا أن", "بيد أن", "but ", "however", "yet ", "غير أن"):
        cut = low.rfind(flip)
        if cut >= 0:
            low = low[cut + len(flip):]
    return any(marker in low for marker in _NEGATION_MARKERS)


# ── قواعد الادعاء الخطر: (الاسم، النمط، السبب) ──
CLAIM_RULES = [
    (
        "CERTIFICATE_OF",
        r"certificate\s+of\s+(?:industrial\s+property|registration|search|authenticity|patent)",
        "يوحي بأن الوثيقة شهادة صادرة عن جهة رسمية",
    ),
    (
        "THIS_CERTIFICATE",
        r"this\s+(?:document\s+|report\s+)?(?:is\s+a\s+)?certificate\s+(?:is\s+generated|certifies|confirms|attests)",
        "يصف المستند بأنه شهادة تصادق على شيء",
    ),
    (
        "OFFICIAL_DOCUMENT",
        r"official\s+(?:search\s+report|report|document|certificate|registration|patent\s+search)",
        "يصف التقرير بأنه رسمي (يستلزم صفة رسمية غير موجودة)",
    ),
    (
        "INAPI_CLAIM",
        r"\bINAPI\b[^.\n]{0,30}\b(?:integrated|partner(?:ship)?|approved|certified|certificate|agreement|affiliated)\b",
        "يوحي بعلاقة/اعتماد رسمي من INAPI",
    ),
    (
        "PARTNER_CLAIM",
        r"\b(?:official|approved|certified|authori[sz]ed)\s+partner\b|\bpartner(?:ship)?\s+with\s+(?:INAPI|the\s+National\s+Institute)",
        "يوحي بشراكة رسمية",
    ),
    (
        "CERTIFIED_BY",
        r"certified\s+by\s+(?:INAPI|the\s+National\s+Institute|the\s+Ministry)",
        "يوحي باعتماد رسمي",
    ),
    (
        "AR_CERTIFICATE",
        r"شهادة\s+(?:رسمية|بحث|براءة)|تقرير\s+(?:رسمي|معتمد)",
        "وصف الوثيقة بأنها شهادة/رسمية",
    ),
    (
        "AR_OFFICIAL_PARTNER",
        r"شريك\s+(?:رسمي|معتمد|مؤسسي)|شراكة\s+(?:رسمية|معتمدة)",
        "يوحي بشراكة رسمية",
    ),
    (
        "AR_INAPI_LINK",
        r"(?:معتمد|بالتعاون|بشراكة|مرتبط|اتفاق|قنوات\s+مباشرة)\s+(?:رسمياً\s+)?(?:مع|من)\s+(?:ال)?INAPI",
        "يوحي بعلاقة رسمية مع INAPI",
    ),
    (
        "AR_LEGAL_EXPERT",
        r"مستشار\s+قانوني\s+متخصص|محام(?:ي|اة)\s+داخلي|فريق\s+قانوني\s+دائم",
        "يوحي بوجود مستشار قانوني بشري",
    ),
    (
        "AR_SAFE_PATH",
        r"مسار\s+آمن\s+نسبياً",
        "يوحي بضمان قانوني غير موجود",
    ),
]

# العبارات العربية الحرفية القديمة (تظل مدعومة كما هي)
FALSE_CLAIMS_AR = [
    "شهادة رسمية", "شهادة بحث", "معتمد من INAPI", "مرتبط رسمياً",
    "قنوات مباشرة مع INAPI", "مستشار قانوني متخصص", "مسار آمن نسبياً",
    "INAPI INTEGRATED", "INAPI Integrated", "INAPI PRE-CHECK", "INAPI CERTIFIED",
]


def scan_text(text: str) -> List[Dict[str, Any]]:
    """يفحص نصاً ويُعيد **كل** الادعاءات الخطرة مع موضعها وسببها (B5).

    كل عنصر: {"phrase", "rule", "line", "col", "reason", "negated"}.
    العبارات المنفيّة تُرجَع بـ`negated=True` (لا تُحتسب خطراً لكن تُتاح للتدقيق).
    """
    import re

    raw = str(text or "")
    hits: List[Dict[str, Any]] = []
    seen = set()

    # 1) قواعد نمطية (عربي + إنجليزي)
    for name, pattern, reason in CLAIM_RULES:
        for m in re.finditer(pattern, raw, re.IGNORECASE):
            phrase = m.group(0).strip()
            key = (name, m.start())
            if key in seen:
                continue
            seen.add(key)
            hits.append({
                "phrase": phrase,
                "rule": name,
                "line": _line_of(raw, m.start()),
                "col": m.start() - raw.rfind("\n", 0, m.start()),
                "reason": reason,
                "negated": _is_negated(raw, m.start()),
            })

    # 2) العبارات الحرفية القديمة
    for term in FALSE_CLAIMS_AR:
        start = 0
        while True:
            idx = raw.find(term, start)
            if idx < 0:
                break
            hits.append({
                "phrase": term,
                "rule": "LEGACY_TERM",
                "line": _line_of(raw, idx),
                "col": idx - raw.rfind("\n", 0, idx),
                "reason": "عبارة محظورة (قائمة B1)",
                "negated": _is_negated(raw, idx),
            })
            start = idx + len(term)

    hits.sort(key=lambda h: (h["line"], h["col"]))
    # إزالة التكرار (نفس العبارة في نفس الموضع من قاعدتين)
    unique: List[Dict[str, Any]] = []
    fingerprints = set()
    for h in hits:
        fp = (h["phrase"].lower(), h["line"], h["col"])
        if fp in fingerprints:
            continue
        fingerprints.add(fp)
        unique.append(h)
    return unique


def risky_claims(text: str) -> List[Dict[str, Any]]:
    """الادعاءات غير المنفيّة فقط — أي ما يجب منعه فعلاً."""
    return [h for h in scan_text(text) if not h["negated"]]


def assert_no_false_claim(text: str) -> List[str]:
    """يفحص نصاً ويُعيد العبارات الخطرة غير المنفيّة (متوافقة مع الاستدعاء القديم)."""
    out: List[str] = []
    for hit in risky_claims(text):
        if hit["phrase"] not in out:
            out.append(hit["phrase"])
    return out
