# -*- coding: utf-8 -*-
# ui_model_team.py — DZ-RetroFit v25.35 — تبويب «🏢 فريق النماذج»
# ★ لوحة موحّدة: حالة المزوّدين + نموذج كل قدرات + توجيه مباشر + أجهزة الفريق + طابور مهام محلي
# ★ يستخدم dz_model_team (محرّك الفريق) + llm_hub_dz + dz_tasks + dz_worker + team_peers.json
#
# المواصفة (Elephant/Goldfish — مواصفة قبل الكود):
#   الهدف:       لوحة واحدة تُظهر الأجهزة/الوكلاء وقدراتها، وتسمح بإنشاء مهمة وتنفيذها محلياً.
#   المدخل:      team_peers.json + jobs/*.json + اختيارات المستخدم داخل Streamlit.
#   المخرَج:     ثلاثة تبويبات: توجيه مباشر · أجهزة وطابور · تقرير Markdown.
#   عتبة النجاح: py_compile + AppTest بلا استثناء؛ إنشاء مهمة يظهر في pending؛ التنفيذ ينقلها
#               إلى done/failed؛ صفر طلبات شبكة وصفر مفاتيح في المسار الجديد.
#   الحالات الحدّية: مجلد jobs مفقود · JSON تالف · ملف peers ليس قائمة · مهمة بلا طلب ·
#               عامل غير متاح · رابط صورة خارجي لا يُحمَّل أبداً.
#   ما لا نفعله: لا Composio ولا Gmail/Slack/Notion ولا خادم ولا تعديل على dz_tasks/dz_worker.
import json
import os
import time

import streamlit as st

try:
    import dz_model_team as team
    import llm_hub_dz as hub
except Exception:
    team = None
    hub = None

try:
    import dz_tasks as tasks
except Exception:
    tasks = None

try:
    import dz_worker as worker
except Exception:
    worker = None


BASE = os.path.dirname(os.path.abspath(__file__))

JOB_TYPES = [
    ("text", "💬 نص / شرح"),
    ("code", "💻 برمجة"),
    ("vision", "👁 تحليل صورة"),
    ("image_gen", "🎨 توليد صورة"),
    ("long", "📚 سياق طويل"),
    ("analyze_doc", "📄 تحليل مستند"),
    ("gen3d", "🧊 توليد مجسم 3D"),
    ("cad_convert", "📐 تحويل CAD"),
]

STATE_LABELS = [
    ("pending", "⏳ في الانتظار"),
    ("running", "🔄 قيد التنفيذ"),
    ("done", "✅ منجزة"),
    ("failed", "❌ فاشلة"),
]


def _inject_css():
    st.markdown("""
    <style>
    [data-testid="stAppViewContainer"]{background: radial-gradient(1200px 800px at 80% -10%, #1a2238 0%, transparent 60%), linear-gradient(180deg,#0f1526 0%,#0b1020 100%)}
    .dz-team-card{border:1px solid rgba(255,255,255,.08);border-radius:12px;padding:12px 14px;background:linear-gradient(180deg,rgba(255,255,255,.02),rgba(255,255,255,.01));box-shadow:0 10px 30px rgba(0,0,0,.25)}
    .dz-team-badge{display:inline-flex;align-items:center;gap:6px;padding:4px 10px;border-radius:999px;border:1px solid rgba(255,255,255,.12);font-size:0.85rem}
    .dz-team-good{color:#3FB950;border-color:rgba(63,185,80,.4)}
    .dz-team-bad{color:#F85149;border-color:rgba(248,81,73,.4)}
    .dz-team-lim{color:#D29922;border-color:rgba(210,153,34,.4)}
    .dz-team-unk{color:#8B949E;border-color:rgba(139,148,158,.4)}
    .dz-team-k{color:#58A6FF}
    </style>
    """, unsafe_allow_html=True)


def _caps_html(caps):
    if not hub:
        return " ".join(caps)
    parts = []
    for c in caps:
        parts.append(hub.CAPABILITIES.get(c, c))
    return " · ".join(parts)


