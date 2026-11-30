# -*- coding: utf-8 -*-
"""هل تحتوي السجلات الجزائرية على نص عربي؟"""
import json
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import inapi_dz as Z  # noqa: E402

for app_id in ("DZP2021000556", "DZP2021000203", "DZP2022000201"):
    with Z.InapiClient() as c:
        try:
            d = c.detail(app_id)
        except Z.InapiError as e:
            print(app_id, "FAIL", e.message_ar)
            continue
    print("=" * 70)
    print(app_id, "|", (d.get("title") or "")[:80])
    print("  AR في العنوان؟", any("AR" in str(v) for v in (d.get("raw_sections") or {}).get("title", [])))
    print("  أقسام:", list((d.get("raw_sections") or {}).keys()))
    raw_title = (d.get("raw_sections") or {}).get("title", [])
    raw_abs = (d.get("raw_sections") or {}).get("abstract", [])
    print("  title raw:", raw_title[:4])
    print("  abstract raw:", [x[:70] for x in raw_abs[:4]])
    print("  applicants:", d.get("applicants"))
    print("  inventors:", d.get("inventors"))
