# DZ-RetroFit v25.16 — billing_dz.py — A2: الخطط · الاشتراكات · الفواتير · الحصص
#
# ⚠️ الأسعار أدناه **تقديرية بالدينار الجزائري (دج)** وغير مُختبرة سوقياً — قابلة للتعديل
#    من جدول `plans` مباشرة دون لمس الكود. لا يُسوَّق أي سعر قبل اختبار 20–30 مستخدماً.
# ⚠️ لا بوابة دفع إلكتروني في هذه المرحلة: الدفع يدوي (نقداً/تحويل بنكي) ويؤكّده المشرف.
#     أي بوابة (Chargily…) تحتاج معرفة **تكلفتها الشهرية بالدينار** قبل اعتمادها.
#
# قاعدة مستقلة: ~/Desktop/karami_vault_files/dz_billing.db  (تجاوز: DZ_BILLING_DB)
#
# العلاقة بـA3 (عدّاد الاستخدام): هذا الملف يوفّر `consume()` و`check_quota()` فعلياً،
# ويكفي لاحقاً أن تنادي المحرّكات (صور/نماذج/3D) هاتين الدالتين قبل كل عملية.

from __future__ import annotations

import json
import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

_DEFAULT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "karami_vault_files")
DB_PATH = os.environ.get("DZ_BILLING_DB") or os.path.join(_DEFAULT_DIR, "dz_billing.db")

CURRENCY = "دج"
PLAN_PERIOD_DAYS = 30

# أنواع الاستهلاك المدعومة
USAGE_KINDS: Dict[str, str] = {
    "image": "توليد صورة",
    "chat": "استدعاء نموذج ذكي",
    "model3d": "توليد مجسّم 3D",
    "cad": "تحويل / تصدير CAD",
}

# الخطط الافتراضية — تُزرع في قاعدة البيانات مرة واحدة، ثم تُعدَّل من هناك
DEFAULT_PLANS: List[Dict[str, Any]] = [
    {
        "code": "free",
        "name": "مجاني",
        "price_dzd": 0,
        "quotas": {"image": 10, "chat": 50, "model3d": 0, "cad": 3},
        "features": [
            "بحث أولي في البراءات",
            "استوديو صور محدود",
            "تصفح السوق والمنتدى",
            "مخطط DXF أساسي",
        ],
        "sort": 1,
    },
    {
        "code": "starter",
        "name": "مبتكر",
        "price_dzd": 2500,
        "quotas": {"image": 100, "chat": 500, "model3d": 5, "cad": 50},
        "features": [
            "كل ما في المجاني",
            "100 صورة شهرياً",
            "500 استدعاء ذكاء اصطناعي",
            "5 مجسّمات 3D",
            "تقديم مشروع للمستثمرين",
        ],
        "sort": 2,
    },
    {
        "code": "pro",
        "name": "مهني",
        "price_dzd": 5000,
        "quotas": {"image": 400, "chat": 2000, "model3d": 25, "cad": 250},
        "features": [
            "كل ما في المبتكر",
            "400 صورة شهرياً",
            "25 مجسّماً 3D",
            "أولوية في الطابور",
            "أرشفة المشاريع",
        ],
        "sort": 3,
    },
    {
        "code": "business",
        "name": "مؤسسة / حاضنة",
        "price_dzd": 12000,
        "quotas": {"image": 1500, "chat": -1, "model3d": 100, "cad": 1000},
        "features": [
            "كل ما في المهني",
            "1500 صورة شهرياً",
            "استدعاء ذكاء غير محدود",
            "100 مجسّم 3D",
            "تقارير استهلاك",
        ],
        "sort": 4,
    },
]

SUB_STATUS = ("pending", "active", "expired", "cancelled")
INV_STATUS = ("unpaid", "paid", "void")
PAY_METHODS = {
    "manual_cash": "نقداً (تأكيد يدوي)",
    "bank_transfer": "تحويل بنكي (تأكيد يدوي)",
    "admin_grant": "منحة إدارية",
}


# ─────────────────────────── أدوات ───────────────────────────

def _utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


def _iso(dt: datetime) -> str:
    return dt.isoformat(timespec="seconds")


