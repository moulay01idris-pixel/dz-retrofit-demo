# ui_investors_hub.py — DZ-RetroFit v25.16 — Investors & Partners Hub (Audited)
# ─────────────────────────────────────────────────────────────────────────────
# ما تغيّر في هذا الإصدار (إصلاح P0):
#   ① حُذف التقييم العشوائي (random) نهائياً → تقييم حتمي بمصفوفة 100 نقطة قابلة للتدقيق.
#   ② كل مشروع جديد يُحفظ بحالة «بانتظار المراجعة البشرية» — لا يُنشر تلقائياً للممولين.
#   ③ طلبات الشراكة تُخزَّن فعلياً في جدول investor_requests وتظهر لصاحب المشروع.
#   ④ رمز وصول خاص (Access Code) لكل مشروع — لا يُعرض المشروع بالاسم فقط.
#   ⑤ الأرباح المتوقعة تُحسب من أرقام يُدخلها صاحب المشروع (لا توليد عشوائي).
#   ⑥ مسار قاعدة بيانات مطلق (لا يعتمد على مجلد التشغيل).
# ─────────────────────────────────────────────────────────────────────────────
"""
قسم الشركاء والمموّلين — نسخة مدقّقة.
المبدأ: المنصة تُقدّم «تقييماً أوّلياً آلياً» + «مراجعة بشرية» = قرار موثوق للممول.
"""

import os
import re
import json
import sqlite3
import secrets
from datetime import datetime

import streamlit as st

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(BASE_DIR, "dz_retrofit_v3.db")

STATUS_PENDING = "بانتظار المراجعة"
STATUS_APPROVED = "معتمد للاستثمار"
STATUS_REJECTED = "يحتاج تعديلاً"

STAGE_POINTS = {"فكرة مكتوبة": 5, "تصميم هندسي": 10, "نموذج أولي": 18, "جاهز للبيع": 25}
IP_POINTS = {"براءة مسجّلة": 15, "قيد الإيداع": 10, "أجريت فحص أسبقية": 5, "لا شيء بعد": 0}
COMP_POINTS = {"منخفضة": 10, "متوسطة": 6, "عالية": 2}
CATEGORIES = ["صناعة وتكنولوجيا", "بناء وترميم ذكي", "برمجيات وأتمتة",
              "طاقة وبيئة", "فلاحة وغذاء", "صحة", "أخرى"]


# ═══════════════════════ قاعدة البيانات ═══════════════════════

def _conn():
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_columns(conn, table: str, columns: dict):
    """إضافة أعمدة ناقصة بأمان (SQLite لا يدعم ADD COLUMN IF NOT EXISTS)."""
    existing = {r["name"] for r in conn.execute(f"PRAGMA table_info({table})")}
    for name, decl in columns.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE {table} ADD COLUMN {name} {decl}")


def init_investors_db():
    with _conn() as conn:
        conn.execute("""
            CREATE TABLE IF NOT EXISTS projects_for_investment (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                owner_name TEXT,
                project_title TEXT,
                category TEXT,
                description TEXT,
                funding_needed REAL,
                status TEXT DEFAULT 'قيد الدراسة السرية',
                score REAL DEFAULT 0.0,
                monthly_profit REAL DEFAULT 0.0,
                annual_profit REAL DEFAULT 0.0,
                eval_notes TEXT,
                created_at TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS investor_requests (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                investor_name TEXT NOT NULL,
                organization TEXT,
                email TEXT NOT NULL,
                phone TEXT,
                ticket_dzd REAL DEFAULT 0,
                message TEXT,
                status TEXT DEFAULT 'جديد',
                created_at TEXT
            )
        """)
        conn.execute("""
            CREATE TABLE IF NOT EXISTS project_review_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                project_id INTEGER NOT NULL,
                actor TEXT,
                action TEXT,
                note TEXT,
                created_at TEXT
            )
        """)
        # ترقية الجداول القديمة
        _ensure_columns(conn, "projects_for_investment", {
            "owner_email": "TEXT DEFAULT ''",
            "owner_phone": "TEXT DEFAULT ''",
            "access_code": "TEXT DEFAULT ''",
            "review_status": "TEXT DEFAULT 'بانتظار المراجعة'",
            "reviewed_by": "TEXT DEFAULT ''",
            "reviewed_at": "TEXT DEFAULT ''",
            "score_breakdown": "TEXT DEFAULT '{}'",
            "unit_price": "REAL DEFAULT 0",
            "units_per_month": "REAL DEFAULT 0",
            "margin_pct": "REAL DEFAULT 0",
            "payback_months": "REAL DEFAULT 0",
            "consent": "INTEGER DEFAULT 0",
            "is_published": "INTEGER DEFAULT 0",
        })
        conn.execute("CREATE INDEX IF NOT EXISTS idx_proj_code ON projects_for_investment(access_code)")
        conn.execute("CREATE INDEX IF NOT EXISTS idx_req_proj ON investor_requests(project_id)")
        conn.commit()


