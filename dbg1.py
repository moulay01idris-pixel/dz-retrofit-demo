# -*- coding: utf-8 -*-
"""اختبار تشخيصي — لماذا لا تُقرأ حقول الصف؟"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import inapi_dz as Z  # noqa: E402

txt = open(r"C:\Users\idris\AppData\Local\Temp\dz_inapi\ajax_result.xml", encoding="utf-8").read()
total, recs = Z.InapiClient._parse_list(txt)
print("total:", total, "records:", len(recs))
for r in recs[:3]:
    print("---", r.app_id)
    print("   title   :", r.title[:60])
    print("   app_no  :", repr(r.app_number))
    print("   filing  :", repr(r.filing_date))
    print("   reg_no  :", repr(r.reg_number))
    print("   ipc     :", repr(r.ipc))
    print("   appl    :", r.applicants)
    print("   inv     :", r.inventors)
