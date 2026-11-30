# DZ-RetroFit v25.16 — ui_billing.py — A2: واجهة الاشتراك والفوترة والحصص
# تُستدعى من app_main.py بعد تسجيل الدخول:  render_billing(USER)
#
# ⚠️ لا بوابة دفع إلكتروني بعد. الدفع يدوي ويؤكّده المشرف من تبويب «إدارة الفواتير».
# ⚠️ كل الأسعار بالدينار الجزائري (دج) وهي **تقديرية** وقابلة للتعديل من تبويب الإدارة.

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

import streamlit as st

import billing_dz as B

GOLD = "#FFD700"
MUTED = "#8B949E"
OK = "#3FB950"
WARN = "#D29922"
ERR = "#F85149"

STATUS_AR = {
    "paid": "✅ مدفوعة",
    "unpaid": "⏳ غير مدفوعة",
    "void": "🚫 مُلغاة",
    "active": "🟢 فعّال",
    "pending": "⏳ بانتظار الدفع",
    "expired": "🔴 منتهٍ",
    "cancelled": "⚪ مُلغى",
}


def _money(amount: int) -> str:
    return f"{int(amount):,}".replace(",", " ") + f" {B.CURRENCY}"


def _flash(ok: bool, msg: str) -> None:
    """رسالة تبقى ظاهرة بعد إعادة التشغيل (st.rerun يمسح الرسائل العادية)."""
    st.session_state["_dz_billing_flash"] = ("ok" if ok else "err", msg)


def _show_flash() -> None:
    flash = st.session_state.pop("_dz_billing_flash", None)
    if not flash:
        return
    kind, msg = flash
    if kind == "ok":
        st.success(msg)
    else:
        st.error(msg)


def _dt(value: Optional[str]) -> str:
    if not value:
        return "—"
    try:
        return datetime.fromisoformat(value).strftime("%Y-%m-%d")
    except (ValueError, TypeError):
        return str(value)[:10]


# ─────────────────────────── بطاقة الاشتراك ───────────────────────────

