# -*- coding: utf-8 -*-
# ═══════════════════════════════════════════════════════════════════════════════
# inapi_browser_dz.py — DZ-RetroFit v25.25 — مسار احتياطي لمحرك INAPI
# ═══════════════════════════════════════════════════════════════════════════════
# الفكرة مأخوذة من برنامج «monstremomo» للمستخدم (بناه Claude Code):
#   لا Selenium، لا ChromeDriver — بل اتصال مباشر بـChrome DevTools Protocol (CDP)
#   على منفذ التصحيح المحلي، مع كتابة/نقر حقيقيين داخل الصفحة.
#
# لماذا نحتاجه؟  المسار الأساسي في inapi_dz.py يكلّم الخادم مباشرة (أسرع 10 مرات).
#   لكن إن غيّرت INAPI نسخة Wicket أو أضافت خطوة JS، فإن المحاكاة المباشرة تنكسر.
#   هنا نُشغّل متصفحاً حقيقياً ونقود الصفحة كما يقودها إنسان — فيبقى العمل مستمراً.
#
# القواعد: كروم محلي، ملف تعريف مؤقت، بلا حساب، بلا رفع بيانات، قراءة فقط.
# ═══════════════════════════════════════════════════════════════════════════════

from __future__ import annotations

import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import urllib.request
from dataclasses import dataclass
from typing import Dict, List, Optional

PAGE_URL = "http://inapi.dz:2023/wopublish-search/public/patents"
CHROME_CANDIDATES = (
    r"C:\Program Files\Google\Chrome\Application\chrome.exe",
    r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
    os.path.join(os.environ.get("LOCALAPPDATA", ""), r"Google\Chrome\Application\chrome.exe"),
    r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
    r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
)
DEFAULT_PORT = 9401


class BrowserUnavailable(Exception):
    """لا يوجد كروم/إيدج، أو تعذّر فتح منفذ التصحيح."""


def find_browser() -> Optional[str]:
    for path in CHROME_CANDIDATES:
        if path and os.path.exists(path):
            return path
    return None


# ═══════════════════════════════════════════════════════════════════════════════
# عميل CDP مصغّر: قارئ واحد في خيط مستقل + جدول انتظار — يمنع تعارض المقبس
# ═══════════════════════════════════════════════════════════════════════════════

class _CDP:
    def __init__(self, ws_url: str, timeout: float = 60.0):
        os.environ["NO_PROXY"] = "127.0.0.1,localhost,::1"
        import websocket  # websocket-client

        self.ws = websocket.create_connection(
            ws_url, timeout=timeout, suppress_origin=True,
            http_no_proxy=["127.0.0.1", "localhost", "::1"])
        self._id = 0
        self._pending: Dict[int, Dict] = {}
        self._lock = threading.Lock()
        self._cv = threading.Condition(self._lock)
        self._stop = False
        self.events: List[Dict] = []
        threading.Thread(target=self._reader, daemon=True).start()

    def _reader(self) -> None:
        while not self._stop:
            try:
                raw = self.ws.recv()
            except Exception:  # noqa: BLE001
                break
            try:
                msg = json.loads(raw)
            except Exception:  # noqa: BLE001
                continue
            mid = msg.get("id")
            if mid is None:
                self.events.append(msg)
                continue
            with self._cv:
                self._pending[mid] = msg
                self._cv.notify_all()

    def send(self, method: str, params: Optional[Dict] = None, timeout: float = 60.0) -> Dict:
        with self._lock:
            self._id += 1
            mid = self._id
        self.ws.send(json.dumps({"id": mid, "method": method, "params": params or {}}))
        deadline = time.time() + timeout
        while True:
            with self._cv:
                if mid in self._pending:
                    return self._pending.pop(mid)
                if time.time() > deadline:
                    raise TimeoutError("CDP: لم يصل رد على %s" % method)
                self._cv.wait(0.25)

    def eval(self, expression: str, timeout: float = 60.0):
        res = self.send("Runtime.evaluate",
                        {"expression": expression, "returnByValue": True, "awaitPromise": True},
                        timeout=timeout)
        payload = res.get("result", {})
        if payload.get("exceptionDetails"):
            return None
        return payload.get("result", {}).get("value")

    def close(self) -> None:
        self._stop = True
        try:
            self.ws.close()
        except Exception:  # noqa: BLE001
            pass


