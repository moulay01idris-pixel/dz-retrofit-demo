# -*- coding: utf-8 -*-
# ═══════════════════════════════════════════════════════════════════════════════
# ui_inapi_dz.py — DZ-RetroFit v25.25 — لوحة قاعدة البراءات الجزائرية (INAPI)
# ═══════════════════════════════════════════════════════════════════════════════
# ما تعرضه:
#   1. بحث حقيقي في قاعدة INAPI الوطنية (WIPO Publish) — لا صفحات وصفية.
#   2. اختيار الحقل: كل الحقول / العنوان / المُودِع / المُخترع / CIB / رقم الإيداع.
#   3. جدول نتائج + عدّاد كلي + عدد الصفحات + الزمن الفعلي.
#   4. تفاصيل كاملة لكل براءة: ملخّص، عناصر الحماية، مُخترعون، أولوية، PCT.
#   5. صورة الرسم التوضيحي إن وُجدت.
#   6. فحص سابقة أولي بالعنوان (مؤشّر لا حكم).
#
# تحذير صريح معروض دائماً: هذه قراءة مباشرة من قاعدة عامة، وليست فحصاً رسمياً
# ولا شهادة، ولا تُغني عن محامي ملكية صناعية معتمد ولا عن إجراء INAPI الرسمي.
# ═══════════════════════════════════════════════════════════════════════════════

from __future__ import annotations

import time
from typing import Dict, List, Optional

import streamlit as st

import inapi_dz as INAPI

try:
    import tts_dz  # 🔊 القارئ الصوتي (اختياري)
except Exception:
    tts_dz = None

_DISCLAIMER = (
    "⚠️ **هذه ليست شهادة ولا فحصاً رسمياً.** ما يظهر هنا قراءة مباشرة من قاعدة "
    "INAPI العمومية (WIPO Publish) لأغراض الاستعلام الأولي. الفحص الرسمي للسابقة "
    "والتسجيل يبقى من اختصاص المعهد الوطني الجزائري للملكية الصناعية (INAPI) "
    "ومحامي ملكية صناعية معتمد."
)


# ═══════════════════════════════════════════════════════════════════════════════
# أدوات عرض صغيرة
# ═══════════════════════════════════════════════════════════════════════════════

def _status_badge(status: Dict) -> None:
    """شارة حالة المنصة — لا تستهلك بحثاً."""
    if status.get("ok"):
        st.success("🟢 قاعدة INAPI متاحة الآن — %s" % status.get("detail", ""))
    else:
        st.error("🔴 تعذّر الوصول إلى قاعدة INAPI — %s" % status.get("detail", "غير معروف"))
        st.markdown("**بديل مباشر:** [قاعدة البيانات الجزائرية للبراءات](%s)" % INAPI.PORTAL_URL)


def _row_label(rec) -> str:
    """عنوان الصف في القائمة المنسدلة للتفاصيل."""
    num = rec.app_number or rec.app_id or "—"
    title = (rec.title or "بدون عنوان")[:72]
    return "%s — %s" % (num, title)


def _records_table(records: List) -> None:
    """جدول نتائج حقيقي مع تحميل CSV."""
    rows = []
    for i, r in enumerate(records, 1):
        rows.append({
            "#": i,
            "العنوان": r.title or "—",
            "رقم الإيداع": r.app_number or "—",
            "تاريخ الإيداع": r.filing_date or "—",
            "رقم التسجيل": r.reg_number or "—",
            "CIB / IPC": r.ipc or "—",
            "المُودِع": " · ".join(r.applicants)[:120] or "—",
            "المُخترع": " · ".join(r.inventors)[:120] or "—",
        })
    st.dataframe(rows, width="stretch", hide_index=True)

    csv = "العنوان,رقم الإيداع,تاريخ الإيداع,رقم التسجيل,CIB,المُودِع,المُخترع\n"
    for r in records:
        def cell(v: str) -> str:
            return ('"%s"' % str(v or "").replace('"', "'").replace("\n", " "))

        csv += ",".join([
            cell(r.title), cell(r.app_number), cell(r.filing_date),
            cell(r.reg_number), cell(r.ipc),
            cell(" · ".join(r.applicants)), cell(" · ".join(r.inventors)),
        ]) + "\n"
    st.download_button("📥 تحميل النتائج CSV", csv.encode("utf-8-sig"),
                       "INAPI_%s.csv" % time.strftime("%Y%m%d_%H%M"),
                       "text/csv", key="inapi_dl_csv")

    # 🔊 قراءة ملخص النتائج بصوت عربي واضح
    if tts_dz is not None and rows:
        try:
            summary = ("نتائج البحث في قاعدة البراءات الجزائرية. عدد النتائج: %d. " % len(rows)) + \
                "؛ ".join("%d. %s، رقم الإيداع %s" % (r["#"], r["العنوان"], r["رقم الإيداع"])
                          for r in rows[:20])
            tts_dz.render_speak_button(summary, key="inapi_table",
                                       label="🔊 اقرأ ملخص النتائج")
        except Exception:
            pass


