# -*- coding: utf-8 -*-
# ═══════════════════════════════════════════════════════════════════════════════
# _test_inapi.py — بوابة فحص جسر INAPI (v25.25)
# ═══════════════════════════════════════════════════════════════════════════════
# 24 فحصاً فعلياً على الشبكة الحقيقية. يفشل بصوت عالٍ عند أي تراجع.
# التشغيل:  python _test_inapi.py
# إذا لم يوجد إنترنت، تُتَخطّى فحوص الشبكة وتُعلَن بصراحة (لا تُحسب نجاحاً).
# ═══════════════════════════════════════════════════════════════════════════════

from __future__ import annotations

import os
import re
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import inapi_dz as Z  # noqa: E402

PASS, FAIL, SKIP = 0, 0, 0
FAILED: list[str] = []


def check(name: str, cond: bool, detail: str = "") -> None:
    global PASS, FAIL
    if cond:
        PASS += 1
        print("  ✅ %-52s %s" % (name, detail))
    else:
        FAIL += 1
        FAILED.append(name)
        print("  ❌ %-52s %s" % (name, detail))


def skip(name: str, why: str = "") -> None:
    global SKIP
    SKIP += 1
    print("  ⏭️  %-52s %s" % (name, why))


def section(title: str) -> None:
    print("\n" + "═" * 78)
    print(" " + title)
    print("═" * 78)


# ═══════════════════════════════════════════════════════════════════════════════
# 1) فحوص بلا شبكة — منطق داخلي
# ═══════════════════════════════════════════════════════════════════════════════

def test_offline() -> None:
    section("1) منطق داخلي (بلا شبكة)")

    q = Z.build_query("ciment", "TXT")
    check("build_query يبني الصيغة الصحيحة", q == "( TXT:ciment )", repr(q))

    q2 = Z.build_query("  panneau   solaire ", "TITL")
    check("build_query ينظّف المسافات", q2 == "( TITL:panneau solaire )", repr(q2))

    q3 = Z.build_query("test", "XXYY")
    check("حقل مجهول يُحوَّل إلى TXT", q3 == "( TXT:test )", repr(q3))

    q4 = Z.build_query("a(b)c", "TXT")
    check("الأقواس تُحذف من الاستعلام", "(" not in q4.split(":", 1)[1].rstrip(" )"), repr(q4))

    try:
        Z.build_query("   ", "TXT")
        check("استعلام فارغ يُرفض", False, "لم يرمِ استثناءً")
    except Z.InapiError:
        check("استعلام فارغ يُرفض", True)

    check("QUERY_FIELDS فيه 12 حقلاً", len(Z.QUERY_FIELDS) == 12, str(len(Z.QUERY_FIELDS)))
    for code in ("TXT", "TITL", "APNA", "INNA", "IPC", "AFNB"):
        check("الحقل الرسمي %s معروف" % code, code in Z.QUERY_FIELDS)

    # normalize
    check("normalize يوحّد الحركات", Z.normalize("Ciment Béton") == "ciment beton",
          repr(Z.normalize("Ciment Béton")))
    check("normalize يحذف الترقيم", Z.normalize("a-b/c") == "a b c", repr(Z.normalize("a-b/c")))

    # التشابه
    rec = Z.PatentRecord(app_id="X", title="Procédé de production de ciment")
    rel = Z._relevance("production de ciment", rec)
    check("_relevance يعطي تشابهاً > 0", rel > 0.3, "%.2f" % rel)
    check("_relevance = 0 عند الغياب", Z._relevance("zzz qqq", rec) == 0.0)

    # التحقق من معرّف غير صالح (بلا شبكة — يُرفض قبل الطلب)
    client = Z.InapiClient()
    for bad in ("", "a", "../../etc/passwd", "x" * 60, "id with spaces"):
        try:
            client.detail(bad)
            check("معرّف غير صالح مرفوض: %r" % bad[:20], False, "مرّ!")
        except Z.InapiError as exc:
            check("معرّف غير صالح مرفوض: %r" % bad[:20], "غير صالح" in exc.message_ar, exc.message_ar[:45])
        except Exception as exc:  # noqa: BLE001
            check("معرّف غير صالح مرفوض: %r" % bad[:20], False, type(exc).__name__)
    client.close()

    # قارئ HTML محفوظ (اختبار انحدار على بنية INAPI)
    fixture = os.path.join(os.environ.get("TEMP", "."), "dz_inapi", "ajax_result.xml")
    if os.path.exists(fixture):
        html = open(fixture, encoding="utf-8").read()
        total, recs = Z.InapiClient._parse_list(html)
        check("قارئ الصفوف: مجموع 87", total == 87, str(total))
        check("قارئ الصفوف: 20 سجل", len(recs) == 20, str(len(recs)))
        if recs:
            first = recs[0]
            check("أول سجل: رقم إيداع صحيح", bool(re.match(r"DZ/P/\d{4}/\d+", first.app_number)),
                  first.app_number)
            check("أول سجل: تاريخ إيداع صحيح", bool(re.match(r"\d{4}\.\d{2}\.\d{2}", first.filing_date)),
                  first.filing_date)
            check("أول سجل: CIB غير فارغ", bool(first.ipc), first.ipc[:30])
            check("أول سجل: مُودِع غير فارغ", bool(first.applicants), str(first.applicants[:2]))
    else:
        skip("اختبار انحدار على HTML محفوظ", "لا ملف مرجعي")

    # قارئ التفاصيل محفوظ — يُختبر عبر parse_detail_html
    detail_fixture = os.path.join(os.environ.get("TEMP", "."), "dz_inapi", "detail.html")
    if os.path.exists(detail_fixture):
        d = Z.parse_detail_html(open(detail_fixture, encoding="utf-8").read(), "TEST", "")
        check("قارئ التفاصيل: عنوان موجود", bool(d.get("title")), (d.get("title") or "")[:50])
        check("قارئ التفاصيل: تاريخ الإيداع", bool(d.get("filing_date")), d.get("filing_date", ""))
    else:
        skip("اختبار انحدار على صفحة تفاصيل محفوظة", "لا ملف مرجعي")