def _http_json(url: str, timeout: float = 5.0) -> Dict:
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    with opener.open(url, timeout=timeout) as resp:
        return json.loads(resp.read().decode("utf-8", "replace"))


@dataclass
class BrowserSearch:
    ok: bool = False
    total: int = 0
    records: List[Dict] = None  # type: ignore[assignment]
    html: str = ""
    error: str = ""
    elapsed_s: float = 0.0

    def __post_init__(self) -> None:
        if self.records is None:
            self.records = []


# ═══════════════════════════════════════════════════════════════════════════════
# البحث عبر المتصفح
# ═══════════════════════════════════════════════════════════════════════════════

def search_via_browser(query: str, headless: bool = True, port: int = DEFAULT_PORT,
                       wait_s: float = 12.0, keep_open: bool = False) -> BrowserSearch:
    """
    ينفّذ البحث داخل متصفح حقيقي ويُعيد السجلات المقروءة من جدول النتائج.
    يُعيد BrowserSearch دائماً — لا يرمي، والسبب يُكتب في .error.
    """
    t0 = time.time()
    out = BrowserSearch()
    exe = find_browser()
    if not exe:
        out.error = "لم أجد كروم أو إيدج على هذا الجهاز — المسار المباشر (inapi_dz) يبقى كافياً."
        return out
    if not (query or "").strip():
        out.error = "استعلام فارغ."
        return out

    profile = os.path.join(tempfile.gettempdir(), "dz_inapi_browser_profile")
    os.makedirs(profile, exist_ok=True)
    args = [exe, "--remote-debugging-port=%d" % port, "--user-data-dir=" + profile,
            "--no-first-run", "--no-default-browser-check", "--disable-gpu",
            "--disable-extensions", "--window-size=1400,1000"]
    if headless:
        args.append("--headless=new")
    args.append("about:blank")

    proc: Optional[subprocess.Popen] = None
    cdp: Optional[_CDP] = None
    try:
        proc = subprocess.Popen(args, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        version = None
        deadline = time.time() + 45
        while time.time() < deadline:
            try:
                version = _http_json("http://127.0.0.1:%d/json/version" % port, timeout=4)
                break
            except Exception:  # noqa: BLE001
                time.sleep(0.6)
        if not version:
            out.error = "فتح كروم لكن منفذ التصحيح لم يستجب (قد يمنعه مضاد الفيروسات)."
            return out

        targets = _http_json("http://127.0.0.1:%d/json/list" % port)
        pages = [t for t in targets if t.get("type") == "page"]
        if not pages:
            out.error = "لم أجد تبويباً صالحاً في كروم."
            return out
        cdp = _CDP(pages[0]["webSocketDebuggerUrl"])
        cdp.send("Page.enable")
        cdp.send("Page.navigate", {"url": PAGE_URL})
        time.sleep(min(15.0, max(6.0, wait_s - 2)))

        has_input = cdp.eval("!!document.getElementById('intelligent_search_component')")
        if not has_input:
            out.error = "صفحة INAPI لم تُحمَّل أو تغيّر بناؤها (لا يوجد حقل بحث)."
            return out

        safe_query = json.dumps(query, ensure_ascii=False)
        cdp.eval("""
        (function(q){
          var el = document.getElementById('intelligent_search_component');
          el.value = q;
          el.dispatchEvent(new Event('input', {bubbles:true}));
          el.dispatchEvent(new Event('change', {bubbles:true}));
          var btn = document.getElementById('buttonSearchBasic');
          if (btn) { btn.click(); return 'clicked'; }
          var f = document.getElementById('id3');
          if (f) { f.submit(); return 'submitted'; }
          return 'no-action';
        })(%s)
        """ % safe_query)
        time.sleep(max(6.0, wait_s))

        out.total = int(cdp.eval(
            "(function(){var m=document.body.innerText.match(/de\\s+(\\d+)\\s+résultats/);"
            "return m?parseInt(m[1],10):0;})()") or 0)
        rows_json = cdp.eval("""
        (function(){
          var out=[];
          document.querySelectorAll('#dataTable tbody tr').forEach(function(tr){
            var prod = tr.querySelector('.product-content') || tr;
            var txt = (prod.innerText||'').trim();
            out.push({id: tr.id || '', text: txt.slice(0, 1200)});
          });
          return JSON.stringify(out);
        })()
        """)
        out.html = cdp.eval("document.documentElement.outerHTML") or ""
        try:
            raw_rows = json.loads(rows_json) if rows_json else []
        except Exception:  # noqa: BLE001
            raw_rows = []

        for row in raw_rows:
            rec = _row_from_text(row.get("id", ""), row.get("text", ""))
            if rec:
                out.records.append(rec)
        out.ok = bool(out.records) or out.total >= 0
        out.elapsed_s = time.time() - t0
        return out
    except Exception as exc:  # noqa: BLE001
        out.error = "%s: %s" % (type(exc).__name__, str(exc)[:180])
        return out
    finally:
        if cdp is not None:
            cdp.close()
        if proc is not None and not keep_open:
            try:
                proc.terminate()
            except Exception:  # noqa: BLE001
                pass


_LABELS = {
    "title": ("intituler:",),
    "app_number": ("Numéro dépot original:", "Numéro de dépot original:"),
    "reg_number": ("Numéro d'enregistrement:",),
    "ipc": ("CIB:",),
    "applicants": ("Déposant:",),
    "inventors": ("Inventeur:",),
}


def _row_from_text(app_id: str, text: str) -> Optional[Dict]:
    """يحوّل نص صف النتيجة إلى سجل مسمّى (نفس منطق inapi_dz لكن على نص المتصفح)."""
    if not text.strip():
        return None
    lines = [ln.strip() for ln in text.split("\n") if ln.strip()]
    rec: Dict = {"app_id": app_id, "title": "", "app_number": "", "filing_date": "",
                 "reg_number": "", "ipc": "", "applicants": [], "inventors": [],
                 "source": "INAPI-Browser"}

    def after(labels) -> List[str]:
        for i, line in enumerate(lines):
            for lab in labels:
                if line.startswith(lab):
                    vals = []
                    for nxt in lines[i + 1:]:
                        if re.match(r"^\(\d{2}", nxt) or nxt.endswith(":"):
                            break
                        vals.append(nxt)
                    return vals
        return []

    rec["title"] = " ".join(after(_LABELS["title"])).strip()
    appno = after(_LABELS["app_number"])
    rec["app_number"] = appno[0] if appno else ""
    filing = after(("Date de dépot",))
    dates = [d for d in re.findall(r"\d{4}\.\d{2}\.\d{2}", " ".join(filing))]
    rec["filing_date"] = dates[0] if dates else ""
    regno = after(_LABELS["reg_number"])
    rec["reg_number"] = regno[0] if regno else ""
    ipc = after(_LABELS["ipc"])
    rec["ipc"] = ", ".join(x for x in ipc if re.search(r"[A-H]\d{2}[A-Z]", x))
    rec["applicants"] = [p for p in re.split(r";\s*", " ".join(after(_LABELS["applicants"]))) if p]
    rec["inventors"] = [p for p in re.split(r";\s*", " ".join(after(_LABELS["inventors"]))) if p]
    return rec if (rec["title"] or rec["app_number"]) else None


def browser_available() -> Dict:
    """هل المسار الاحتياطي قابل للاستعمال؟ (لا يشغّل المتصفح)"""
    exe = find_browser()
    try:
        import websocket  # noqa: F401
        has_ws = True
    except Exception:  # noqa: BLE001
        has_ws = False
    return {"browser": exe or "", "found": bool(exe), "websocket_client": has_ws,
            "usable": bool(exe and has_ws)}


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    print("حالة المسار الاحتياطي:", browser_available())
    term = sys.argv[1] if len(sys.argv) > 1 else "ciment"
    print("\nبحث عبر المتصفح:", term)
    res = search_via_browser(term, headless=True)
    print("ok=%s · total=%d · records=%d · %.1fs · error=%s"
          % (res.ok, res.total, len(res.records), res.elapsed_s, res.error or "—"))
    for r in res.records[:5]:
        print("  • %-14s %s" % (r.get("app_number", "—"), (r.get("title") or "")[:80]))
    if res.html:
        out = os.path.join(tempfile.gettempdir(), "dz_inapi_browser.html")
        with open(out, "w", encoding="utf-8") as fh:
            fh.write(res.html)
        print("HTML محفوظ:", out)
    shutil.rmtree(f"{tempfile.gettempdir()}/dz_inapi_browser_profile", ignore_errors=True)