def _render_detail(client: "INAPI.InapiClient", rec) -> None:
    """لوحة تفاصيل براءة واحدة: ببليوغرافيا + ملخّص + عناصر حماية + صورة."""
    try:
        d = client.detail(rec.app_id)
    except INAPI.InapiError as exc:
        st.error("تعذّر جلب التفاصيل: %s" % exc.message_ar)
        if exc.url:
            st.markdown("[فتح الصفحة في INAPI](%s)" % exc.url)
        return
    except Exception as exc:  # noqa: BLE001
        st.error("خطأ غير متوقّع: %s: %s" % (type(exc).__name__, str(exc)[:160]))
        return

    left, right = st.columns([3, 1])
    with left:
        st.markdown("#### 📄 %s" % (d.get("title") or rec.title or d.get("app_id", "—")))
        facts = [
            ("رقم الإيداع", d.get("app_number")),
            ("تاريخ الإيداع", d.get("filing_date")),
            ("رقم التسجيل", d.get("reg_number")),
            ("تاريخ التسجيل", d.get("reg_date")),
            ("تاريخ الانتهاء", d.get("expiry_date")),
            ("نوع الطلب", d.get("type")),
            ("تصنيف CIB", d.get("ipc")),
            ("رقم PCT", d.get("pct_number")),
            ("دخول المرحلة الوطنية", d.get("national_phase_date")),
        ]
        shown = [("• **%s:** %s" % (k, v)) for k, v in facts if v]
        if shown:
            st.markdown("\n".join(shown))
        if d.get("applicants"):
            st.markdown("**المُودِع:** " + " · ".join(d["applicants"]))
        if d.get("inventors"):
            st.markdown("**المُخترع:** " + " · ".join(d["inventors"]))
        if d.get("representative"):
            st.markdown("**الوكيل:** " + " · ".join(d["representative"]))
        if d.get("priority"):
            st.markdown("**الأولوية:** " + " · ".join(d["priority"]))
    with right:
        img = None
        try:
            img = client.thumbnail(rec.app_id)
        except Exception:  # noqa: BLE001
            img = None
        if img:
            st.image(img, caption="الرسم التوضيحي", width="stretch")
        else:
            st.caption("لا يوجد رسم توضيحي متاح لهذه البراءة.")

    if d.get("abstract"):
        st.markdown("##### الملخّص")
        st.write(d["abstract"])
    if d.get("claims"):
        claims = d["claims"]
        st.markdown("##### عناصر الحماية")
        st.write(claims[:4000] + ("…" if len(claims) > 4000 else ""))

    st.caption("المصدر: قاعدة INAPI الوطنية — تاريخ الجلب: %s" % d.get("fetched_at", "—"))
    st.warning(_DISCLAIMER, icon="⚠️")


# ═══════════════════════════════════════════════════════════════════════════════
# اللوحة الرئيسية
# ═══════════════════════════════════════════════════════════════════════════════