# ═══════════════════════════════════════════════════════════════════════════════
# 2) فحوص الشبكة الحقيقية
# ═══════════════════════════════════════════════════════════════════════════════

def test_network() -> None:
    section("2) الشبكة الحقيقية — INAPI")

    t0 = time.time()
    status = Z.engine_status()
    check("engine_status يعمل", isinstance(status, dict) and "ok" in status,
          "%.1fs" % (time.time() - t0))
    if not status.get("ok"):
        skip("كل فحوص الشبكة", "INAPI غير متاحة: %s" % status.get("detail", "")[:70])
        return
    check("INAPI متاحة", True, status.get("detail", "")[:60])

    # ── بحث حقيقي ─────────────────────────────────────────────────────────
    t0 = time.time()
    res = Z.search_patents("ciment", limit=20)
    elapsed = time.time() - t0
    check("البحث نجح بلا خطأ", res.ok, res.error[:70])
    if not res.ok:
        return
    check("البحث أعاد نتائج", res.total > 0, "total=%d" % res.total)
    check("عدد السجلات = 20", len(res.records) == 20, str(len(res.records)))
    check("البحث أسرع من 30 ثانية", elapsed < 30, "%.1fs" % elapsed)

    rec0 = res.records[0]
    check("سجل 1: معرّف داخلي DZP...", bool(re.match(r"^DZP\d+$", rec0.app_id)), rec0.app_id)
    check("سجل 1: عنوان غير فارغ", len(rec0.title) > 10, rec0.title[:50])
    check("سجل 1: رقم إيداع", bool(re.match(r"DZ/P/\d{4}/\d+", rec0.app_number)), rec0.app_number)
    check("سجل 1: تاريخ إيداع", bool(re.match(r"\d{4}\.\d{2}\.\d{2}", rec0.filing_date)),
          rec0.filing_date)
    check("سجل 1: CIB", bool(rec0.ipc), rec0.ipc[:30])
    check("سجل 1: مُودِع", bool(rec0.applicants), str(rec0.applicants[:1]))

    # ── بحث بحقل محدّد ────────────────────────────────────────────────────
    res_t = Z.search_patents("ciment", field="TITL", limit=20)
    check("البحث بالعنوان TITL يعمل", res_t.ok, res_t.error[:60])
    check("TITL يعطي نتائج أقل أو تساوي TXT",
          res_t.ok and res_t.total <= res.total,
          "TITL=%d ≤ TXT=%d" % (res_t.total if res_t.ok else -1, res.total))

    # ── الترقيم ───────────────────────────────────────────────────────────
    with Z.InapiClient() as c:
        multi = c.search("ciment", field="TXT", max_pages=2)
        check("الترقيم: صفحتان", multi.pages_fetched == 2, str(multi.pages_fetched))
        check("الترقيم: 40 سجلاً", len(multi.records) == 40, str(len(multi.records)))
        if len(multi.records) >= 40:
            ids = [r.app_id for r in multi.records]
            check("الترقيم: لا تكرار بين الصفحتين", len(set(ids)) == len(ids),
                  "%d فريد" % len(set(ids)))
            check("الترقيم: الصفحة 2 مختلفة", ids[0] != ids[20],
                  "%s ≠ %s" % (ids[0], ids[20]))

    # ── التفاصيل ──────────────────────────────────────────────────────────
    target = None
    for r in res.records:
        if r.app_id:
            target = r
            break
    if target:
        t0 = time.time()
        with Z.InapiClient() as c:
            try:
                d = c.detail(target.app_id)
                check("التفاصيل: جُلبت", True, "%.1fs" % (time.time() - t0))
                check("التفاصيل: عنوان", bool(d.get("title")), (d.get("title") or "")[:50])
                check("التفاصيل: رقم إيداع", bool(d.get("app_number")), d.get("app_number", ""))
                check("التفاصيل: تاريخ إيداع", bool(d.get("filing_date")), d.get("filing_date", ""))
                check("التفاصيل: أقسام ببليوغرافية ≥ 8",
                      len(d.get("raw_sections") or {}) >= 8,
                      str(len(d.get("raw_sections") or {})))
                check("التفاصيل: ملخّص أو عناصر حماية",
                      bool(d.get("abstract") or d.get("claims")),
                      "abs=%d claims=%d" % (len(d.get("abstract") or ""),
                                            len(d.get("claims") or "")))
                # الكاش
                t1 = time.time()
                d2 = c.detail(target.app_id)
                check("الكاش يعمل (أسرع من 0.5ث)", time.time() - t1 < 0.5,
                      "%.2fs" % (time.time() - t1))
                check("الكاش يُعيد نفس المعرّف", d2.get("app_id") == d.get("app_id"))
            except Z.InapiError as exc:
                check("التفاصيل: جُلبت", False, exc.message_ar[:70])

    # ── صورة مصغّرة (لا يُشترط وجودها) ────────────────────────────────────
    with Z.InapiClient() as c:
        thumb = c.thumbnail(target.app_id) if target else None
        if thumb:
            check("الصورة: JPEG صالح", thumb[:2] == b"\xff\xd8", "%d بايت" % len(thumb))
        else:
            skip("الصورة المصغّرة", "لا صورة لهذه البراءة (أمر طبيعي)")


