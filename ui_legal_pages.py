# -*- coding: utf-8 -*-
# ui_legal_pages.py — DZ-RetroFit v25.16 — عرض الوثائق القانونية + بوابة قبول الشروط (P0)
#
# مبدأ التصميم: الواجهة تعرض فقط، والمحتوى في `legal_content_dz.py`، والتتبّع في
# `terms_acceptance_dz.py`. لا منطق قانوني هنا.
from __future__ import annotations

from typing import Any, Dict, Optional

import streamlit as st

import legal_content_dz as LC
import legal_truth_dz as LT
import terms_acceptance_dz as TA


def _doc_markdown(key: str) -> str:
    """يجمع وثيقة كاملة كنص Markdown (للعرض وللتحميل)."""
    doc = LC.DOCS[key]
    parts = [f"# {doc['title']}", "", f"> {doc['intro']}", "", "---", ""]
    for sec in doc["sections"]:
        parts.append(f"## {sec['title']}")
        parts.append("")
        parts.append(sec["body"])
        parts.append("")
    parts.append("---")
    parts.append(LC.version_line())
    return "\n".join(parts)


def _all_docs_text() -> str:
    return "\n\n".join(_doc_markdown(k) for k in LC.DOCS)


def _render_refs() -> None:
    """جدول المراجع المتحقَّقة + البنود غير المتحقَّقة (مصدرها legal_truth_dz).

    Markdown لا DataFrame: النص يبقى قابلاً للقراءة والنسخ والتحقق الآلي.
    """
    refs = LC.legal_refs()
    if refs:
        st.markdown(f"**{len(refs)} مرجعاً مُتحقَّقاً من بوابات رسمية:**")
        lines = ["| المرجع | يغطي | الحالة |", "|---|---|---|"]
        for r in refs:
            lines.append(
                f"| {r.get('ref', '')} | {r.get('covers', '')} | {r.get('status', '')} |"
            )
        st.markdown("\n".join(lines))
    pending = LC.pending_verification()
    if pending:
        st.markdown("#### ⏳ بنود لم تُتحقَّق (تُعلَن صراحةً بدل تجاهلها)")
        for item in pending:
            st.markdown(f"- {item}")


def render_legal_hub(user: Optional[Dict[str, Any]] = None, show_intro: bool = True) -> None:
    """الصفحة القانونية الكاملة بأربعة تبويبات + حالة القبول."""
    st.markdown("## ⚖️ الوثائق القانونية للمنصة")
    st.info(LC.DRAFT_BANNER, icon="⚠️")

    if show_intro:
        st.markdown(
            f"<div style='color:#8B949E; font-size:0.9rem;'>{LC.version_line()} — "
            "هذه الوثائق جزء من اتفاقك مع المنصة، وليست نصاً زخرفياً.</div>",
            unsafe_allow_html=True,
        )

    # ── حالة القبول ──
    if user:
        uid = int(user["id"])
        accepted = TA.is_current(uid)
        if accepted:
            last = TA.latest_acceptance(uid) or {}
            st.success(
                f"✅ قبلتَ النسخة السارية ({last.get('terms_version', LC.TERMS_VERSION)}) "
                f"بتاريخ {str(last.get('accepted_at', ''))[:10]}.",
                icon="✅",
            )
        else:
            st.warning("⚠️ لم تقبل النسخة السارية من الشروط بعد — لن تعمل بقية الأقسام قبل القبول.")
            _accept_button(uid, source="legal_page")

    tabs = st.tabs([f"{d['icon']} {d['title']}" for d in LC.DOCS.values()])
    for tab, key in zip(tabs, LC.DOCS.keys()):
        with tab:
            doc = LC.DOCS[key]
            st.markdown(f"### {doc['icon']} {doc['title']}")
            st.caption(doc["intro"])
            for sec in doc["sections"]:
                st.markdown(f"#### {sec['title']}")
                st.markdown(sec["body"])
            if key == "notice":
                st.markdown("### 📚 المراجع المتحقَّق منها")
                _render_refs()
                st.markdown(
                    f"<div style='color:#8B949E; font-size:0.82rem;'>تحقُّق المصادر: {LT.VERIFIED_ON}</div>",
                    unsafe_allow_html=True,
                )
            st.divider()
            st.download_button(
                "⬇️ تحميل هذه الوثيقة (نص)",
                _doc_markdown(key),
                file_name=f"DZ_RetroFit_{key}_{LC.TERMS_VERSION}.txt",
                mime="text/plain",
                key=f"dl_{key}",
                use_container_width=False,
            )

    st.divider()
    st.download_button(
        "⬇️ تحميل كل الوثائق (نص واحد للمراجعة القانونية)",
        _all_docs_text(),
        file_name=f"DZ_RetroFit_legal_pack_{LC.TERMS_VERSION}.txt",
        mime="text/plain",
        key="dl_all_legal",
    )


