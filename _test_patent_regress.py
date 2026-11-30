# -*- coding: utf-8 -*-
"""انحدار: هل ما زال محرّك البراءات يعمل بعد ربط INAPI الحقيقي؟"""
import sys
import time

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

print("=== 1) multi_check ===")
import inapi_smart_mod as SM

t0 = time.time()
r = SM.multi_check("ciment", focus_class2=True, use_legal_ai=False)
print("  الزمن: %.1f ث" % (time.time() - t0))
print("  success:", r.get("success"))
print("  sources_status:", r.get("sources_status"))
print("  results_count:", r.get("results_count"), "| similar_found:", r.get("similar_found"))
print("  risk_level:", r.get("risk_level"))
print("  نتائج INAPI-DZ:", len([x for x in (r.get("results") or []) if x.get("source") == "INAPI-DZ"]))

print("\n=== 2) search_inapi ===")
t0 = time.time()
s = SM.search_inapi("ciment")
print("  الزمن: %.1f ث" % (time.time() - t0))
print("  مفاتيح:", sorted(k for k in s.keys() if k != "results")[:12])
print("  results_count:", s.get("results_count"), "| similar:", s.get("similar_found"))

print("\n=== 3) classify_nice ===")
n = SM.classify_nice("كرسي معدني قابل للطي")
print("  الصنف:", n.get("class_code") or n.get("code"), "|", (n.get("title") or n.get("label") or "")[:60])

print("\n=== 4) patent_auto_engine ===")
try:
    import patent_auto_engine as PA
    print("  يُستورد: True")
    t0 = time.time()
    res = PA.search_inapi_dz("ciment")
    print("  search_inapi_dz: %d نتيجة في %.1f ث" % (len(res), time.time() - t0))
    if res:
        print("  أول نتيجة:", str(res[0])[:150])
except Exception as exc:  # noqa: BLE001
    print("  ❌", type(exc).__name__, str(exc)[:200])

print("\n=== 5) generate_smart_modifications (بلا AI) ===")
try:
    mods = SM.generate_smart_modifications("كرسي معدني قابل للطي", {"results": [], "similar_found": 0})
    print("  اقتراحات:", len(mods))
except Exception as exc:  # noqa: BLE001
    print("  ❌", type(exc).__name__, str(exc)[:150])

print("\nانتهى.")
