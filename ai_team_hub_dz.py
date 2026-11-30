# ═══════════════════════════════════════════════════════════════════════════════
# DZ-RetroFit — AI Team Hub (مركز فريق الذكاء الاصطناعي)
# ═══════════════════════════════════════════════════════════════════════════════
# الهدف: إدارة موحدة لجميع نماذج AI مع مشاركة السياق تلقائياً
# ═══════════════════════════════════════════════════════════════════════════════

import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# ═══════════════════════════════════════════════════════════════════════════════
# الثوابت
# ═══════════════════════════════════════════════════════════════════════════════

TEAM_DIR = Path(__file__).parent
CONTEXT_FILE = TEAM_DIR / "ai_team_context_dz.json"
STATUS_FILE = TEAM_DIR / "ai_team_status_dz.json"

# ترتيب النماذج حسب الأولوية (أول واحد ينجح هو المستخدم)
MODEL_PRIORITY = [
    {"name": "deepseek", "provider": "openrouter", "model": "deepseek/deepseek-chat", "daily_limit": 50},
    {"name": "bigpickle", "provider": "openrouter", "model": "opencode/big-pickle", "daily_limit": 30},
    {"name": "minimax", "provider": "openrouter", "model": "opencode/minimax-m3.1-flash-free", "daily_limit": 20},
    {"name": "nemotron", "provider": "openrouter", "model": "opencode/nemotron-3.5-super-vl-free", "daily_limit": 20},
    {"name": "glm", "provider": "google", "model": "gemini-3.1-flash-lite", "daily_limit": 1500},
    {"name": "gemini", "provider": "google", "model": "gemini-3.5-flash-lite", "daily_limit": 1000},
]

# ═══════════════════════════════════════════════════════════════════════════════
# إدارة السياق المشترك
# ═══════════════════════════════════════════════════════════════════════════════

