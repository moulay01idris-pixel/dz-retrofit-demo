# ═══════════════════════════════════════════════════════════════════════════════
# DZ-RetroFit — AI Control Panel (لوحة تحكم مركزية للنماذج)
# ═══════════════════════════════════════════════════════════════════════════════
# واجهة رسومية Tkinter للتحكم بفريق الذكاء الاصطناعي
# ═══════════════════════════════════════════════════════════════════════════════

import tkinter as tk
from tkinter import ttk, messagebox
import json
import os
from datetime import datetime
from pathlib import Path
import subprocess

# استيراد مركز الفريق
try:
    import ai_team_hub_dz as team
    TEAM_AVAILABLE = True
except ImportError:
    TEAM_AVAILABLE = False

# ═══════════════════════════════════════════════════════════════════════════════
# الإعدادات
# ═══════════════════════════════════════════════════════════════════════════════

PROJECT_PATH = "C:\\Users\\idris\\Desktop\\DZ-RetroFit"
TEAM_DIR = Path(__file__).parent

# ألوان الثيم
COLORS = {
    "bg": "#1a1a2e",
    "fg": "#eaeaea",
    "accent": "#FFD700",  # ذهبي
    "success": "#00c853",
    "warning": "#ffab00",
    "error": "#ff1744",
    "card_bg": "#16213e",
    "button_bg": "#0f3460",
}

# ═══════════════════════════════════════════════════════════════════════════════
# دوال مساعدة
# ═══════════════════════════════════════════════════════════════════════════════

def get_status_color(remaining: int, total: int) -> str:
    """تحديد اللون حسب نسبة الاستهلاك"""
    pct = remaining / total if total > 0 else 0
    if pct <= 0:
        return COLORS["error"]
    elif pct <= 0.2:
        return COLORS["warning"]
    else:
        return COLORS["success"]

def get_status_icon(remaining: int) -> str:
    """أيقونة الحالة"""
    if remaining <= 0:
        return "🔴"
    elif remaining <= 5:
        return "🟡"
    else:
        return "🟢"

# ═══════════════════════════════════════════════════════════════════════════════
# الواجهة الرئيسية
# ═══════════════════════════════════════════════════════════════════════════════

