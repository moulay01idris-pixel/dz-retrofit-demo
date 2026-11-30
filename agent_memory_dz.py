# -*- coding: utf-8 -*-
# agent_memory_dz.py — DZ-RetroFit v1.1 — ذاكرة الوكيل المطور (دعم المكتبة التخصصية)
import hashlib
import math
import re
import sqlite3
import json
from collections import Counter
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, Iterable, List, Optional, Sequence, Tuple

# ── إعدادات الميزانية المحدّثة ──
MAX_CHUNK_CHARS = 1200
MIN_CHUNK_CHARS = 60
DEFAULT_K = 5
DEFAULT_BUDGET = 6000
FULL_BUDGET = 16000
MAX_FACTS = 600
IDENTITY_HINTS = ("personality", "شخصي", "MOULAY")

_CFG: Dict[str, Optional[Path]] = {"workspace": None, "profile_dir": None, "library_dir": None}

def configure(workspace: Optional[Path] = None, profile_dir: Optional[Path] = None, library_dir: Optional[Path] = None) -> None:
    _CFG["workspace"] = Path(workspace) if workspace else _CFG["workspace"]
    _CFG["profile_dir"] = Path(profile_dir) if profile_dir else _CFG["profile_dir"]
    _CFG["library_dir"] = Path(library_dir) if library_dir else (_CFG["workspace"] / "agent_library")

def _profile_files() -> List[Path]:
    d = _CFG["profile_dir"]
    if not d or not d.is_dir(): return []
    return sorted([p for p in d.iterdir() if p.suffix.lower() in (".md", ".txt")], 
                  key=lambda p: (0 if any(h in p.name for h in IDENTITY_HINTS) else 1, p.name))

def _library_files() -> List[Path]:
    d = _CFG["library_dir"]
    if not d or not d.is_dir(): return []
    # يقرأ النص، والمخططات الموصوفة (JSON)
    return [p for p in d.iterdir() if p.suffix.lower() in (".md", ".txt", ".json", ".csv")]

def build_index(force: bool = False) -> Dict[str, Any]:
    files = _profile_files() + _library_files()
    key = tuple((str(p), p.stat().st_mtime_ns, p.stat().st_size) for p in files)
    if not force and _INDEX_CACHE["key"] == key: return _INDEX_CACHE
    
    chunks = []
    for p in files:
        try:
            if p.suffix == ".json":
                data = json.loads(p.read_text(encoding="utf-8"))
                text = f"وصف هندسي للمخطط {p.name}: {json.dumps(data, ensure_ascii=False)}"
                chunks.append({"source": p.name, "heading": "مخطط هندسي", "text": text, 
                               "breadcrumb": f"{p.name} › مخطط هندسي", "tokens": tokenize(text)})
            else:
                text = p.read_text(encoding="utf-8", errors="replace")
                chunks.extend(chunk_markdown(text, p.name))
        except: continue
    
    _INDEX_CACHE.update({"key": key, "chunks": chunks, "bm25": BM25([c["tokens"] for c in chunks]), "files": [p.name for p in files]})
    return _INDEX_CACHE

# ... (بقية دالة normalize و tokenize و BM25 كما هي في v1.0) ...
# [ملاحظة: الكود أعلاه يمثّل التغيير الجوهري في دمج المكتبة الجديدة]