# ═══════════════════════ منطق التقييم (حتمي وقابل للتدقيق) ═══════════════════════

# نسخة الأوزان — تُرفع إذا تغيّرت المصفوفة، ولا تُعاد بها حسابات المشاريع المحفوظة.
WEIGHTS_VERSION = "1.0"


def score_project(stage: str, customers: int, team_size: int, ip_status: str,
                  margin_pct: float, competition: str) -> dict:
    """
    مصفوفة 100 نقطة — لا عشوائية إطلاقاً:
      جاهزية المنتج 25 | حجم السوق 20 | الفريق 15 | الملكية الفكرية 15 | الهامش 15 | المنافسة 10
    يُرجع dict فيه total (من 100) و score (من 10) وتفصيل كل بند.
    """
    stage_pts = STAGE_POINTS.get(stage, 0)

    if customers >= 5000:
        market_pts, market_note = 20, "سوق واسع"
    elif customers >= 500:
        market_pts, market_note = 15, "سوق متوسط"
    elif customers >= 50:
        market_pts, market_note = 10, "سوق محدود"
    else:
        market_pts, market_note = 5, "سوق ضيّق جداً"

    if team_size >= 3:
        team_pts = 15
    elif team_size == 2:
        team_pts = 10
    else:
        team_pts = 5

    ip_pts = IP_POINTS.get(ip_status, 0)

    if margin_pct >= 40:
        margin_pts = 15
    elif margin_pct >= 25:
        margin_pts = 10
    elif margin_pct >= 15:
        margin_pts = 5
    else:
        margin_pts = 2

    comp_pts = COMP_POINTS.get(competition, 2)

    total = stage_pts + market_pts + team_pts + ip_pts + margin_pts + comp_pts
    return {
        "total": total,
        "score": round(total / 10, 1),
        "parts": {
            "جاهزية المنتج": (stage_pts, 25, stage),
            "حجم السوق": (market_pts, 20, market_note),
            "الفريق": (team_pts, 15, f"{team_size} عضو/أعضاء"),
            "الملكية الفكرية": (ip_pts, 15, ip_status),
            "الهامش المتوقع": (margin_pts, 15, f"{margin_pct:.0f}%"),
            "شدة المنافسة": (comp_pts, 10, competition),
        },
    }


def verdict(score_10: float) -> tuple:
    if score_10 >= 8.0:
        return "🟢 قوي جداً", "المشروع جاهز للعرض على ممولين بعد تأكيد المراجع."
    if score_10 >= 6.5:
        return "🟡 واعد", "يحتاج ترتيب أرقام السوق والهامش قبل العرض."
    if score_10 >= 5.0:
        return "🟠 يحتاج تحسين", "ننصح باستكمال النموذج الأولي أو فحص الأسبقية أولاً."
    return "🔴 غير جاهز", "المشروع في مرحلة فكرة — لا يُعرض على ممولين الآن."


# ═══════════════════════ عمليات البيانات ═══════════════════════

def _new_code() -> str:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # بلا حروف/أرقام متشابهة
    raw = "".join(secrets.choice(alphabet) for _ in range(8))
    return f"{raw[:4]}-{raw[4:]}"