# ═══════════════════════════════════════════════════════════════════════════════
# 3) فحص السابقة + التنسيق
# ═══════════════════════════════════════════════════════════════════════════════

def test_prior_art() -> None:
    section("3) فحص السابقة الأولي + التنسيق")

    if not Z.engine_status().get("ok"):
        skip("prior_art_probe", "INAPI غير متاحة")
        return
    rep = Z.prior_art_probe("production de ciment", keywords=["ciment"], limit_per_term=5)
    check("prior_art_probe يُعيد dict", isinstance(rep, dict))
    check("prior_art_probe فيه terms", bool(rep.get("terms")), str(rep.get("terms")))
    check("prior_art_probe فيه disclaimer", "رسمي" in (rep.get("disclaimer") or ""),
          (rep.get("disclaimer") or "")[:40])
    check("prior_art_probe بلا أخطاء", not rep.get("errors"), str(rep.get("errors"))[:60])
    check("prior_art_probe يُرتّب بالتشابه",
          all("relevance" in (r.extra or {}) for r in (rep.get("records") or [])[:3]),
          str(len(rep.get("records") or [])))

    res = Z.search_patents("ciment", limit=5)
    md = Z.format_result_markdown(res)
    check("تنسيق Markdown: عنوان", "INAPI" in md)
    check("تنسيق Markdown: جدول", "|---" in md)
    check("تنسيق Markdown: لا استثناء", True)

    with Z.InapiClient() as c:
        if res.records:
            try:
                d = c.detail(res.records[0].app_id)
                mdd = Z.format_detail_markdown(d)
                check("تنسيق التفاصيل: جدول", "| البند | القيمة |" in mdd)
                check("تنسيق التفاصيل: مصدر", "INAPI" in mdd)
            except Z.InapiError:
                skip("تنسيق التفاصيل", "تعذّر الجلب")


