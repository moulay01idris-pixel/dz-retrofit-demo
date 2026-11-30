# DZ-RetroFit v25.16 — _test_quota_guard.py — اختبار A3 (ربط الحصص بالمحرّكات)
# يعمل بلا Streamlit runtime وبلا قاعدة المنصة (قاعدة مؤقتة تماماً).
# التشغيل:  py _test_quota_guard.py
# النجاح:  QUOTA_GUARD_TESTS_OK

import os
import sys
import tempfile
import traceback

_TMP = tempfile.mkdtemp(prefix="dz_qg_test_")
os.environ["DZ_BILLING_DB"] = os.path.join(_TMP, "test_quota.db")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import billing_dz as B          # noqa: E402
import quota_guard_dz as Q      # noqa: E402

_passed = 0
_failed = 0

CLIENT = {"id": 900, "role": "client"}
ADMIN = {"id": 901, "role": "admin"}
PENDING = {"id": 902, "role": "client"}
BUSINESS = {"id": 903, "role": "client"}


def check(name: str, condition: bool, extra: str = "") -> None:
    global _passed, _failed
    if condition:
        _passed += 1
        print(f"  PASS  {name}")
    else:
        _failed += 1
        print(f"  FAIL  {name}  {extra}")


def main() -> int:
    print("=" * 62)
    print("A3 — اختبار بوابة الحصص (quota_guard_dz)")
    print("=" * 62)

    B.init_billing_db()
    B.ensure_free_subscription(CLIENT["id"])                    # خطة مجانية: 10 صور
    B.subscribe(PENDING["id"], "starter")                       # بانتظار الدفع ⇒ بلا حصة
    B.subscribe(BUSINESS["id"], "business", method="admin_grant")  # ذكاء غير محدود (-1)
    B.ensure_free_subscription(ADMIN["id"])

    # 1) الفحص الأولي
    allowed, msg, used, limit = Q.gate("image", 1, CLIENT)
    check("حصة متاحة قبل أي استهلاك", allowed and used == 0 and limit == 10, msg)
    check("رسالة السماح تعرض المتاح", "متبقٍ" in msg, msg)

    # 2) التسجيل بعد النجاح
    ok, _ = Q.consume("image", 1, CLIENT, meta="test")
    check("تسجيل صورة واحدة", ok and B.usage_used(CLIENT["id"], "image") == 1)

    # 3) الطلب المجمّع: 4 مطلوبة وبقي 1 ⇒ رفض صريح بلا خصم جزئي
    B.consume(CLIENT["id"], "image", 8)   # صار المستهلك 9 من 10
    before = B.usage_used(CLIENT["id"], "image")
    allowed4, msg4, used4, limit4 = Q.gate("image", 4, CLIENT)
    check("طلب 4 والمتبقي 1 ⇒ مرفوض", (not allowed4), msg4)
    check("لا خصم جزئي عند الرفض", B.usage_used(CLIENT["id"], "image") == before)
    check("الرفض يذكر الحصة", "حصّتك" in msg4 or "حصتك" in msg4, msg4)

    # 4) استهلاك الأخير ثم الرفض
    ok_last, _ = Q.consume("image", 1, CLIENT)
    check("استهلاك الأخير ينجح", ok_last and B.usage_used(CLIENT["id"], "image") == 10)
    blocked, msg_b, used_b, _ = Q.gate("image", 1, CLIENT)
    check("الحصة المنتهية ترفض العملية", (not blocked), msg_b)

    # 5) المشرف يتجاوز ولا يُحتسب
    ok_adm, msg_adm, _, limit_adm = Q.gate("image", 50, ADMIN)
    check("المشرف يتجاوز الحصة", ok_adm and limit_adm == -1, msg_adm)
    adm_before = B.usage_used(ADMIN["id"], "image")
    Q.consume("image", 3, ADMIN)
    check("عمليات المشرف لا تُحتسب", B.usage_used(ADMIN["id"], "image") == adm_before)

    # 6) اشتراك مدفوع «بانتظار الدفع»: يبقى على المجاني ولا يُلغى طلبه
    allowed_p, msg_p, _, limit_p = Q.gate("image", 1, PENDING)
    check("غير المدفوع يستخدم الخطة المجانية مؤقتاً", allowed_p and limit_p == 10, msg_p)
    pending_rows = [s for s in B.subscription_history(PENDING["id"]) if s["status"] == "pending"]
    check("طلب الاشتراك المدفوع لم يُلغَ", len(pending_rows) == 1, str(len(pending_rows)))
    pend_inv = [i for i in B.invoices_for(PENDING["id"]) if i["status"] == "unpaid"]
    check("فاتورة الاشتراك ما زالت بانتظار الدفع", len(pend_inv) == 1)

    # 7) الحصة غير المحدودة (-1)
    allowed_u, msg_u, _, limit_u = Q.gate("chat", 500, BUSINESS)
    check("الخطة غير المحدودة تسمح بكميات كبيرة", allowed_u and limit_u == -1, msg_u)
    ok_uc, _ = Q.consume("chat", 5, BUSINESS)
    check("تسجيل استهلاك في خطة غير محدودة", ok_uc and B.usage_used(BUSINESS["id"], "chat") == 5)

    # 8) مدخلات غير صالحة
    check("نوع عملية مجهول مرفوض", (not Q.gate("teleport", 1, CLIENT)[0]))
    check("كمية أقل من 1 تُعتبر 1 بلا انهيار", Q.gate("image", 0, BUSINESS)[0])
    check("مستخدم فارغ مرفوض", (not Q.gate("image", 1, {})[0]))

    # 8ب) مستخدم جديد بلا اشتراك ⇒ يجب ألا يُحجب (منح المجاني تلقائياً)
    NEWUSER = {"id": 904, "role": "client"}
    allowed_new, msg_new, _, limit_new = Q.gate("image", 1, NEWUSER)
    check("مستخدم بلا اشتراك لا يُحجب", allowed_new, msg_new)
    check("الخطة المجانية مُنحت تلقائياً", B.get_active_subscription(904) is not None)
    check("حد الصور في المجاني = 10", limit_new == 10, str(limit_new))
    blocked_3d, msg_3d, _, limit_3d = Q.gate("model3d", 1, NEWUSER)
    check("ميزة غير مشمولة في الخطة ترفض", (not blocked_3d), msg_3d)
    check("رسالة الميزة غير المشمولة واضحة", "غير مشمولة" in msg_3d, msg_3d)

    # 9) fail-open عند تعطّل قاعدة الفوترة
    original = B.check_quota

    def _boom(*a, **k):
        raise RuntimeError("billing down")

    B.check_quota = _boom
    try:
        allowed_e, msg_e, _, _ = Q.gate("image", 1, CLIENT)
    finally:
        B.check_quota = original
    check("تعطّل الفوترة لا يُعطّل المنصة (fail-open)", allowed_e, msg_e)
    check("الرسالة تُخبر بالسماح المؤقت", "تعذّر التحقق" in msg_e, msg_e)

    # 10) ملخّص الحصة للعرض
    used_s, limit_s, text_s, renew_s = Q.summary("image", CLIENT)
    check("الملخّص يعيد 10/10", used_s == 10 and limit_s == 10, f"{used_s}/{limit_s}")
    check("نص الملخّص عربي ومفهوم", "متبقٍ" in text_s, text_s)
    check("تاريخ التجديد موجود", bool(renew_s), str(renew_s))
    _, _, text_bus, _ = Q.summary("chat", BUSINESS)
    check("ملخّص غير المحدود صريح", "غير محدود" in text_bus, text_bus)
    check("ملخّص مستخدم جديد يمنح المجاني تلقائياً", "متبقٍ" in Q.summary("image", {"id": 9999, "role": "client"})[2])

    print("-" * 62)
    if _failed == 0:
        print(f"QUOTA_GUARD_TESTS_OK ({_passed}/{_passed})")
        return 0
    print(f"QUOTA_GUARD_TESTS_FAILED (passed={_passed}, failed={_failed})")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        print("QUOTA_GUARD_TESTS_CRASHED")
        sys.exit(2)
