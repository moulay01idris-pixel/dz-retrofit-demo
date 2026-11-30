# -*- coding: utf-8 -*-
# legal_ops_dz.py — DZ-RetroFit v25.17 — إشعارات إزالة المحتوى + سجل الحوادث
#
# لماذا وحدة مستقلة؟ لأن لها قاعدة وقواعد زمنية خاصة (مهلة الإبلاغ)، ولا علاقة لها
# بالفوترة ولا بالاستشارات. القاعدة: ~/Desktop/karami_vault_files/dz_legal_ops.db
#   (يُتجاوز في الاختبار بـ DZ_LEGAL_OPS_DB)
#
# صدق الصياغة: المهلة (5 أيام) **التزام داخلي معلن** في المنصة، ولا تُغني عن الإبلاغ
# الرسمي للسلطة الوطنية المختصة وفق القانون 18-07 — والصياغة النهائية تحتاج محامياً ⏳.
from __future__ import annotations

import os
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

_DEFAULT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "karami_vault_files")
DB_PATH = os.environ.get("DZ_LEGAL_OPS_DB") or os.path.join(_DEFAULT_DIR, "dz_legal_ops.db")

# ─────────────────────────── الثوابت ───────────────────────────

TAKEDOWN_FLOW: Dict[str, Tuple[str, ...]] = {
    "open": ("reviewing", "rejected"),
    "reviewing": ("removed", "rejected"),
    "removed": (),
    "rejected": (),
}

TAKEDOWN_STATUS: Dict[str, str] = {
    "open": "مُستلَم",
    "reviewing": "قيد الفحص",
    "removed": "أُزيل المحتوى",
    "rejected": "مرفوض (بعد فحص)",
}

INCIDENT_FLOW: Dict[str, Tuple[str, ...]] = {
    "open": ("contained",),
    "contained": ("notified", "closed"),
    "notified": ("closed",),
    "closed": (),
}

INCIDENT_STATUS: Dict[str, str] = {
    "open": "مفتوح — لم يُحتجَب بعد",
    "contained": "مُحتجَب (أُوقف النفاذ)",
    "notified": "أُبلغ المتأثرون/السلطة",
    "closed": "مُقفل",
}

INCIDENT_KINDS: Dict[str, str] = {
    "data_leak": "تسريب بيانات",
    "unauthorized_access": "دخول غير مصرَّح",
    "lost_device": "فقدان جهاز/نسخة",
    "payment_error": "خطأ في الدفع أو الفوترة",
    "content_abuse": "محتوى مسيء أو منتحل",
    "other": "أخرى",
}

SEVERITIES: Dict[str, str] = {
    "low": "منخفض",
    "medium": "متوسط",
    "high": "مرتفع",
}

# المهلة المعلنة داخلياً (أيام) من لحظة العلم بالحادث
NOTIFY_DAYS = 5

BREACH_PROCEDURE = """
**إجراء التعامل مع حادث بيانات (التزام داخلي معلن — ليس نصاً قانونياً):**

1. **الاكتشاف والتسجيل** — يُسجَّل الحادث هنا فوراً: النوع، الخطورة، الوصف، زمن العلم.
2. **الاحتواء** — إيقاف النفاذ (تعطيل الحساب/المفتاح، عزل القاعدة)، ويُسجَّل وقت الاحتواء.
3. **التقييم** — تحديد البيانات والمستخدمين المتأثرين، وما إذا كان الخطر مرتفعاً.
4. **الإبلاغ** — إبلاغ المتأثرين والسلطة الوطنية المختصة **خلال {days} أيام** من العلم
   (مهلة داخلية للمنصة؛ المدة والجهة الرسميتان تحتاجان تأكيد محامٍ ⏳).
5. **الإقفال** — كتابة ما تعلّمناه والإجراء الوقائي الذي أُضيف، ثم إقفال الحادث.

**صدق:** هذه المنصة تعمل محلياً على حاسوب واحد، ولا تملك فريق أمن سيبراني ولا شهادة
امتثال. الإجراء يقلّل الضرر ولا يضمن الحماية الكاملة.
""".strip().format(days=NOTIFY_DAYS)


# ─────────────────────────── أدوات ───────────────────────────

