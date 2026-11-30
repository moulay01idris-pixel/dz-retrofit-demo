# -*- coding: utf-8 -*-
# dz_consultancy_dz.py — DZ-RetroFit v25.17 — نواة مركز الاستشارات ودراسات المشاريع
#
# المسؤولية الوحيدة: البيانات والحالات والصلاحيات. لا Streamlit هنا إطلاقاً.
# القاعدة الحاكمة: **fail-closed** — لا تُقبل استشارة ولا تُسند دراسة إلا بفاتورة **مدفوعة**
# مرتبطة في `billing_dz` (لا جدول دفع موازٍ، ولا تأكيد دفع من داخل هذه الوحدة).
#
# ملف قاعدة مستقل: ~/Desktop/karami_vault_files/dz_consultancy.db
#   (يُتجاوز في الاختبار بـ DZ_CONSULTANCY_DB)
from __future__ import annotations

import hashlib
import os
import sqlite3
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Tuple

import billing_dz as B

_DEFAULT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "karami_vault_files")
DB_PATH = os.environ.get("DZ_CONSULTANCY_DB") or os.path.join(_DEFAULT_DIR, "dz_consultancy.db")

# ─────────────────────────── الثوابت ───────────────────────────

STUDY_TYPES: Dict[str, str] = {
    "feasibility": "دراسة جدوى أولية",
    "technical": "دراسة تقنية وقابلية التصنيع",
    "financial": "دراسة التكاليف والمالية",
    "investor_pack": "ملف جاهزية للممولين",
}

CONSULT_TYPES: Dict[str, str] = {
    "video": "جلسة مرئية",
    "audio": "جلسة صوتية",
    "written": "استشارة كتابية",
}

SPECIALTIES: Dict[str, str] = {
    "civil": "هندسة مدنية وترميم",
    "ip": "براءات اختراع وملكية صناعية",
    "commercial": "قانون تجاري وعقود",
    "economy": "اقتصاد وتمويل",
    "manufacturing": "تصنيع وإنتاج",
}

CONSULT_STATUS: Dict[str, str] = {
    "pending": "بانتظار المراجعة",
    "quoted": "سُعِّرت — بانتظار الدفع",
    "accepted": "مقبولة (مدفوعة)",
    "completed": "منجزة",
    "cancelled": "ملغاة",
}

STUDY_STATUS: Dict[str, str] = {
    "submitted": "1) طلب مقدَّم",
    "reviewed": "2) مراجعة أولية",
    "priced": "3) سُعِّرت — بانتظار الدفع",
    "paid": "4) مدفوعة",
    "assigned": "5) مُسندة لفريق",
    "in_progress": "6) قيد التنفيذ",
    "delivered": "7) مُسلَّمة",
    "cancelled": "ملغاة",
}

# انتقالات مسموحة فقط — أي حالة غير مذكورة مرفوضة (لا قفز مراحل)
CONSULT_FLOW: Dict[str, Tuple[str, ...]] = {
    # «quoted» تُبلَغ فقط عبر set_request_price (تسعير + فاتورة في خطوة واحدة)
    "pending": ("cancelled",),
    "quoted": ("accepted", "cancelled"),
    "accepted": ("completed", "cancelled"),
    "completed": (),
    "cancelled": (),
}

STUDY_FLOW: Dict[str, Tuple[str, ...]] = {
    "submitted": ("reviewed", "cancelled"),
    "reviewed": ("priced", "cancelled"),
    "priced": ("paid", "cancelled"),
    "paid": ("assigned", "cancelled"),
    "assigned": ("in_progress", "cancelled"),
    "in_progress": ("delivered",),
    "delivered": (),
    "cancelled": (),
}

# الحالة التي لا تُبلَغ إلا بدفع مؤكَّد
PAID_REQUIRED_CONSULT = "accepted"
PAID_REQUIRED_STUDY = ("paid", "assigned", "in_progress", "delivered")


# ─────────────────────────── أدوات عامة ───────────────────────────