class AIControlPanel:
    def __init__(self, root):
        self.root = root
        self.root.title("🎛️ مركز فريق الذكاء الاصطناعي - DZ-RetroFit")
        self.root.geometry("900x700")
        self.root.configure(bg=COLORS["bg"])
        
        # تحميل الحالة
        self.refresh_data()
        
        # بناء الواجهة
        self.build_header()
        self.build_quota_display()
        self.build_team_control()
        self.build_context_display()
        self.build_actions()
        self.build_footer()
        
        # تحديث تلقائي كل 30 ثانية
        self.auto_refresh()
    
    def refresh_data(self):
        """تحميل البيانات من مركز الفريق"""
        if TEAM_AVAILABLE:
            self.context = team.get_context()
            self.status = team.get_status()
            self.quick_status = team.quick_status()
        else:
            self.context = {"user": {"name": "كريم"}, "project": {"name": "DZ-RetroFit"}, "team_state": {}}
            self.status = {"models": {}}
            self.quick_status = "⚠️ مركز الفريق غير متاح"
    
    def build_header(self):
        """العنوان الرئيسي"""
        header_frame = tk.Frame(self.root, bg=COLORS["bg"])
        header_frame.pack(fill="x", padx=20, pady=15)
        
        # الشعار
        logo_label = tk.Label(
            header_frame,
            text="🎛️",
            font=("Arial", 32),
            bg=COLORS["bg"],
            fg=COLORS["accent"]
        )
        logo_label.pack(side="right", padx=10)
        
        # العنوان
        title_label = tk.Label(
            header_frame,
            text="مركز فريق الذكاء الاصطناعي",
            font=("Arial", 20, "bold"),
            bg=COLORS["bg"],
            fg=COLORS["fg"]
        )
        title_label.pack(side="right")
        
        # اسم المستخدم
        user_name = self.context.get("user", {}).get("name", "كريم")
        user_label = tk.Label(
            header_frame,
            text=f"👤 {user_name}",
            font=("Arial", 12),
            bg=COLORS["bg"],
            fg=COLORS["accent"]
        )
        user_label.pack(side="left")
    
    def build_quota_display(self):
        """عرض الحصص"""
        quota_frame = tk.LabelFrame(
            self.root,
            text="📊 حصص النماذج اليومية",
            font=("Arial", 12, "bold"),
            bg=COLORS["bg"],
            fg=COLORS["accent"]
        )
        quota_frame.pack(fill="x", padx=20, pady=10)
        
        if not TEAM_AVAILABLE:
            tk.Label(
                quota_frame,
                text="⚠️ مركز الفريق غير مثبت",
                bg=COLORS["bg"],
                fg=COLORS["warning"]
            ).pack(pady=20)
            return
        
        # شبكة البطاقات
        models = team.MODEL_PRIORITY
        for i, model in enumerate(models):
            model_name = model["name"]
            limit = model["daily_limit"]
            used = self.status.get("models", {}).get(model_name, {}).get("used", 0)
            remaining = limit - used
            
            card = tk.Frame(quota_frame, bg=COLORS["card_bg"], bd=2, relief="raised")
            card.grid(row=i // 3, column=i % 3, padx=10, pady=10, sticky="nsew")
            
            # أيقونة الحالة
            icon = tk.Label(
                card,
                text=get_status_icon(remaining),
                font=("Arial", 16),
                bg=COLORS["card_bg"]
            )
            icon.pack(pady=(10, 0))
            
            # اسم النموذج
            tk.Label(
                card,
                text=model_name.upper(),
                font=("Arial", 11, "bold"),
                bg=COLORS["card_bg"],
                fg=COLORS["accent"]
            ).pack(pady=5)
            
            # النسبة المئوية
            pct = (remaining / limit) * 100 if limit > 0 else 0
            tk.Label(
                card,
                text=f"{pct:.0f}% متبقي",
                font=("Arial", 10),
                bg=COLORS["card_bg"],
                fg=get_status_color(remaining, limit)
            ).pack()
            
            # الأرقام
            tk.Label(
                card,
                text=f"{remaining} / {limit}",
                font=("Arial", 9),
                bg=COLORS["card_bg"],
                fg=COLORS["fg"]
            ).pack(pady=(0, 10))
        
        # ضبط الشبكة
        quota_frame.grid_columnconfigure(0, weight=1)
        quota_frame.grid_columnconfigure(1, weight=1)
        quota_frame.grid_columnconfigure(2, weight=1)
    
    def build_team_control(self):
        """التحكم بالفريق"""
        control_frame = tk.LabelFrame(
            self.root,
            text="🎮 التحكم بالفريق",
            font=("Arial", 12, "bold"),
            bg=COLORS["bg"],
            fg=COLORS["accent"]
        )
        control_frame.pack(fill="x", padx=20, pady=10)
        
        if not TEAM_AVAILABLE:
            tk.Label(
                control_frame,
                text="⚠️ مركز الفريق غير متاح",
                bg=COLORS["bg"],
                fg=COLORS["warning"]
            ).pack(pady=20)
            return
        
        # النموذج الحالي
        current = self.context.get("team_state", {}).get("current_model")
        current_frame = tk.Frame(control_frame, bg=COLORS["card_bg"])
        current_frame.pack(fill="x", padx=10, pady=10)
        
        tk.Label(
            current_frame,
            text="🤖 النموذج الحالي:",
            font=("Arial", 11),
            bg=COLORS["card_bg"],
            fg=COLORS["fg"]
        ).pack(side="right", padx=10, pady=10)
        
        self.current_model_label = tk.Label(
            current_frame,
            text=current.upper() if current else "لم يختار بعد",
            font=("Arial", 11, "bold"),
            bg=COLORS["card_bg"],
            fg=COLORS["accent"]
        )
        self.current_model_label.pack(side="right", padx=10)
        
        # سبب التبديل إن وجد
        reason = self.context.get("team_state", {}).get("last_switch_reason")
        if reason:
            tk.Label(
                current_frame,
                text=f"📝 {reason}",
                font=("Arial", 9),
                bg=COLORS["card_bg"],
                fg=COLORS["warning"]
            ).pack(side="right", padx=10)
        
        # أزرار التحكم
        btn_frame = tk.Frame(control_frame, bg=COLORS["bg"])
        btn_frame.pack(fill="x", padx=10, pady=10)
        
        buttons = [
            ("🔄 تبديل تلقائي", lambda: self.switch_model("الحصة مستنفودة")),
            ("📊 تحديث الحالة", self.refresh),
            ("⏰ إعادة تعيين الحصص", self.reset_quotas),
            ("🚀 تشغيل DZ-RetroFit", self.launch_app),
        ]
        
        for text, cmd in buttons:
            btn = tk.Button(
                btn_frame,
                text=text,
                font=("Arial", 10),
                bg=COLORS["button_bg"],
                fg=COLORS["fg"],
                command=cmd,
                padx=15,
                pady=5
            )
            btn.pack(side="right", padx=5)
    
    def build_context_display(self):
        """عرض السياق الحالي"""
        context_frame = tk.LabelFrame(
            self.root,
            text="📋 السياق الحالي",
            font=("Arial", 12, "bold"),
            bg=COLORS["bg"],
            fg=COLORS["accent"]
        )
        context_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # نص السياق
        context_text = tk.Text(
            context_frame,
            font=("Arial", 10),
            bg=COLORS["card_bg"],
            fg=COLORS["fg"],
            wrap="word",
            height=10
        )
        context_text.pack(fill="both", expand=True, padx=10, pady=10)
        
        # تعبئة السياق
        project = self.context.get("project", {})
        task = project.get("current_task") or "غير محددة"
        files = ", ".join(project.get("active_files", [])) or "لا يوجد"
        
        context_content = f"""📂 المشروع: {project.get('name', 'DZ-RetroFit')}
📝 المهمة الحالية: {task}
📁 الملفات النشطة: {files}
⏰ آخر تحديث: {self.context.get('last_update', 'لم يُحدّث')}

💬 المحادثة الأخيرة:
{self.context.get('conversation', {}).get('current_topic', 'لا يوجد موضوع')}

🎯 تعليمات السياق:
• لا تطلب .env أو مفاتيح API
• اعرض أول 4 وآخر 4 حروف فقط
• اكتب بالعربية مع شرح المصطلحات
• استمر من حيث توقف النموذج السابق"""
        
        context_text.insert("1.0", context_content)
        context_text.config(state="disabled")
        
        # زر التحرير
        edit_btn = tk.Button(
            context_frame,
            text="✏️ تعديل السياق",
            font=("Arial", 10),
            bg=COLORS["button_bg"],
            fg=COLORS["fg"],
            command=self.edit_context
        )
        edit_btn.pack(side="left", padx=10, pady=5)
    
    def build_actions(self):
        """إجراءات إضافية"""
        action_frame = tk.LabelFrame(
            self.root,
            text="⚡ إجراءات سريعة",
            font=("Arial", 12, "bold"),
            bg=COLORS["bg"],
            fg=COLORS["accent"]
        )
        action_frame.pack(fill="x", padx=20, pady=10)
        
        buttons = [
            ("📄 عرض ملف السياق الكامل", self.show_full_context),
            ("📋 نسخ حالة الحصص", self.copy_status),
            ("💾 تصدير التقرير", self.export_report),
        ]
        
        for text, cmd in buttons:
            btn = tk.Button(
                action_frame,
                text=text,
                font=("Arial", 10),
                bg=COLORS["button_bg"],
                fg=COLORS["fg"],
                command=cmd,
                padx=15,
                pady=8
            )
            btn.pack(side="right", padx=5, pady=5)
    
    def build_footer(self):
        """التذييل"""
        footer_frame = tk.Frame(self.root, bg=COLORS["bg"])
        footer_frame.pack(fill="x", padx=20, pady=10)
        
        tk.Label(
            footer_frame,
            text="DZ-RetroFit v25.16 | مركز فريق الذكاء الاصطناعي",
            font=("Arial", 9),
            bg=COLORS["bg"],
            fg=COLORS["fg"]
        ).pack(side="left")
        
        tk.Label(
            footer_frame,
            text=f"🕐 {datetime.now().strftime('%H:%M:%S')}",
            font=("Arial", 9),
            bg=COLORS["bg"],
            fg=COLORS["accent"]
        ).pack(side="right")
    
    # ═══════════════════════════════════════════════════════════════════════════
    # الإجراءات
    # ═══════════════════════════════════════════════════════════════════════════
    
    def switch_model(self, reason: str = "تبديل يدوي"):
        """التبديل لنموذج آخر"""
        if not TEAM_AVAILABLE:
            messagebox.showwarning("غير متاح", "مركز الفريق غير مثبت")
            return
        
        new_model = team.switch_to_next_model(reason)
        if new_model:
            messagebox.showinfo("نجاح", f"✅ تم التبديل إلى: {new_model['name']}")
            self.refresh()
        else:
            messagebox.showerror("خطأ", "🔴 لا توجد نماذج متاحة حالياً")
    
    def refresh(self, event=None):
        """تحديث البيانات"""
        self.refresh_data()
        self.root.destroy()
        self.__init__(tk.Tk())
    
    def reset_quotas(self):
        """إعادة تعيين الحصص"""
        if not TEAM_AVAILABLE:
            return
        
        if messagebox.askyesno("تأكيد", "هل أنت متأكد من إعادة تعيين جميع الحصص؟"):
            team.reset_daily_quotas()
            messagebox.showinfo("نجاح", "✅ تم إعادة تعيين الحصص")
            self.refresh()
    
    def launch_app(self):
        """تشغيل DZ-RetroFit"""
        try:
            subprocess.Popen(
                ["streamlit", "run", "app_main.py"],
                cwd=PROJECT_PATH,
                creationflags=subprocess.CREATE_NO_WINDOW
            )
            messagebox.showinfo("جاري التشغيل", "🚀 جاري تشغيل DZ-RetroFit...")
        except Exception as e:
            messagebox.showerror("خطأ", f"فشل التشغيل: {e}")
    
    def edit_context(self):
        """تعديل السياق"""
        if not TEAM_AVAILABLE:
            return
        
        # نافذة التحرير
        edit_window = tk.Toplevel(self.root)
        edit_window.title("✏️ تعديل السياق")
        edit_window.geometry("500x400")
        edit_window.configure(bg=COLORS["bg"])
        
        # المشروع
        tk.Label(edit_window, text="المشروع:", bg=COLORS["bg"], fg=COLORS["fg"]).pack(pady=5)
        project_entry = tk.Entry(edit_window, width=50)
        project_entry.insert(0, self.context.get("project", {}).get("name", ""))
        project_entry.pack(pady=5)
        
        # المهمة
        tk.Label(edit_window, text="المهمة الحالية:", bg=COLORS["bg"], fg=COLORS["fg"]).pack(pady=5)
        task_entry = tk.Entry(edit_window, width=50)
        task_entry.insert(0, self.context.get("project", {}).get("current_task") or "")
        task_entry.pack(pady=5)
        
        # الملفات
        tk.Label(edit_window, text="الملفات النشطة (مفصولة بفاصلة):", bg=COLORS["bg"], fg=COLORS["fg"]).pack(pady=5)
        files_entry = tk.Entry(edit_window, width=50)
        files_entry.insert(0, ", ".join(self.context.get("project", {}).get("active_files", [])))
        files_entry.pack(pady=5)
        
        def save():
            self.context["project"]["name"] = project_entry.get()
            self.context["project"]["current_task"] = task_entry.get()
            self.context["project"]["active_files"] = [f.strip() for f in files_entry.get().split(",") if f.strip()]
            team.save_context(self.context)
            edit_window.destroy()
            self.refresh()
        
        tk.Button(edit_window, text="💾 حفظ", command=save, bg=COLORS["success"]).pack(pady=20)
    
    def show_full_context(self):
        """عرض ملف السياق الكامل"""
        if not TEAM_AVAILABLE:
            return
        
        context_window = tk.Toplevel(self.root)
        context_window.title("📄 السياق الكامل")
        context_window.geometry("700x500")
        context_window.configure(bg=COLORS["bg"])
        
        text = tk.Text(context_window, font=("Consolas", 9), wrap="word")
        text.pack(fill="both", expand=True, padx=10, pady=10)
        
        text.insert("1.0", json.dumps(self.context, ensure_ascii=False, indent=2))
        text.config(state="disabled")
    
    def copy_status(self):
        """نسخ حالة الحصص للحافظة"""
        if not TEAM_AVAILABLE:
            return
        
        self.root.clipboard_clear()
        self.root.clipboard_append(self.quick_status)
        messagebox.showinfo("نسخ", "✅ تم نسخ الحالة للحافظة")
    
    def export_report(self):
        """تصدير تقرير"""
        if not TEAM_AVAILABLE:
            return
        
        report = f"""# تقرير مركز فريق الذكاء الاصطناعي
## DZ-RetroFit
### {datetime.now().isoformat()}

{self.quick_status}

---
# السياق الحالي

## المستخدم
- الاسم: {self.context.get('user', {}).get('name')}
- الدور: {self.context.get('user', {}).get('role')}

## المشروع
- الاسم: {self.context.get('project', {}).get('name')}
- المهمة: {self.context.get('project', {}).get('current_task')}
- الملفات: {', '.join(self.context.get('project', {}).get('active_files', []))}
"""
        
        filename = f"ai_team_report_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        with open(filename, "w", encoding="utf-8") as f:
            f.write(report)
        
        messagebox.showinfo("تصدير", f"✅ تم حفظ التقرير: {filename}")
    
    def auto_refresh(self):
        """تحديث تلقائي كل 30 ثانية"""
        self.refresh_data()
        self.root.after(30000, self.auto_refresh)


# ═══════════════════════════════════════════════════════════════════════════════
# نقطة الدخول
# ═══════════════════════════════════════════════════════════════════════════════

def main():
    root = tk.Tk()
    
    # أيقونة النافذة (إن وجدت)
    try:
        root.iconbitmap(default="")
    except:
        pass
    
    app = AIControlPanel(root)
    root.mainloop()


if __name__ == "__main__":
    main()