# ═══════════════════════════════════════════════════════════════════════════════
# 4) الوحدات المرتبطة
# ═══════════════════════════════════════════════════════════════════════════════

def test_integration() -> None:
    section("4) التكامل مع محرّك البراءات")

    try:
        import inapi_smart_mod as SM
        check("inapi_smart_mod يُستورد", True)
    except Exception as exc:  # noqa: BLE001
        check("inapi_smart_mod يُستورد", False, "%s: %s" % (type(exc).__name__, str(exc)[:60]))
        return

    check("inapi_search_real موجودة", hasattr(SM, "inapi_search_real"))
    if hasattr(SM, "inapi_search_real"):
        r = SM.inapi_search_real("ciment", limit=5)
        check("inapi_search_real: مفتاح ok", "ok" in r)
        if r.get("ok"):
            check("inapi_search_real: عدّاد > 0", r.get("total", 0) > 0, "total=%d" % r.get("total", 0))
            check("inapi_search_real: سجلات", len(r.get("records") or []) > 0,
                  str(len(r.get("records") or [])))
            check("inapi_search_real: زمن مُقاس", r.get("elapsed_s", 0) >= 0)

    if hasattr(SM, "_inapi_search_direct"):
        rows = SM._inapi_search_direct("ciment")
        check("_inapi_search_direct يُعيد قائمة", isinstance(rows, list), str(len(rows)))
        if rows:
            check("الصف الأول فيه source=INAPI-DZ", rows[0].get("source") == "INAPI-DZ",
                  str(rows[0].get("source")))
            check("الصف الأول فيه official=True", rows[0].get("official") is True)

    # التكامل مع الواجهة
    try:
        import ui_inapi_dz
        check("ui_inapi_dz يُستورد", True)
        check("ui_inapi_dz: render_inapi_panel", hasattr(ui_inapi_dz, "render_inapi_panel"))
        check("ui_inapi_dz: render_inapi_quick", hasattr(ui_inapi_dz, "render_inapi_quick"))
    except Exception as exc:  # noqa: BLE001
        check("ui_inapi_dz يُستورد", False, "%s: %s" % (type(exc).__name__, str(exc)[:60]))

    # المسار الاحتياطي: وجوده فقط (لا نشغّل متصفحاً في كل فحص)
    try:
        import inapi_browser_dz as BR
        avail = BR.browser_available()
        check("المسار الاحتياطي: كروم موجود", avail.get("found") is True, avail.get("browser", "")[:60])
        check("المسار الاحتياطي: websocket متاح", avail.get("websocket_client") is True)
    except Exception as exc:  # noqa: BLE001
        check("المسار الاحتياطي يُستورد", False, "%s: %s" % (type(exc).__name__, str(exc)[:60]))


# ═══════════════════════════════════════════════════════════════════════════════

def main() -> int:
    print("╔" + "═" * 76 + "╗")
    print("║  DZ-RetroFit — بوابة فحص INAPI (v25.25)" + " " * 35 + "║")
    print("╚" + "═" * 76 + "╝")
    t0 = time.time()

    test_offline()
    test_network()
    test_prior_art()
    test_integration()

    print("\n" + "═" * 78)
    print(" النتيجة: %d ✅ · %d ❌ · %d ⏭️  — %.1f ثانية"
          % (PASS, FAIL, SKIP, time.time() - t0))
    if FAILED:
        print(" الفحوص الفاشلة:")
        for name in FAILED:
            print("   • " + name)
    print("═" * 78)
    return 0 if FAIL == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