def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_conn() -> sqlite3.Connection:
    parent = os.path.dirname(os.path.abspath(DB_PATH))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db() -> None:
    """ينشئ الجداول إن لم توجد (متكرّر وآمن)."""
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS experts (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id         INTEGER NOT NULL UNIQUE,
                full_name       TEXT    NOT NULL,
                specialty       TEXT    NOT NULL,
                bio             TEXT,
                hourly_rate_dzd REAL    DEFAULT 1500.0,
                rating          REAL    DEFAULT 5.0,
                is_active       INTEGER DEFAULT 1,
                verified_by     INTEGER,
                verified_at     TEXT,
                created_at      TEXT    NOT NULL
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS consult_requests (
                id                INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id         INTEGER NOT NULL,
                expert_id         INTEGER,
                title             TEXT    NOT NULL,
                description       TEXT    NOT NULL,
                consultation_type TEXT    DEFAULT 'video',
                preferred_date    TEXT,
                budget_dzd        REAL,
                price_dzd         INTEGER,
                status            TEXT    DEFAULT 'pending',
                invoice_id        INTEGER,
                admin_note        TEXT,
                created_at        TEXT    NOT NULL,
                updated_at        TEXT    NOT NULL,
                FOREIGN KEY(expert_id) REFERENCES experts(id)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS studies (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                client_id     INTEGER NOT NULL,
                study_type    TEXT    NOT NULL,
                title         TEXT    NOT NULL,
                description   TEXT    NOT NULL,
                sector        TEXT,
                stage         TEXT    DEFAULT 'submitted',
                price_dzd     INTEGER,
                invoice_id    INTEGER,
                lead_expert_id INTEGER,
                report_note   TEXT,
                delivered_by  INTEGER,
                delivered_at  TEXT,
                created_at    TEXT    NOT NULL,
                updated_at    TEXT    NOT NULL,
                FOREIGN KEY(lead_expert_id) REFERENCES experts(id)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS study_milestones (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                study_id   INTEGER NOT NULL,
                stage      TEXT    NOT NULL,
                note       TEXT,
                actor_id   INTEGER,
                created_at TEXT    NOT NULL,
                FOREIGN KEY(study_id) REFERENCES studies(id)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS study_files (
                id          INTEGER PRIMARY KEY AUTOINCREMENT,
                study_id    INTEGER NOT NULL,
                filename    TEXT    NOT NULL,
                path        TEXT    NOT NULL,
                sha256      TEXT,
                size_bytes  INTEGER,
                uploaded_by INTEGER,
                created_at  TEXT    NOT NULL,
                FOREIGN KEY(study_id) REFERENCES studies(id)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS service_invoices (
                id           INTEGER PRIMARY KEY AUTOINCREMENT,
                service_type TEXT    NOT NULL,
                ref_id       INTEGER NOT NULL,
                user_id      INTEGER NOT NULL,
                invoice_id   INTEGER NOT NULL UNIQUE,
                amount_dzd   INTEGER NOT NULL,
                created_at   TEXT    NOT NULL,
                UNIQUE(service_type, ref_id)
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id         INTEGER PRIMARY KEY AUTOINCREMENT,
                entity     TEXT    NOT NULL,
                entity_id  INTEGER,
                action     TEXT    NOT NULL,
                actor_id   INTEGER,
                detail     TEXT,
                created_at TEXT    NOT NULL
            )
            """
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_req_client ON consult_requests(client_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_req_status ON consult_requests(status)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_study_client ON studies(client_id)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_study_stage ON studies(stage)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_audit_entity ON audit_log(entity, entity_id)")
        conn.commit()
    finally:
        conn.close()


def _audit(conn: sqlite3.Connection, entity: str, entity_id: Optional[int],
           action: str, actor_id: Optional[int], detail: str = "") -> None:
    conn.execute(
        "INSERT INTO audit_log (entity, entity_id, action, actor_id, detail, created_at) "
        "VALUES (?,?,?,?,?,?)",
        (entity, entity_id, action, actor_id, detail[:400], _now()),
    )


# ─────────────────────────── الخبراء ───────────────────────────

def add_expert(user_id: int, full_name: str, specialty: str, bio: str = "",
               hourly_rate_dzd: float = 1500.0, actor_id: Optional[int] = None) -> Tuple[bool, str, Optional[int]]:
    """يُسجّل خبيراً. التصديق يتم هنا فقط (لا إسناد ذاتي ولا تسجيل بلا مدخل)."""
    name = (full_name or "").strip()
    if len(name) < 3:
        return False, "اسم الخبير قصير جداً.", None
    if specialty not in SPECIALTIES:
        return False, "تخصص غير معروف.", None
    try:
        init_db()
        conn = get_conn()
        try:
            cur = conn.execute(
                "INSERT INTO experts (user_id, full_name, specialty, bio, hourly_rate_dzd, "
                "rating, is_active, verified_by, verified_at, created_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (int(user_id), name, specialty, (bio or "").strip()[:600],
                 float(hourly_rate_dzd), 5.0, 1, actor_id, _now(), _now()),
            )
            eid = int(cur.lastrowid)
            _audit(conn, "expert", eid, "add", actor_id, f"verified expert: {name}")
            conn.commit()
            return True, "أُضيف الخبير.", eid
        finally:
            conn.close()
    except sqlite3.IntegrityError:
        return False, "هذا الحساب مسجَّل كخبير مسبقاً.", None
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر الحفظ: {type(exc).__name__}", None


def list_experts(active_only: bool = True) -> List[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            q = "SELECT * FROM experts"
            if active_only:
                q += " WHERE is_active = 1"
            q += " ORDER BY specialty, full_name"
            return [dict(r) for r in conn.execute(q).fetchall()]
        finally:
            conn.close()
    except Exception:
        return []


def get_expert(expert_id: int) -> Optional[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM experts WHERE id = ?", (int(expert_id),)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
    except Exception:
        return None


def expert_for_user(user_id: int) -> Optional[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM experts WHERE user_id = ?", (int(user_id),)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
    except Exception:
        return None


def set_expert_active(expert_id: int, active: bool, actor_id: Optional[int] = None) -> Tuple[bool, str]:
    try:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE experts SET is_active = ? WHERE id = ?", (1 if active else 0, int(expert_id))
            )
            _audit(conn, "expert", int(expert_id), "activate" if active else "deactivate", actor_id)
            conn.commit()
            return True, "تم التحديث."
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر التحديث: {type(exc).__name__}"


# ─────────────────────────── طلبات الاستشارة ───────────────────────────

def create_request(client_id: int, title: str, description: str,
                   consultation_type: str = "video", preferred_date: str = "",
                   budget_dzd: Optional[float] = None,
                   expert_id: Optional[int] = None) -> Tuple[bool, str, Optional[int]]:
    t = (title or "").strip()
    d = (description or "").strip()
    if len(t) < 5:
        return False, "العنوان قصير (5 أحرف على الأقل).", None
    if len(d) < 20:
        return False, "الوصف قصير (20 حرفاً على الأقل).", None
    if consultation_type not in CONSULT_TYPES:
        return False, "نوع استشارة غير معروف.", None
    try:
        init_db()
        conn = get_conn()
        try:
            cur = conn.execute(
                "INSERT INTO consult_requests (client_id, expert_id, title, description, "
                "consultation_type, preferred_date, budget_dzd, status, created_at, updated_at) "
                "VALUES (?,?,?,?,?,?,?,?,?,?)",
                (int(client_id), expert_id, t[:160], d[:4000], consultation_type,
                 (preferred_date or "")[:40], budget_dzd, "pending", _now(), _now()),
            )
            rid = int(cur.lastrowid)
            _audit(conn, "consult", rid, "create", client_id, t[:120])
            conn.commit()
            return True, "أُرسل الطلب ويُراجع من الإدارة.", rid
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر الحفظ: {type(exc).__name__}", None


def get_request(req_id: int) -> Optional[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM consult_requests WHERE id = ?", (int(req_id),)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
    except Exception:
        return None


def requests_for_user(user_id: int) -> List[Dict[str, Any]]:
    """كل ما يملك المستخدم رؤيته: طلباته + الطلبات المُسندة إليه كخبير."""
    try:
        init_db()
        conn = get_conn()
        try:
            exp = conn.execute("SELECT id FROM experts WHERE user_id = ?", (int(user_id),)).fetchone()
            rows = conn.execute(
                "SELECT * FROM consult_requests WHERE client_id = ? "
                "OR expert_id = ? ORDER BY id DESC",
                (int(user_id), int(exp["id"]) if exp else -1),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()
    except Exception:
        return []


def all_requests(status: Optional[str] = None, limit: int = 200) -> List[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            q = "SELECT * FROM consult_requests"
            args: List[Any] = []
            if status:
                q += " WHERE status = ?"
                args.append(status)
            q += " ORDER BY id DESC LIMIT ?"
            args.append(int(limit))
            return [dict(r) for r in conn.execute(q, args).fetchall()]
        finally:
            conn.close()
    except Exception:
        return []


def _invoice_paid(invoice_id: Optional[int]) -> bool:
    if not invoice_id:
        return False
    inv = B.get_invoice(int(invoice_id))
    return bool(inv) and inv.get("status") == "paid"


def issue_invoice(service_type: str, ref_id: int, user_id: int, amount_dzd: int,
                  note: str, actor_id: Optional[int] = None) -> Tuple[bool, str, Optional[int]]:
    """يُصدر فاتورة خدمة واحدة فقط لكل مرجع (لا ازدواج محاسبة)."""
    if service_type not in ("consult", "study"):
        return False, "نوع خدمة غير معروف.", None
    if int(amount_dzd) <= 0:
        return False, "المبلغ يجب أن يكون أكبر من صفر.", None
    try:
        init_db()
        conn = get_conn()
        try:
            exists = conn.execute(
                "SELECT invoice_id FROM service_invoices WHERE service_type = ? AND ref_id = ?",
                (service_type, int(ref_id)),
            ).fetchone()
            if exists:
                return False, f"لهذا المرجع فاتورة سابقة (رقم {exists['invoice_id']}).", int(exists["invoice_id"])
        finally:
            conn.close()

        inv = B.issue_service_invoice(int(user_id), int(amount_dzd), note)
        if not inv:
            return False, "تعذّر إصدار الفاتورة.", None
        inv_id = int(inv["id"])

        conn = get_conn()
        try:
            conn.execute(
                "INSERT INTO service_invoices (service_type, ref_id, user_id, invoice_id, "
                "amount_dzd, created_at) VALUES (?,?,?,?,?,?)",
                (service_type, int(ref_id), int(user_id), inv_id, int(amount_dzd), _now()),
            )
            _audit(conn, service_type, int(ref_id), "invoice", actor_id, f"invoice={inv_id} amount={amount_dzd}")
            conn.commit()
        finally:
            conn.close()
        return True, f"أُصدرت الفاتورة {inv['number']} بمبلغ {int(amount_dzd)} دج (غير مدفوعة).", inv_id
    except sqlite3.IntegrityError:
        return False, "الفاتورة مرتبطة مسبقاً.", None
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر الإصدار: {type(exc).__name__}", None


def set_request_price(req_id: int, price_dzd: int, actor_id: Optional[int] = None) -> Tuple[bool, str]:
    """التسعير: يضبط السعر ويُصدر الفاتورة وينقل الحالة إلى quoted — في خطوة واحدة."""
    req = get_request(req_id)
    if not req:
        return False, "الطلب غير موجود."
    if req["status"] not in ("pending", "quoted"):
        return False, f"لا يمكن التسعير في الحالة «{CONSULT_STATUS.get(req['status'], req['status'])}»."
    ok, msg, inv_id = issue_invoice(
        "consult", int(req_id), int(req["client_id"]), int(price_dzd),
        note=f"استشارة #{req_id}: {req['title'][:80]}", actor_id=actor_id,
    )
    try:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE consult_requests SET price_dzd = ?, invoice_id = ?, status = 'quoted', "
                "updated_at = ? WHERE id = ?",
                (int(price_dzd), inv_id, _now(), int(req_id)),
            )
            _audit(conn, "consult", int(req_id), "price", actor_id, f"price={price_dzd}")
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر التسعير: {type(exc).__name__}"
    return ok, msg


def set_request_status(req_id: int, new_status: str,
                       actor_id: Optional[int] = None, note: str = "") -> Tuple[bool, str]:
    """نقل الحالة مع فرض الترتيب وشرط الدفع (fail-closed)."""
    req = get_request(req_id)
    if not req:
        return False, "الطلب غير موجود."
    cur = req["status"]
    if new_status not in CONSULT_STATUS:
        return False, "حالة غير معروفة."
    if new_status not in CONSULT_FLOW.get(cur, ()):
        return False, f"انتقال غير مسموح: {CONSULT_STATUS.get(cur, cur)} ← {CONSULT_STATUS.get(new_status, new_status)}."
    if new_status == PAID_REQUIRED_CONSULT and not _invoice_paid(req.get("invoice_id")):
        return False, "لا تُقبل الاستشارة قبل تأكيد الدفع (فاتورة غير مدفوعة)."
    try:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE consult_requests SET status = ?, admin_note = COALESCE(?, admin_note), "
                "updated_at = ? WHERE id = ?",
                (new_status, (note or None), _now(), int(req_id)),
            )
            _audit(conn, "consult", int(req_id), f"status:{new_status}", actor_id, note[:200])
            conn.commit()
            return True, "تم تحديث الحالة."
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر التحديث: {type(exc).__name__}"


def assign_request(req_id: int, expert_id: int, actor_id: Optional[int] = None) -> Tuple[bool, str]:
    exp = get_expert(expert_id)
    if not exp or not exp.get("is_active"):
        return False, "الخبير غير موجود أو غير فعّال."
    req = get_request(req_id)
    if not req:
        return False, "الطلب غير موجود."
    if int(exp["user_id"]) == int(req["client_id"]):
        return False, "لا يُسند الطلب إلى صاحبه."
    try:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE consult_requests SET expert_id = ?, updated_at = ? WHERE id = ?",
                (int(expert_id), _now(), int(req_id)),
            )
            _audit(conn, "consult", int(req_id), "assign", actor_id, f"expert={expert_id}")
            conn.commit()
            return True, "أُسند الطلب."
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر الإسناد: {type(exc).__name__}"


# ─────────────────────────── الدراسات الكبرى ───────────────────────────

def create_study(client_id: int, study_type: str, title: str, description: str,
                 sector: str = "") -> Tuple[bool, str, Optional[int]]:
    if study_type not in STUDY_TYPES:
        return False, "نوع دراسة غير معروف.", None
    t = (title or "").strip()
    d = (description or "").strip()
    if len(t) < 5:
        return False, "عنوان الدراسة قصير.", None
    if len(d) < 40:
        return False, "وصف الدراسة قصير (40 حرفاً على الأقل).", None
    try:
        init_db()
        conn = get_conn()
        try:
            cur = conn.execute(
                "INSERT INTO studies (client_id, study_type, title, description, sector, stage, "
                "created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                (int(client_id), study_type, t[:160], d[:6000], (sector or "")[:80],
                 "submitted", _now(), _now()),
            )
            sid = int(cur.lastrowid)
            conn.execute(
                "INSERT INTO study_milestones (study_id, stage, note, actor_id, created_at) "
                "VALUES (?,?,?,?,?)",
                (sid, "submitted", "استلام الطلب", client_id, _now()),
            )
            _audit(conn, "study", sid, "create", client_id, t[:120])
            conn.commit()
            return True, "أُرسل طلب الدراسة.", sid
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر الحفظ: {type(exc).__name__}", None


def get_study(study_id: int) -> Optional[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM studies WHERE id = ?", (int(study_id),)).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
    except Exception:
        return None


def studies_for_user(user_id: int) -> List[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            exp = conn.execute("SELECT id FROM experts WHERE user_id = ?", (int(user_id),)).fetchone()
            rows = conn.execute(
                "SELECT * FROM studies WHERE client_id = ? OR lead_expert_id = ? ORDER BY id DESC",
                (int(user_id), int(exp["id"]) if exp else -1),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()
    except Exception:
        return []


def all_studies(stage: Optional[str] = None, limit: int = 200) -> List[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            q = "SELECT * FROM studies"
            args: List[Any] = []
            if stage:
                q += " WHERE stage = ?"
                args.append(stage)
            q += " ORDER BY id DESC LIMIT ?"
            args.append(int(limit))
            return [dict(r) for r in conn.execute(q, args).fetchall()]
        finally:
            conn.close()
    except Exception:
        return []


def milestones(study_id: int) -> List[Dict[str, Any]]:
    try:
        conn = get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM study_milestones WHERE study_id = ? ORDER BY id", (int(study_id),)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()
    except Exception:
        return []


def advance_study(study_id: int, new_stage: str, actor_id: Optional[int] = None,
                  note: str = "") -> Tuple[bool, str]:
    """نقل مرحلة مع فرض الترتيب وشرط الدفع — لا قفز مراحل."""
    st = get_study(study_id)
    if not st:
        return False, "الدراسة غير موجودة."
    cur = st["stage"]
    if new_stage not in STUDY_STATUS:
        return False, "مرحلة غير معروفة."
    if new_stage not in STUDY_FLOW.get(cur, ()):
        return False, f"انتقال غير مسموح: {STUDY_STATUS.get(cur, cur)} ← {STUDY_STATUS.get(new_stage, new_stage)}."
    if new_stage in PAID_REQUIRED_STUDY and not _invoice_paid(st.get("invoice_id")):
        return False, "مرحلة تتطلب فاتورة مدفوعة — الدفع غير مؤكَّد."
    if new_stage == "assigned" and not st.get("lead_expert_id"):
        return False, "أسند الدراسة إلى خبير قبل هذه المرحلة."
    if new_stage == "delivered" and not (note or "").strip():
        return False, "التسليم يتطلب ملاحظة/ملخص التسليم."
    try:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE studies SET stage = ?, updated_at = ? WHERE id = ?",
                (new_stage, _now(), int(study_id)),
            )
            conn.execute(
                "INSERT INTO study_milestones (study_id, stage, note, actor_id, created_at) "
                "VALUES (?,?,?,?,?)",
                (int(study_id), new_stage, note[:400], actor_id, _now()),
            )
            if new_stage == "delivered":
                conn.execute(
                    "UPDATE studies SET report_note = ?, delivered_by = ?, delivered_at = ? WHERE id = ?",
                    (note[:2000], actor_id, _now(), int(study_id)),
                )
            _audit(conn, "study", int(study_id), f"stage:{new_stage}", actor_id, note[:200])
            conn.commit()
            return True, "تم نقل المرحلة."
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر النقل: {type(exc).__name__}"


def price_study(study_id: int, price_dzd: int, actor_id: Optional[int] = None) -> Tuple[bool, str]:
    st = get_study(study_id)
    if not st:
        return False, "الدراسة غير موجودة."
    if st["stage"] != "reviewed":
        return False, "التسعير يأتي بعد المراجعة الأولية فقط."
    ok, msg, inv_id = issue_invoice(
        "study", int(study_id), int(st["client_id"]), int(price_dzd),
        note=f"{STUDY_TYPES.get(st['study_type'], 'دراسة')} #{study_id}: {st['title'][:70]}",
        actor_id=actor_id,
    )
    if not ok:
        return False, msg
    try:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE studies SET price_dzd = ?, invoice_id = ?, stage = 'priced', updated_at = ? "
                "WHERE id = ?",
                (int(price_dzd), inv_id, _now(), int(study_id)),
            )
            conn.execute(
                "INSERT INTO study_milestones (study_id, stage, note, actor_id, created_at) "
                "VALUES (?,?,?,?,?)",
                (int(study_id), "priced", f"{int(price_dzd)} دج", actor_id, _now()),
            )
            _audit(conn, "study", int(study_id), "price", actor_id, f"price={price_dzd}")
            conn.commit()
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر التسعير: {type(exc).__name__}"
    return True, msg


def assign_study(study_id: int, expert_id: int, actor_id: Optional[int] = None) -> Tuple[bool, str]:
    exp = get_expert(expert_id)
    st = get_study(study_id)
    if not st:
        return False, "الدراسة غير موجودة."
    if not exp or not exp.get("is_active"):
        return False, "الخبير غير موجود أو غير فعّال."
    if int(exp["user_id"]) == int(st["client_id"]):
        return False, "لا تُسند الدراسة إلى صاحبها."
    if st["stage"] not in ("paid", "assigned"):
        return False, "الإسناد يكون بعد تأكيد الدفع."
    try:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE studies SET lead_expert_id = ?, updated_at = ? WHERE id = ?",
                (int(expert_id), _now(), int(study_id)),
            )
            _audit(conn, "study", int(study_id), "assign", actor_id, f"expert={expert_id}")
            conn.commit()
            return True, "أُسندت الدراسة."
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر الإسناد: {type(exc).__name__}"


# ─────────────────────────── ملفات الدراسة ───────────────────────────

def files_dir() -> str:
    d = os.path.join(_DEFAULT_DIR, "consultancy_files")
    os.makedirs(d, exist_ok=True)
    return d


def save_study_file(study_id: int, filename: str, data: bytes,
                    uploaded_by: Optional[int] = None) -> Tuple[bool, str]:
    """يحفظ ملفاً بحجم محدود ويُسجّله (اسم + بصمة + حجم + رافع)."""
    if not data:
        return False, "ملف فارغ."
    if len(data) > 8 * 1024 * 1024:
        return False, "الحد الأقصى 8 ميغابايت."
    safe = "".join(ch for ch in os.path.basename(filename or "file") if ch.isalnum() or ch in "._- ")[:80]
    if not safe:
        safe = "file.bin"
    try:
        conn = get_conn()
        try:
            cnt = conn.execute(
                "SELECT COUNT(*) AS n FROM study_files WHERE study_id = ?", (int(study_id),)
            ).fetchone()["n"]
        finally:
            conn.close()
        if int(cnt) >= 20:
            return False, "الحد 20 ملفاً لكل دراسة."
        target = os.path.join(files_dir(), f"study{int(study_id)}_{int(cnt) + 1}_{safe}")
        with open(target, "wb") as fh:
            fh.write(data)
        digest = hashlib.sha256(data).hexdigest()
        conn = get_conn()
        try:
            conn.execute(
                "INSERT INTO study_files (study_id, filename, path, sha256, size_bytes, "
                "uploaded_by, created_at) VALUES (?,?,?,?,?,?,?)",
                (int(study_id), safe, target, digest, len(data), uploaded_by, _now()),
            )
            _audit(conn, "study", int(study_id), "file", uploaded_by, safe)
            conn.commit()
        finally:
            conn.close()
        return True, f"حُفظ الملف ({len(data)} بايت)."
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر الحفظ: {type(exc).__name__}"


def study_files(study_id: int) -> List[Dict[str, Any]]:
    try:
        conn = get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM study_files WHERE study_id = ? ORDER BY id", (int(study_id),)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()
    except Exception:
        return []


# ─────────────────────────── الصلاحيات ───────────────────────────

def is_admin(user: Optional[Dict[str, Any]]) -> bool:
    return bool(user) and user.get("role") == "admin"


def can_view_consult(user: Optional[Dict[str, Any]], req: Optional[Dict[str, Any]]) -> bool:
    if not user or not req:
        return False
    if is_admin(user):
        return True
    if int(req["client_id"]) == int(user["id"]):
        return True
    exp = expert_for_user(int(user["id"]))
    return bool(exp) and req.get("expert_id") == exp["id"]


def can_view_study(user: Optional[Dict[str, Any]], st: Optional[Dict[str, Any]]) -> bool:
    if not user or not st:
        return False
    if is_admin(user):
        return True
    if int(st["client_id"]) == int(user["id"]):
        return True
    exp = expert_for_user(int(user["id"]))
    return bool(exp) and st.get("lead_expert_id") == exp["id"]


def stats() -> Dict[str, int]:
    out = {"consults": 0, "consults_open": 0, "studies": 0, "studies_open": 0,
           "experts": 0, "unpaid": 0}
    try:
        init_db()
        conn = get_conn()
        try:
            out["consults"] = conn.execute("SELECT COUNT(*) c FROM consult_requests").fetchone()["c"]
            out["consults_open"] = conn.execute(
                "SELECT COUNT(*) c FROM consult_requests WHERE status IN ('pending','quoted','accepted')"
            ).fetchone()["c"]
            out["studies"] = conn.execute("SELECT COUNT(*) c FROM studies").fetchone()["c"]
            out["studies_open"] = conn.execute(
                "SELECT COUNT(*) c FROM studies WHERE stage NOT IN ('delivered','cancelled')"
            ).fetchone()["c"]
            out["experts"] = conn.execute("SELECT COUNT(*) c FROM experts WHERE is_active = 1").fetchone()["c"]
            out["unpaid"] = conn.execute(
                "SELECT COUNT(*) c FROM service_invoices si JOIN invoices i ON i.id = si.invoice_id "
                "WHERE i.status <> 'paid'"
            ).fetchone()["c"]
            return out
        finally:
            conn.close()
    except Exception:
        return out


def audit_tail(limit: int = 40) -> List[Dict[str, Any]]:
    try:
        conn = get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM audit_log ORDER BY id DESC LIMIT ?", (int(limit),)
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()
    except Exception:
        return []


# تهيئة آمنة عند الاستيراد (لا تُسقط التطبيق إن فشلت)
try:
    init_db()
except Exception:
    pass