def _accept_button(user_id: int, source: str) -> None:
    """زرّ قبول صريح يسجّل النسخة + التاريخ."""
    ok_box = st.checkbox(
        f"أقرأتُ وأوافق على «شروط الاستخدام» و«شروط البيع» و«سياسة الخصوصية» (نسخة {LC.TERMS_VERSION}).",
        key=f"terms_ok_{user_id}",
    )
    if st.button("✅ أسجّل قبولي", key=f"terms_btn_{user_id}", disabled=not ok_box, use_container_width=True):
        if TA.record_acceptance(user_id, source=source):
            st.success("تم تسجيل قبولك. شكراً — يمكنك متابعة استعمال المنصة.")
            st.rerun()
        else:
            st.error("تعذّر تسجيل القبول في قاعدة البيانات. أبلغ المشرف.")


def render_terms_gate(user: Dict[str, Any]) -> bool:
    """بوابة إلزامية: تُعرض بدل المنصة حتى يُقبل النص الساري.

    تُرجع True إذا كان القبول مطلوباً (والواجهة عُرضت)، وFalse إن كان القبول مكتملاً.
    """
    uid = int(user["id"])
    if not TA.requires_acceptance(uid):
        return False

    st.markdown(
        "<h1 style='text-align:center; color:#FFD700;'>⚖️ قبل الدخول — قبول الشروط</h1>",
        unsafe_allow_html=True,
    )
    st.info(LC.DRAFT_BANNER, icon="⚠️")
    st.markdown(
        f"<div style='color:#9CA3AF;'>مرحباً <b>{user.get('full_name') or user.get('email','')}</b> — "
        f"{LC.version_line()}</div>",
        unsafe_allow_html=True,
    )

    st.markdown(
        "**الخلاصة في أربع نقاط:**\n"
        "1. المنصة أداة تقنية استرشادية، **ليست** مكتب محاماة ولا جهة رسمية ولا معتمدة من INAPI.\n"
        "2. مخرجاتها الآلية (بحث أسبقية، مسودات، تقييمات) **لا حجية قانونية** لها وتحتاج مختصاً.\n"
        "3. بياناتك تبقى على جهازك في قواعد محلية، وبعض النصوص/الصور تُرسَل لمزوّدي خدمة خارجيين لتشغيل الأدوات.\n"
        "4. لك حق الوصول إلى بياناتك وتصحيحها وحذفها في أي وقت."
    )

    with st.expander("📖 اقرأ النصوص الكاملة قبل الموافقة", expanded=False):
        tabs = st.tabs([f"{d['icon']} {d['title']}" for d in LC.DOCS.values()])
        for tab, key in zip(tabs, LC.DOCS.keys()):
            with tab:
                st.markdown(_doc_markdown(key))

    _accept_button(uid, source="gate")
    st.caption("يمكنك دائماً العودة إلى «⚖️ الوثائق القانونية» من القائمة الجانبية، أو الخروج من الحساب.")
    return True


def legal_footer_note() -> str:
    """سطر التذييل الموحّد (HTML جاهز)."""
    return (
        "<div style='text-align:center; color:#8B949E; font-size:0.78rem;'>"
        f"⚖️ الوثائق القانونية: نسخة {LC.TERMS_VERSION} — مسودة آلية تُراجع مع محامٍ معتمد. "
        "المنصة أداة تقنية: ليست مكتب محاماة ولا جهة رسمية ولا معتمدة من INAPI."
        "</div>"
    )