def _parse(value: Optional[str]) -> Optional[datetime]:
    if not value:
        return None
    try:
        return datetime.fromisoformat(value)
    except (ValueError, TypeError):
        return None


def get_conn() -> sqlite3.Connection:
    parent = os.path.dirname(os.path.abspath(DB_PATH))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    try:
        conn.execute("PRAGMA journal_mode=WAL")
        conn.execute("PRAGMA foreign_keys=ON")
    except sqlite3.DatabaseError:
        pass
    return conn


# ─────────────────────────── التهيئة ───────────────────────────

def init_billing_db() -> None:
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS plans (
                code TEXT PRIMARY KEY,
                name TEXT NOT NULL,
                price_dzd INTEGER NOT NULL DEFAULT 0,
                period_days INTEGER NOT NULL DEFAULT 30,
                quotas_json TEXT NOT NULL,
                features_json TEXT NOT NULL,
                sort INTEGER NOT NULL DEFAULT 99,
                is_active INTEGER NOT NULL DEFAULT 1
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS subscriptions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                plan_code TEXT NOT NULL,
                status TEXT NOT NULL DEFAULT 'pending',
                started_at TEXT,
                ends_at TEXT,
                created_at TEXT NOT NULL,
                cancelled_at TEXT,
                FOREIGN KEY (plan_code) REFERENCES plans(code)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS invoices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                number TEXT NOT NULL UNIQUE,
                user_id INTEGER NOT NULL,
                subscription_id INTEGER,
                amount_dzd INTEGER NOT NULL DEFAULT 0,
                total_dzd INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'unpaid',
                method TEXT,
                issued_at TEXT NOT NULL,
                paid_at TEXT,
                note TEXT
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS usage_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                kind TEXT NOT NULL,
                qty INTEGER NOT NULL DEFAULT 1,
                meta TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_sub_user ON subscriptions(user_id, status)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_inv_user ON invoices(user_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_usage_user ON usage_events(user_id, kind, created_at)")
        conn.commit()
    finally:
        conn.close()
    seed_plans()


def seed_plans() -> None:
    """زرع الخطط الافتراضية إن لم تكن موجودة — لا يلمس أي تعديل إداري لاحق."""
    conn = get_conn()
    try:
        for plan in DEFAULT_PLANS:
            conn.execute(
                "INSERT INTO plans (code, name, price_dzd, period_days, quotas_json, features_json, sort, is_active) "
                "VALUES (?,?,?,?,?,?,?,1) ON CONFLICT(code) DO NOTHING",
                (
                    plan["code"], plan["name"], int(plan["price_dzd"]), PLAN_PERIOD_DAYS,
                    json.dumps(plan["quotas"], ensure_ascii=False),
                    json.dumps(plan["features"], ensure_ascii=False), int(plan["sort"]),
                ),
            )
        conn.commit()
    finally:
        conn.close()


# ─────────────────────────── الخطط ───────────────────────────

def _plan_row(row: sqlite3.Row) -> Dict[str, Any]:
    d = dict(row)
    try:
        d["quotas"] = json.loads(d.pop("quotas_json"))
    except (ValueError, TypeError):
        d["quotas"] = {}
    try:
        d["features"] = json.loads(d.pop("features_json"))
    except (ValueError, TypeError):
        d["features"] = []
    d["is_active"] = bool(d.get("is_active", 1))
    return d


def list_plans(active_only: bool = True) -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        sql = "SELECT * FROM plans" + (" WHERE is_active=1" if active_only else "") + " ORDER BY sort, price_dzd"
        return [_plan_row(r) for r in conn.execute(sql).fetchall()]
    finally:
        conn.close()


def get_plan(code: str) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM plans WHERE code=?", (code,)).fetchone()
        return _plan_row(row) if row else None
    finally:
        conn.close()


def update_plan_price(code: str, price_dzd: int) -> Tuple[bool, str]:
    if price_dzd < 0:
        return False, "السعر لا يكون سالباً."
    conn = get_conn()
    try:
        cur = conn.execute("UPDATE plans SET price_dzd=? WHERE code=?", (int(price_dzd), code))
        conn.commit()
        if cur.rowcount == 0:
            return False, "الخطة غير موجودة."
    finally:
        conn.close()
    return True, f"تم تحديث السعر إلى {price_dzd} {CURRENCY}."


# ─────────────────────────── الاشتراكات ───────────────────────────

def _sub_row(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    return dict(row) if row else None


def expire_due_subscriptions() -> int:
    now = _iso(_utcnow())
    conn = get_conn()
    try:
        cur = conn.execute(
            "UPDATE subscriptions SET status='expired' WHERE status='active' AND ends_at IS NOT NULL AND ends_at<=?",
            (now,),
        )
        conn.commit()
        return int(cur.rowcount or 0)
    finally:
        conn.close()


def get_active_subscription(user_id: int) -> Optional[Dict[str, Any]]:
    expire_due_subscriptions()
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT * FROM subscriptions WHERE user_id=? AND status='active' "
            "AND (ends_at IS NULL OR ends_at>?) ORDER BY id DESC LIMIT 1",
            (int(user_id), _iso(_utcnow())),
        ).fetchone()
        if not row:
            return None
        sub = dict(row)
        sub["plan"] = get_plan(sub["plan_code"])
        return sub
    finally:
        conn.close()


def ensure_free_subscription(user_id: int) -> Optional[Dict[str, Any]]:
    """أي مستخدم بلا اشتراك فعّال يحصل على الخطة المجانية تلقائياً.

    لا يلغي أي اشتراك مدفوع «بانتظار الدفع» — الطلب يبقى قائماً حتى يؤكّد المشرف الدفع.
    """
    sub = get_active_subscription(user_id)
    if sub:
        return sub
    ok, _msg, _sub = subscribe(user_id, "free", cancel_pending=False)
    return get_active_subscription(user_id) if ok else None


def subscribe(user_id: int, plan_code: str, method: str = "manual_cash",
              days: Optional[int] = None,
              cancel_pending: bool = True) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """يبدأ اشتراكاً. المجاني يُفعَّل فوراً، المدفوع يبقى «بانتظار الدفع» مع فاتورة.

    `cancel_pending=False` يُستعمل في المنح التلقائي للخطة المجانية حتى لا يُلغي طلب دفع قائم.
    """
    plan = get_plan(plan_code)
    if plan is None or not plan["is_active"]:
        return False, "الخطة المطلوبة غير متاحة.", None
    if method not in PAY_METHODS:
        method = "manual_cash"
    period = int(days) if days is not None else int(plan["period_days"] or PLAN_PERIOD_DAYS)
    now = _utcnow()

    # إلغاء أي اشتراك «قيد الانتظار» سابق لتجنّب تكرار الفواتير (لا يُطبَّق على المنح التلقائي للمجاني)
    if cancel_pending:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE subscriptions SET status='cancelled', cancelled_at=? "
                "WHERE user_id=? AND status='pending'",
                (_iso(now), int(user_id)),
            )
            conn.commit()
        finally:
            conn.close()

    price = int(plan["price_dzd"])

    # 1) خطة مجانية أو منحة إدارية ⇒ تفعيل فوري
    if price == 0 or method == "admin_grant":
        conn = get_conn()
        try:
            cur = conn.execute(
                "INSERT INTO subscriptions (user_id, plan_code, status, started_at, ends_at, created_at) "
                "VALUES (?,?,?,?,?,?)",
                (int(user_id), plan_code, "active", _iso(now), _iso(now + timedelta(days=period)), _iso(now)),
            )
            sub_id = int(cur.lastrowid)
            conn.commit()
        finally:
            conn.close()
        invoice = _issue_invoice(user_id, sub_id, 0 if price == 0 else price, method, "تفعيل مباشر")
        if invoice:
            _mark_invoice_paid(invoice["id"], method, "activation")
        # خطّة واحدة فعّالة: التفعيل المباشر (مجاني/منحة) يُلغي الاشتراكات النشطة الأخرى
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE subscriptions SET status='cancelled', cancelled_at=? "
                "WHERE user_id=? AND status='active' AND id<>?",
                (_iso(now), int(user_id), sub_id),
            )
            conn.commit()
        finally:
            conn.close()
        return True, "تم تفعيل الخطة.", {"id": sub_id, "plan_code": plan_code, "status": "active"}

    # 2) خطة مدفوعة ⇒ اشتراك «بانتظار الدفع» + فاتورة غير مدفوعة
    conn = get_conn()
    try:
        cur = conn.execute(
            "INSERT INTO subscriptions (user_id, plan_code, status, started_at, ends_at, created_at) "
            "VALUES (?,?,?,NULL,NULL,?)",
            (int(user_id), plan_code, "pending", _iso(now)),
        )
        sub_id = int(cur.lastrowid)
        conn.commit()
    finally:
        conn.close()

    invoice = _issue_invoice(user_id, sub_id, price, method, f"اشتراك {plan['name']}")
    if invoice is None:
        return False, "تعذّر إنشاء الفاتورة.", None
    return True, (
        f"أُنشئت فاتورة بمبلغ {price} {CURRENCY} برقم {invoice['number']}. "
        "أكمل الدفع ثم يفعّل المشرف الاشتراك."
    ), {"id": sub_id, "plan_code": plan_code, "status": "pending", "invoice": invoice}


