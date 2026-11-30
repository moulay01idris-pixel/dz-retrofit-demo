# DZ-RetroFit v25.16 — auth_dz.py — A1: طبقة المصادقة والصلاحيات
# لا اعتماد على أي مكتبة خارجية: sqlite3 + hashlib + hmac + secrets فقط.
# قاعدة بيانات مستقلة (dz_auth.db) قابلة للنقل والنسخ الاحتياطي، ومسارها:
#   %USERPROFILE%\Desktop\karami_vault_files\dz_auth.db
# يمكن تجاوز المسار بمتغيّر البيئة DZ_AUTH_DB (يُستخدم في الاختبارات).
#
# مبادئ الأمان المطبَّقة:
#   1) كلمات المرور لا تُخزَّن أبداً — PBKDF2-HMAC-SHA256 + ملح عشوائي 16 بايت + 240,000 دورة.
#   2) المقارنة بزمن ثابت (hmac.compare_digest) لمنع هجمات التوقيت.
#   3) رموز الجلسات تُخزَّن **مُجزَّأة** (SHA-256) — تسريب قاعدة البيانات لا يمنح جلسات.
#   4) قفل تلقائي بعد 5 محاولات فاشلة خلال 15 دقيقة (مقاومة تخمين كلمة المرور).
#   5) سجل أحداث (auth_events) لكل عملية دخول/تغيير — أساس «سجل التدقيق» لاحقاً.

from __future__ import annotations

import hashlib
import hmac
import os
import re
import secrets
import sqlite3
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

# ─────────────────────────── الإعدادات ───────────────────────────

_DEFAULT_DIR = os.path.join(os.path.expanduser("~"), "Desktop", "karami_vault_files")
DB_PATH = os.environ.get("DZ_AUTH_DB") or os.path.join(_DEFAULT_DIR, "dz_auth.db")

PBKDF2_ITERATIONS = 240_000
SALT_BYTES = 16
SESSION_DAYS = 7
MAX_FAILED_ATTEMPTS = 5
LOCK_MINUTES = 15
MIN_PASSWORD_LEN = 8

ROLES: Dict[str, str] = {
    "client": "زبون",
    "inventor": "مخترع",
    "partner": "شريك صناعي",
    "investor": "ممول / مستثمر",
    "admin": "مشرف المنصة",
}

PUBLIC_ROLES = ("client", "inventor", "partner", "investor")  # لا يُسمح بالتسجيل كمشرف

# الصلاحيات لكل دور — المشرف يملك كل شيء تلقائياً
PERMISSIONS: Dict[str, Tuple[str, ...]] = {
    "client": ("marketplace_buy", "forum_post", "ai_chat"),
    "inventor": (
        "marketplace_buy", "marketplace_sell", "inventor_tools", "investors_submit",
        "forum_post", "ai_chat", "image_studio", "cad_3d",
    ),
    "partner": ("marketplace_buy", "marketplace_sell", "forum_post", "ai_chat", "investors_view"),
    "investor": ("investors_view", "investors_submit", "forum_post", "ai_chat"),
    "admin": ("*",),
}

_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[A-Za-z]{2,}$")


# ─────────────────────────── أدوات داخلية ───────────────────────────

def _utcnow() -> datetime:
    """وقت UTC بلا منطقة زمنية — متوافق مع تخزين ISO نصّي وقابل للمقارنة."""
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


def _hash_password(password: str, salt: Optional[bytes] = None) -> str:
    salt = salt or secrets.token_bytes(SALT_BYTES)
    digest = hashlib.pbkdf2_hmac("sha256", password.encode("utf-8"), salt, PBKDF2_ITERATIONS)
    return f"pbkdf2_sha256${PBKDF2_ITERATIONS}${salt.hex()}${digest.hex()}"


def _verify_password(password: str, stored: str) -> bool:
    try:
        algorithm, iterations, salt_hex, digest_hex = stored.split("$")
        if algorithm != "pbkdf2_sha256":
            return False
        digest = hashlib.pbkdf2_hmac(
            "sha256", password.encode("utf-8"), bytes.fromhex(salt_hex), int(iterations)
        )
        return hmac.compare_digest(digest.hex(), digest_hex)
    except (ValueError, AttributeError):
        return False


