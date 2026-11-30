# image_board_dz.py — DZ-RetroFit v25.18 — «لوحتي»: سجل التصاميم + المفضلة + التكبير المحلي
# يحفظ كل صورة مولَّدة في مجلد image_board/ مع صورة مصغّرة وملف index.json (كتابة ذرّية).
# التكبير هنا كلاسيكي (Lanczos + حدّة) وليس بالذكاء الاصطناعي — وهذا مذكور في الواجهة.

import io
import json
import os
import threading
import time
import uuid
from typing import Dict, List, Optional

from PIL import Image, ImageFilter

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
BOARD_DIR = os.path.join(BASE_DIR, "image_board")
INDEX_PATH = os.path.join(BOARD_DIR, "index.json")
MAX_ITEMS = 120          # الأقدم غير المفضّل يُحذف عند التجاوز
THUMB_SIDE = 420
MAX_SIDE = 4096          # أقصى ضلع بعد التكبير

_LOCK = threading.Lock()
_META_KEYS = ("prompt", "prompt_used", "engine", "engine_label", "seed", "style",
              "kind", "mode", "aspect", "template")


def _ensure() -> None:
    os.makedirs(BOARD_DIR, exist_ok=True)


def _load() -> List[Dict]:
    try:
        with open(INDEX_PATH, encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []


def _save(items: List[Dict]) -> None:
    _ensure()
    tmp = INDEX_PATH + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(items, f, ensure_ascii=False, indent=1)
    os.replace(tmp, INDEX_PATH)


def _safe_id(item_id: str) -> str:
    return os.path.basename(str(item_id or ""))


def _paths(item_id: str):
    iid = _safe_id(item_id)
    return (os.path.join(BOARD_DIR, f"{iid}.png"), os.path.join(BOARD_DIR, f"{iid}_t.jpg"))


def _remove_files(item_id: str) -> None:
    for p in _paths(item_id):
        try:
            if os.path.exists(p):
                os.remove(p)
        except Exception:
            pass


def add_item(raw: bytes, meta: Optional[Dict] = None) -> Optional[str]:
    """يحفظ صورة في اللوحة ويعيد معرّفها (None إن لم تكن الصورة صالحة)."""
    if not raw:
        return None
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception:
        return None
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGB")
    iid = time.strftime("%Y%m%d_%H%M%S") + "_" + uuid.uuid4().hex[:6]
    full_p, thumb_p = _paths(iid)
    try:
        _ensure()
        im.save(full_p, format="PNG")
        th = im.convert("RGB")
        th.thumbnail((THUMB_SIDE, THUMB_SIDE))
        th.save(thumb_p, format="JPEG", quality=82)
    except Exception:
        _remove_files(iid)
        return None
    item = {"id": iid, "ts": time.strftime("%Y-%m-%d %H:%M"), "w": im.width, "h": im.height,
            "fav": False}
    for k in _META_KEYS:
        v = (meta or {}).get(k)
        if v is not None and v != "":
            item[k] = v if not isinstance(v, str) else v[:1500]
    with _LOCK:
        items = _load()
        items.insert(0, item)
        # إزالة الأقدم غير المفضّل عند تجاوز الحد
        i = len(items) - 1
        while len(items) > MAX_ITEMS and i > 0:
            if not items[i].get("fav"):
                _remove_files(items[i].get("id", ""))
                items.pop(i)
            i -= 1
        _save(items)
    return iid


def list_items(fav_only: bool = False) -> List[Dict]:
    items = [it for it in _load() if os.path.exists(_paths(it.get("id", ""))[0])]
    return [it for it in items if it.get("fav")] if fav_only else items


def count() -> int:
    return len(list_items())


def get_item(item_id: str) -> Optional[Dict]:
    for it in _load():
        if it.get("id") == item_id:
            return it
    return None


def read_bytes(item_id: str, thumb: bool = False) -> Optional[bytes]:
    full_p, thumb_p = _paths(item_id)
    p = thumb_p if thumb and os.path.exists(thumb_p) else full_p
    try:
        with open(p, "rb") as f:
            return f.read()
    except Exception:
        return None


def toggle_fav(item_id: str) -> None:
    with _LOCK:
        items = _load()
        for it in items:
            if it.get("id") == item_id:
                it["fav"] = not it.get("fav", False)
        _save(items)


def delete_item(item_id: str) -> None:
    with _LOCK:
        items = [it for it in _load() if it.get("id") != item_id]
        _save(items)
    _remove_files(item_id)


def upscale_bytes(raw: bytes, factor: float = 2.0) -> Optional[bytes]:
    """تكبير كلاسيكي (Lanczos + حدّة خفيفة). يعيد PNG أو None."""
    try:
        im = Image.open(io.BytesIO(raw))
        im.load()
    except Exception:
        return None
    if im.mode not in ("RGB", "RGBA"):
        im = im.convert("RGB")
    f = float(factor)
    longest = max(im.width, im.height)
    if longest * f > MAX_SIDE:
        f = MAX_SIDE / float(longest)
    if f < 1.1:
        return None
    new_size = (int(im.width * f), int(im.height * f))
    big = im.resize(new_size, Image.LANCZOS)
    big = big.filter(ImageFilter.UnsharpMask(radius=1.2, percent=70, threshold=3))
    buf = io.BytesIO()
    big.save(buf, format="PNG")
    return buf.getvalue()


# ───────────────────────── هويتي (Brand Kit) ─────────────────────────
BRAND_PATH = os.path.join(BOARD_DIR, "brand.json")
BRAND_LOGO_PATH = os.path.join(BOARD_DIR, "brand_logo.png")
_BRAND_KEYS = ("brand", "contact", "font", "color_main", "color_accent", "band_color", "logo_pos")


def load_brand() -> Dict:
    try:
        with open(BRAND_PATH, encoding="utf-8") as f:
            d = json.load(f)
        return {k: d[k] for k in _BRAND_KEYS if k in d} if isinstance(d, dict) else {}
    except Exception:
        return {}


def load_brand_logo() -> Optional[bytes]:
    try:
        with open(BRAND_LOGO_PATH, "rb") as f:
            return f.read()
    except Exception:
        return None


def save_brand(data: Dict, logo_bytes: Optional[bytes] = None) -> bool:
    """يحفظ هوية المستخدم (اسم/تواصل/ألوان/خط/شعار) لتُملأ تلقائياً في كل مرة."""
    try:
        _ensure()
        clean = {k: str(data[k])[:300] for k in _BRAND_KEYS if k in data}
        tmp = BRAND_PATH + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(clean, f, ensure_ascii=False, indent=1)
        os.replace(tmp, BRAND_PATH)
        if logo_bytes:
            im = Image.open(io.BytesIO(logo_bytes))
            im.load()
            im = im.convert("RGBA")
            im.thumbnail((800, 800))
            im.save(BRAND_LOGO_PATH, format="PNG")
        return True
    except Exception:
        return False