def render_inapi_panel() -> None:
    """لوحة قاعدة البراءات الجزائرية الكاملة."""
    st.markdown("### 🇩🇿 قاعدة البراءات الجزائرية — INAPI")
    st.caption("بحث حقيقي في قاعدة WIPO Publish الوطنية · بلا مفتاح · بلا تسجيل · قراءة فقط.")

    if "inapi_status" not in st.session_state:
        st.session_state["inapi_status"] = None
    c1, c2 = st.columns([4, 1])
    if c1.button("🩺 فحص حالة القاعدة", key="inapi_check"):
        with st.spinner("أتحقّق من INAPI..."):
            st.session_state["inapi_status"] = INAPI.engine_status()
    if st.session_state.get("inapi_status"):
        _status_badge(st.session_state["inapi_status"])

    st.markdown("---")

    # ── نموذج البحث ────────────────────────────────────────────────────────
    with st.form("inapi_search_form"):
        col1, col2 = st.columns([3, 2])
        with col1:
            query = st.text_input(
                "🔍 كلمة البحث",
                placeholder="ciment · béton · dispositif · panneau solaire …",
                key="inapi_real_q",
                help="INAPI يبحث بالفرنسية أساساً. الكلمات العربية قد لا تُطابق شيئاً.",
            )
        with col2:
            field_label = st.selectbox(
                "الحقل",
                options=list(INAPI.QUERY_FIELDS.values()),
                index=0,
                key="inapi_real_field",
                help="«كل الحقول» يبحث في العنوان والملخّص والمُودِع والمُخترع معاً.",
            )
        col3, col4 = st.columns(2)
        with col3:
            max_pages = st.slider("عدد الصفحات (20 نتيجة/صفحة)", 1, 5, 1, key="inapi_real_pages")
        with col4:
            use_browser = st.checkbox(
                "🌐 استعمل المتصفح الاحتياطي (أبطأ ~25ث)",
                value=False, key="inapi_real_browser",
                help="مفيد إن تغيّرت بنية المنصة. المسار المباشر أسرع 10 مرات.",
            )
        submitted = st.form_submit_button("🚀 ابحث في القاعدة", width="stretch")

    field_code = "TXT"
    for code, label in INAPI.QUERY_FIELDS.items():
        if label == field_label:
            field_code = code
            break

    if submitted:
        if not (query or "").strip():
            st.warning("اكتب كلمة للبحث أولاً.")
        else:
            _run_search(query.strip(), field_code, max_pages, use_browser)

    # ── عرض آخر نتيجة ──────────────────────────────────────────────────────
    last = st.session_state.get("inapi_last_real")
    if last:
        _render_result(last)

    st.markdown("---")
    _render_prior_art()


def _run_search(query: str, field_code: str, max_pages: int, use_browser: bool) -> None:
    """ينفّذ البحث ويحفظه في الجلسة — المسار المباشر أولاً ثم المتصفح عند الطلب."""
    if use_browser:
        try:
            import inapi_browser_dz as BR
        except Exception as exc:  # noqa: BLE001
            st.error("وحدة المتصفح غير متاحة: %s" % exc)
            return
        with st.spinner("أشغّل متصفحاً حقيقياً وأبحث… قد يستغرق ~25 ثانية."):
            res = BR.search_via_browser(query, headless=True)
        if res.error and not res.records:
            st.error("فشل المسار الاحتياطي: %s" % res.error)
            st.info("جرّب المسار المباشر (أزل علامة المتصفح).")
            return
        st.session_state["inapi_last_real"] = {
            "query": query, "field": field_code, "total": res.total,
            "records": res.records, "pages": 1, "elapsed": res.elapsed_s,
            "path": "browser", "error": res.error,
        }
    else:
        with st.spinner("أبحث في قاعدة INAPI…"):
            result = INAPI.search_patents(query, field=field_code, limit=max_pages * 20)
        if not result.ok:
            st.error("تعذّر الفحص: %s" % result.error)
            st.markdown("[فتح القاعدة يدوياً](%s)" % INAPI.PORTAL_URL)
            return
        st.session_state["inapi_last_real"] = {
            "query": query, "field": field_code, "total": result.total,
            "records": result.records, "pages": result.pages_fetched,
            "elapsed": result.elapsed_s, "path": "direct", "error": "",
        }


def _render_result(last: Dict) -> None:
    """يعرض النتيجة المحفوظة + تفاصيل قابلة للطي."""
    records = last.get("records") or []
    st.markdown("#### 📊 نتيجة البحث")
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("الكلمة", last.get("query", "—"))
    m2.metric("المجموع في القاعدة", "%d" % last.get("total", 0))
    m3.metric("المعروض", "%d" % len(records))
    m4.metric("الزمن", "%.1f ث" % last.get("elapsed", 0.0))
    st.caption("المسار: %s · الحقل: %s · الصفحات: %d" % (
        "متصفح احتياطي" if last.get("path") == "browser" else "مباشر (JSON/Wicket)",
        INAPI.QUERY_FIELDS.get(last.get("field", "TXT"), last.get("field", "TXT")),
        last.get("pages", 1)))

    if not records:
        st.info("لا نتائج مطابقة. جرّب كلمة أعمّ أو بالفرنسية (INAPI لا تحتوي نصاً عربياً).")
        return

    _records_table(records)

    # ── التفاصيل ───────────────────────────────────────────────────────────
    st.markdown("#### 🔎 تفاصيل براءة")
    labels = [_row_label(r) for r in records]
    choice = st.selectbox("اختر براءة", options=range(len(labels)),
                          format_func=lambda i: labels[i], key="inapi_detail_choice")
    rec = records[choice]
    if st.button("📖 اعرض التفاصيل الكاملة", key="inapi_detail_btn"):
        with st.spinner("أجلب تفاصيل %s…" % (rec.app_number or rec.app_id)):
            client = INAPI.InapiClient()
            try:
                _render_detail(client, rec)
            finally:
                client.close()

    st.warning(_DISCLAIMER, icon="⚠️")


