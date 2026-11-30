# -*- coding: utf-8 -*-
# inventors_dz.py — DZ-RetroFit v25.16 — منصة المخترعين + الفحص الأولي للأسبقية
# ✅ v25.16 (B1): تصحيح الادعاء — البحث يقرأ صفحات عامة ولا يوجد أي ربط رسمي بـINAPI
# ✅ فحص أولي فور الإرسال (صفحات INAPI العامة + WIPO + Google Patents + ويب)
# ✅ مؤشر الجدارة (Merit Meter) + تقرير استرشادي فوري
# ✅ مسودة براءة اختراع آلية قابلة للطباعة (HTML → PDF) — ليست طلباً نظامياً
# ✅ نتائج كل فحص محفوظة في قاعدة البيانات وتظهر في لوحة الإدارة

import streamlit as st
import json
import legal_truth_dz as legal  # B1 — الصياغة الآمنة والتنبيه القانوني
from database_dz_v3 import (add_inventor, get_inventors, update_inventor_status,
                            add_patent_check, get_latest_patent_check)

try:
    import patent_auto_engine as pae
    HAS_ENGINE = True
except Exception:
    HAS_ENGINE = False


_RISK_COLORS = {"عالي جداً": "#F85149", "عالي": "#F85149", "متوسط": "#D29922", "منخفض": "#3FB950"}


def _risk_color(level):
    return _RISK_COLORS.get(level, "#8B949E")


def _render_check_report(check: dict):
    """يعرض تقرير الفحص التلقائي بشكل منسق."""
    risk = check.get("risk", {})
    level = risk.get("level", "غير معروف")
    color = _risk_color(level)
    crit = len(risk.get("critical", []))
    med = len(risk.get("medium", []))

    st.markdown(f"""
    <div class="dz-card">
        <h4 style="color:{color};">🔍 تقرير الفحص التلقائي للأسبقية</h4>
        <p style="color:#C9D1D9;">
        ⚖️ مستوى الخطر: <b style="color:{color};">{level}</b> |
        أقصى تشابه: <b>{risk.get('best_similarity', 0):.0%}</b> |
        نتائج: <b>{len(check.get('results', []))}</b> |
        🔴 حرجة: {crit} | 🟡 متوسطة: {med}
        </p>
        <p style="color:#8B949E; font-size:0.85rem;">المصادر: {("، ".join(check.get("sources", []))) or "لا يوجد اتصال بالمصادر"}</p>
    </div>
    """, unsafe_allow_html=True)

    results = check.get("results", [])
    if results:
        with st.expander("📋 النتائج التفصيلية", expanded=(level in ("عالي جداً", "عالي"))):
            for r in results:
                sim = r.get("similarity")
                sim_txt = f" — تشابه {sim:.0%}" if sim is not None else ""
                st.markdown(f"• **[{r.get('source', '?')}]** {r.get('title', '')}{sim_txt}")
                if r.get("url"):
                    st.caption(r["url"])

    report = check.get("legal_report", "")
    if report:
        with st.expander("⚖️ التقرير القانوني الفوري"):
            st.markdown(f"<div style='color:#C9D1D9; line-height:1.9;'>{report.replace(chr(10), '<br>')}</div>",
                        unsafe_allow_html=True)


def _render_merit(merit: dict):
    total = merit.get("total", 0)
    color = "#3FB950" if total >= 65 else "#D29922" if total >= 40 else "#F85149"
    st.markdown(f"""
    <div class="dz-card">
        <h4 style="color:#FFD700;">📊 مؤشر الجدارة وبراءة الاختراع</h4>
        <p style="font-size:2rem; color:{color}; font-weight:900; margin:4px 0;">{total}/100</p>
        <p style="color:#C9D1D9; font-size:1.05rem;">التقييم: <b style="color:{color};">{merit.get('grade','')}</b></p>
    </div>
    """, unsafe_allow_html=True)
    with st.expander("تفاصيل التقييم"):
        for k, v in merit.get("breakdown", {}).items():
            st.markdown(f"• **{k}:** {v} نقطة")
        st.markdown("**توصيات التحسين:**")
        for rco in merit.get("recommendations", []):
            st.markdown(f"→ {rco}")


