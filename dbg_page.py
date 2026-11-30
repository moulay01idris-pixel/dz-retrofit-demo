# -*- coding: utf-8 -*-
"""تشخيص: لماذا لا يُجلب الصفحة الثانية داخل search()؟"""
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import inapi_dz as Z

c = Z.InapiClient(verbose=True)
c._ensure_ready()
print("base:", c._base)
print("jsessionid:", c._jsessionid[:10], "len", len(c._jsessionid))

html = c._post_search("ciment", "TXT")
total, rows = c._parse_list(html)
print("POST -> total", total, "rows", len(rows))

# جرّب نفس ما يفعله _get_page لكن بلا التقاط الخطأ
import time
url = (c._base + Z.PUBLIC_PATENTS + ";jsessionid=" + c._jsessionid
       + (Z._NAV_SUFFIX % 1) + "&_=%d" % int(time.time() * 1000))
print("\nURL:", url[:220])
headers = {
    "Wicket-Ajax": "true",
    "X-Requested-With": "XMLHttpRequest",
    "Wicket-Ajax-BaseURL": Z._AJAX_BLOCK_HEADER,
    "Accept": "application/xml, text/xml, */*; q=0.01",
    "Referer": c._session_referer(),
}
r = c._session.get(url, headers=headers, timeout=90)
print("GET status:", r.status_code, "len", len(r.text))
t2, rows2 = c._parse_list(r.text)
print("pages2 total", t2, "rows", len(rows2))
if r.status_code != 200:
    print(r.text[:500])

# الآن جرّب search() الحقيقية
print("\n--- search(max_pages=2) ---")
res = c.search("ciment", max_pages=2)
print("error:", repr(res.error))
print("total", res.total, "records", len(res.records), "pages", res.pages_fetched)
c.close()
