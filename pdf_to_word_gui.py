# pdf_to_word_gui.py — DZ-RetroFit — أداة تحويل PDF إلى Word
import os
import sys
import threading
import tkinter as tk
from tkinter import filedialog, messagebox, ttk
from pdf2docx import Converter

def convert_single_pdf(pdf_path, callback=None):
    try:
        docx_path = os.path.splitext(pdf_path)[0] + ".docx"
        cv = Converter(pdf_path)
        cv.convert(docx_path)
        cv.close()
        if callback:
            callback(True, pdf_path, docx_path, None)
    except Exception as e:
        if callback:
            callback(False, pdf_path, None, str(e))

class PDF2WordApp:
    def __init__(self, root):
        self.root = root
        self.root.title("محوّل PDF إلى Word — DZ-RetroFit")
        self.root.geometry("520x360")
        self.root.resizable(False, False)

        # Style
        style = ttk.Style()
        style.theme_use("clam")

        title_lbl = tk.Label(root, text="📄 محوّل ملفات PDF إلى Word (.docx)", font=("Segoe UI", 14, "bold"), fg="#1e293b")
        title_lbl.pack(pady=15)

        subtitle_lbl = tk.Label(root, text="اختر ملف PDF أو عدة ملفات لتحويلها مع الحفاظ على التنسيق والجدول", font=("Segoe UI", 10), fg="#64748b")
        subtitle_lbl.pack(pady=5)

        # Buttons frame
        btn_frame = tk.Frame(root)
        btn_frame.pack(pady=20)

        self.btn_select = tk.Button(
            btn_frame,
            text="📁 اختيار ملفات PDF...",
            font=("Segoe UI", 11, "bold"),
            bg="#2563eb",
            fg="white",
            activebackground="#1d4ed8",
            activeforeground="white",
            padx=15,
            pady=8,
            relief="flat",
            command=self.select_files
        )
        self.btn_select.pack(side=tk.LEFT, padx=10)

        # Progress / Status
        self.status_lbl = tk.Label(root, text="جاهز للتحويل", font=("Segoe UI", 10), fg="#0f766e")
        self.status_lbl.pack(pady=10)

        self.progress = ttk.Progressbar(root, orient="horizontal", length=440, mode="determinate")
        self.progress.pack(pady=10)

        # Info footer
        footer_lbl = tk.Label(root, text="DZ-RetroFit v25.28 — أداة سريعة تعمل محلياً 100% بلا إنترنت", font=("Segoe UI", 8), fg="#94a3b8")
        footer_lbl.pack(side=tk.BOTTOM, pady=10)

    def select_files(self):
        files = filedialog.askopenfilenames(
            title="اختر ملفات PDF للتحويل",
            filetypes=[("PDF Files", "*.pdf"), ("All Files", "*.*")]
        )
        if files:
            self.start_conversion(list(files))

    def start_conversion(self, file_list):
        self.btn_select.config(state=tk.DISABLED)
        self.progress["maximum"] = len(file_list)
        self.progress["value"] = 0
        
        def run_thread():
            count_ok = 0
            for idx, pdf in enumerate(file_list):
                self.status_lbl.config(text=f"جاري تحويل: {os.path.basename(pdf)} ({idx+1}/{len(file_list)})...")
                try:
                    docx_path = os.path.splitext(pdf)[0] + ".docx"
                    cv = Converter(pdf)
                    cv.convert(docx_path)
                    cv.close()
                    count_ok += 1
                except Exception as err:
                    print(f"Error converting {pdf}: {err}")
                self.progress["value"] = idx + 1
                self.root.update_idletasks()

            self.status_lbl.config(text=f"تم التحويل بنجاح! ({count_ok}/{len(file_list)} ملفات)")
            self.btn_select.config(state=tk.NORMAL)
            messagebox.showinfo("تم الاكتشمال", f"تم تحويل {count_ok} من أصل {len(file_list)} ملف(ات) بنجاح!\nالملفات المخرجة في نفس مجلد الأصليات.")

        threading.Thread(target=run_thread, daemon=True).start()

def main():
    if len(sys.argv) > 1:
        # Drag and drop or command line CLI mode
        files = sys.argv[1:]
        print(f"جاري تحويل {len(files)} ملف(ات)...")
        for pdf in files:
            if pdf.lower().endswith(".pdf") and os.path.exists(pdf):
                docx = os.path.splitext(pdf)[0] + ".docx"
                print(f"تحويل {pdf} -> {docx}")
                cv = Converter(pdf)
                cv.convert(docx)
                cv.close()
        print("اكتمل التحويل!")
    else:
        root = tk.Tk()
        app = PDF2WordApp(root)
        root.mainloop()

if __name__ == "__main__":
    main()
