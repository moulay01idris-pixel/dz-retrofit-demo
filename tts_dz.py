# -*- coding: utf-8 -*-
# tts_dz.py — DZ-RetroFit — القارئ الصوتي (Text-to-Speech)
# ---------------------------------------------------------------------------
# أداة مفتوحة المصدر: edge-tts (أصوات Neural عربية واضحة، منها الجزائرية).
# * المحرّك الأساسي: edge-tts عبر الإنترنت -> mp3 -> st.audio (تلقائي التشغيل).
# * البديل التلقائي عند انقطاع الإنترنت/فشل المحرّك: صوت المتصفح (Web Speech API).
# * زر عام "اقرأ محتوى الصفحة" يقرأ أي نتائج معروضة في أي قسم.
# * إعدادات الصوت (اللغة/السرعة/النبرة) تُحفظ في جلسة Streamlit وتُطبَّق في كل مكان.
# ---------------------------------------------------------------------------
from __future__ import annotations

import asyncio
import concurrent.futures
import json
import re

import streamlit as st

# ── الأصوات العربية المتاحة (edge-tts) ────────────────────────────────────────
VOICES = {
    "ar-DZ-AminaNeural":   "🇩🇿 الجزائرية — أمينة (أنثى)",
    "ar-DZ-IsmaelNeural":  "🇩🇿 الجزائري — إسماعيل (ذكر)",
    "ar-SA-ZariyahNeural": "🕌 الفصحى — زارية (أنثى)",
    "ar-SA-HamedNeural":   "🕌 الفصحى — حامد (ذكر)",
    "ar-EG-SalmaNeural":   "🇪🇬 المصرية — سلمى (أنثى)",
    "ar-MA-MounaNeural":   "🇲🇦 المغربية — منى (أنثى)",
    "ar-TN-ReemNeural":    "🇹🇳 التونسية — ريم (أنثى)",
}
DEFAULT_VOICE = "ar-DZ-AminaNeural"
MAX_CHARS = 12000          # سقف ما يُقرأ من رد واحد (حماية من الردود الضخمة)
CHUNK_CHARS = 2800         # تقسيم داخلي لطلبات edge-tts

# ── تنظيف النص قبل النطق ──────────────────────────────────────────────────────
_RE_CODE_FENCE = re.compile(r"```.*?```", re.S)
_RE_CODE_INLINE = re.compile(r"`([^`]*)`")
_RE_MD_LINK = re.compile(r"\[([^\]]+)\]\([^)]+\)")
_RE_HTML = re.compile(r"<[^>]+>")
_RE_URL = re.compile(r"https?://\S+")
_RE_EMOJI = re.compile(
    "[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\uFE0F\u200d]+"
)
_RE_WS = re.compile(r"[ \t]+")
_RE_HEADING = re.compile(r"(?m)^\s{0,3}#{1,6}\s*")
_RE_BULLET = re.compile(r"(?m)^\s*[-•*]\s+")


def clean_for_speech(text) -> str:
    """يحوّل Markdown/HTML إلى نص مسموع نظيف بلا رموز أو روابط أو أكواد."""
    if not text:
        return ""
    t = str(text)
    t = _RE_CODE_FENCE.sub(" ... كود برمجي ... ", t)
    t = _RE_MD_LINK.sub(r"\1", t)
    t = _RE_HTML.sub(" ", t)
    t = _RE_URL.sub(" ", t)
    t = _RE_CODE_INLINE.sub(r"\1", t)
    t = _RE_EMOJI.sub(" ", t)
    t = _RE_HEADING.sub("", t)
    t = _RE_BULLET.sub("", t)
    t = (t.replace("**", "").replace("__", "")
          .replace("*", "").replace("`", "")
          .replace("|", " ").replace(">", " ")
          .replace("_", " "))
    t = _RE_WS.sub(" ", t)
    t = re.sub(r"\n{2,}", "\n", t)
    return t.strip()


# ── المحرّك الأساسي: edge-tts ──────────────────────────────────────────────────
def _chunks(text: str, size: int = CHUNK_CHARS):
    """تقسيم النص عند حدود الجمل حتى لا تنقطع الكلمة/المعنى."""
    text = text.strip()
    if len(text) <= size:
        return [text] if text else []
    parts, buf = [], ""
    for sent in re.split(r"(?<=[.!?؟\n])\s+", text):
        if len(buf) + len(sent) + 1 > size and buf:
            parts.append(buf)
            buf = sent
        else:
            buf = (buf + " " + sent).strip()
    if buf:
        parts.append(buf)
    out = []
    for p in parts:
        while len(p) > size:
            out.append(p[:size])
            p = p[size:]
        if p:
            out.append(p)
    return out


def _rate_str(v) -> str:
    v = int(v)
    return f"{'+' if v >= 0 else ''}{v}%"


def _pitch_str(v) -> str:
    v = int(v)
    return f"{'+' if v >= 0 else ''}{v}Hz"


def _run_async(coro):
    """تشغيل coroutine بأمان حتى لو كان هناك event loop قائم."""
    try:
        asyncio.get_running_loop()
    except RuntimeError:
        return asyncio.run(coro)
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as ex:
        return ex.submit(asyncio.run, coro).result()