def _render_prior_art() -> None:
    """فحص سابقة أولي بالعنوان — مؤشّر فقط."""
    st.markdown("#### 🧪 فحص سابقة أولي (بالعنوان)")
    st.caption("يبحث بعنوان اختراعك في قاعدة INAPI ويرتّب النتائج بتشابه الكلمات. "
               "مؤشّر أولي فقط — لا يحكم بالجدة ولا بالحماية.")
    with st.form("inapi_prior_form"):
        title = st.text_area(
            "عنوان اختراعك (بالفرنسية أفضل)",
            placeholder="Dispositif de fixation pour panneaux solaires sur toiture inclinée",
            height=90, key="inapi_prior_title",
        )
        kw = st.text_input("كلمات مفتاحية إضافية (فاصلة بينها)",
                           placeholder="panneau solaire, fixation, toiture",
                           key="inapi_prior_kw")
        go = st.form_submit_button("🔬 افحص", width="stretch")

    if not go:
        return
    if not (title or "").strip():
        st.warning("اكتب عنواناً أولاً.")
        return

    keywords = [k.strip() for k in (kw or "").split(",") if k.strip()]
    with st.spinner("أبحث بالعنوان والكلمات المفتاحية…"):
        try:
            report = INAPI.prior_art_probe(title.strip(), keywords=keywords, limit_per_term=10)
        except Exception as exc:  # noqa: BLE001
            st.error("تعذّر الفحص: %s: %s" % (type(exc).__name__, str(exc)[:160]))
            return

    if report.get("errors"):
        for e in report["errors"]:
            st.warning("خطأ جزئي: %s" % e)
    if report.get("totals"):
        st.markdown("**عدد النتائج لكل مصطلح:** " + " · ".join(
            "%s = %d" % (k, v) for k, v in report["totals"].items()))

    records = report.get("records") or []
    if not records:
        st.success("لا نتائج مطابقة في قاعدة INAPI لهذه الكلمات — هذا لا يعني تلقائياً أن الاختراع جديد، "
                   "فالقاعدة تغطي البراءات المودعة في الجزائر وحدها.")
    else:
        rows = []
        for i, r in enumerate(records[:20], 1):
            rows.append({
                "#": i,
                "التشابه": r.extra.get("relevance", "—"),
                "العنوان": (r.title or "—")[:110],
                "رقم الإيداع": r.app_number or "—",
                "تاريخ الإيداع": r.filing_date or "—",
                "المُودِع": " · ".join(r.applicants)[:80] or "—",
            })
        st.dataframe(rows, width="stretch", hide_index=True)

        # 🔊 قراءة ملخص نتائج فحص السابقة
        if tts_dz is not None:
            try:
                summary = ("فحص السابقة في قاعدة البراءات الجزائرية. عدد النتائج: %d. " % len(rows)) + \
                    "؛ ".join("%d. %s" % (r["#"], r["العنوان"]) for r in rows[:20])
                tts_dz.render_speak_button(summary, key="inapi_prior",
                                           label="🔊 اقرأ ملخص النتائج")
            except Exception:
                pass

    st.info(report.get("disclaimer", _DISCLAIMER))


# ═══════════════════════════════════════════════════════════════════════════════
# نقطة دخول مختصرة للاستدعاء من أي مكان
# ═══════════════════════════════════════════════════════════════════════════════

def render_inapi_quick(query_default: str = "") -> Optional[Dict]:
    """
    نسخة مصغّرة للاستعمال داخل أقسام أخرى (مثل قسم البراءات):
    حقل واحد + زر + جدول. تُعيد آخر نتيجة أو None.
    """
    q = st.text_input("🇩🇿 ابحث في قاعدة INAPI الوطنية", value=query_default,
                      placeholder="ciment · béton …", key="inapi_quick_q")
    if st.button("بحث سريع في INAPI", key="inapi_quick_btn") and (q or "").strip():
        with st.spinner("أبحث…"):
            res = INAPI.search_patents(q.strip(), limit=20)
        if not res.ok:
            st.error(res.error)
            return None
        st.success("**%d نتيجة** في القاعدة — المعروض %d (%.1f ث)" % (
            res.total, len(res.records), res.elapsed_s))
        if res.records:
            _records_table(res.records)
        return res.as_dict()
    return None
