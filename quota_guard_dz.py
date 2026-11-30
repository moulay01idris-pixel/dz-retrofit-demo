# DZ-RetroFit v25.16 — quota_guard_dz.py — A3: ربط الحصص بالمحرّكات الفعلية
#
# القاعدة الذهبية:
#   1) الفحص **قبل** التشغيل (gate) — لا نُشغّل عملية بلا رصيد.
#   2) التسجيل **بعد النجاح فقط** (consume) — لا نُحاسب المستخدم على فشل المحرّك.
#   3) عند تعطّل قاعدة الفوترة: **سماح مؤقت + تنبيه** (fail-open) بدل تعطيل المنصة،
#      ولا يُسجَّل استهلاك في حالة الشك.
#   4) المشرف يتجاوز الحصص ولا تُحتسب عملياته في إحصاءات المستخدمين.
#
# لا تغيير على توقيعات الواجهات: المستخدم يُقرأ من `ui_auth.current_user()`
# (أو يُمرَّر صراحةً للاختبار).

from __future__ import annotations

from typing import Any, Dict, Optional, Tuple

import billing_dz as B

KIND_LABEL = dict(B.USAGE_KINDS)  # مصدر واحد: أي نوع جديد يُضاف في billing_dz يظهر هنا تلقائياً

MUTED = "#8B949E"
GOLD = "#FFD700"
WARN = "#D29922"
ERR = "#F85149"
OK = "#3FB950"


# ─────────────────────────── المستخدم ───────────────────────────

def get_user() -> Optional[Dict[str, Any]]:
    """المستخدم الحالي عبر ui_auth — استيراد مؤجَّل لتفادي الاستيراد الدائري."""
    try:
        import ui_auth  # noqa: PLC0415
        return ui_auth.current_user()
    except Exception:
        return None


def is_admin(user: Optional[Dict[str, Any]]) -> bool:
    return bool(user) and user.get("role") == "admin"


def _resolve(user: Optional[Dict[str, Any]]) -> Tuple[Optional[Dict[str, Any]], bool]:
    """يعيد (المستخدم، هل_التحقق_سليم)."""
    if user is not None:
        return user, True
    resolved = get_user()
    return resolved, resolved is not None


# ─────────────────────────── الفحص ───────────────────────────

def gate(kind: str, qty: int = 1,
         user: Optional[Dict[str, Any]] = None) -> Tuple[bool, str, int, int]:
    """بوابة قبل التنفيذ ⇒ (مسموح، رسالة، مستهلك، حد)."""
    if kind not in B.USAGE_KINDS:
        return False, "نوع العملية غير معروف.", 0, 0
    if qty < 1:
        qty = 1

    current, verified = _resolve(user)
    if not verified or not current:
        return False, "يجب تسجيل الدخول لاستخدام هذه الميزة.", 0, 0

    if is_admin(current):
        return True, "غير محدود (مشرف)", 0, -1

    try:
        uid = int(current["id"])
        # أي مستخدم بلا اشتراك فعّال يحصل على الخطة المجانية تلقائياً — وإلا حُجب كل مستخدم جديد
        try:
            B.ensure_free_subscription(uid)
        except Exception:
            pass
        allowed, msg, used, limit = B.check_quota(uid, kind, qty)
        if not allowed and limit == 0 and used == 0:
            msg = (f"«{KIND_LABEL.get(kind, kind)}» غير مشمولة في خطتك الحالية — "
                   "رقِّ خطتك من تبويب «💳 الاشتراك والفوترة».")
        return allowed, msg, used, limit
    except Exception:
        # fail-open: لا نُعطّل المنصة بسبب خلل مؤقّت في قاعدة الفوترة
        return True, "⚠️ تعذّر التحقق من الحصة مؤقتاً — سُمح بالعملية دون احتساب.", 0, -1


def summary(kind: str, user: Optional[Dict[str, Any]] = None) -> Tuple[int, int, str, Optional[str]]:
    """(مستهلك، حد، نص مختصر، تاريخ التجديد) — بلا أي استثناء."""
    current, verified = _resolve(user)
    if not verified or not current:
        return 0, 0, "", None
    if is_admin(current):
        return 0, -1, "غير محدود (مشرف)", None

    try:
        uid = int(current["id"])
        try:
            B.ensure_free_subscription(uid)
        except Exception:
            pass
        sub = B.get_active_subscription(uid)
        if sub is None:
            return 0, 0, "لا اشتراك فعّال", None
        quota = int((sub.get("plan") or {}).get("quotas", {}).get(kind, 0))
        used = B.usage_used(uid, kind, since=sub.get("started_at"))
        renew = (sub.get("ends_at") or "")[:10] or None
        if quota == -1:
            return used, -1, f"مستخدم {used} · غير محدود", renew
        left = max(0, quota - used)
        return used, quota, f"متبقٍ {left} من {quota}", renew
    except Exception:
        return 0, 0, "", None


def consume(kind: str, qty: int = 1, user: Optional[Dict[str, Any]] = None,
            meta: str = "") -> Tuple[bool, str]:
    """يُستدعى **بعد النجاح فقط**. يعيد (سُجِّل، رسالة)."""
    if kind not in B.USAGE_KINDS or qty < 1:
        return False, "نوع أو كمية غير صالحة."
    current, verified = _resolve(user)
    if not verified or not current:
        return False, "بلا مستخدم."
    if is_admin(current):
        return True, "تجاوز المشرف — لم تُحتسب."

    try:
        ok, msg, _used, _limit = B.consume(int(current["id"]), kind, qty, meta)
        return ok, msg
    except Exception:
        return False, "تعذّر تسجيل الاستهلاك."


# ─────────────────────────── عرض Streamlit ───────────────────────────

def caption(kind: str, planned: int = 1, user: Optional[Dict[str, Any]] = None) -> None:
    """سطر واحد رقيق فوق زر التشغيل. لا يُعرض للمشرف (لا حاجة)."""
    current, verified = _resolve(user)
    if not verified or not current or is_admin(current):
        return
    used, limit, text, renew = summary(kind, current)
    if not text:
        return
    try:
        import streamlit as st  # noqa: PLC0415
    except Exception:
        return

    if limit == -1:
        color = OK
    else:
        left = max(0, limit - used)
        color = OK if left >= planned else (WARN if left > 0 else ERR)
    tail = f" · تتجدد في {renew}" if renew else ""
    st.markdown(
        f"<div style='color:{color}; font-size:0.82rem; font-weight:600; margin:2px 0 6px 0;'>"
        f"📊 حصّتك من «{KIND_LABEL.get(kind, kind)}»: {text}{tail}</div>",
        unsafe_allow_html=True,
    )


def block_message(kind: str, msg: str) -> None:
    """رسالة تجاوز الحصة + مسار الترقية (بلا أزرار تنقّل قسرية)."""
    try:
        import streamlit as st  # noqa: PLC0415
    except Exception:
        return
    st.error(f"🚫 {msg}")
    st.info(
        f"💡 لرفع حصّتك من «{KIND_LABEL.get(kind, kind)}»: افتح تبويب **💳 الاشتراك والفوترة** من القائمة الجانبية "
        "ثم اختر خطة أعلى (الأسعار بالدينار، والتفعيل بعد تأكيد الدفع)."
    )


def gate_or_block(kind: str, qty: int = 1,
                  user: Optional[Dict[str, Any]] = None) -> bool:
    """اختصار للواجهات: يفحص، وإن رُفض يعرض رسالة واضحة ويعيد False."""
    allowed, msg, _used, _limit = gate(kind, qty, user)
    if not allowed:
        block_message(kind, msg)
    return allowed