def _run_full_pipeline(inventor_name, email, phone, title, desc):
    """يشغل الفحص التلقائي + مؤشر الجدارة + الصياغة — ويعيد كل النتائج."""
    check = pae.auto_pre_search(title, desc)
    merit = pae.merit_meter(title, desc, check)
    draft = pae.draft_patent_document(inventor_name, title, desc, merit, check)
    html = pae.build_patent_html(inventor_name, f"{email} | {phone}",
                                 draft["sections"], merit, check)
    return check, merit, draft, html


def _save_check(inv_id, check, merit, html):
    add_patent_check(
        inventor_id=inv_id,
        query=check.get("query", ""),
        risk_level=check.get("risk", {}).get("level", ""),
        best_similarity=check.get("risk", {}).get("best_similarity", 0),
        results_count=len(check.get("results", [])),
        results_json=json.dumps(check.get("results", []), ensure_ascii=False),
        merit_score=merit.get("total", 0),
        merit_grade=merit.get("grade", ""),
        merit_breakdown=json.dumps(merit.get("breakdown", {}), ensure_ascii=False),
        legal_report=check.get("legal_report", ""),
        patent_doc_html=html,
    )


def render_inventors_platform():
    st.markdown("""
    <div style="text-align: center; padding: 20px 0;">
        <div style="font-size: 4rem;">💡</div>
        <h1 style="font-size: 2.2rem;">منصة المخترعين الجزائريين</h1>
        <p style="color: #8B949E;">فحص أسبقية أولي 🔍 | مؤشر جدارة ذكي 📊 | مسودة براءة استرشادية 📝</p>
    </div>
    """, unsafe_allow_html=True)

    if not HAS_ENGINE:
        st.error("❌ ملف patent_auto_engine.py غير موجود في مجلد المنصة — انسخه من الملفات الجديدة.")

    tabs = st.tabs(["📝 تقديم مشروع (فحص تلقائي)", "🔍 استعراض المشاريع", "📊 لوحة الإدارة"])

    # ═══════════ 1) تقديم مشروع مع فحص تلقائي فوري ═══════════
    with tabs[0]:
        legal.banner()  # B1 — تنبيه: النتائج مؤشرات أولية وليست فحصاً رسمياً
        legal.legal_notice()  # الإشعار القانوني + المراجع الرسمية المتحقَّقة
        st.markdown("### 📝 قدّم مشروعك — والفحص الأولي يتم تلقائياً")
        st.info("💡 بمجرد الضغط على إرسال، يبحث النظام في **صفحات بحث عامة** (INAPI العامة + WIPO + "
                "Google Patents + بحث ويب) ويصدر تقريراً **استرشادياً**. لا يوجد أي ربط رسمي بـINAPI.")
        with st.form(key="inventor_form"):
            col1, col2 = st.columns(2)
            with col1:
                full_name = st.text_input("الاسم الكامل:", placeholder="محمد أحمد")
                email = st.text_input("البريد الإلكتروني:", placeholder="email@example.com")
                phone = st.text_input("رقم الهاتف:", placeholder="05XX XX XX XX")
            with col2:
                specialty = st.selectbox("التخصص:", [
                    "هندسة ميكانيكية", "هندسة كهربائية", "هندسة مدنية",
                    "تكنولوجيا المعلومات", "كيمياء", "فيزياء", "طب", "أخرى"
                ])
                patent_needed = st.checkbox("أحتاج تسجيل براءة اختراع")
                prototype_needed = st.checkbox("أحتاج نموذج أولي")

            bio = st.text_area("نبذة عنك:", placeholder="خبراتك وإنجازاتك...", max_chars=500)
            project_title = st.text_input("عنوان المشروع:", placeholder="جهاز كذا لكذا...")
            project_desc = st.text_area("وصف المشروع (كلما كان أدق، كان الفحص والمستند أصح):",
                                        placeholder="اشرح الفكرة: المشكلة، الحل، المواد، المقاسات، آلية العمل...",
                                        max_chars=4000, height=160)

            submit = st.form_submit_button("🚀 إرسال + الفحص التلقائي الشامل")
            if submit:
                if not full_name or not project_title or not project_desc:
                    st.error("❌ الاسم وعنوان المشروع والوصف مطلوبة.")
                elif not HAS_ENGINE:
                    st.error("❌ محرك الفحص غير مثبت — أضف ملف patent_auto_engine.py")
                else:
                    with st.spinner("🔍 جاري البحث في صفحات عامة (INAPI · WIPO · Google Patents) — قد يستغرق 20-60 ثانية"):
                        try:
                            check, merit, draft, html = _run_full_pipeline(
                                full_name, email, phone, project_title, project_desc)
                        except Exception as e:
                            st.error(f"❌ خطأ أثناء الفحص: {e}")
                            st.stop()

                    inv_id = add_inventor(full_name, email, phone, specialty, bio,
                                          project_title, project_desc,
                                          int(patent_needed), int(prototype_needed))
                    _save_check(inv_id, check, merit, html)
                    st.session_state["last_new_inventor"] = inv_id
                    # حفظ بيانات الفحص في session_state لعرضها خارج النموذج
                    st.session_state["_inv_check"] = check
                    st.session_state["_inv_merit"] = merit
                    st.session_state["_inv_draft"] = draft
                    st.session_state["_inv_html"] = html
                    st.session_state["_inv_id"] = inv_id

        # ── عرض نتائج الفحص + زر التحميل «خارج» النموذج ──
        if "_inv_id" in st.session_state:
            _inv_id   = st.session_state["_inv_id"]
            _check    = st.session_state["_inv_check"]
            _merit    = st.session_state["_inv_merit"]
            _draft    = st.session_state["_inv_draft"]
            _html     = st.session_state["_inv_html"]

            st.success(f"🎉 تم استلام مشروعك + الفحص التلقائي! رقم التتبع: **#{_inv_id:04d}**")
            st.balloons()

            st.markdown("---")
            st.markdown("## 📑 نتائج الفحص الفوري")
            _render_check_report(_check)
            _render_merit(_merit)

            level = _check.get("risk", {}).get("level", "")
            if level in ("عالي جداً", "عالي"):
                st.warning("⚠️ **تنبيه:** الفحص الأولي كشف تشابهات. راجع التعديلات الهندسية المقترحة "
                           "في قسم البراءات قبل التقدم للتسجيل الرسمي.")
            elif level == "منخفض":
                st.success("🟢 لا تشابهات ظاهرة في المصادر العامة — مؤشر أولي فقط، "
                           "ولا يُغني عن الفحص الرسمي لدى INAPI.")

            fn = f"Patent_Draft_{_inv_id:04d}.html"
            st.download_button("📥 تحميل مسودة البراءة (استرشادية — افتحها بالمتصفح ثم طباعة → PDF)",
                               _html, fn, "text/html", use_container_width=True)
            st.caption("⚠️ هذه مسودة آلية غير معتمدة: لا تُودَع لدى INAPI قبل مراجعة محامي ملكية صناعية.")
            if not _draft.get("ai_used"):
                st.caption("ℹ️ صيغ المستند بقالب منظّم (لم يتوفر اتصال بالذكاء الاصطناعي للصياغة) — سيُحسَّن تلقائياً عند توفر الاتصال.")

            # زر مسح النتائج بعد التحميل
            if st.button("🔄 بدء مشروع جديد", key="clear_inv_results"):
                for k in ("_inv_check", "_inv_merit", "_inv_draft", "_inv_html", "_inv_id", "last_new_inventor"):
                    st.session_state.pop(k, None)
                st.rerun()

    # ═══════════ 2) استعراض المشاريع ═══════════
    with tabs[1]:
        st.markdown("### 🔍 المشاريع المعتمدة")
        inventors = get_inventors("approved")
        if not inventors:
            st.info("لا توجد مشاريع معتمدة للعرض حالياً.")
        else:
            for inv in inventors:
                chk = get_latest_patent_check(inv["id"])
                badge = ""
                if chk:
                    c = _risk_color(chk["risk_level"])
                    badge = (f'<span style="background:{c}22; color:{c}; padding:3px 10px; '
                             f'border-radius:12px; font-size:0.8rem;">جدارة {chk["merit_score"]}/100 | '
                             f'خطر: {chk["risk_level"]}</span>')
                st.markdown(f"""
                <div class="dz-card">
                    <h4 style="color: #FFD700;">💡 {inv['project_title']} {badge}</h4>
                    <p style="color: #8B949E;">بواسطة: <b>{inv['full_name']}</b> | التخصص: {inv['specialty']}</p>
                    <p style="color: #C9D1D9;">{inv['project_description'][:200]}...</p>
                </div>
                """, unsafe_allow_html=True)

    # ═══════════ 3) لوحة الإدارة ═══════════
    with tabs[2]:
        st.markdown("### 📊 لوحة مراجعة المشاريع (للكرامي فقط)")
        all_invs = get_inventors("all")
        if not all_invs:
            st.info("لا توجد مشاريع مقدمة.")
            return

        status_color = {"pending": "#D29922", "reviewing": "#58A6FF", "approved": "#3FB950", "rejected": "#F85149"}
        status_name = {"pending": "⏳ قيد الانتظار", "reviewing": "🔍 قيد المراجعة",
                       "approved": "✅ معتمد", "rejected": "❌ مرفوض"}

        for inv in all_invs:
            chk = get_latest_patent_check(inv["id"])
            color = status_color.get(inv["status"], "#8B949E")
            extra = ""
            if chk:
                rc = _risk_color(chk["risk_level"])
                extra = (f' — <span style="color:{rc};">خطر: {chk["risk_level"]}</span>'
                         f' — <span style="color:#FFD700;">جدارة: {chk["merit_score"]}/100</span>')

            with st.expander(f"#{inv['id']:04d} — {inv['project_title']} [{status_name.get(inv['status'], inv['status'])}]{extra}"):
                st.write(f"**الزبون:** {inv['full_name']} | **الهاتف:** {inv['phone']} | **البريد:** {inv['email']}")
                st.write(f"**الوصف:** {inv['project_description']}")

                # ── نتائج الفحص التلقائي المحفوظة ──
                if chk:
                    st.markdown("#### 🔍 نتائج الفحص التلقائي (محفوظة)")
                    try:
                        check_view = {"risk": {"level": chk["risk_level"],
                                               "best_similarity": chk["best_similarity"],
                                               "critical": [], "medium": []},
                                      "results": json.loads(chk["results_json"] or "[]"),
                                      "sources": sorted({r.get("source", "") for r in json.loads(chk["results_json"] or "[]")})}
                        _render_check_report(check_view)
                    except Exception:
                        st.caption(f"مستوى الخطر: {chk['risk_level']} | أقصى تشابه: {chk['best_similarity']:.0%}")
                    st.caption(f"📊 الجدارة: {chk['merit_score']}/100 — {chk['merit_grade']} | 🗓️ {chk['created_at'][:16]}")
                    if chk.get("legal_report"):
                        with st.expander("⚖️ التقرير القانوني"):
                            st.markdown(f"<div style='color:#C9D1D9;'>{chk['legal_report'].replace(chr(10), '<br>')}</div>",
                                        unsafe_allow_html=True)
                    if chk.get("patent_doc_html"):
                        st.download_button("📥 تحميل مسودة البراءة (استرشادية — غير نظامية)",
                                           chk["patent_doc_html"],
                                           f"Patent_Draft_{inv['id']:04d}.html",
                                           "text/html", key=f"doc_{inv['id']}")
                else:
                    st.info("ℹ️ لا يوجد فحص محفوظ لهذا المشروع (قُدّم قبل تفعيل الفحص التلقائي).")

                # ── أزرار التشغيل ──
                c1, c2, c3, c4 = st.columns(4)
                if c1.button("✅ اعتماد", key=f"app_{inv['id']}"):
                    update_inventor_status(inv["id"], "approved")
                    st.success("تم الاعتماد!"); st.rerun()
                if c2.button("🔍 مراجعة", key=f"rev_{inv['id']}"):
                    update_inventor_status(inv["id"], "reviewing")
                    st.info("تم التحويل للمراجعة!"); st.rerun()
                if c3.button("❌ رفض", key=f"rej_{inv['id']}"):
                    update_inventor_status(inv["id"], "rejected")
                    st.error("تم الرفض!"); st.rerun()
                if HAS_ENGINE and c4.button("🔄 إعادة الفحص", key=f"recheck_{inv['id']}"):
                    with st.spinner("🔍 جاري إعادة الفحص الشامل..."):
                        try:
                            check, merit, draft, html = _run_full_pipeline(
                                inv["full_name"], inv["email"] or "", inv["phone"] or "",
                                inv["project_title"], inv["project_description"])
                            _save_check(inv["id"], check, merit, html)
                            st.success("✅ تم إعادة الفحث وحفظ النتائج!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"❌ {e}")
