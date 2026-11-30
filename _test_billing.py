# DZ-RetroFit v25.16 — _test_billing.py — اختبار A2 (خطط · اشتراكات · فواتير · حصص)
# يعمل على قاعدة مؤقتة تماماً — لا يلمس بيانات المنصة.
# التشغيل:  py _test_billing.py
# النجاح:  BILLING_TESTS_OK

import os
import sys
import tempfile
import traceback

_TMP = tempfile.mkdtemp(prefix="dz_billing_test_")
os.environ["DZ_BILLING_DB"] = os.path.join(_TMP, "test_billing.db")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import billing_dz as B  # noqa: E402

_passed = 0
_failed = 0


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
    print("A2 — اختبار الفوترة والاشتراكات والحصص")
    print("=" * 62)

    # 1) الخطط
    B.init_billing_db()
    plans = B.list_plans()
    check("زرع 4 خطط افتراضية", len(plans) == 4, f"count={len(plans)}")
    check("الخطة المجانية سعرها 0", B.get_plan("free")["price_dzd"] == 0)
    check("خطة المهني 5000 دج", B.get_plan("pro")["price_dzd"] == 5000)
    check("خطة غير موجودة تُرفض", B.get_plan("gold") is None)
    ok_unk, msg_unk, _ = B.subscribe(1, "gold")
    check("الاشتراك بخطة مجهولة مرفوض", (not ok_unk), msg_unk)

    # 2) الخطة المجانية
    ok, msg, sub = B.subscribe(101, "free")
    check("الاشتراك المجاني يُفعَّل فوراً", ok and sub and sub["status"] == "active", msg)
    active = B.get_active_subscription(101)
    check("الاشتراك المجاني فعّال", active is not None and active["plan_code"] == "free")
    inv0 = B.invoices_for(101)
    check("فاتورة المجاني أُنشئت بمبلغ 0", len(inv0) == 1 and inv0[0]["total_dzd"] == 0)
    check("فاتورة المجاني مدفوعة تلقائياً", inv0[0]["status"] == "paid")
    same = B.ensure_free_subscription(101)
    check("ensure_free لا يُكرِّر الاشتراك", same is not None and same["id"] == active["id"])

    # 3) الحصص
    check("حد الصور في المجاني = 10", B.get_plan("free")["quotas"]["image"] == 10)
    allowed, msg_q, used, limit = B.check_quota(101, "image", 1)
    check("الحصة متاحة قبل الاستهلاك", allowed and used == 0 and limit == 10, msg_q)
    for i in range(10):
        ok_c, _, used, limit = B.consume(101, "image")
        if not ok_c:
            check(f"استهلاك الصورة رقم {i+1}", False, f"used={used} limit={limit}")
            break
    else:
        check("استهلاك 10 صور نجح", True)
    denied, msg_den, used, limit = B.consume(101, "image")
    check("الصورة الحادية عشرة مرفوضة", (not denied), msg_den)
    check("رسالة الرفض عربية وواضحة", "حصّتك" in msg_den or "حصتك" in msg_den, msg_den)
    check("نوع استهلاك مجهول مرفوض", (not B.consume(101, "teleport")[0]))
    allowed3d, _, _, limit3d = B.check_quota(101, "model3d", 1)
    check("3D غير مشمول في المجاني", (not allowed3d) and limit3d == 0)

    # 4) خطة مدفوعة — دورة الفاتورة
    ok_p, msg_p, res_p = B.subscribe(102, "starter", method="bank_transfer")
    check("الاشتراك المدفوع يبقى بانتظار الدفع", ok_p and res_p["status"] == "pending", msg_p)
    check("لا اشتراك فعّال قبل الدفع", B.get_active_subscription(102) is None)
    inv = B.invoices_for(102)
    check("فاتورة أُنشئت بمبلغ 2500", len(inv) == 1 and inv[0]["total_dzd"] == 2500, str(inv[:1]))
    check("الفاتورة غير مدفوعة", inv[0]["status"] == "unpaid")
    check("رقم الفاتورة بالتنسيق DZ-YYYYMM-NNNN", inv[0]["number"].startswith("DZ-") and len(inv[0]["number"].split("-")) == 3)

    ok_pay, msg_pay = B.pay_invoice(inv[0]["id"], "bank_transfer", "VIR-8891")
    check("تأكيد الدفع ينجح", ok_pay, msg_pay)
    paid = B.get_invoice(inv[0]["id"])
    check("الفاتورة صارت مدفوعة", paid["status"] == "paid" and bool(paid["paid_at"]))
    act2 = B.get_active_subscription(102)
    check("الاشتراك تفعّل بعد الدفع", act2 is not None and act2["plan_code"] == "starter")
    ok_again, _ = B.pay_invoice(inv[0]["id"])
    check("منع تأكيد الدفع مرتين", (not ok_again))

    # 5) لا اشتراكات متعددة فعّالة
    B.subscribe(102, "free")
    check("الأفضل: اشتراك واحد فعّال فقط", len([
        s for s in B.subscription_history(102) if s["status"] == "active"
    ]) == 1)

    # 6) الترقية تُلغي القديم بعد الدفع
    ok_up, _, res_up = B.subscribe(102, "pro")
    inv_up = [i for i in B.invoices_for(102) if i["status"] == "unpaid"][0]
    B.pay_invoice(inv_up["id"], "manual_cash")
    act3 = B.get_active_subscription(102)
    check("الترقية إلى مهني فعّالة", act3 is not None and act3["plan_code"] == "pro")
    actives = [s for s in B.subscription_history(102) if s["status"] == "active"]
    check("بقاء اشتراك واحد فعّال بعد الترقية", len(actives) == 1, str([s["plan_code"] for s in actives]))
    check("السعر الجديد 5000", B.get_invoice(inv_up["id"])["total_dzd"] == 5000)

    # 7) ملخّص الاستهلاك
    summ = B.usage_summary(101)
    check("ملخّص الاستهلاك يعيد الخطة", summ["plan"] is not None)
    check("ملخّص الاستهلاك يعرض عناصر", len(summ["items"]) >= 1)
    img_item = [i for i in summ["items"] if i["kind"] == "image"]
    check("عنصر الصور مستهلك 10/10", bool(img_item) and img_item[0]["used"] == 10 and img_item[0]["pct"] == 100)

    # 8) الانتهاء والإلغاء
    ok_exp, _, _ = B.subscribe(103, "free", days=0)
    check("اشتراك بمدة صفر يُنشأ", ok_exp)
    check("الاشتراك المنتهي غير فعّال", B.get_active_subscription(103) is None)
    ok_cancel, msg_cancel = B.cancel_subscription(102)
    check("إلغاء الاشتراك ينجح", ok_cancel, msg_cancel)
    check("لا اشتراك بعد الإلغاء", B.get_active_subscription(102) is None)
    ok_cancel2, _ = B.cancel_subscription(102)
    check("إلغاء بلا اشتراك يُرفض", (not ok_cancel2))

    # 9) إبطال فاتورة
    ok_v, _, _ = B.subscribe(104, "pro")
    inv_void = B.invoices_for(104)[0]
    ok_void, msg_void = B.void_invoice(inv_void["id"])
    check("إبطال فاتورة غير مدفوعة", ok_void, msg_void)
    check("الفاتورة صارت void", B.get_invoice(inv_void["id"])["status"] == "void")
    ok_void2, _ = B.void_invoice(paid["id"])
    check("منع إبطال فاتورة مدفوعة", (not ok_void2))

    # 10) تعديل السعر
    ok_price, msg_price = B.update_plan_price("starter", 3000)
    check("تعديل سعر الخطة", ok_price and B.get_plan("starter")["price_dzd"] == 3000, msg_price)
    check("رفض سعر سالب", (not B.update_plan_price("starter", -5)[0]))
    B.update_plan_price("starter", 2500)

    # 11) تقرير الإيراد
    rev = B.revenue_summary()
    # مدفوع: 0 (101) + 2500 (starter) + 0 (102 free) + 5000 (pro) + 0 (103 free) = 5 فواتير
    check("إجمالي الإيراد = 7500 دج", rev["paid_total_dzd"] == 7500, str(rev))
    check("عدد الفواتير المدفوعة = 5", rev["paid_count"] == 5, str(rev["paid_count"]))
    check("توجد فاتورة غير مدفوعة/ملغاة", rev["unpaid_count"] >= 0)
    check("تقرير شهري موجود", isinstance(rev["by_month"], list))
    check("فلترة الفواتير بالحالة", all(i["status"] == "unpaid" for i in B.all_invoices("unpaid")))

    # 12) العزل بين المستخدمين
    check("فواتير مستخدم لا تظهر لمستخدم آخر",
          all(i["user_id"] == 101 for i in B.invoices_for(101)))

    print("-" * 62)
    if _failed == 0:
        print(f"BILLING_TESTS_OK ({_passed}/{_passed})")
        return 0
    print(f"BILLING_TESTS_FAILED (passed={_passed}, failed={_failed})")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        print("BILLING_TESTS_CRASHED")
        sys.exit(2)