def _now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def get_conn() -> sqlite3.Connection:
    parent = os.path.dirname(os.path.abspath(DB_PATH))
    if parent:
        os.makedirs(parent, exist_ok=True)
    conn = sqlite3.connect(DB_PATH, timeout=15)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS takedowns (
                id             INTEGER PRIMARY KEY AUTOINCREMENT,
                product_id     INTEGER,
                product_label  TEXT,
                claimant_name  TEXT NOT NULL,
                contact        TEXT NOT NULL,
                claim_text     TEXT NOT NULL,
                status         TEXT DEFAULT 'open',
                created_at     TEXT NOT NULL,
                updated_at     TEXT NOT NULL,
                resolved_at    TEXT,
                resolution     TEXT,
                actor_id       INTEGER
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS incidents (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                kind          TEXT NOT NULL,
                severity      TEXT NOT NULL,
                description   TEXT NOT NULL,
                discovered_at TEXT NOT NULL,
                due_at        TEXT NOT NULL,
                contained_at  TEXT,
                notified_at   TEXT,
                closed_at     TEXT,
                status        TEXT DEFAULT 'open',
                action_taken  TEXT,
                actor_id      INTEGER,
                created_at    TEXT NOT NULL
            )
            """
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_takedown_status ON takedowns(status)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_incident_status ON incidents(status)")
        conn.commit()
    finally:
        conn.close()


def _due(discovered_at: str, days: int = NOTIFY_DAYS) -> str:
    try:
        base = datetime.fromisoformat(discovered_at)
    except ValueError:
        base = datetime.now(timezone.utc)
    return (base + timedelta(days=days)).replace(microsecond=0).isoformat()


# ─────────────────────────── إشعارات الإزالة ───────────────────────────

def create_takedown(product_id: Optional[int], product_label: str, claimant_name: str,
                    contact: str, claim_text: str) -> Tuple[bool, str, Optional[int]]:
    """أي شخص يرى محتوى ينتهك حقه يستطيع تقديم إشعار — يُسجَّل ولا يُحذف تلقائياً."""
    name = (claimant_name or "").strip()
    contact_v = (contact or "").strip()
    claim = (claim_text or "").strip()
    if len(name) < 3:
        return False, "الاسم قصير (3 أحرف على الأقل).", None
    if len(contact_v) < 6:
        return False, "أدخل وسيلة تواصل صالحة (بريد أو هاتف) لمراجعة الإشعار.", None
    if len(claim) < 30:
        return False, "اشرح سبب الإشعار (30 حرفاً على الأقل): ما الحق المنتهك؟", None
    try:
        init_db()
        conn = get_conn()
        try:
            cur = conn.execute(
                "INSERT INTO takedowns (product_id, product_label, claimant_name, contact, "
                "claim_text, status, created_at, updated_at) VALUES (?,?,?,?,?,?,?,?)",
                (product_id, (product_label or "")[:160], name[:80], contact_v[:120],
                 claim[:2000], "open", _now(), _now()),
            )
            tid = int(cur.lastrowid)
            conn.commit()
            return True, f"سُجِّل الإشعار برقم #{tid} — يُراجع بشرياً قبل أي إزالة.", tid
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر التسجيل: {type(exc).__name__}", None


def list_takedowns(status: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            q = "SELECT * FROM takedowns"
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


def set_takedown_status(takedown_id: int, new_status: str, actor_id: Optional[int] = None,
                        resolution: str = "") -> Tuple[bool, str]:
    row = None
    try:
        init_db()
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM takedowns WHERE id = ?", (int(takedown_id),)).fetchone()
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر القراءة: {type(exc).__name__}"
    if not row:
        return False, "الإشعار غير موجود."
    cur = row["status"]
    if new_status not in TAKEDOWN_STATUS:
        return False, "حالة غير معروفة."
    if new_status not in TAKEDOWN_FLOW.get(cur, ()):
        return False, (f"انتقال غير مسموح: {TAKEDOWN_STATUS.get(cur, cur)} ← "
                       f"{TAKEDOWN_STATUS.get(new_status, new_status)}.")
    if new_status in ("removed", "rejected") and len((resolution or "").strip()) < 10:
        return False, "اكتب سبب القرار (10 أحرف على الأقل) — لا إزالة ولا رفض بلا تعليل."
    try:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE takedowns SET status = ?, resolution = COALESCE(?, resolution), "
                "actor_id = ?, updated_at = ?, resolved_at = ? WHERE id = ?",
                (new_status, (resolution or None), actor_id, _now(),
                 _now() if new_status in ("removed", "rejected") else None, int(takedown_id)),
            )
            conn.commit()
            return True, "تم تحديث الإشعار."
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر التحديث: {type(exc).__name__}"


# ─────────────────────────── سجل الحوادث ───────────────────────────

def log_incident(kind: str, severity: str, description: str,
                 actor_id: Optional[int] = None,
                 discovered_at: Optional[str] = None) -> Tuple[bool, str, Optional[int]]:
    if kind not in INCIDENT_KINDS:
        return False, "نوع حادث غير معروف.", None
    if severity not in SEVERITIES:
        return False, "خطورة غير معروفة.", None
    desc = (description or "").strip()
    if len(desc) < 30:
        return False, "الوصف قصير (30 حرفاً على الأقل): ماذا حدث؟ ما البيانات المعنية؟", None
    raw = (discovered_at or _now()).strip()
    try:
        found_dt = datetime.fromisoformat(raw)
    except ValueError:
        found_dt = datetime.now(timezone.utc)
    if found_dt.tzinfo is None:
        found_dt = found_dt.replace(tzinfo=timezone.utc)
    found = found_dt.replace(microsecond=0).isoformat()
    try:
        init_db()
        conn = get_conn()
        try:
            cur = conn.execute(
                "INSERT INTO incidents (kind, severity, description, discovered_at, due_at, "
                "status, actor_id, created_at) VALUES (?,?,?,?,?,?,?,?)",
                (kind, severity, desc[:4000], found, _due(found), "open", actor_id, _now()),
            )
            iid = int(cur.lastrowid)
            conn.commit()
            return True, f"سُجِّل الحادث #{iid} — مهلة الإبلاغ الداخلية {NOTIFY_DAYS} أيام.", iid
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر التسجيل: {type(exc).__name__}", None


def list_incidents(status: Optional[str] = None, limit: int = 100) -> List[Dict[str, Any]]:
    try:
        init_db()
        conn = get_conn()
        try:
            q = "SELECT * FROM incidents"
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


def is_overdue(incident: Dict[str, Any]) -> bool:
    """هل تجاوز الحادث مهلة الإبلاغ الداخلية؟ (لا يُحتسب المُقفل ولا المُبلَّغ)."""
    if not incident:
        return False
    if incident.get("status") in ("notified", "closed"):
        return False
    try:
        due = datetime.fromisoformat(str(incident.get("due_at")))
    except ValueError:
        return False
    if due.tzinfo is None:
        due = due.replace(tzinfo=timezone.utc)
    return datetime.now(timezone.utc) > due


def set_incident_status(incident_id: int, new_status: str, actor_id: Optional[int] = None,
                        action_taken: str = "") -> Tuple[bool, str]:
    row = None
    try:
        conn = get_conn()
        try:
            row = conn.execute("SELECT * FROM incidents WHERE id = ?", (int(incident_id),)).fetchone()
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر القراءة: {type(exc).__name__}"
    if not row:
        return False, "الحادث غير موجود."
    cur = row["status"]
    if new_status not in INCIDENT_STATUS:
        return False, "حالة غير معروفة."
    if new_status not in INCIDENT_FLOW.get(cur, ()):
        return False, (f"انتقال غير مسموح: {INCIDENT_STATUS.get(cur, cur)} ← "
                       f"{INCIDENT_STATUS.get(new_status, new_status)}.")
    if new_status in ("notified", "closed") and len((action_taken or "").strip()) < 10:
        return False, "اكتب ما جرى فعلياً (10 أحرف على الأقل) قبل هذا الانتقال."
    try:
        conn = get_conn()
        try:
            conn.execute(
                "UPDATE incidents SET status = ?, action_taken = COALESCE(?, action_taken), "
                "actor_id = ?, contained_at = CASE WHEN ? = 'contained' THEN ? ELSE contained_at END, "
                "notified_at = CASE WHEN ? = 'notified' THEN ? ELSE notified_at END, "
                "closed_at = CASE WHEN ? = 'closed' THEN ? ELSE closed_at END WHERE id = ?",
                (new_status, (action_taken or None), actor_id,
                 new_status, _now(), new_status, _now(), new_status, _now(), int(incident_id)),
            )
            conn.commit()
            return True, "تم تحديث الحادث."
        finally:
            conn.close()
    except Exception as exc:  # pragma: no cover
        return False, f"تعذّر التحديث: {type(exc).__name__}"


def stats() -> Dict[str, int]:
    out = {"takedowns_open": 0, "takedowns_total": 0, "incidents_open": 0,
           "incidents_overdue": 0, "incidents_total": 0}
    try:
        init_db()
        conn = get_conn()
        try:
            out["takedowns_total"] = conn.execute("SELECT COUNT(*) c FROM takedowns").fetchone()["c"]
            out["takedowns_open"] = conn.execute(
                "SELECT COUNT(*) c FROM takedowns WHERE status IN ('open','reviewing')"
            ).fetchone()["c"]
            out["incidents_total"] = conn.execute("SELECT COUNT(*) c FROM incidents").fetchone()["c"]
            out["incidents_open"] = conn.execute(
                "SELECT COUNT(*) c FROM incidents WHERE status <> 'closed'"
            ).fetchone()["c"]
        finally:
            conn.close()
        out["incidents_overdue"] = sum(1 for i in list_incidents() if is_overdue(i))
    except Exception:
        pass
    return out


try:
    init_db()
except Exception:
    pass