async def _synth_async(text: str, voice: str, rate: int, pitch: int) -> bytes:
    import edge_tts  # استيراد متأخر حتى لا يتعطّل التطبيق إن لم تُثبَّت الأداة

    buf = bytearray()
    for chunk in _chunks(text):
        comm = edge_tts.Communicate(chunk, voice, rate=_rate_str(rate),
                                    pitch=_pitch_str(pitch))
        async for piece in comm.stream():
            if piece.get("type") == "audio":
                buf.extend(piece["data"])
    return bytes(buf)


@st.cache_data(show_spinner=False, max_entries=128)
def synthesize(text: str, voice: str = DEFAULT_VOICE,
               rate: int = 0, pitch: int = 0) -> bytes:
    """يولّد mp3 من النص ويخزّنه مؤقتاً (نفس النص+الصوت لا يُعاد توليده)."""
    return _run_async(_synth_async(text, voice, rate, pitch))


# ── إعدادات المستخدم ──────────────────────────────────────────────────────────
def _ensure_defaults():
    st.session_state.setdefault("tts_voice", DEFAULT_VOICE)
    st.session_state.setdefault("tts_rate", 0)
    st.session_state.setdefault("tts_pitch", 0)


def _settings():
    _ensure_defaults()
    voice = st.session_state.get("tts_voice", DEFAULT_VOICE)
    if voice not in VOICES:
        voice = DEFAULT_VOICE
    return voice, int(st.session_state.get("tts_rate", 0)), int(st.session_state.get("tts_pitch", 0))


# ── تضمين HTML+JS (st.iframe الحديث، مع بديل للمنسخات الأقدم) ────────────────
def _embed_html(content: str, height: int):
    if hasattr(st, "iframe"):
        try:
            st.iframe(content, height=height)
            return
        except Exception:
            pass
    try:
        from streamlit.components.v1 import html as _html
        _html(content, height=height, scrolling=False)
    except Exception:
        st.caption("⚠️ تعذّر تحميل مكوّن الصوت في المتصفح.")


# ── بديل المتصفح (Web Speech API) ─────────────────────────────────────────────
def _browser_speak_button(text: str, key: str):
    payload = json.dumps(text[:6000]).replace("</", "<\\/")
    _embed_html(
        f"""
        <button id="dz_b_{key}" style="width:100%;padding:7px 10px;border-radius:9px;
          border:1px solid #FFD70066;background:#161B22;color:#FFD700;font-weight:700;
          cursor:pointer;font-family:inherit;">🔊 اقرأ بصوت المتصفح</button>
        <script>
        (function(){{
          var t = {payload};
          var b = document.getElementById('dz_b_{key}');
          function P(){{ try {{ return window.parent; }} catch(e) {{ return window; }} }}
          b.addEventListener('click', function(){{
            var w = P();
            var syn = w.speechSynthesis || window.speechSynthesis;
            if (syn.speaking) {{ syn.cancel(); b.textContent = '🔊 اقرأ بصوت المتصفح'; return; }}
            var u = new w.SpeechSynthesisUtterance(t);
            var vs = syn.getVoices() || [];
            var v = null;
            for (var i=0;i<vs.length;i++){{
              if (vs[i].lang && vs[i].lang.toLowerCase().indexOf('ar')===0) {{ v = vs[i]; break; }}
            }}
            if (v) {{ u.voice = v; u.lang = v.lang; }}
            u.onend = function(){{ b.textContent = '🔊 اقرأ بصوت المتصفح'; }};
            u.onerror = function(){{ b.textContent = '🔊 اقرأ بصوت المتصفح'; }};
            syn.speak(u);
            b.textContent = '⏹️ إيقاف القراءة';
          }});
        }})();
        </script>
        """,
        46,
    )


# ── زر القراءة بجانب أي نتيجة ────────────────────────────────────────────────
def render_speak_button(text, key: str, label: str = "🔊 اقرأ بصوت",
                        help: str | None = None):
    """زر يقرأ النص بصوت عربي واضح. يُستدعى تحت أي نتيجة/رد."""
    clean = clean_for_speech(text)
    if not clean:
        return
    truncated = len(clean) > MAX_CHARS
    if truncated:
        clean = clean[:MAX_CHARS]

    akey, pkey, ekey = f"_tts_a_{key}", f"_tts_p_{key}", f"_tts_e_{key}"

    if st.button(label, key=f"_tts_b_{key}",
                 help=help or "يقرأ هذا الرد بصوت عربي واضح (Neural)"):
        voice, rate, pitch = _settings()
        with st.spinner("🔊 يحضّر الصوت..."):
            try:
                data = synthesize(clean, voice, rate, pitch)
                if not data:
                    raise RuntimeError("ملف صوتي فارغ")
                st.session_state[akey] = data
                st.session_state[pkey] = False
                st.session_state.pop(ekey, None)
            except Exception as e:  # noqa: BLE001
                st.session_state[ekey] = f"{type(e).__name__}: {e}"[:180]
                st.session_state.pop(akey, None)

    data = st.session_state.get(akey)
    if data:
        autoplay = not st.session_state.get(pkey, False)
        st.audio(data, format="audio/mp3", autoplay=autoplay)
        if autoplay:
            st.session_state[pkey] = True
        st.caption("▶️ إن لم يبدأ الصوت تلقائياً فاضغط زر التشغيل في المشغّل أعلاه.")
        if truncated:
            st.caption(f"ℹ️ قُرئ أول {MAX_CHARS:,} حرف فقط من الرد الطويل.")

    err = st.session_state.get(ekey)
    if err:
        _browser_speak_button(clean, key)
        st.caption("⚠️ الصوت السحابي غير متاح الآن (تحقّق من الإنترنت) — "
                   "استُعمل صوت المتصفح كبديل.")