def cancel_subscription(user_id: int) -> Tuple[bool, str]:
    conn = get_conn()
    try:
        cur = conn.execute(
            "UPDATE subscriptions SET status='cancelled', cancelled_at=? "
            "WHERE user_id=? AND status IN ('active','pending')",
            (_iso(_utcnow()), int(user_id)),
        )
        conn.commit()
        if cur.rowcount == 0:
            return False, "لا يوجد اشتراك فعّال لإلغائه."
    finally:
        conn.close()
    return True, "تم إلغاء الاشتراك."


# ─────────────────────────── الفواتير ───────────────────────────

def _next_invoice_number() -> str:
    month = _utcnow().strftime("%Y%m")
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM invoices WHERE number LIKE ?", (f"DZ-{month}-%",)
        ).fetchone()
        seq = int(row["n"]) + 1
    finally:
        conn.close()
    return f"DZ-{month}-{seq:04d}"


def _issue_invoice(user_id: int, subscription_id: Optional[int], amount: int,
                   method: Optional[str], note: str = "") -> Optional[Dict[str, Any]]:
    number = _next_invoice_number()
    conn = get_conn()
    try:
        # حلّ تصادم الأرقام إن حدث تزامن
        for attempt in range(5):
            try:
                cur = conn.execute(
                    "INSERT INTO invoices (number, user_id, subscription_id, amount_dzd, total_dzd, "
                    "status, method, issued_at, note) VALUES (?,?,?,?,?,?,?,?,?)",
                    (number, int(user_id), subscription_id, int(amount), int(amount),
                     "unpaid", method, _iso(_utcnow()), note),
                )
                conn.commit()
                invoice_id = int(cur.lastrowid)
                break
            except sqlite3.IntegrityError:
                number = _next_invoice_number() + f"-{attempt + 2}"
        else:
            return None
        row = conn.execute("SELECT * FROM invoices WHERE id=?", (invoice_id,)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def _mark_invoice_paid(invoice_id: int, method: str, reference: str = "") -> Tuple[bool, str]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM invoices WHERE id=?", (int(invoice_id),)).fetchone()
        if row is None:
            return False, "الفاتورة غير موجودة."
        if row["status"] == "paid":
            return False, "الفاتورة مدفوعة مسبقاً."
        if row["status"] == "void":
            return False, "الفاتورة مُلغاة."
        now = _utcnow()
        conn.execute(
            "UPDATE invoices SET status='paid', paid_at=?, method=?, note=COALESCE(note,'')||? WHERE id=?",
            (_iso(now), method, f" | دفع: {reference}" if reference else "", int(invoice_id)),
        )
        sub_id = row["subscription_id"]
        if sub_id:
            sub = conn.execute("SELECT * FROM subscriptions WHERE id=?", (int(sub_id),)).fetchone()
            if sub and sub["status"] == "pending":
                plan = get_plan(sub["plan_code"])
                period = int(plan["period_days"]) if plan else PLAN_PERIOD_DAYS
                conn.execute(
                    "UPDATE subscriptions SET status='active', started_at=?, ends_at=? WHERE id=?",
                    (_iso(now), _iso(now + timedelta(days=period)), int(sub_id)),
                )
                # خطة واحدة فعّالة لكل مستخدم — إلغاء الاشتراكات النشطة الأخرى
                conn.execute(
                    "UPDATE subscriptions SET status='cancelled', cancelled_at=? "
                    "WHERE user_id=? AND status='active' AND id<>?",
                    (_iso(now), int(sub["user_id"]), int(sub_id)),
                )
        conn.commit()
    finally:
        conn.close()
    return True, "تم تأكيد الدفع وتفعيل الاشتراك."


def issue_service_invoice(user_id: int, amount_dzd: int, note: str,
                          method: Optional[str] = None) -> Optional[Dict[str, Any]]:
    """فاتورة خدمة (استشارة/دراسة) — بلا اشتراك، تبقى `unpaid` حتى يؤكّد المشرف الدفع.

    أُضيفت في v25.17 لتفادي جدول دفع موازٍ: كل خدمة تمرّ عبر نفس مسار الفواتير.
    """
    if int(amount_dzd) <= 0:
        return None
    return _issue_invoice(int(user_id), None, int(amount_dzd), method, note=note)


def pay_invoice(invoice_id: int, method: str = "manual_cash", reference: str = "") -> Tuple[bool, str]:
    if method not in PAY_METHODS:
        return False, "طريقة دفع غير معروفة."
    return _mark_invoice_paid(invoice_id, method, reference)


def void_invoice(invoice_id: int) -> Tuple[bool, str]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT status FROM invoices WHERE id=?", (int(invoice_id),)).fetchone()
        if row is None:
            return False, "الفاتورة غير موجودة."
        if row["status"] == "paid":
            return False, "لا يمكن إلغاء فاتورة مدفوعة — أصدر إشعاراً دائناً (لم يُنفَّذ بعد)."
        conn.execute("UPDATE invoices SET status='void' WHERE id=?", (int(invoice_id),))
        conn.commit()
    finally:
        conn.close()
    return True, "أُلغيت الفاتورة."


def get_invoice(invoice_id: int) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM invoices WHERE id=?", (int(invoice_id),)).fetchone()
        return dict(row) if row else None
    finally:
        conn.close()


def invoices_for(user_id: int, limit: int = 100) -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM invoices WHERE user_id=? ORDER BY id DESC LIMIT ?", (int(user_id), int(limit))
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def all_invoices(status: Optional[str] = None, limit: int = 200) -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        if status in INV_STATUS:
            rows = conn.execute(
                "SELECT * FROM invoices WHERE status=? ORDER BY id DESC LIMIT ?", (status, int(limit))
            ).fetchall()
        else:
            rows = conn.execute("SELECT * FROM invoices ORDER BY id DESC LIMIT ?", (int(limit),)).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ─────────────────────────── الاستهلاك والحصص ───────────────────────────

def usage_used(user_id: int, kind: str, since: Optional[str] = None) -> int:
    conn = get_conn()
    try:
        if since:
            row = conn.execute(
                "SELECT COALESCE(SUM(qty),0) AS n FROM usage_events WHERE user_id=? AND kind=? AND created_at>=?",
                (int(user_id), kind, since),
            ).fetchone()
        else:
            row = conn.execute(
                "SELECT COALESCE(SUM(qty),0) AS n FROM usage_events WHERE user_id=? AND kind=?",
                (int(user_id), kind),
            ).fetchone()
        return int(row["n"]) if row else 0
    finally:
        conn.close()


def check_quota(user_id: int, kind: str, qty: int = 1) -> Tuple[bool, str, int, int]:
    """يعيد (مسموح، رسالة، مستهلك، حد). الحد = -1 يعني غير محدود."""
    if kind not in USAGE_KINDS:
        return False, "نوع استهلاك غير معروف.", 0, 0
    sub = get_active_subscription(user_id)
    if sub is None:
        return False, "لا يوجد اشتراك فعّال — اختر خطة أولاً.", 0, 0
    quota = int((sub["plan"] or {}).get("quotas", {}).get(kind, 0))
    start = sub.get("started_at")
    used = usage_used(user_id, kind, since=start)
    if quota == -1:
        return True, "غير محدود", used, -1
    if used + qty > quota:
        return False, (
            f"انتهت حصّتك من «{USAGE_KINDS[kind]}» ({used}/{quota}). "
            "رقِّ خطتك أو انتظر تجديد الاشتراك."
        ), used, quota
    return True, f"متبقٍ {quota - used - qty}", used, quota


def consume(user_id: int, kind: str, qty: int = 1, meta: str = "") -> Tuple[bool, str, int, int]:
    """يسجّل استهلاكاً بعد فحص الحصة. يعيد (نُفِّذ، رسالة، مستهلك، حد)."""
    allowed, msg, used, limit = check_quota(user_id, kind, qty)
    if not allowed:
        return False, msg, used, limit
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO usage_events (user_id, kind, qty, meta, created_at) VALUES (?,?,?,?,?)",
            (int(user_id), kind, int(qty), (meta or "")[:400], _iso(_utcnow())),
        )
        conn.commit()
    finally:
        conn.close()
    return True, msg, used + int(qty), limit