def _render_current_subscription(user: Dict[str, Any]) -> None:
    sub = B.get_active_subscription(int(user["id"]))
    if sub is None:
        st.warning("لا يوجد اشتراك فعّال. اختر خطة من تبويب «الخطط والأسعار».")
        return

    plan = sub.get("plan") or {}
    st.markdown(
        f"""
        <div style="background:rgba(255,215,0,0.07); border:1px solid rgba(255,215,0,0.35);
                    border-radius:14px; padding:18px 20px; margin-bottom:14px;">
            <div style="color:{MUTED}; font-size:0.85rem;">خطتك الحالية</div>
            <div style="color:{GOLD}; font-size:1.9rem; font-weight:900; line-height:1.3;">
                {plan.get('name', sub['plan_code'])}
            </div>
            <div style="color:#F8FAFC; font-size:0.95rem; margin-top:6px;">
                {_money(plan.get('price_dzd', 0))} / {plan.get('period_days', 30)} يوماً
                · من {_dt(sub.get('started_at'))} إلى {_dt(sub.get('ends_at'))}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    summary = B.usage_summary(int(user["id"]))
    if summary["items"]:
        st.markdown("#### 📊 استهلاكك في هذه الدورة")
        for item in summary["items"]:
            limit = item["limit"]
            used = item["used"]
            label = item["label"]
            if limit == -1:
                st.markdown(
                    f"**{label}** — {used} مستخدمة · <span style='color:{OK}'>غير محدود</span>",
                    unsafe_allow_html=True,
                )
                continue
            pct = item["pct"]
            color = OK if pct < 70 else (WARN if pct < 100 else ERR)
            st.markdown(
                f"**{label}** — {used}/{limit} "
                f"<span style='color:{color}; font-weight:700;'>({pct}%)</span>",
                unsafe_allow_html=True,
            )
            st.progress(min(1.0, pct / 100))
    else:
        st.info("لا يوجد استهلاك مسجَّل بعد في هذه الدورة.")

    st.markdown("---")
    col1, col2 = st.columns(2)
    if col1.button("🔄 تجديد الخطة الحالية", use_container_width=True, key="_dz_renew"):
        ok, msg, _ = B.subscribe(int(user["id"]), sub["plan_code"])
        _flash(ok, msg)
        st.rerun()
    if col2.button("🚫 إلغاء الاشتراك", use_container_width=True, key="_dz_cancel_sub"):
        ok, msg = B.cancel_subscription(int(user["id"]))
        _flash(ok, msg)
        st.rerun()

    with st.expander("📜 سجل اشتراكاتي"):
        history = B.subscription_history(int(user["id"]))
        if not history:
            st.caption("لا يوجد سجل بعد.")
        for row in history:
            st.markdown(
                f"- **{B.get_plan(row['plan_code'])['name'] if B.get_plan(row['plan_code']) else row['plan_code']}** · "
                f"{STATUS_AR.get(row['status'], row['status'])} · "
                f"{_dt(row.get('started_at'))} → {_dt(row.get('ends_at'))}"
            )


# ─────────────────────────── بطاقات الخطط ───────────────────────────

def _plan_card(plan: Dict[str, Any], user: Dict[str, Any], is_current: bool) -> None:
    price = plan["price_dzd"]
    price_txt = "مجاناً" if price == 0 else _money(price)
    quotas = plan.get("quotas", {})
    quota_lines = []
    for kind, label in B.USAGE_KINDS.items():
        q = int(quotas.get(kind, 0))
        if q == 0:
            continue
        quota_lines.append(f"• {label}: {'غير محدود' if q == -1 else q}")
    features = "".join(f"<div style='color:#CBD5F1; font-size:0.86rem;'>{f}</div>" for f in plan.get("features", []))

    border = GOLD if is_current else "rgba(148,163,184,0.28)"
    badge = (
        f"<span style='background:{GOLD}; color:#0B1026; border-radius:999px; padding:2px 10px; "
        f"font-size:0.72rem; font-weight:900;'>خطتك الحالية</span>"
        if is_current else ""
    )

    st.markdown(
        f"""
        <div style="border:1px solid {border}; border-radius:16px; padding:16px 18px; height:100%;
                    background:rgba(17,25,40,0.65);">
            <div style="display:flex; justify-content:space-between; align-items:center;">
                <div style="color:{GOLD}; font-weight:900; font-size:1.15rem;">{plan['name']}</div>
                {badge}
            </div>
            <div style="color:#F8FAFC; font-size:1.6rem; font-weight:900; margin:8px 0 2px 0;">{price_txt}</div>
            <div style="color:{MUTED}; font-size:0.8rem; margin-bottom:10px;">لكل {plan['period_days']} يوماً</div>
            {features}
            <div style="border-top:1px dashed rgba(148,163,184,0.35); margin:12px 0; padding-top:10px;
                        color:{MUTED}; font-size:0.8rem; line-height:1.9;">
                {"<br>".join(quota_lines) if quota_lines else "لا حصص إنتاج"}
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def _render_plans(user: Dict[str, Any]) -> None:
    st.caption(
        "💡 الأسعار **تقديرية بالدينار الجزائري (دج)** وقابلة للتعديل من إدارة المنصة. "
        "لا يوجد دفع إلكتروني بعد: تُصدر فاتورة، تُدفع نقداً أو تحويلاً، ثم يفعّل المشرف الاشتراك."
    )
    plans = B.list_plans()
    active = B.get_active_subscription(int(user["id"]))
    current_code = active["plan_code"] if active else None

    cols = st.columns(len(plans)) if plans else []
    for col, plan in zip(cols, plans):
        with col:
            _plan_card(plan, user, plan["code"] == current_code)
            if plan["code"] == current_code:
                st.button("✅ خطتك الحالية", key=f"_dz_plan_{plan['code']}", disabled=True,
                          use_container_width=True)
            else:
                label = "⬇️ الانتقال إلى هذه الخطة" if plan["price_dzd"] == 0 else "💳 اشتراك / ترقية"
                if st.button(label, key=f"_dz_plan_{plan['code']}", use_container_width=True):
                    ok, msg, res = B.subscribe(int(user["id"]), plan["code"])
                    if ok and res and res.get("status") == "pending":
                        msg += " — 📄 الفاتورة جاهزة في تبويب «فواتيري»؛ أكمل الدفع ليُفعَّل الاشتراك."
                    _flash(ok, msg)
                    st.rerun()


# ─────────────────────────── الفواتير ───────────────────────────

def _render_invoices(user: Dict[str, Any]) -> None:
    invoices = B.invoices_for(int(user["id"]))
    if not invoices:
        st.info("لا توجد فواتير بعد.")
        return

    paid_total = sum(i["total_dzd"] for i in invoices if i["status"] == "paid")
    st.metric("💵 إجمالي ما دفعته", _money(paid_total))

    rows = [
        {
            "الرقم": i["number"],
            "التاريخ": _dt(i["issued_at"]),
            "المبلغ": _money(i["total_dzd"]),
            "الحالة": STATUS_AR.get(i["status"], i["status"]),
            "طريقة الدفع": B.PAY_METHODS.get(i["method"] or "", i["method"] or "—"),
            "تاريخ الدفع": _dt(i.get("paid_at")),
        }
        for i in invoices
    ]
    st.dataframe(rows, use_container_width=True, hide_index=True)

    csv = "رقم,التاريخ,المبلغ,الحالة\n" + "\n".join(
        f"{i['number']},{i['issued_at'][:10]},{i['total_dzd']},{i['status']}" for i in invoices
    )
    st.download_button("⬇️ تحميل كشف الفواتير (CSV)", csv.encode("utf-8-sig"),
                       file_name="dz_invoices.csv", mime="text/csv")

    pending = [i for i in invoices if i["status"] == "unpaid"]
    if pending:
        st.warning(
            f"لديك {len(pending)} فاتورة غير مدفوعة. للدفع: نقداً أو تحويلاً بنكياً، "
            "ثم يفعّل المشرف الاشتراك بعد التأكد."
        )


# ─────────────────────────── إدارة الفواتير (مشرف) ───────────────────────────

def _render_admin(user: Dict[str, Any]) -> None:
    st.markdown("### 🛠️ إدارة الفوترة (مشرف فقط)")
    rev = B.revenue_summary()
    c1, c2, c3, c4 = st.columns(4)
    c1.metric("💰 إيراد محقَّق", _money(rev["paid_total_dzd"]))
    c2.metric("⏳ مستحقّ غير مدفوع", _money(rev["unpaid_total_dzd"]))
    c3.metric("🧾 فواتير مدفوعة", rev["paid_count"])
    c4.metric("🟢 اشتراكات فعّالة", rev["active_subscriptions"])

    if rev["by_month"]:
        with st.expander("📈 الإيراد الشهري"):
            st.dataframe(
                [{"الشهر": m["month"], "الإيراد": _money(m["total"]), "الفواتير": m["count"]}
                 for m in rev["by_month"]],
                use_container_width=True, hide_index=True,
            )

    st.markdown("#### ⏳ فواتير بانتظار التأكيد")
    unpaid = B.all_invoices("unpaid")
    if not unpaid:
        st.success("لا توجد فواتير معلّقة.")
    else:
        options = {f"{inv['number']} — مستخدم #{inv['user_id']} — {_money(inv['total_dzd'])}": inv["id"]
                   for inv in unpaid}
        choice = st.selectbox("اختر الفاتورة", list(options.keys()), key="_dz_pick_invoice")
        col1, col2 = st.columns([1, 2])
        method = col1.selectbox(
            "طريقة الدفع", list(B.PAY_METHODS.keys()),
            format_func=lambda m: B.PAY_METHODS[m], key="_dz_pay_method",
        )
        reference = col2.text_input("مرجع الدفع (رقم وصل/تحويل)", key="_dz_pay_ref")
        if st.button("✅ تأكيد الدفع وتفعيل الاشتراك", key="_dz_confirm_pay"):
            ok, msg = B.pay_invoice(options[choice], method, reference)
            _flash(ok, msg)
            st.rerun()

        if st.button("🚫 إلغاء الفاتورة", key="_dz_void_invoice"):
            ok, msg = B.void_invoice(options[choice])
            _flash(ok, msg)
            st.rerun()

    st.markdown("#### 💲 تعديل أسعار الخطط")
    plans = B.list_plans(active_only=False)
    with st.form("_dz_price_form"):
        code = st.selectbox("الخطة", [p["code"] for p in plans],
                            format_func=lambda c: B.get_plan(c)["name"])
        current = B.get_plan(code)["price_dzd"]
        new_price = st.number_input("السعر الجديد (دج / دورة)", min_value=0, step=500, value=int(current))
        if st.form_submit_button("تحديث السعر"):
            ok, msg = B.update_plan_price(code, int(new_price))
            _flash(ok, msg)
            st.rerun()

    with st.expander("🧾 كل الفواتير"):
        every = B.all_invoices(None, 300)
        st.dataframe(
            [{"الرقم": i["number"], "مستخدم": i["user_id"], "المبلغ": _money(i["total_dzd"]),
              "الحالة": STATUS_AR.get(i["status"], i["status"]), "التاريخ": _dt(i["issued_at"])}
             for i in every],
            use_container_width=True, hide_index=True,
        )


# ─────────────────────────── نقطة الدخول ───────────────────────────

def render_billing(user: Optional[Dict[str, Any]] = None) -> None:
    """الواجهة الكاملة. تتوقّف إن لم يكن هناك مستخدم مسجّل."""
    if not user:
        st.error("يجب تسجيل الدخول لعرض الاشتراكات.")
        return

    B.ensure_free_subscription(int(user["id"]))

    st.markdown("## 💳 الاشتراك والفوترة")
    _show_flash()
    is_admin = user.get("role") == "admin"
    tabs = ["💳 اشتراكي", "📦 الخطط والأسعار", "🧾 فواتيري"] + (["🛠️ إدارة الفواتير"] if is_admin else [])
    rendered = st.tabs(tabs)

    with rendered[0]:
        _render_current_subscription(user)
    with rendered[1]:
        _render_plans(user)
    with rendered[2]:
        _render_invoices(user)
    if is_admin and len(rendered) > 3:
        with rendered[3]:
            _render_admin(user)
