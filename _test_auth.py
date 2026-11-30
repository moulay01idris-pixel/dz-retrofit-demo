# DZ-RetroFit v25.16 — _test_auth.py — اختبار A1 (مصادقة + جلسات + صلاحيات)
# يعمل على قاعدة بيانات مؤقتة تماماً — لا يلمس بيانات المنصة الحقيقية.
# التشغيل:  py _test_auth.py
# النجاح:  AUTH_TESTS_OK

import os
import sqlite3
import sys
import tempfile
import traceback

_TMP = tempfile.mkdtemp(prefix="dz_auth_test_")
os.environ["DZ_AUTH_DB"] = os.path.join(_TMP, "test_auth.db")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import auth_dz as A  # noqa: E402  (يجب أن يأتي بعد ضبط البيئة)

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
    print("=" * 60)
    print("A1 — اختبار المصادقة")
    print("=" * 60)

    # 1) قاعدة فارغة
    A.init_auth_db()
    check("قاعدة جديدة بلا مستخدمين", A.count_users() == 0, f"count={A.count_users()}")

    # 2) المشرف الأول
    ok, msg, admin = A.first_user_setup("Admin@DZ.dz", "Karami2026", "المهندس كرامي")
    check("إنشاء المشرف الأول", ok and admin is not None, msg)
    check("دور المشرف الأول = admin", bool(admin) and admin["role"] == "admin")
    check("البريد يُطبَّع إلى حروف صغيرة", bool(admin) and admin["email"] == "admin@dz.dz")
    ok2, msg2, _ = A.first_user_setup("x@y.dz", "Karami2026", "آخر")
    check("منع إنشاء مشرف ثانٍ", (not ok2), msg2)

    # 3) سياسة كلمة المرور
    check("رفض كلمة قصيرة", not A.validate_password("Ab1")[0])
    check("رفض كلمة بلا رقم", not A.validate_password("OnlyLetters")[0])
    check("رفض كلمة بلا حرف", not A.validate_password("123456789")[0])
    check("رفض كلمة شائعة", not A.validate_password("password1")[0])
    check("قبول كلمة سليمة", A.validate_password("Karami2026")[0])

    # 4) إنشاء مستخدمين
    ok, msg, inv = A.create_user("inventor@test.dz", "Invent2026", "أحمد المخترع", "0555000000", "inventor")
    check("إنشاء حساب مخترع", ok and inv is not None, msg)
    ok_dup, msg_dup, _ = A.create_user("inventor@test.dz", "Invent2026", "مكرر", "", "inventor")
    check("منع تكرار البريد", (not ok_dup), msg_dup)
    ok_role, _, _ = A.create_user("bad@test.dz", "Invent2026", "دور خاطئ", "", "hacker")
    check("منع دور غير معروف", (not ok_role))
    ok_short, _, _ = A.create_user("short@test.dz", "Ab1", "اسم صحيح", "", "client")
    check("منع كلمة مرور ضعيفة عند التسجيل", (not ok_short))

    # 5) الدخول
    ok, msg, user = A.authenticate("inventor@test.dz", "Invent2026")
    check("دخول صحيح", ok and user is not None, msg)
    ok_bad, msg_bad, _ = A.authenticate("inventor@test.dz", "WrongPass1")
    check("رفض كلمة مرور خاطئة", (not ok_bad), msg_bad)
    ok_ghost, _, _ = A.authenticate("ghost@test.dz", "Invent2026")
    check("رفض بريد غير مسجَّل", (not ok_ghost))

    # 6) الجلسات
    token = A.create_session(int(inv["id"]))
    check("إنشاء جلسة يعيد رمزاً طويلاً", len(token) >= 32)
    check("الرمز صالح ويُعيد المستخدم", bool(A.get_user_by_token(token)))
    conn = sqlite3.connect(A.DB_PATH)
    try:
        stored = [r[0] for r in conn.execute("SELECT token_hash FROM sessions").fetchall()]
    finally:
        conn.close()
    check("الرمز لا يُخزَّن صراحةً (تجزئة فقط)", token not in stored and len(stored[0]) == 64)

    A.revoke_session(token)
    check("إبطال الجلسة يمنع استخدام الرمز", A.get_user_by_token(token) is None)

    expired = A.create_session(int(inv["id"]), days=0)
    check("الجلسة المنتهية مرفوضة", A.get_user_by_token(expired) is None)

    token2 = A.create_session(int(inv["id"]))
    check("جلسة جديدة صالحة", bool(A.get_user_by_token(token2)))

    # 7) الصلاحيات
    check("المخترع يملك أدوات الابتكار", A.has_permission(inv, "inventor_tools"))
    check("المخترع لا يملك الإدارة", not A.has_permission(inv, "admin"))
    check("المشرف يملك كل الصلاحيات", A.has_permission(admin, "admin"))
    check("الزائر بلا صلاحيات", not A.has_permission(None, "forum_post"))
    A.set_role(int(inv["id"]), "partner")
    partner = A.get_user(int(inv["id"]))
    check("تغيير الدور يعمل", partner["role"] == "partner")
    check("الشريك يرى سوق المستثمرين", A.has_permission(partner, "investors_view"))
    A.set_role(int(inv["id"]), "inventor")

    # 8) تغيير كلمة المرور
    ok_cp, msg_cp = A.change_password(int(inv["id"]), "WrongOld1", "NewPass2026")
    check("رفض التغيير بكلمة قديمة خاطئة", (not ok_cp), msg_cp)
    ok_cp2, msg_cp2 = A.change_password(int(inv["id"]), "Invent2026", "NewPass2026")
    check("تغيير كلمة المرور بنجاح", ok_cp2, msg_cp2)
    check("الجلسات القديمة أُبطلت بعد التغيير", A.get_user_by_token(token2) is None)
    ok_old, _, _ = A.authenticate("inventor@test.dz", "Invent2026")
    check("الكلمة القديمة لم تعد تعمل", (not ok_old))
    ok_new, _, _ = A.authenticate("inventor@test.dz", "NewPass2026")
    check("الكلمة الجديدة تعمل", ok_new)

    # 9) القفل بعد المحاولات الفاشلة
    A.create_user("lock@test.dz", "LockTest2026", "حساب القفل", "", "client")
    for _ in range(A.MAX_FAILED_ATTEMPTS):
        A.authenticate("lock@test.dz", "WrongPass9")
    ok_locked, msg_locked, _ = A.authenticate("lock@test.dz", "LockTest2026")
    check("القفل يمنع الدخول حتى بكلمة صحيحة", (not ok_locked), msg_locked)
    check("رسالة القفل عربية وواضحة", "قفل" in msg_locked, msg_locked)

    # 10) إيقاف الحساب
    ok_d, _, _ = A.create_user("off@test.dz", "OffTest2026", "حساب موقوف", "", "client")
    off = A.get_user_by_email("off@test.dz")
    A.set_active(int(off["id"]), False)
    ok_off, msg_off, _ = A.authenticate("off@test.dz", "OffTest2026")
    check("الحساب الموقوف لا يدخل", (not ok_off), msg_off)

    # 11) إعادة تعيين بكلمة مؤقتة
    temp = A.generate_temp_password()
    check("كلمة المرور المؤقتة صالحة", A.validate_password(temp)[0], temp)
    ok_reset, msg_reset = A.reset_password_by_admin(int(off["id"]), temp, int(admin["id"]))
    check("المشرف يعيد تعيين كلمة المرور", ok_reset, msg_reset)
    A.set_active(int(off["id"]), True)
    ok_temp, _, _ = A.authenticate("off@test.dz", temp)
    check("الدخول بالكلمة المؤقتة", ok_temp)

    # 12) لا تسريب للتجزئة في الواجهة
    users = A.list_users()
    check("قائمة المستخدمين بلا pwd_hash", all("pwd_hash" not in u for u in users))
    single = A.get_user(int(admin["id"]))
    check("get_user بلا pwd_hash", "pwd_hash" not in single)

    # 13) سجل الأحداث
    events = A.recent_events(100)
    check("سجل الأحداث يعمل", len(events) > 0)
    actions = {e["action"] for e in events}
    check("تسجيل الدخول مُسجَّل", "login" in actions, str(actions))
    check("تسجيل الحساب مُسجَّل", "register" in actions, str(actions))

    print("-" * 60)
    if _failed == 0:
        print(f"AUTH_TESTS_OK ({_passed}/{_passed})")
        return 0
    print(f"AUTH_TESTS_FAILED (passed={_passed}, failed={_failed})")
    return 1


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception:
        traceback.print_exc()
        print("AUTH_TESTS_CRASHED")
        sys.exit(2)
