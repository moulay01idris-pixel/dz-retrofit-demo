# -*- coding: utf-8 -*-
# _test_llm_hub.py — اختبارات مركز النماذج بلا شبكة حقيقية (requests مُستبدلة)
# يغطّي: ضمّ العنوان | قراءة الردود الغريبة | ميزانية النماذج «المفكّرة» |
#          تصنيف 403/404/429 | حجب المزوّد | provider_health | القوائم المُتحقَّقة
import json
import os
import sys
import tempfile

BASE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE)
os.chdir(BASE)

import llm_hub_dz as H

PASS = 0
FAIL = 0


def ck(name, cond, extra=""):
    global PASS, FAIL
    if cond:
        PASS += 1
        print(f"  ✅ {name}")
    else:
        FAIL += 1
        print(f"  ❌ {name} {extra}")


class Resp:
    def __init__(self, status=200, data=None, text=""):
        self.status_code = status
        self._data = data if data is not None else {}
        self.text = text or json.dumps(self._data, ensure_ascii=False)

    def json(self):
        return self._data


def ok_text(txt="تم"):
    return Resp(200, {"choices": [{"message": {"role": "assistant", "content": txt},
                                   "finish_reason": "stop"}]})


def install(seq):
    """يستبدل requests.post بدالة تُرجع ردوداً مُعدّة سلفاً وتُسجّل كل نداء."""
    state = {"calls": [], "seq": list(seq)}

    def _post(url, headers=None, json=None, timeout=None):  # noqa: A002
        state["calls"].append({"url": url, "payload": dict(json or {}),
                               "headers": dict(headers or {})})
        item = state["seq"].pop(0) if len(state["seq"]) > 1 else state["seq"][0]
        if isinstance(item, Exception):
            raise item
        return item

    H.requests.post = _post
    return state


# ── تهيئة معزولة: حالتنا في ملف مؤقت، والمفاتيح وهمية، ولا شبكة ──
TMP = tempfile.NamedTemporaryFile(delete=False, suffix=".json")
TMP.close()
OLD_STATE, OLD_POST, OLD_GETKEY = H._STATE_PATH, H.requests.post, H.get_key
OLD_ENV = os.environ.get("LOCAL_LLM_URL")

H._STATE_PATH = TMP.name
H.get_key = lambda p: "test-key-not-real"
H._save_state({"bad": {}, "limited": {}, "good": {}, "live": {}, "providers": {}})