# ── إعدادات القارئ (الشريط الجانبي) ──────────────────────────────────────────
def render_voice_settings(container=None):
    c = container if container is not None else st
    _ensure_defaults()
    with c.expander("🔊 إعدادات القارئ الصوتي", expanded=False):
        names = list(VOICES.keys())
        st.selectbox("الصوت:", names, format_func=lambda v: VOICES[v],
                     key="tts_voice")
        st.slider("سرعة القراءة:", -50, 50, step=10, key="tts_rate",
                  format="%d%%")
        st.slider("نبرة الصوت (حدّة):", -50, 50, step=10, key="tts_pitch",
                  format="%dHz")
        if st.button("▶️ تجربة الصوت المختار", key="tts_try"):
            voice, rate, pitch = _settings()
            sample = ("مرحباً، هذا صوت القارئ في منصة DZ-RetroFit. "
                      "اضغط زر «اقرأ بصوت» بجانب أي نتيجة لسماعها بصوت واضح.")
            try:
                data = synthesize(sample, voice, rate, pitch)
                st.audio(data, format="audio/mp3", autoplay=True)
            except Exception as e:  # noqa: BLE001
                st.warning(f"⚠️ تعذّر توليد الصوت ({type(e).__name__}). "
                           f"تحقّق من اتصال الإنترنت. ({e})")
        st.caption("الصوت السحابي (Neural) يحتاج إنترنت؛ وعند انقطاعه "
                   "يتحوّل تلقائياً إلى صوت المتصفح.")


# ── زر عام: اقرأ محتوى الصفحة الحالية (أي نتائج في أي قسم) ───────────────────
def render_read_page_button(container=None):
    if container is not None:
        with container:
            _read_page_html()
    else:
        _read_page_html()


def _read_page_html():
    _embed_html(
            """
            <button id="dzReadPage" style="width:100%;padding:9px 10px;border-radius:10px;
              border:1px solid #FFD70066;background:linear-gradient(135deg,#FFD700,#e6c200);
              color:#0A0C10;font-weight:800;cursor:pointer;font-family:inherit;font-size:0.9rem;">
              🔊 اقرأ محتوى الصفحة</button>
            <script>
            (function(){
              var btn = document.getElementById('dzReadPage');
              function P(){ try { return window.parent; } catch(e) { return window; } }
              function getText(){
                try {
                  var doc = P().document;
                  var main = doc.querySelector('[data-testid="stMain"]')
                          || doc.querySelector('[data-testid="stAppViewContainer"]')
                          || doc.body;
                  var clone = main.cloneNode(true);
                  var junk = clone.querySelectorAll('script,style,noscript,iframe,button,[data-testid="stToolbar"],[data-testid="stDecoration"],[data-testid="stSidebar"]');
                  for (var i=0;i<junk.length;i++){ junk[i].remove(); }
                  return (clone.innerText || clone.textContent || '').replace(/\\s+/g,' ').trim();
                } catch(e) { return ''; }
              }
              btn.addEventListener('click', function(){
                var w = P();
                var syn = w.speechSynthesis || window.speechSynthesis;
                if (syn.speaking){ syn.cancel(); btn.textContent = '🔊 اقرأ محتوى الصفحة'; return; }
                var txt = getText();
                if (!txt){ btn.textContent = '⚠️ لا يوجد نص للقراءة'; return; }
                var u = new w.SpeechSynthesisUtterance(txt.slice(0, 6000));
                var vs = syn.getVoices() || [];
                var v = null;
                for (var i=0;i<vs.length;i++){
                  if (vs[i].lang && vs[i].lang.toLowerCase().indexOf('ar')===0){ v = vs[i]; break; }
                }
                if (v){ u.voice = v; u.lang = v.lang; }
                u.rate = 1.0;
                u.onend = function(){ btn.textContent = '🔊 اقرأ محتوى الصفحة'; };
                u.onerror = function(){ btn.textContent = '🔊 اقرأ محتوى الصفحة'; };
                syn.speak(u);
                btn.textContent = '⏹️ إيقاف القراءة';
              });
            })();
            </script>
            """,
            50,
        )


__all__ = [
    "VOICES", "DEFAULT_VOICE", "clean_for_speech", "synthesize",
    "render_speak_button", "render_voice_settings", "render_read_page_button",
]
