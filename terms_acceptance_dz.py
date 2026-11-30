# -*- coding: utf-8 -*-
# terms_acceptance_dz.py — DZ-RetroFit v25.16 — تتبّع قبول الشروط (P0)
#
# لماذا وحدة مستقلة؟ حتى لا يتضخّم `auth_dz.py` (568 سطراً) ولا نلمس جداوله القائمة.
# الترحيل آمن: `CREATE TABLE IF NOT EXISTS` فقط — لا تعديل على جدول `users`.
#
# القاعدة: أي تعديل جوهري في الشروط يرفع `legal_content_dz.TERMS_VERSION`،
#         فيصبح القبول القديم غير كافٍ ويُطلب قبول جديد صريح.
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import auth_dz
import legal_content_dz as LC


def _now_iso() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


def init_terms_table() -> None:
    """ينشئ جدول القبول إن لم يوجد (آمن ومتكرّر)."""
    conn = auth_dz.get_conn()
    try:
        conn.execute(
            """
            CREATE TABLE IF NOT EXISTS terms_acceptances (
                id            INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id       INTEGER NOT NULL,
                terms_version TEXT    NOT NULL,
                accepted_at   TEXT    NOT NULL,
                source        TEXT    DEFAULT 'ui',
                UNIQUE(user_id, terms_version)
            )
            """
        )
        conn.execute("CREATE INDEX IF NOT EXISTS idx_terms_user ON terms_acceptances(user_id)")
        conn.commit()
    finally:
        conn.close()


def record_acceptance(user_id: int, source: str = "ui", version: Optional[str] = None) -> bool:
    """يسجّل قبول المستخدم للنسخة الحالية (متكرّر الاستدعاء بلا ضرر)."""
    version = version or LC.TERMS_VERSION
    try:
        init_terms_table()
        conn = auth_dz.get_conn()
        try:
            conn.execute(
                "INSERT OR IGNORE INTO terms_acceptances (user_id, terms_version, accepted_at, source) "
                "VALUES (?, ?, ?, ?)",
                (int(user_id), str(version), _now_iso(), str(source)[:40]),
            )
            conn.commit()
            return True
        finally:
            conn.close()
    except Exception:
        return False


def latest_acceptance(user_id: int) -> Optional[Dict[str, Any]]:
    """أحدث قبول مسجّل للمستخدم (أي نسخة)."""
    try:
        init_terms_table()
        conn = auth_dz.get_conn()
        try:
            row = conn.execute(
                "SELECT user_id, terms_version, accepted_at, source FROM terms_acceptances "
                "WHERE user_id = ? ORDER BY accepted_at DESC, id DESC LIMIT 1",
                (int(user_id),),
            ).fetchone()
            return dict(row) if row else None
        finally:
            conn.close()
    except Exception:
        return None


def is_current(user_id: int, version: Optional[str] = None) -> bool:
    """هل قبِل المستخدم النسخة السارية؟"""
    version = version or LC.TERMS_VERSION
    last = latest_acceptance(user_id)
    return bool(last) and str(last.get("terms_version")) == str(version)


def requires_acceptance(user_id: int, version: Optional[str] = None) -> bool:
    """هل يجب إيقاف المستخدم عند بوابة القبول؟

    fail-open: أي خلل في قاعدة البيانات لا يحبس المستخدم خارج المنصة،
    لكنه يعني أن التتبّع معطّل (يُنبَّه المشرف في لوحة التحكم).
    """
    version = version or LC.TERMS_VERSION
    try:
        init_terms_table()
        conn = auth_dz.get_conn()
        try:
            row = conn.execute(
                "SELECT terms_version FROM terms_acceptances WHERE user_id = ? "
                "ORDER BY accepted_at DESC, id DESC LIMIT 1",
                (int(user_id),),
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            return True
        return str(row["terms_version"]) != str(version)
    except Exception:
        return False


def history(user_id: int, limit: int = 10) -> List[Dict[str, Any]]:
    """سجل القبولات (للتدقيق)."""
    try:
        init_terms_table()
        conn = auth_dz.get_conn()
        try:
            rows = conn.execute(
                "SELECT terms_version, accepted_at, source FROM terms_acceptances "
                "WHERE user_id = ? ORDER BY accepted_at DESC, id DESC LIMIT ?",
                (int(user_id), int(limit)),
            ).fetchall()
            return [dict(r) for r in rows]
        finally:
            conn.close()
    except Exception:
        return []


def stats() -> Dict[str, int]:
    """إحصاء سريع: كم مستخدماً قبل النسخة السارية؟"""
    out = {"total": 0, "current": 0, "outdated": 0, "no_record": 0}
    try:
        init_terms_table()
        conn = auth_dz.get_conn()
        try:
            users = conn.execute("SELECT id FROM users WHERE is_active = 1").fetchall()
            out["total"] = len(users)
            current_ids = {
                int(r["user_id"])
                for r in conn.execute(
                    "SELECT user_id FROM terms_acceptances WHERE terms_version = ?",
                    (LC.TERMS_VERSION,),
                ).fetchall()
            }
            for u in users:
                uid = int(u["id"])
                if uid in current_ids:
                    out["current"] += 1
                elif conn.execute(
                    "SELECT 1 FROM terms_acceptances WHERE user_id = ? LIMIT 1", (uid,)
                ).fetchone():
                    out["outdated"] += 1
                else:
                    out["no_record"] += 1
            return out
        finally:
            conn.close()
    except Exception:
        return out


# تهيئة آمنة عند الاستيراد (لا تُسقط التطبيق إن فشلت)
try:
    init_terms_table()
except Exception:
    pass
