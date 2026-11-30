# -*- coding: utf-8 -*-
"""تشخيص: بنية صفحة الترقيم مقابل صفحة البحث."""
import re
import sys

from bs4 import BeautifulSoup

sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import inapi_dz as Z

c = Z.InapiClient()
c._ensure_ready()
html1 = c._post_search("ciment", "TXT")
html2 = c._get_page(1)
c.close()

for name, html in (("search", html1), ("page2", html2)):
    print("=" * 70, name, len(html))
    soup = BeautifulSoup(html, "lxml")
    table = soup.find("table", id="dataTable")
    print("  table:", bool(table))
    if table:
        tbody = table.find("tbody")
        print("  tbody:", bool(tbody))
        if tbody:
            trs = tbody.find_all("tr")
            print("  tbody tr:", len(trs))
            for tr in trs[:3]:
                print("     id=", repr(tr.get("id")), "class=", tr.get("class"))
                prod = tr.find("div", class_="product-content")
                print("       product-content:", bool(prod))
        # كل tr في الجدول
        alltr = table.find_all("tr")
        print("  all tr:", len(alltr))
        withid = [t for t in alltr if t.get("id")]
        print("  tr with id:", len(withid), [t.get("id") for t in withid[:4]])
    print("  regex <tr id='DZP..'>:", len(re.findall(r'<tr[^>]+id="(DZP\w+)"', html)))
    print("  product-content count:", len(soup.select("div.product-content")))
    print("  dataTable tbody tr selector:", len(soup.select("#dataTable tbody tr")))
    # أين الصفوف؟
    for div in soup.select("div.product-content")[:2]:
        print("     prod in tag:", div.find_parent("tr") is not None,
              "| parent chain:", [p.name for p in list(div.parents)[:5]])
    # هل يوجد div id=dataTable؟
    print("  div#dataTable:", bool(soup.find("div", id="dataTable")))
    print("  أي عنصر id=dataTable:",
          [t.name for t in soup.find_all(id="dataTable")])