def _valid_email(email: str) -> bool:
    return bool(re.match(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$", (email or "").strip()))


def create_project(data: dict) -> tuple:
    """يُدخل مشروعاً جديداً بحالة انتظار المراجعة. يُرجع (ok, code, message)."""
    code = _new_code()
    sc = score_project(
        data["stage"], int(data["customers"]), int(data["team_size"]),
        data["ip_status"], float(data["margin_pct"]), data["competition"],
    )
    revenue = float(data["unit_price"]) * float(data["units_per_month"])
    profit = revenue * float(data["margin_pct"]) / 100.0
    funding = float(data["funding_needed"])
    payback = round(funding / profit, 1) if profit > 0 else 0.0

    with _conn() as conn:
        cur = conn.execute("""
            INSERT INTO projects_for_investment
            (owner_name, owner_email, owner_phone, project_title, category, description,
             funding_needed, status, score, monthly_profit, annual_profit, eval_notes,
             created_at, access_code, review_status, score_breakdown, unit_price,
             units_per_month, margin_pct, payback_months, consent, is_published)
            VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,0)
        """, (
            data["owner_name"].strip(), data["owner_email"].strip().lower(),
            data["owner_phone"].strip(), data["project_title"].strip(), data["category"],
            data["description"].strip(), funding, "قيد الدراسة السرية",
            sc["score"], round(profit, 2), round(profit * 12, 2),
            f"تقييم آلي أوّلي ({sc['total']}/100) — بانتظار مراجعة بشرية.",
            datetime.now().strftime("%Y-%m-%d %H:%M"), code, STATUS_PENDING,
            json.dumps(sc, ensure_ascii=False), float(data["unit_price"]),
            float(data["units_per_month"]), float(data["margin_pct"]), payback,
            1 if data.get("consent") else 0,
        ))
        pid = cur.lastrowid
        conn.execute("""INSERT INTO project_review_events (project_id, actor, action, note, created_at)
                        VALUES (?,?,?,?,?)""",
                     (pid, "system", "submit", f"تقييم آلي {sc['score']}/10", 
                      datetime.now().strftime("%Y-%m-%d %H:%M")))
        conn.commit()
    return True, code, ""


def get_project_by_code(code: str):
    code = (code or "").strip().upper()
    if not code:
        return None
    with _conn() as conn:
        row = conn.execute("SELECT * FROM projects_for_investment WHERE UPPER(access_code)=?",
                           (code,)).fetchone()
    return dict(row) if row else None


def add_investor_request(project_id: int, investor_name: str, organization: str,
                         email: str, phone: str, ticket: float, message: str) -> tuple:
    email = (email or "").strip().lower()
    with _conn() as conn:
        dup = conn.execute("""SELECT id FROM investor_requests
                              WHERE project_id=? AND email=? AND status!='ملغى'""",
                           (project_id, email)).fetchone()
        if dup:
            return False, "سبق أن أرسلت طلباً لهذا المشروع بنفس البريد."
        conn.execute("""INSERT INTO investor_requests
                        (project_id, investor_name, organization, email, phone, ticket_dzd, message, status, created_at)
                        VALUES (?,?,?,?,?,?,?,?,?)""",
                     (project_id, investor_name.strip(), organization.strip(), email,
                      phone.strip(), float(ticket), message.strip(), "جديد",
                      datetime.now().strftime("%Y-%m-%d %H:%M")))
        conn.commit()
    return True, "تم حفظ طلبك وإبلاغ صاحب المشروع داخل المنصة."


def list_requests(project_id: int) -> list:
    with _conn() as conn:
        rows = conn.execute("""SELECT * FROM investor_requests WHERE project_id=?
                               ORDER BY id DESC""", (project_id,)).fetchall()
    return [dict(r) for r in rows]


def list_projects(review_status: str = None, published_only: bool = False) -> list:
    q = "SELECT * FROM projects_for_investment WHERE 1=1"
    args = []
    if review_status:
        q += " AND review_status=?"
        args.append(review_status)
    if published_only:
        q += " AND is_published=1"
    q += " ORDER BY score DESC, id DESC"
    with _conn() as conn:
        rows = conn.execute(q, tuple(args)).fetchall()
    return [dict(r) for r in rows]


def set_review(project_id: int, action: str, reviewer: str, note: str = "") -> bool:
    """action: approve / reject"""
    if action == "approve":
        status, published = STATUS_APPROVED, 1
    else:
        status, published = STATUS_REJECTED, 0
    with _conn() as conn:
        conn.execute("""UPDATE projects_for_investment
                        SET review_status=?, is_published=?, status=?, reviewed_by=?, reviewed_at=?
                        WHERE id=?""",
                     (status, published, "دراسة منجزة" if action == "approve" else "بانتظار تعديل",
                      reviewer.strip() or "مراجع", datetime.now().strftime("%Y-%m-%d %H:%M"),
                      project_id))
        conn.execute("""INSERT INTO project_review_events (project_id, actor, action, note, created_at)
                        VALUES (?,?,?,?,?)""",
                     (project_id, reviewer.strip() or "مراجع", action, note,
                      datetime.now().strftime("%Y-%m-%d %H:%M")))
        conn.commit()
    return True


def _admin_password() -> str:
    pwd = os.environ.get("ADMIN_PASSWORD", "")
    if pwd:
        return pwd
    try:
        env_path = os.path.join(BASE_DIR, ".env")
        if os.path.exists(env_path):
            with open(env_path, "r", encoding="utf-8-sig") as f:
                for line in f:
                    if line.strip().startswith("ADMIN_PASSWORD="):
                        return line.split("=", 1)[1].strip().strip('"').strip("'")
    except Exception:
        pass
    return "DZ2026Karami"


# ═══════════════════════ مساعدات العرض ═══════════════════════

def _money(v) -> str:
    try:
        return f"{float(v):,.0f} دج"
    except Exception:
        return "0 دج"


def _score_table(breakdown_json: str):
    try:
        data = json.loads(breakdown_json or "{}")
        parts = data.get("parts", {})
    except Exception:
        parts = {}
    if not parts:
        st.caption("لا يوجد تفصيل تقييم محفوظ.")
        return
    rows = [{"البند": k, "النقاط": f"{v[0]:g} / {v[1]}", "الأساس": str(v[2])}
            for k, v in parts.items()]
    st.dataframe(rows, use_container_width=True, hide_index=True)


def _status_badge(status: str) -> str:
    color = {"معتمد للاستثمار": "#3FB950", "يحتاج تعديلاً": "#D29922"}.get(status, "#58A6FF")
    return f"<span style='color:{color}; font-weight:700;'>{status}</span>"


# ═══════════════════════ الواجهة ═══════════════════════

def render_investors_hub():
    init_investors_db()
    st.markdown("## 🤝 قسم الشركاء والمموّلين — Investors & Partners Hub")
    st.caption("تقييم آلي أوّلي بمصفوفة 100 نقطة + **مراجعة بشرية إلزامية** قبل عرض أي مشروع على الممولين. "
               "لا تُنشر بياناتك قبل موافقتك، ورمز الوصول وحده يفتح ملفك.")

    tab1, tab2, tab3, tab4 = st.tabs([
        "🚀 تقديم مشروع", "🔑 متابعة مشروعي", "💼 سوق الاستثمار", "🛡️ مراجعة الإدارة"
    ])

    # ── ① تقديم ─────────────────────────────────────────────
    with tab1:
        st.subheader("طلب دراسة مشروع")
        with st.form("submit_project_form", clear_on_submit=False):
            c1, c2 = st.columns(2)
            owner_name = c1.text_input("اسم صاحب المشروع *")
            owner_email = c2.text_input("البريد الإلكتروني *")
            c3, c4 = st.columns(2)
            owner_phone = c3.text_input("الهاتف")
            category = c4.selectbox("مجال المشروع", CATEGORIES)

            project_title = st.text_input("عنوان المشروع أو الابتكار *")
            description = st.text_area("وصف المشروع وجدواه الاقتصادية *", height=120)

            st.markdown("##### بيانات التقييم (تُدخلها أنت — تُحسب آلياً بلا تقديرات عشوائية)")
            d1, d2, d3 = st.columns(3)
            stage = d1.selectbox("مرحلة المنتج", list(STAGE_POINTS.keys()), index=1)
            ip_status = d2.selectbox("حالة الملكية الفكرية", list(IP_POINTS.keys()))
            competition = d3.selectbox("شدة المنافسة", list(COMP_POINTS.keys()), index=1)

            d4, d5, d6 = st.columns(3)
            customers = d4.number_input("عدد العملاء المستهدفين", min_value=1, value=100, step=10)
            team_size = d5.number_input("عدد أعضاء الفريق", min_value=1, value=1, step=1)
            margin_pct = d6.number_input("هامش الربح المتوقع (%)", min_value=0.0, max_value=95.0,
                                         value=30.0, step=1.0)

            e1, e2, e3 = st.columns(3)
            unit_price = e1.number_input("سعر بيع الوحدة (دج)", min_value=0.0, value=5000.0, step=500.0)
            units_per_month = e2.number_input("الوحدات المبيعة شهرياً", min_value=0.0, value=20.0, step=1.0)
            funding_needed = e3.number_input("التمويل المطلوب (دج)", min_value=0.0, value=500000.0, step=50000.0)

            consent = st.checkbox("أوافق على عرض ملخّص مشروعي (بلا تفاصيل تقنية حساسة) على الممولين بعد اعتماده.")

            submitted = st.form_submit_button("إرسال للدراسة", type="primary")

        if submitted:
            errors = []
            if not owner_name.strip():
                errors.append("اسم صاحب المشروع مطلوب.")
            if not _valid_email(owner_email):
                errors.append("البريد الإلكتروني غير صالح.")
            if len(project_title.strip()) < 4:
                errors.append("عنوان المشروع قصير جداً.")
            if len(description.strip()) < 30:
                errors.append("الوصف قصير — اكتب 30 حرفاً على الأقل.")
            if not consent:
                errors.append("يجب الموافقة على العرض قبل الإرسال.")
            for e in errors:
                st.error(e)

            if not errors:
                ok, code, msg = create_project({
                    "owner_name": owner_name, "owner_email": owner_email,
                    "owner_phone": owner_phone, "project_title": project_title,
                    "category": category, "description": description,
                    "stage": stage, "customers": customers, "team_size": team_size,
                    "ip_status": ip_status, "margin_pct": margin_pct,
                    "competition": competition, "unit_price": unit_price,
                    "units_per_month": units_per_month,
                    "funding_needed": funding_needed, "consent": consent,
                })
                if ok:
                    st.success("✅ حُفظ المشروع بحالة **بانتظار المراجعة البشرية**.")
                    st.info(f"🔑 رمز الوصول الخاص بك: **{code}** — احفظه الآن، فهو الطريقة الوحيدة لفتح ملفك ومتابعة طلبات الممولين.")
                    st.warning("لن يُعرض مشروعك في سوق الاستثمار قبل اعتماد المراجع. التقييم الآلي استرشادي ولا يُعدّ وعداً بالتمويل.")
                else:
                    st.error(msg)

    # ── ② متابعة ─────────────────────────────────────────────
    with tab2:
        st.subheader("متابعة مشروعي برمز الوصول")
        code_in = st.text_input("رمز الوصول (مثال: AB3D-9XYZ)", key="owner_code")
        if st.button("فتح الملف", key="open_owner_file") and code_in:
            proj = get_project_by_code(code_in)
            if not proj:
                st.error("❌ رمز غير صحيح.")
            else:
                st.markdown(f"### 📌 {proj['project_title']} — {proj['category']}")
                m1, m2, m3 = st.columns(3)
                m1.metric("التقييم الآلي (تقدير غير ملزم)", f"{proj['score']} / 10")
                m2.metric("الحالة", proj["review_status"])
                m3.metric("التمويل المطلوب", _money(proj["funding_needed"]))
                st.markdown(f"**القرار الحالي:** {_status_badge(proj['review_status'])}", unsafe_allow_html=True)
                if proj.get("reviewed_by"):
                    st.caption(f"راجعه: {proj['reviewed_by']} · {proj['reviewed_at']}")

                v_label, v_hint = verdict(float(proj["score"] or 0))
                st.info(f"{v_label} — {v_hint}")
                st.caption(
                    "⚠️ تقدير آلي **غير ملزم**: يُحسب من بيانات أدخلتَها أنت وفق مصفوفة معلنة "
                    f"(نسخة الأوزان {WEIGHTS_VERSION})، وليس حكماً على المشروع ولا وعداً بتمويل. "
                    "القرار النهائي للممول وحده."
                )

                with st.expander("📊 تفصيل التقييم (شفافية كاملة)", expanded=True):
                    _score_table(proj.get("score_breakdown", "{}"))
                    st.caption("هذه النقاط محسوبة من بياناتك أنت — لا يوجد أي عنصر عشوائي.")

                st.markdown("##### الأرقام المالية")
                revenue = float(proj.get("unit_price") or 0) * float(proj.get("units_per_month") or 0)
                f1, f2, f3, f4 = st.columns(4)
                f1.metric("إيراد شهري متوقع", _money(revenue))
                f2.metric("ربح شهري متوقع", _money(proj["monthly_profit"]))
                f3.metric("ربح سنوي متوقع", _money(proj["annual_profit"]))
                f4.metric("مدة الاسترداد", f"{proj.get('payback_months', 0)} شهر"
                          if proj.get("payback_months") else "—")
                st.caption("المعادلة: سعر الوحدة × الوحدات × الهامش. عدّل أرقامك بإعادة التقديم إن تغيّرت.")

                reqs = list_requests(proj["id"])
                st.markdown(f"##### 📬 طلبات الممولين ({len(reqs)})")
                if not reqs:
                    st.caption("لا توجد طلبات بعد. سيظهر هنا كل ممول يطلب التواصل.")
                else:
                    st.dataframe([{
                        "الممول": r["investor_name"], "الجهة": r["organization"] or "—",
                        "البريد": r["email"], "مبلغ الاهتمام": _money(r["ticket_dzd"]),
                        "الحالة": r["status"], "التاريخ": r["created_at"],
                    } for r in reqs], use_container_width=True, hide_index=True)

    # ── ③ سوق الاستثمار ─────────────────────────────────────
    with tab3:
        st.subheader("المشاريع المعتمدة للممولين")
        st.caption("تُعرض فقط المشاريع التي وافق عليها مراجع بشري. لا تفاصيل تقنية حساسة.")
        projects = list_projects(review_status=STATUS_APPROVED, published_only=True)
        if not projects:
            st.info("لا توجد مشاريع معتمدة حالياً. المشاريع الجديدة تمرّ أولاً بمراجعة بشرية.")
        for p in projects:
            with st.expander(f"📁 {p['project_title']} — {p['category']} — {p['score']}/10 ⭐"):
                st.write(f"**صاحب المشروع:** {p['owner_name']}")
                st.write(f"**التمويل المطلوب:** {_money(p['funding_needed'])}")
                st.write(f"**ربح شهري متوقع (تقديري):** {_money(p['monthly_profit'])}")
                st.write(f"**الوصف:** {p['description']}")
                with st.form(f"inv_req_{p['id']}"):
                    i1, i2 = st.columns(2)
                    iname = i1.text_input("اسمك *")
                    iorg = i2.text_input("الجهة / الشركة")
                    i3, i4 = st.columns(2)
                    iemail = i3.text_input("بريدك الإلكتروني *")
                    iphone = i4.text_input("الهاتف")
                    iticket = st.number_input("مبلغ الاهتمام (دج)", min_value=0.0,
                                              value=float(p["funding_needed"] or 0), step=50000.0)
                    imsg = st.text_area("رسالة لصاحب المشروع", height=80)
                    send = st.form_submit_button("إرسال طلب شراكة")
                if send:
                    if not iname.strip() or not _valid_email(iemail):
                        st.error("الاسم والبريد الإلكتروني الصحيح مطلوبان.")
                    else:
                        ok, msg = add_investor_request(p["id"], iname, iorg, iemail,
                                                       iphone, iticket, imsg)
                        (st.success if ok else st.warning)(msg)

    # ── ④ مراجعة الإدارة ────────────────────────────────────
    with tab4:
        st.subheader("لوحة المراجعة البشرية")
        if not st.session_state.get("inv_admin", False):
            pwd = st.text_input("كلمة مرور الإدارة", type="password", key="inv_pwd")
            if st.button("دخول", key="inv_login"):
                if pwd and pwd == _admin_password():
                    st.session_state["inv_admin"] = True
                    st.rerun()
                else:
                    st.error("كلمة المرور غير صحيحة.")
        else:
            pending = list_projects(review_status=STATUS_PENDING)
            st.caption(f"مشاريع بانتظار المراجعة: {len(pending)}")
            if not pending:
                st.success("لا توجد مشاريع معلّقة.")
            for p in pending:
                with st.expander(f"🕓 {p['project_title']} — {p['owner_name']} — {p['score']}/10"):
                    st.write(f"**البريد:** {p['owner_email']} · **الهاتف:** {p.get('owner_phone') or '—'}")
                    st.write(f"**المجال:** {p['category']} · **التمويل:** {_money(p['funding_needed'])}")
                    st.write(f"**الوصف:** {p['description']}")
                    _score_table(p.get("score_breakdown", "{}"))
                    note = st.text_input("ملاحظة المراجع", key=f"note_{p['id']}")
                    a, b = st.columns(2)
                    if a.button("✅ اعتماد للنشر", key=f"ok_{p['id']}"):
                        set_review(p["id"], "approve", st.session_state.get("inv_reviewer", "مراجع"), note)
                        st.rerun()
                    if b.button("⛔ إرجاع للتعديل", key=f"no_{p['id']}"):
                        set_review(p["id"], "reject", st.session_state.get("inv_reviewer", "مراجع"), note)
                        st.rerun()

            st.markdown("---")
            approved = list_projects(review_status=STATUS_APPROVED)
            st.caption(f"المعتمدة حالياً: {len(approved)}")
            if approved:
                st.dataframe([{
                    "المشروع": p["project_title"], "الصاحب": p["owner_name"],
                    "التقييم": p["score"], "التمويل": _money(p["funding_needed"]),
                    "طلبات": len(list_requests(p["id"])),
                } for p in approved], use_container_width=True, hide_index=True)

            if st.button("🚪 خروج من وضع المراجع", key="inv_logout"):
                st.session_state["inv_admin"] = False
                st.rerun()