def usage_summary(user_id: int) -> Dict[str, Any]:
    sub = get_active_subscription(user_id)
    if sub is None:
        return {"plan": None, "started_at": None, "ends_at": None, "items": []}
    quotas = (sub["plan"] or {}).get("quotas", {})
    start = sub.get("started_at")
    items = []
    for kind, label in USAGE_KINDS.items():
        limit = int(quotas.get(kind, 0))
        used = usage_used(user_id, kind, since=start)
        if limit == 0 and used == 0:
            continue  # غير مشمول في الخطة
        items.append({
            "kind": kind, "label": label, "used": used, "limit": limit,
            "pct": 100 if limit == -1 else (min(100, int(used * 100 / limit)) if limit else 0),
        })
    return {
        "plan": sub["plan"],
        "started_at": sub.get("started_at"),
        "ends_at": sub.get("ends_at"),
        "items": items,
    }


# ─────────────────────────── الإيراد ───────────────────────────

def revenue_summary() -> Dict[str, Any]:
    conn = get_conn()
    try:
        total = conn.execute("SELECT COALESCE(SUM(total_dzd),0) AS s FROM invoices WHERE status='paid'").fetchone()["s"]
        count = conn.execute("SELECT COUNT(*) AS n FROM invoices WHERE status='paid'").fetchone()["n"]
        pending = conn.execute("SELECT COALESCE(SUM(total_dzd),0) AS s FROM invoices WHERE status='unpaid'").fetchone()["s"]
        pending_n = conn.execute("SELECT COUNT(*) AS n FROM invoices WHERE status='unpaid'").fetchone()["n"]
        by_month = [
            {"month": r["m"], "total": r["s"], "count": r["n"]}
            for r in conn.execute(
                "SELECT substr(paid_at,1,7) AS m, COALESCE(SUM(total_dzd),0) AS s, COUNT(*) AS n "
                "FROM invoices WHERE status='paid' GROUP BY m ORDER BY m DESC LIMIT 12"
            ).fetchall()
        ]
        active_subs = conn.execute("SELECT COUNT(*) AS n FROM subscriptions WHERE status='active'").fetchone()["n"]
        return {
            "paid_total_dzd": int(total), "paid_count": int(count),
            "unpaid_total_dzd": int(pending), "unpaid_count": int(pending_n),
            "active_subscriptions": int(active_subs), "by_month": by_month,
        }
    finally:
        conn.close()


def subscription_history(user_id: int, limit: int = 20) -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM subscriptions WHERE user_id=? ORDER BY id DESC LIMIT ?",
            (int(user_id), int(limit)),
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# التهيئة عند الاستيراد
# محروسة: فشل إنشاء/فتح قاعدة الفوترة (صلاحية/قفل/قرص) لا يجوز أن يمنع إقلاع المنصة.
try:
    init_billing_db()
    BILLING_DB_READY = True
except Exception as _billing_init_error:  # noqa: BLE001
    BILLING_DB_READY = False
    BILLING_INIT_ERROR = str(_billing_init_error)[:200]