# ─────────────────────────────────────────────────────────────
#  مسار الفريق والأجهزة (جديد v25.35) — محلي بالكامل
# ─────────────────────────────────────────────────────────────
def read_peers():
    """قراءة team_peers.json بأمان: قائمة أو dict ب_m peers أو قائمة فارغة."""
    try:
        p = os.path.join(BASE, "team_peers.json")
        with open(p, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
        if isinstance(data, dict):
            data = data.get("peers", [])
        if not isinstance(data, list):
            return []
        return [x for x in data if isinstance(x, dict)]
    except Exception:
        return []


def fmt_time(ts):
    """الوقت المحلي بصيغة قابلة للقراءة، أو شرطة عند الغياب/التلف."""
    try:
        if not ts:
            return "—"
        return time.strftime("%Y-%m-%d %H:%M", time.localtime(float(ts)))
    except Exception:
        return "—"


def job_status(job):
    """حالة عربية صريحة لكل مهمة، مع سبب الفشل مختصراً."""
    s = job.get("status") or ""
    if s == "done":
        return "✅ تم"
    if s == "failed":
        return "❌ " + str(job.get("error") or "فشل")[:80]
    if s == "running":
        return "🔄 قيد التنفيذ"
    return "⏳ في الانتظار"


def job_view(job):
    """صف عربي واحد للجدول — لا يعرض كامل الحمولة (قد تحتاجات سرية)."""
    return {
        "المعرّف": job.get("id", ""),
        "النوع": job.get("type", ""),
        "الجهاز": job.get("peer") or "—",
        "الأولوية": job.get("priority", 5),
        "أُنشئت": fmt_time(job.get("created")),
        "الحالة": job_status(job),
    }


def _render_notice():
    msg = st.session_state.pop("_fleet_notice", "")
    if msg:
        st.success(msg)


def _render_peers():
    st.markdown("#### 🖥️ الأجهزة والوكلاء")
    peers = read_peers()
    if not peers:
        st.warning("لا توجد أجهزة مُعرَّفة في `team_peers.json` — الجهاز الرئيسي يعمل وحده.")
        return
    cols = st.columns(min(len(peers), 3))
    for i, p in enumerate(peers):
        with cols[i % len(cols)]:
            online = p.get("online", False)
            cls = "dz-team-good" if online else "dz-team-unk"
            txt = "🟢 متصل" if online else "⚪ غير متصل"
            caps = p.get("caps") or []
            cap_txt = _caps_html(caps) if caps else "لا قدرات مُعلَنة"
            st.markdown(
                f"<div class='dz-team-card'><div style='font-weight:700'>{p.get('name') or p.get('id') or 'جهاز'}</div>"
                f"<div style='opacity:.8;font-size:.85rem;margin-top:4px'>الدور: {p.get('role') or '—'}</div>"
                f"<span class='dz-team-badge {cls}'>{txt}</span>"
                f"<div style='opacity:.8;font-size:.82rem;margin-top:6px'>القدرات: {cap_txt}</div>"
                f"<div style='opacity:.6;font-size:.78rem;margin-top:4px'>{str(p.get('note') or '')[:120]}</div></div>",
                unsafe_allow_html=True,
            )


def _render_queue(stats):
    st.write("")
    st.markdown("#### 📬 طابور المهام (محلي — `jobs/`)")
    mc = st.columns(4)
    labels = [("pending", "⏳ في الانتظار"), ("running", "🔄 قيد التنفيذ"),
              ("done", "✅ منجزة"), ("failed", "❌ فاشلة")]
    for i, (key, label) in enumerate(labels):
        mc[i].metric(label, stats.get(key, 0))

    if tasks is None:
        st.error("❌ `dz_tasks.py` غير متاح — لا يمكن قراءة الطابور.")
        return

    for state, label in STATE_LABELS:
        with st.expander(f"{label} ({stats.get(state, 0)})", expanded=(state == "pending")):
            try:
                jobs = tasks.list_jobs(state)
            except Exception as e:
                st.error(f"تعذّرت قراءة {state}: {e}")
                continue
            if not jobs:
                st.caption("لا توجد مهام في هذه الحالة.")
                continue
            st.dataframe([job_view(j) for j in jobs], hide_index=True, width="stretch")
            ids = [str(j.get("id") or "") for j in jobs]
            chosen = st.selectbox(f"تفاصيل مهمة — {label}:", ids, key=f"fleet_sel_{state}")
            j = next((x for x in jobs if str(x.get("id") or "") == chosen), None)
            if not j:
                continue
            st.markdown(f"**النوع:** `{j.get('type', '')}` · **بطلب من:** {j.get('by') or '—'} · **الجهاز:** {j.get('peer') or '—'}")
            payload = j.get("payload") or {}
            prompt = str(payload.get("prompt") or payload.get("text") or "")
            if prompt:
                st.caption("الطلب: " + prompt[:160] + ("…" if len(prompt) > 160 else ""))
            if state in ("done", "failed"):
                res = j.get("result")
                if isinstance(res, dict):
                    txt = str(res.get("text") or res.get("note") or "")
                    if txt:
                        st.markdown(txt[:2000])
                    src = res.get("source") or res.get("engine") or res.get("peer")
                    if src:
                        st.caption("أنجزها: " + str(src))
                    if res.get("glb"):
                        st.caption("ملف المجسم: " + str(res["glb"]))
                    if res.get("image_url"):
                        # لا نحمّل رابطاً خارجياً: قد يكشف ملفات/عناوين على جهاز كريم
                        st.caption("صورة بنتيجة مهمة (رابط خارجي، لم تُحمَّل حفاظاً على الخصوصية).")
                if j.get("error"):
                    st.error(str(j["error"])[:500])


def _render_runner(stats):
    st.write("")
    st.markdown("#### ▶️ تنفيذ محلي")
    st.caption("ينفّذ مهمة واحدة من `pending/` على هذا الجهاز بقدراتك — بلا منافذ ولا خدمات سحابية.")
    if st.button("▶️ نفّذ مهمة واحدة الآن", disabled=(stats.get("pending", 0) == 0)):
        if worker is None:
            st.error("❌ `dz_worker.py` غير متاح.")
            return
        try:
            with st.spinner("يجري تنفيذ مهمة واحدة..."):
                did = worker.work_once()
        except Exception as e:
            st.error(f"فشل التنفيذ: {e}")
            return
        if did:
            st.session_state["_fleet_notice"] = "✅ نُفِّذت مهمة واحدة — راجع الجداول أعلاه."
            st.rerun()
        else:
            st.info("لا توجد مهمة قابلة للتنفيذ الآن.")


def _render_submit():
    st.write("")
    st.markdown("#### 📤 إرسال مهمة إلى الفريق")
    c1, c2 = st.columns([2, 1])
    jt = c1.selectbox(
        "نوع المهمة:",
        [x[0] for x in JOB_TYPES],
        format_func=lambda k: dict(JOB_TYPES)[k],
        key="fleet_job_type",
    )
    prio = c2.slider("الأولوية (9 الأعلى)", 1, 9, 5, key="fleet_job_prio")
    prompt = st.text_area("وصف المهمة:", height=100, key="fleet_job_prompt")
    img_path = ""
    if jt == "gen3d":
        img_path = st.text_input("مسار الصورة المحلية (داخل المشروع):", key="fleet_job_img")
    if st.button("📤 أضف إلى الطابور", type="primary", width="stretch", disabled=not prompt.strip()):
        if tasks is None:
            st.error("❌ `dz_tasks.py` غير متاح.")
            return
        payload = {"prompt": prompt.strip()}
        if jt == "analyze_doc":
            payload["text"] = prompt.strip()
        if jt == "gen3d":
            if not img_path.strip():
                st.error("أدخل مسار الصورة المحلية أولاً.")
                return
            payload["image_path"] = img_path.strip()
        try:
            j = tasks.create(jt, payload, priority=prio, by=os.environ.get("COMPUTERNAME", "hub"))
            st.session_state["_fleet_notice"] = f"✅ أُضيفت المهمة `{j['id']}` إلى `pending/`."
            st.rerun()
        except Exception as e:
            st.error(f"لم تُضف المهمة: {e}")
    st.caption("المهام تُحفظ كملفات JSON داخل `jobs/` على هذا الجهاز — لا رفع سحابي ولا مفاتيح.")


def _render_fleet():
    _render_notice()
    if tasks is None:
        st.error("❌ ملف `dz_tasks.py` غير متاح — الطابور معطّل.")
        return
    try:
        stats = tasks.stats()
    except Exception:
        stats = {k: 0 for k, _ in STATE_LABELS}
        st.warning("تعذّرت قراءة حالة الطابور — عُرضت أصفار مؤقتاً.")
    _render_peers()
    _render_queue(stats)
    _render_runner(stats)
    _render_submit()


# ─────────────────────────────────────────────────────────────
#  المسار الأصلي: التوجيه المباشر (محفوظ كما كان)
# ─────────────────────────────────────────────────────────────
def _render_router():
    st.markdown("#### 1) المزوّدون الجاهزون")
    rows = team.provider_rows()
    cols = st.columns(len(rows) or 1)
    for i, r in enumerate(rows):
        with cols[i % len(cols)]:
            color = "#3FB950" if r["ready"] else "#F85149"
            st.markdown(f"<div class='dz-team-card'><div style='font-weight:700'>{r['label']}</div><div style='color:{color};font-size:.9rem;margin-top:4px'>{r['detail']}</div><div style='opacity:.8;font-size:.85rem;margin-top:4px'>{r['count']} نموذج</div><div style='opacity:.7;font-size:.8rem;margin-top:2px;word-break:break-all'>{r['url'] or '—'}</div></div>", unsafe_allow_html=True)
    st.write("")

    st.markdown("#### 2) فريق النماذج وقدراته")
    mrows = team.model_rows()
    if not mrows:
        st.warning("لا توجد نماذج جاهزة. أضف مفاتيح في تبويب «🔑 مفاتيح المحركات» أو اضبط `LOCAL_LLM_URL` للمزوّد المحلي.")
    else:
        for p in hub.ORDER:
            plist = [x for x in mrows if x["provider"] == p]
            if not plist:
                continue
            with st.expander(f"{plist[0]['label']} ({len(plist)} نموذج)", expanded=(p == "gemini")):
                for r in plist:
                    c1, c2, c3, c4 = st.columns([4, 3, 2, 1])
                    c1.markdown(f"`{r['model']}`")
                    c2.markdown(_caps_html(r["caps"]))
                    stmap = {"good": ("dz-team-good", "يعمل ✅"), "bad": ("dz-team-bad", "معطّل ⛔"), "limited": ("dz-team-lim", "حصة خلصت ⏳"), "unknown": ("dz-team-unk", "لم يُجرَّب ⚪")}
                    cls, txt = stmap.get(r["state"], ("dz-team-unk", r["state"]))
                    c3.markdown(f"<span class='dz-team-badge {cls}'>{txt}</span>", unsafe_allow_html=True)
                    c4.markdown(f"**{r['done']}** ✅ / {r['failed']} ❌")

    st.write("")

    st.markdown("#### 3) جرّب الفريق مباشرة (يختار الأنسب تلقائياً)")
    t1, t2 = st.columns([2, 2])
    task = t1.selectbox("نوع المهمة:", list(team.TASKS), format_func=lambda x: team.TASKS[x]["label"])
    auto = t2.checkbox("تحديد مزوّد/نموذج يدوياً", value=False)
    prov = model = None
    if auto:
        c3, c4 = st.columns([2, 2])
        avail = hub.available()
        if avail:
            prov = c3.selectbox("المزوّد:", avail, format_func=lambda p: hub.PROVIDERS[p]["label"])
            if prov:
                model = c4.selectbox("النموذج:", hub.models_for(prov))
    st.info(team.explain(task, prov, model))

    if task == "image_gen":
        ptxt = st.text_area("وصف الصورة:", height=90, key="team_img_prompt")
        if st.button("🎨 ولّد عبر فريق الصور", type="primary", width="stretch"):
            with st.spinner("يختار محرّك الصور الأنسب ويولد..."):
                res = team.run(task, prompt=ptxt)
            if res["ok"] and res.get("image_url"):
                st.image(res["image_url"], caption=res["source"])
                st.caption(res["text"])
            else:
                st.error(res.get("error", "فشل"))
                for a in res.get("attempts", []):
                    st.caption(a)
    elif task == "vision":
        up = st.file_uploader("ارفع صورة للتحليل", type=["jpg", "jpeg", "png", "webp", "gif", "bmp"], key="team_vision")
        q = st.text_input("السؤال عن الصورة:", value="حلّل هذه الصورة بالتفصيل واذكر أهم الملاحظات.", key="team_vision_q")
        if st.button("👁 حلّل عبر الفريق", type="primary", width="stretch", disabled=not up):
            data = up.read()
            mime = up.type or "image/jpeg"
            with st.spinner("يبحث عن أفضل نموذج رؤية ويحلّل..."):
                res = team.run(task, prompt=q, image_bytes=data, mime=mime)
            if res["ok"]:
                st.markdown(res["text"])
                st.caption(f"**أنجزها:** {res['source']} | ⏱ {res['elapsed']}ث")
            else:
                st.error(res.get("error", "فشل"))
                for a in res.get("attempts", []):
                    st.caption(a)
    else:
        q = st.text_area("سؤالك / مهمتك:", height=120, key="team_text")
        if st.button("▶️ نفّذ عبر الفريق", type="primary", width="stretch", disabled=not q.strip()):
            with st.spinner("يختار أفضل نموذج ويُنفّذ مع احتياط تلقائي..."):
                res = team.run(task, prompt=q, provider=prov, model=model)
            if res["ok"]:
                st.markdown(res["text"])
                st.caption(f"**أنجزها:** {res['source']} | ⏱ {res['elapsed']}ث")
            else:
                st.error(res.get("error", "فشل"))
                for a in res.get("attempts", []):
                    st.caption(a)


def _render_report():
    with st.expander("📄 تقرير كامل للفريق (Markdown)", expanded=True):
        st.code(team.report_md(), language="markdown")
    with st.expander("ℹ️ كيف يعمل؟"):
        st.markdown("""
- **تصنيف تلقائي**: من كلماتك يُحدّد النوع ويُوجّه للنموذج المناسب.
- **سلسلة احتياط**: إن فشل أول نموذج، ينتقل للتالي تلقائياً دون تعطيل المهمة.
- **ذاكرة**: يحفظ أي نموذج فشل مؤقتاً/دائماً ويجنّبه في المحاولة القادمة.
- **المزوّد المحلي**: ضع `LOCAL_LLM_URL` (Ollama/OmniRoute/جهاز صديق) ليصير جزءاً من الفريق **مجانيّاً وبلا حدود**.
- **صور**: توليد الصور عبر محرّكات الصور الموحدة، وتحليل الصور عبر نماذج الرؤية.
- **الطابور**: مهام `jobs/` تُقرأ وتُنفَّذ محلياً بالضغط على زر «نفّذ مهمة واحدة الآن» — لا منافذ ولا سحابة.
        """)


def render():
    _inject_css()
    st.markdown("<div class='dz-team-card'><h3 style='margin:0'>🏢 لوحة الفريق الموحّدة — توجيه ذكي + أجهزة + طابور محلي</h3><p style='margin:4px 0 0 0;opacity:.8'>كل مهمة تذهب تلقائياً لأقوى/أسرع نموذج قادر عليها، أو تُوضع في طابور محلي ينفّذه جهازك.</p></div>", unsafe_allow_html=True)
    st.write("")

    if team is None or hub is None:
        st.error("❌ ملفات غير متاحة: `dz_model_team.py` أو `llm_hub_dz.py`.")
        return

    tabs = st.tabs(["🧠 التوجيه المباشر", "🖥️ الفريق والطابور", "📄 التقرير"])
    with tabs[0]:
        _render_router()
    with tabs[1]:
        _render_fleet()
    with tabs[2]:
        _render_report()