def get_context() -> Dict[str, Any]:
    """قراءة السياق المشترك من الملف"""
    default_context = {
        "version": "1.0",
        "last_update": None,
        "user": {
            "name": "كريم",
            "role": "مهندس مدني - غير مبرمج",
            "language": "عربي"
        },
        "project": {
            "name": "DZ-RetroFit",
            "path": "C:\\Users\\idris\\Desktop\\DZ-RetroFit",
            "current_task": None,
            "active_files": [],
            "handoff_summary": None
        },
        "conversation": {
            "history": [],
            "current_topic": None,
            "pending_questions": [],
            "model_used": None
        },
        "team_state": {
            "current_model": None,
            "quota_used": {},
            "last_switch_reason": None
        }
    }
    
    if CONTEXT_FILE.exists():
        try:
            with open(CONTEXT_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    
    return default_context


def save_context(context: Dict[str, Any]) -> None:
    """حفظ السياق المشترك"""
    context["last_update"] = datetime.now().isoformat()
    with open(CONTEXT_FILE, "w", encoding="utf-8") as f:
        json.dump(context, f, ensure_ascii=False, indent=2)


def update_conversation(role: str, content: str) -> None:
    """إضافة رسالة للمحادثة (يُشارك بين جميع النماذج)"""
    context = get_context()
    context["conversation"]["history"].append({
        "role": role,  # "user" | "assistant" | "system"
        "content": content,
        "timestamp": datetime.now().isoformat()
    })
    
    # keep last 50 messages only
    if len(context["conversation"]["history"]) > 50:
        context["conversation"]["history"] = context["conversation"]["history"][-50:]
    
    save_context(context)


def build_system_prompt() -> str:
    """بناء البرومبت الأساسي للسياق (يُرسل لكل نموذج)"""
    context = get_context()
    
    prompt = """# 🎯 سياق المشروع — سيُشارك بين جميع النماذج

## المستخدم
- **الاسم:** {user_name}
- **الدور:** {user_role}
- **اللغة:** العربية (مع شرح أي مصطلح تقني عند أول ذكر)

## المشروع الحالي
- **الاسم:** {project_name}
- **المسار:** {project_path}
- **المهمة الحالية:** {current_task}
- **الملفات النشطة:** {active_files}

## ملخص المحادثة الأخيرة
{conversation_summary}

## أهم النقاط المتفق عليها
{agreed_points}

---

# 📋 تعليمات إلزامية (لا تُهمل)
1. لا تطلب .env أو مفاتيح API أبداً
2. اعرض أول 4 وآخر 4 حروف من أي مفتاح فقط
3. اكتب بالعربية مع شرح المصطلحات التقنية
4. لا تُظهر التفكير الداخلي — النتائج فقط
5. في حالة تبديل النموذج: استمر من حيث توقف الآخر (لا تُفترض فشلاً)
6. إذا سألت عن معلومة غير موجودة: اسأل سؤالاً واحداً محدداً

# 🔄 حالة الفريق
- **النموذج الحالي:** {current_model}
- **سبب التبديل إن وجد:** {switch_reason}
""".format(
        user_name=context["user"]["name"],
        user_role=context["user"]["role"],
        project_name=context["project"]["name"],
        project_path=context["project"]["path"],
        current_task=context["project"]["current_task"] or "غير محددة",
        active_files=", ".join(context["project"]["active_files"]) or "لا يوجد",
        conversation_summary=get_conversation_summary(),
        agreed_points=get_agreed_points(),
        current_model=context["team_state"]["current_model"] or "لم يبدأ بعد",
        switch_reason=context["team_state"]["last_switch_reason"] or "أول استخدام"
    )
    
    return prompt


def get_conversation_summary() -> str:
    """تلخيص آخر 5 رسائل في المحادثة"""
    context = get_context()
    history = context["conversation"]["history"]
    
    if not history:
        return "لا يوجد محادثة سابقة"
    
    last_messages = history[-5:]
    lines = []
    for msg in last_messages:
        role = {"user": "👤 المستخدم", "assistant": "🤖 النموذج", "system": "⚙️ النظام"}[msg["role"]]
        # أول 100 حرف فقط
        content = msg["content"][:100] + "..." if len(msg["content"]) > 100 else msg["content"]
        lines.append(f"{role}: {content}")
    
    return "\n".join(lines)


def get_agreed_points() -> str:
    """استخراج النقاط المتفق عليها من المحادثة"""
    context = get_context()
    history = context["conversation"]["history"]
    
    agreed = []
    for msg in history:
        if msg["role"] == "assistant":
            # البحث عن تأكيدات
            content = msg["content"]
            if "✅" in content or "تم" in content or "سلّمت" in content:
                # استخراج الجمل التي تحتوي على نتيجة
                lines = content.split("\n")
                for line in lines:
                    if line.startswith("✅") or line.startswith("✓"):
                        agreed.append(line)
    
    return "\n".join(agreed[-5:]) if agreed else "لا توجد نتائج مؤكدة بعد"


# ═══════════════════════════════════════════════════════════════════════════════
# إدارة حالة الفريق
# ═══════════════════════════════════════════════════════════════════════════════

def get_status() -> Dict[str, Any]:
    """قراءة حالة الفريق"""
    if STATUS_FILE.exists():
        try:
            with open(STATUS_FILE, "r", encoding="utf-8") as f:
                return json.load(f)
        except:
            pass
    
    return {
        "models": {},
        "last_update": None,
        "active_sessions": []
    }


def save_status(status: Dict[str, Any]) -> None:
    """حفظ حالة الفريق"""
    status["last_update"] = datetime.now().isoformat()
    with open(STATUS_FILE, "w", encoding="utf-8") as f:
        json.dump(status, f, ensure_ascii=False, indent=2)


def update_model_quota(model_name: str, used: int) -> None:
    """تحديث استهلاك الحصة"""
    status = get_status()
    status["models"][model_name] = {
        "used": used,
        "last_update": datetime.now().isoformat()
    }
    save_status(status)


def get_available_model() -> Optional[Dict[str, Any]]:
    """الحصول على أول نموذج متاح (له حصة متبقية)"""
    status = get_status()
    
    for model in MODEL_PRIORITY:
        model_name = model["name"]
        quota_used = status["models"].get(model_name, {}).get("used", 0)
        daily_limit = model["daily_limit"]
        
        if quota_used < daily_limit:
            return model
    
    return None  # كل الحصص مستنفودة


def switch_to_next_model(reason: str = "الحصة مستنفودة") -> Optional[Dict[str, Any]]:
    """التبديل للنموذج التالي المتاح"""
    context = get_context()
    
    # تحديث سبب التبديل
    context["team_state"]["last_switch_reason"] = reason
    save_context(context)
    
    # الحصول على النموذج المتاح
    available = get_available_model()
    
    if available:
        context["team_state"]["current_model"] = available["name"]
        save_context(context)
        
        # تحديث الحالة
        status = get_status()
        status["active_sessions"].append({
            "model": available["name"],
            "started": datetime.now().isoformat(),
            "reason": reason
        })
        save_status(status)
    
    return available


def reset_daily_quotas() -> None:
    """إعادة تعيين الحصص اليومية (يُستدعى عند منتصف الليل)"""
    status = get_status()
    for model_name in status["models"]:
        status["models"][model_name]["used"] = 0
    status["models"] = {}
    save_status(status)


# ═══════════════════════════════════════════════════════════════════════════════
# تنسيق الطلب للنماذج المختلفة
# ═══════════════════════════════════════════════════════════════════════════════

def format_for_model(model_config: Dict[str, Any], user_message: str) -> Dict[str, Any]:
    """تنسيق الطلب حسب نموذج معين"""
    
    system_prompt = build_system_prompt()
    context = get_context()
    
    # بناء الرسائل
    messages = [{"role": "system", "content": system_prompt}]
    
    # إضافة آخر المحادثة
    for msg in context["conversation"]["history"][-10:]:
        messages.append({"role": msg["role"], "content": msg["content"]})
    
    # إضافة رسالة المستخدم
    messages.append({"role": "user", "content": user_message})
    
    return {
        "model": model_config["model"],
        "messages": messages,
        "provider": model_config["provider"]
    }


# ═══════════════════════════════════════════════════════════════════════════════
# واجهة بسيطة للفحص
# ═══════════════════════════════════════════════════════════════════════════════

def quick_status() -> str:
    """عرض حالة سريعة (للطباعة في الطرفية)"""
    context = get_context()
    status = get_status()
    available = get_available_model()
    
    lines = [
        "=" * 50,
        "🎛️ مركز فريق الذكاء الاصطناعي - DZ-RetroFit",
        "=" * 50,
        f"👤 المستخدم: {context['user']['name']}",
        f"📂 المشروع: {context['project']['name']}",
        f"📋 المهمة: {context['project']['current_task'] or 'غير محددة'}",
        "-" * 50,
        "📊 حالة النماذج:",
    ]
    
    for model in MODEL_PRIORITY:
        model_name = model["name"]
        used = status["models"].get(model_name, {}).get("used", 0)
        limit = model["daily_limit"]
        remaining = limit - used
        
        if remaining <= 0:
            status_icon = "🔴"
        elif remaining <= limit * 0.2:
            status_icon = "🟡"
        else:
            status_icon = "🟢"
        
        lines.append(f"   {status_icon} {model_name:12} | مستخدم: {used:4} | متبقي: {remaining:4}")
    
    lines.extend([
        "-" * 50,
        f"✅ النموذج الحالي: {context['team_state']['current_model'] or 'لم يختار بعد'}",
        f"🎯 النموذج المتاح: {available['name'] if available else 'لا يوجد'}",
        "=" * 50,
    ])
    
    return "\n".join(lines)


def init_team() -> None:
    """تهيئة الفريق (يُستدعى مرة واحدة)"""
    # إنشاء ملفات السياق إن لم توجد
    if not CONTEXT_FILE.exists():
        context = get_context()
        save_context(context)
    
    if not STATUS_FILE.exists():
        status = get_status()
        save_status(status)
    
    print("✅ تم تهيئة مركز فريق الذكاء الاصطناعي")
    print(f"📁 ملف السياق: {CONTEXT_FILE}")
    print(f"📁 ملف الحالة: {STATUS_FILE}")
    print("\n" + quick_status())


# ═══════════════════════════════════════════════════════════════════════════════
# نقطة الدخول المباشرة
# ═══════════════════════════════════════════════════════════════════════════════

if __name__ == "__main__":
    import sys
    
    if len(sys.argv) > 1:
        command = sys.argv[1]
        
        if command == "status":
            print(quick_status())
        
        elif command == "switch":
            reason = sys.argv[2] if len(sys.argv) > 2 else "تبديل يدوي"
            new_model = switch_to_next_model(reason)
            if new_model:
                print(f"✅ تم التبديل إلى: {new_model['name']}")
            else:
                print("🔴 لا توجد نماذج متاحة")
        
        elif command == "reset":
            reset_daily_quotas()
            print("✅ تم إعادة تعيين الحصص اليومية")
        
        elif command == "context":
            print(json.dumps(get_context(), ensure_ascii=False, indent=2))
        
        else:
            print("❌ أمر غير معروف. الخيارات: status | switch | reset | context")
    
    else:
        init_team()