def _token_hash(token: str) -> str:
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def _row_to_user(row: Optional[sqlite3.Row]) -> Optional[Dict[str, Any]]:
    if row is None:
        return None
    data = dict(row)
    data.pop("pwd_hash", None)  # لا يخرج التجزئة إلى الواجهة أبداً
    data["is_active"] = bool(data.get("is_active", 1))
    return data


def normalize_email(email: str) -> str:
    return (email or "").strip().lower()


def role_label(role: str) -> str:
    return ROLES.get(role, role)


# ─────────────────────────── إنشاء القاعدة ───────────────────────────

def init_auth_db() -> None:
    conn = get_conn()
    try:
        c = conn.cursor()
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                email TEXT NOT NULL UNIQUE,
                full_name TEXT NOT NULL,
                phone TEXT,
                role TEXT NOT NULL DEFAULT 'inventor',
                pwd_hash TEXT NOT NULL,
                is_active INTEGER NOT NULL DEFAULT 1,
                created_at TEXT NOT NULL,
                last_login_at TEXT
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS sessions (
                token_hash TEXT PRIMARY KEY,
                user_id INTEGER NOT NULL,
                created_at TEXT NOT NULL,
                expires_at TEXT NOT NULL,
                last_seen TEXT,
                FOREIGN KEY (user_id) REFERENCES users(id) ON DELETE CASCADE
            )
            """
        )
        c.execute(
            """
            CREATE TABLE IF NOT EXISTS auth_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER,
                email TEXT,
                action TEXT NOT NULL,
                ok INTEGER NOT NULL DEFAULT 1,
                detail TEXT,
                created_at TEXT NOT NULL
            )
            """
        )
        c.execute("CREATE INDEX IF NOT EXISTS idx_auth_events_email ON auth_events(email, created_at)")
        c.execute("CREATE INDEX IF NOT EXISTS idx_sessions_user ON sessions(user_id)")
        conn.commit()
    finally:
        conn.close()


# ─────────────────────────── سجل الأحداث ───────────────────────────

def log_event(action: str, ok: bool = True, email: Optional[str] = None,
              user_id: Optional[int] = None, detail: str = "") -> None:
    """تسجيل حدث أمني — يُستدعى داخلياً، ومتاح للأدوار الإدارية لاحقاً."""
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO auth_events (user_id, email, action, ok, detail, created_at) VALUES (?,?,?,?,?,?)",
            (user_id, normalize_email(email) if email else None, action, 1 if ok else 0, detail[:500], _iso(_utcnow())),
        )
        conn.commit()
    finally:
        conn.close()


def recent_events(limit: int = 50) -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT * FROM auth_events ORDER BY id DESC LIMIT ?", (int(limit),)
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def _failed_attempts(email: str) -> int:
    since = _iso(_utcnow() - timedelta(minutes=LOCK_MINUTES))
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT COUNT(*) AS n FROM auth_events WHERE email=? AND action='login' AND ok=0 AND created_at>=?",
            (normalize_email(email), since),
        ).fetchone()
        return int(row["n"]) if row else 0
    finally:
        conn.close()


# ─────────────────────────── تحقّق من المدخلات ───────────────────────────

def validate_email(email: str) -> Tuple[bool, str]:
    email = normalize_email(email)
    if not email:
        return False, "البريد الإلكتروني مطلوب."
    if len(email) > 190:
        return False, "البريد الإلكتروني طويل جداً."
    if not _EMAIL_RE.match(email):
        return False, "صيغة البريد الإلكتروني غير صحيحة (مثال: name@example.com)."
    return True, ""


_WEAK = {
    "12345678", "password", "password1", "123456789", "qwerty123", "admin123",
    "dzretrofit", "azerty123", "00000000", "11111111",
}


def validate_password(password: str) -> Tuple[bool, str]:
    if not password:
        return False, "كلمة المرور مطلوبة."
    if len(password) < MIN_PASSWORD_LEN:
        return False, f"كلمة المرور قصيرة: {MIN_PASSWORD_LEN} حرفاً على الأقل."
    if len(password) > 200:
        return False, "كلمة المرور طويلة جداً (200 حرف كحد أقصى)."
    if not re.search(r"[A-Za-z]", password):
        return False, "أضف حرفاً لاتينياً واحداً على الأقل إلى كلمة المرور."
    if not re.search(r"[0-9]", password):
        return False, "أضف رقماً واحداً على الأقل إلى كلمة المرور."
    if password.lower() in _WEAK:
        return False, "كلمة المرور شائعة جداً — اختر غيرها."
    return True, ""


# ─────────────────────────── المستخدمون ───────────────────────────

def count_users() -> int:
    conn = get_conn()
    try:
        row = conn.execute("SELECT COUNT(*) AS n FROM users").fetchone()
        return int(row["n"]) if row else 0
    finally:
        conn.close()


def create_user(email: str, password: str, full_name: str = "", phone: str = "",
                role: str = "inventor") -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """إنشاء مستخدم جديد. يعيد (نجاح، رسالة، المستخدم)."""
    email = normalize_email(email)
    ok, msg = validate_email(email)
    if not ok:
        return False, msg, None
    ok, msg = validate_password(password)
    if not ok:
        return False, msg, None
    if role not in ROLES:
        return False, "الدور المطلوب غير معروف.", None
    name = (full_name or "").strip()
    if len(name) < 3:
        return False, "الاسم الكامل مطلوب (3 أحرف على الأقل).", None

    conn = get_conn()
    try:
        exists = conn.execute("SELECT id FROM users WHERE email=?", (email,)).fetchone()
        if exists:
            return False, "هذا البريد مسجَّل مسبقاً — استخدم «تسجيل الدخول».", None
        cur = conn.execute(
            "INSERT INTO users (email, full_name, phone, role, pwd_hash, is_active, created_at) "
            "VALUES (?,?,?,?,?,1,?)",
            (email, name, (phone or "").strip(), role, _hash_password(password), _iso(_utcnow())),
        )
        conn.commit()
        user_id = int(cur.lastrowid)
        row = conn.execute("SELECT * FROM users WHERE id=?", (user_id,)).fetchone()
    finally:
        conn.close()

    log_event("register", True, email=email, user_id=user_id, detail=f"role={role}")
    return True, "تم إنشاء الحساب بنجاح.", _row_to_user(row)


def first_user_setup(email: str, password: str, full_name: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """إنشاء المشرف الأول — يعمل فقط عندما تكون القاعدة فارغة تماماً."""
    if count_users() > 0:
        return False, "المشرف الأول موجود مسبقاً. استخدم تسجيل الدخول.", None
    ok, msg, user = create_user(email, password, full_name, role="admin")
    if ok:
        log_event("bootstrap_admin", True, email=email, detail="أول حساب في المنصة")
    return ok, msg, user


def get_user(user_id: int) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        return _row_to_user(conn.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone())
    finally:
        conn.close()


def get_user_by_email(email: str) -> Optional[Dict[str, Any]]:
    conn = get_conn()
    try:
        return _row_to_user(conn.execute("SELECT * FROM users WHERE email=?", (normalize_email(email),)).fetchone())
    finally:
        conn.close()


def authenticate(email: str, password: str) -> Tuple[bool, str, Optional[Dict[str, Any]]]:
    """تحقّق من بيانات الدخول مع قفل تلقائي. يعيد (نجاح، رسالة، المستخدم)."""
    email = normalize_email(email)
    if not email or not password:
        return False, "أدخل البريد وكلمة المرور.", None

    if _failed_attempts(email) >= MAX_FAILED_ATTEMPTS:
        log_event("login", False, email=email, detail="locked")
        return False, (
            f"تم قفل الحساب مؤقتاً بعد {MAX_FAILED_ATTEMPTS} محاولات فاشلة. "
            f"انتظر {LOCK_MINUTES} دقيقة أو اطلب من المشرف إعادة التعيين."
        ), None

    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
        if row is None:
            log_event("login", False, email=email, detail="unknown_email")
            return False, "البريد أو كلمة المرور غير صحيحة.", None
        if not bool(row["is_active"]):
            log_event("login", False, email=email, user_id=row["id"], detail="inactive")
            return False, "هذا الحساب موقوف — تواصل مع إدارة المنصة.", None
        if not _verify_password(password, row["pwd_hash"]):
            log_event("login", False, email=email, user_id=row["id"], detail="wrong_password")
            remaining = MAX_FAILED_ATTEMPTS - (_failed_attempts(email) + 1)
            extra = f" (بقيت {remaining} محاولة قبل القفل)" if 0 < remaining <= 3 else ""
            return False, "البريد أو كلمة المرور غير صحيحة." + extra, None

        conn.execute("UPDATE users SET last_login_at=? WHERE id=?", (_iso(_utcnow()), row["id"]))
        conn.commit()
    finally:
        conn.close()

    log_event("login", True, email=email, user_id=row["id"])
    return True, "تم الدخول.", get_user(int(row["id"]))


def change_password(user_id: int, old_password: str, new_password: str) -> Tuple[bool, str]:
    conn = get_conn()
    try:
        row = conn.execute("SELECT * FROM users WHERE id=?", (int(user_id),)).fetchone()
        if row is None:
            return False, "المستخدم غير موجود."
        if not _verify_password(old_password, row["pwd_hash"]):
            log_event("change_password", False, email=row["email"], user_id=int(user_id), detail="wrong_old")
            return False, "كلمة المرور الحالية غير صحيحة."
        ok, msg = validate_password(new_password)
        if not ok:
            return False, msg
        if _verify_password(new_password, row["pwd_hash"]):
            return False, "كلمة المرور الجديدة مطابقة للحالية — اختر غيرها."
        conn.execute("UPDATE users SET pwd_hash=? WHERE id=?", (_hash_password(new_password), int(user_id)))
        conn.commit()
        email = row["email"]
    finally:
        conn.close()

    revoke_all_sessions(int(user_id))  # تغيير كلمة المرور يُبطل كل الجلسات
    log_event("change_password", True, email=email, user_id=int(user_id))
    return True, "تم تغيير كلمة المرور. سجّل الدخول من جديد."


def reset_password_by_admin(user_id: int, new_password: str, admin_id: Optional[int] = None) -> Tuple[bool, str]:
    ok, msg = validate_password(new_password)
    if not ok:
        return False, msg
    conn = get_conn()
    try:
        row = conn.execute("SELECT email FROM users WHERE id=?", (int(user_id),)).fetchone()
        if row is None:
            return False, "المستخدم غير موجود."
        conn.execute("UPDATE users SET pwd_hash=? WHERE id=?", (_hash_password(new_password), int(user_id)))
        conn.commit()
        email = row["email"]
    finally:
        conn.close()
    revoke_all_sessions(int(user_id))
    log_event("admin_reset_password", True, email=email, user_id=int(user_id), detail=f"by={admin_id}")
    return True, "تم تعيين كلمة مرور جديدة."


def set_role(user_id: int, role: str) -> Tuple[bool, str]:
    if role not in ROLES:
        return False, "دور غير معروف."
    conn = get_conn()
    try:
        conn.execute("UPDATE users SET role=? WHERE id=?", (role, int(user_id)))
        conn.commit()
    finally:
        conn.close()
    log_event("set_role", True, user_id=int(user_id), detail=f"role={role}")
    return True, f"تم تعيين الدور: {role_label(role)}."


def set_active(user_id: int, active: bool) -> Tuple[bool, str]:
    conn = get_conn()
    try:
        conn.execute("UPDATE users SET is_active=? WHERE id=?", (1 if active else 0, int(user_id)))
        conn.commit()
    finally:
        conn.close()
    if not active:
        revoke_all_sessions(int(user_id))
    log_event("set_active", True, user_id=int(user_id), detail=str(bool(active)))
    return True, "تم التحديث."


def list_users(limit: int = 200) -> List[Dict[str, Any]]:
    conn = get_conn()
    try:
        rows = conn.execute(
            "SELECT id, email, full_name, phone, role, is_active, created_at, last_login_at "
            "FROM users ORDER BY id DESC LIMIT ?",
            (int(limit),),
        ).fetchall()
        out = []
        for r in rows:
            d = dict(r)
            d["is_active"] = bool(d.get("is_active", 1))
            out.append(d)
        return out
    finally:
        conn.close()


# ─────────────────────────── الجلسات ───────────────────────────

def create_session(user_id: int, days: int = SESSION_DAYS) -> str:
    token = secrets.token_urlsafe(32)
    now = _utcnow()
    expires = now + timedelta(days=days)
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO sessions (token_hash, user_id, created_at, expires_at, last_seen) VALUES (?,?,?,?,?)",
            (_token_hash(token), int(user_id), _iso(now), _iso(expires), _iso(now)),
        )
        conn.commit()
    finally:
        conn.close()
    return token


def get_user_by_token(token: str) -> Optional[Dict[str, Any]]:
    if not token:
        return None
    conn = get_conn()
    try:
        row = conn.execute(
            "SELECT s.user_id, s.expires_at FROM sessions s WHERE s.token_hash=?",
            (_token_hash(token),),
        ).fetchone()
        if row is None:
            return None
        expires = _parse(row["expires_at"])
        if expires is None or expires <= _utcnow():
            conn.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(token),))
            conn.commit()
            return None
        user = _row_to_user(conn.execute("SELECT * FROM users WHERE id=?", (int(row["user_id"]),)).fetchone())
        if user is None or not user.get("is_active"):
            return None
        conn.execute("UPDATE sessions SET last_seen=? WHERE token_hash=?", (_iso(_utcnow()), _token_hash(token)))
        conn.commit()
        return user
    finally:
        conn.close()


def revoke_session(token: str) -> None:
    if not token:
        return
    conn = get_conn()
    try:
        conn.execute("DELETE FROM sessions WHERE token_hash=?", (_token_hash(token),))
        conn.commit()
    finally:
        conn.close()


def revoke_all_sessions(user_id: int) -> None:
    conn = get_conn()
    try:
        conn.execute("DELETE FROM sessions WHERE user_id=?", (int(user_id),))
        conn.commit()
    finally:
        conn.close()


def purge_expired_sessions() -> int:
    conn = get_conn()
    try:
        cur = conn.execute("DELETE FROM sessions WHERE expires_at<=?", (_iso(_utcnow()),))
        conn.commit()
        return int(cur.rowcount or 0)
    finally:
        conn.close()


# ─────────────────────────── الصلاحيات ───────────────────────────

def has_permission(user: Optional[Dict[str, Any]], permission: str) -> bool:
    if not user or not user.get("is_active", True):
        return False
    perms = PERMISSIONS.get(user.get("role", ""), ())
    return "*" in perms or permission in perms


def has_role(user: Optional[Dict[str, Any]], *roles: str) -> bool:
    return bool(user) and user.get("role") in roles


def is_admin(user: Optional[Dict[str, Any]]) -> bool:
    return has_role(user, "admin")


def generate_temp_password() -> str:
    """كلمة مرور مؤقتة قوية — تُسلَّم للمستخدم شفهياً/بالبريد ويُلزم بتغييرها.

    مضمون أن تحتوي حرفاً لاتينياً ورقماً على الأقل ليطابق `validate_password`
    (كانت النسخة السابقة قد تولّد 12 حرفاً بلا رقم فترفضها السياسة).
    """
    letters = "ABCDEFGHJKLMNPQRSTUVWXYZabcdefghijkmnpqrstuvwxyz"
    digits = "23456789"
    core = [secrets.choice(letters) for _ in range(10)]
    for _ in range(2):
        core.insert(secrets.randbelow(len(core) + 1), secrets.choice(digits))
    return "".join(core)[:12]


# التهيئة عند الاستيراد — آمنة ومتكرّرة (CREATE TABLE IF NOT EXISTS)
init_auth_db()