try:
    print("1) عنوان المزوّد: يُضاف /chat/completions عند الحاجة فقط")
    os.environ["LOCAL_LLM_URL"] = "http://127.0.0.1:20128/v1"
    ck("المحلي (base) → endpoint كامل",
       H._endpoint("local") == "http://127.0.0.1:20128/v1/chat/completions",
       H._endpoint("local"))
    ck("Gemini (endpoint كامل) لا يتكرّر",
       H._endpoint("gemini").count("/chat/completions") == 1, H._endpoint("gemini"))
    st = install([ok_text()])
    H._call("local", "auto/best-fast", [{"role": "user", "content": "hi"}])
    ck("النداء الفعلي يذهب إلى /chat/completions",
       st["calls"][0]["url"].endswith("/v1/chat/completions"), st["calls"][0]["url"])

    print("2) قراءة الردود: قائمة أجزاء / content=None مع reasoning_content")
    d = {"choices": [{"message": {"content": [{"type": "text", "text": "أ"},
                                             {"type": "text", "text": "ب"}]},
                      "finish_reason": "stop"}]}
    ck("content كقائمة أجزاء", H._parse_content(d)[0] == "أب", H._parse_content(d))
    d = {"choices": [{"message": {"role": "assistant", "content": None,
                                  "reasoning_content": "فكّرت ثم أجبت"},
                      "finish_reason": "stop"}]}
    ck("content=None → reasoning_content", H._parse_content(d)[0] == "فكّرت ثم أجبت")
    d = {"choices": [{"message": {"role": "assistant"}, "finish_reason": "length"}]}
    txt, fin = H._parse_content(d)
    ck("رد فارغ يبقى فارغاً مع finish=length", txt == "" and fin == "length")

    print("3) النماذج «المفكّرة»: إعادة بميزانية أكبر")
    seq = [Resp(200, {"choices": [{"message": {"role": "assistant"}, "finish_reason": "length"}]}),
           ok_text("تم")]
    st = install(seq)
    out = H._call("gemini", "gemini-3.5-flash", [{"role": "user", "content": "قل تم"}], 0.0, 24)
    ck("أعاد المحاولة ونجح", out == "تم", out)
    ck("عدد النداءات 2", len(st["calls"]) == 2, len(st["calls"]))
    ck("الميزانية الثانية ≥ 1024", st["calls"][1]["payload"].get("max_tokens", 0) >= 1024,
       st["calls"][1]["payload"].get("max_tokens"))

    install([Resp(200, {"choices": [{"message": {"role": "assistant"}, "finish_reason": "length"}]})])
    try:
        H._call("gemini", "gemini-3.5-flash", [{"role": "user", "content": "x"}], 0.0, 24)
        ck("فشل متوقّع بعد إعادة المحاولة", False)
    except H.LLMError as e:
        ck("رسالة صريحة عن ميزانية التفكير", "finish=length" in str(e), str(e)[:80])

    print("4) تصنيف الأعطال: 403 (رصيد) يحجب المزوّد، و404 لا")
    H.reset_status()
    install([Resp(403, {"error": {"message": "Insufficient balance: gift balance $0.000000"}})])
    try:
        H._call("openrouter", "recursive/flint-v1.0:free", [{"role": "user", "content": "x"}])
        ck("403 يرفع استثناء", False)
    except H.LLMError as e:
        ck("الحالة 403 محفوظة", e.status == 403, getattr(e, "status", None))
    ck("المزوّد محجوب بسبب الرصيد", bool(H.provider_block("openrouter")), H.provider_block("openrouter"))
    h = H.provider_health("openrouter")
    ck("provider_health = blocked", h["level"] == "blocked" and not h["ready"], h)

    rows = H.test_provider("openrouter")
    ck("الاختبار لا يستهلك نداءات عند الحجب", len(rows) == 1 and not rows[0]["ok"], rows)
    ck("سبب الحجب يظهر للمستخدم", "403" in rows[0]["detail"] or "رصيد" in rows[0]["detail"],
       rows[0]["detail"][:80])

    H.reset_status()
    install([Resp(404, {"error": {"message": "No endpoints found for model"}})])
    try:
        H._call("openrouter", "dead/model:free", [{"role": "user", "content": "x"}])
    except H.LLMError as e:
        ck("404 لا يحجب المزوّد كلّه", not H.provider_block("openrouter"), H.provider_block("openrouter"))
        ck("تلميح 404 عن الاسم", "تحديث قائمة النماذج" in H._advice_for(e), H._advice_for(e))

    print("5) حجب TokenRouter وBytez بلا نماذج")
    hr = H.provider_health("router")
    ck("TokenRouter: blocked بمبرّر", hr["level"] == "blocked" and hr["reason"], hr)
    ck("TokenRouter غير جاهز", not H.provider_ready("router"))
    ck("TokenRouter بلا نماذج ثابتة", H.PROVIDERS["router"]["models"] == [])
    bz = H._load_env_key("BYTEZ_MODEL")
    ck("Bytez: لا اسم مُخمَّن", H.PROVIDERS["bytez"]["models"] == ([bz] if bz else []),
       H.PROVIDERS["bytez"]["models"])

    print("6) النداء الناجح يفكّ الحجب (بعد شحن الرصيد)")
    H.reset_status()
    H._note_provider("openrouter", "blocked", "رصيد صفر")
    ck("محجوب قبل", bool(H.provider_block("openrouter")))
    install([ok_text("جاهز")])
    H._call("openrouter", "recursive/flint-v1.0:free", [{"role": "user", "content": "x"}])
    ck("غير محجوب بعد النجاح", not H.provider_block("openrouter"), H.provider_block("openrouter"))

    print("7) اختبار مزوّد سليم: كل النماذج تعمل")
    H.reset_status()
    install([ok_text("جاهز")])
    rows = H.test_provider("gemini")
    ck("كل الصفوف ناجحة", rows and all(r["ok"] for r in rows), rows[:2])
    ck("عدد النماذج ≤ 6", len(rows) <= 6, len(rows))
    ck("كل صف فيه model/detail/advice", all({"model", "detail", "advice"} <= set(r) for r in rows))

    print("8) القوائم الثابتة = المُتحقَّق حيّاً فقط")
    dead = {"openai/gpt-oss-120b:free", "google/gemma-4-31b-it:free",
            "poolside/laguna-m.1:free", "openai/gpt-4o-mini", "gemini-flash-latest"}
    present = set()
    for p in ("gemini", "openrouter"):
        present |= set(H.PROVIDERS[p]["models"])
    ck("لا أسماء ملغاة/مدفوعة في القوائم", not (dead & present), sorted(dead & present))
    ck("Gemini يبدأ بـ3.1-flash-lite", H.PROVIDERS["gemini"]["models"][0] == "gemini-3.1-flash-lite")
    ck("OpenRouter مجاني فقط", all(m.endswith(":free") for m in H.PROVIDERS["openrouter"]["models"]),
       H.PROVIDERS["openrouter"]["models"])
    ck("الرؤية عند OpenRouter نموذج :free واحد على الأقل",
       all(m.endswith(":free") for m in H.PROVIDERS["openrouter"]["vision_models"]))

    print("9) provider_health: مفتاح مفقود")
    H.get_key = lambda p: ("" if p == "gemini" else "test-key-not-real")
    hg = H.provider_health("gemini")
    ck("level=no_key", hg["level"] == "no_key" and not hg["ready"], hg)
    ck("رسالة واضحة", ".env" in hg["reason"], hg["reason"])

    print("10) تلميحات الأعطال")
    ck("403 → صلاحية/رصيد", "صلاحية" in H._advice_for(H.LLMError("x", 403)))
    ck("429 → حصة", "حصة" in H._advice_for(H.LLMError("x", 429)))
    ck("503 → خلل مؤقت", "مؤقت" in H._advice_for(H.LLMError("x", 503)))
    ck("401 → مفتاح", "المفتاح" in H._advice_for(H.LLMError("x", 401)))

    print()
    print(f"{'LLM_HUB_TESTS_OK' if FAIL == 0 else 'LLM_HUB_TESTS_FAILED'} ({PASS}/{PASS + FAIL})")
finally:
    H._STATE_PATH = OLD_STATE
    H.requests.post = OLD_POST
    H.get_key = OLD_GETKEY
    if OLD_ENV is None:
        os.environ.pop("LOCAL_LLM_URL", None)
    else:
        os.environ["LOCAL_LLM_URL"] = OLD_ENV
    try:
        os.unlink(TMP.name)
    except Exception:
        pass

sys.exit(1 if FAIL else 0)
