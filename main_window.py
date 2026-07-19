import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

import pyautogui
import pyperclip

from automation import activate_window
from backends import get_backend
from config import (
    DEFAULT_REDEEM_MODE,
    MAIN_WINDOW_TITLE,
    MODE_WINDOW_KEYWORDS,
    START_DELAY,
)
from logger_utils import append_failed_code, append_result, ensure_dirs, save_debug_screenshot
from template_debug_window import TemplateDebugWindow

MODE_LABELS = {"game": "游戏内兑换", "web": "网页兑换"}
LABEL_TO_MODE = {v: k for k, v in MODE_LABELS.items()}


class RedeemApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(MAIN_WINDOW_TITLE)
        self.root.geometry("1200x760")

        self.stop_requested = False
        self.worker_thread = None
        self.status_counts = {
            "SUCCESS": 0,
            "RECAPTCHA": 0,
            "DUPLICATE": 0,
            "FAILED": 0,
            "TIMEOUT": 0,
            "ERROR": 0,
            "STOPPED": 0,
        }

        self.build_ui()

    def current_mode(self) -> str:
        return LABEL_TO_MODE.get(self.mode_label_var.get(), DEFAULT_REDEEM_MODE)

    def remove_code_from_input(self, code: str):
        """
        从输入框中删除指定的一行 code
        """
        self.root.after(0, self._remove_code_from_input, code)

    def _remove_code_from_input(self, code: str):
        lines = self.code_text.get("1.0", tk.END).splitlines()

        new_lines = []
        removed = False

        for line in lines:
            if not removed and line.strip() == code:
                removed = True
                continue
            new_lines.append(line)

        self.code_text.delete("1.0", tk.END)
        self.code_text.insert("1.0", "\n".join(new_lines))

    def build_ui(self):
        self.build_menu()

        top_frame = ttk.Frame(self.root, padding=10)
        top_frame.pack(fill="x")

        ttk.Label(top_frame, text="兑换模式:").grid(row=0, column=0, sticky="w")
        self.mode_label_var = tk.StringVar(value=MODE_LABELS[DEFAULT_REDEEM_MODE])
        self.mode_combo = ttk.Combobox(
            top_frame,
            textvariable=self.mode_label_var,
            values=list(MODE_LABELS.values()),
            state="readonly",
            width=12,
        )
        self.mode_combo.grid(row=0, column=1, sticky="w", padx=(6, 12))
        self.mode_combo.bind("<<ComboboxSelected>>", self.on_mode_changed)

        ttk.Label(top_frame, text="窗口标题关键字:").grid(row=0, column=2, sticky="w")
        self.window_keyword_var = tk.StringVar(value=MODE_WINDOW_KEYWORDS[DEFAULT_REDEEM_MODE])
        self.window_keyword_entry = ttk.Entry(top_frame, textvariable=self.window_keyword_var, width=36)
        self.window_keyword_entry.grid(row=0, column=3, sticky="we", padx=(6, 12))

        ttk.Label(top_frame, text="开始延迟(秒):").grid(row=0, column=4, sticky="w")
        self.start_delay_var = tk.StringVar(value=str(START_DELAY))
        self.start_delay_entry = ttk.Entry(top_frame, textvariable=self.start_delay_var, width=8)
        self.start_delay_entry.grid(row=0, column=5, sticky="w", padx=(6, 12))

        self.start_button = ttk.Button(top_frame, text="开始兑换", command=self.start_run)
        self.start_button.grid(row=0, column=6, padx=6)

        self.stop_button = ttk.Button(top_frame, text="停止", command=self.stop_run)
        self.stop_button.grid(row=0, column=7, padx=6)

        self.clear_button = ttk.Button(top_frame, text="清空输入", command=self.clear_input)
        self.clear_button.grid(row=0, column=8, padx=6)

        top_frame.columnconfigure(3, weight=1)

        input_frame = ttk.LabelFrame(self.root, text="待兑换 Code（每行一个）", padding=10)
        input_frame.pack(fill="both", expand=False, padx=10, pady=(0, 10))

        input_toolbar = ttk.Frame(input_frame)
        input_toolbar.pack(fill="x", pady=(0, 6))

        self.line_count_var = tk.StringVar(value="总数: 0")
        ttk.Label(input_toolbar, textvariable=self.line_count_var).pack(side="left")

        button_group = ttk.Frame(input_toolbar)
        button_group.pack(side="right")

        ttk.Button(button_group, text="清除全部", command=self.confirm_clear_all).pack(side="right", padx=(6, 0))
        ttk.Button(button_group, text="复制全部", command=self.copy_all_codes).pack(side="right", padx=(6, 0))
        ttk.Button(button_group, text="从剪贴板粘贴", command=self.paste_from_clipboard).pack(side="right")

        self.code_text = tk.Text(input_frame, height=10, wrap="none")
        self.code_text.pack(fill="both", expand=True)
        self.code_text.bind("<<Modified>>", self.update_line_count)

        status_frame = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        status_frame.pack(fill="x")

        self.summary_var = tk.StringVar(
            value="已兑换总计: 0 | SUCCESS: 0 | RECAPTCHA: 0 | DUPLICATE: 0 | FAILED: 0 | TIMEOUT: 0 | ERROR: 0"
        )
        ttk.Label(status_frame, textvariable=self.summary_var).pack(anchor="w")

        middle_pane = ttk.Panedwindow(self.root, orient=tk.VERTICAL)
        middle_pane.pack(fill="both", expand=True, padx=10, pady=(0, 10))

        table_frame = ttk.LabelFrame(middle_pane, text="实时结果")
        log_frame = ttk.LabelFrame(middle_pane, text="运行日志")

        middle_pane.add(table_frame, weight=3)
        middle_pane.add(log_frame, weight=2)

        columns = ("index", "code", "status", "detail", "time")
        self.tree = ttk.Treeview(table_frame, columns=columns, show="headings", height=14)
        self.tree.heading("index", text="#")
        self.tree.heading("code", text="Code")
        self.tree.heading("status", text="状态")
        self.tree.heading("detail", text="详情")
        self.tree.heading("time", text="时间")

        self.tree.column("index", width=50, anchor="center")
        self.tree.column("code", width=260, anchor="w")
        self.tree.column("status", width=110, anchor="center")
        self.tree.column("detail", width=250, anchor="w")
        self.tree.column("time", width=160, anchor="center")

        tree_scroll = ttk.Scrollbar(table_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=tree_scroll.set)

        self.tree.pack(side="left", fill="both", expand=True)
        tree_scroll.pack(side="right", fill="y")

        self.log_text = tk.Text(log_frame, height=10, state="disabled", wrap="word")
        log_scroll = ttk.Scrollbar(log_frame, orient="vertical", command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=log_scroll.set)

        self.log_text.pack(side="left", fill="both", expand=True)
        log_scroll.pack(side="right", fill="y")

    def on_mode_changed(self, event=None):
        mode = self.current_mode()
        self.window_keyword_var.set(MODE_WINDOW_KEYWORDS[mode])

    def set_mode_combo_enabled(self, enabled: bool):
        state = "readonly" if enabled else "disabled"
        self.mode_combo.configure(state=state)

    def build_menu(self):
        menubar = tk.Menu(self.root)
        debug_menu = tk.Menu(menubar, tearoff=0)
        debug_menu.add_command(label="打开图像调试菜单", command=self.open_template_debug_window)
        menubar.add_cascade(label="图像调试", menu=debug_menu)
        self.root.config(menu=menubar)

    def open_template_debug_window(self):
        TemplateDebugWindow(
            self.root,
            log_callback=self.log,
            window_keyword_getter=lambda: self.window_keyword_var.get().strip(),
            mode_getter=self.current_mode,
        )

    def clear_input(self):
        self.code_text.delete("1.0", tk.END)

    def log(self, message: str):
        now = datetime.now().strftime("%H:%M:%S")
        full = f"[{now}] {message}\n"
        self.root.after(0, self._append_log, full)

    def paste_from_clipboard(self):
        code = self.get_clipboard_code()
        if code:
            self.code_text.insert(tk.END, code + "\n")
            self.get_codes_from_input()
            self.log("已从剪贴板粘贴代码")
        else:
            messagebox.showwarning("错误", "剪贴板没有有效的代码")

    def get_clipboard_code(self):
        try:
            return pyperclip.paste().strip()
        except Exception as e:
            messagebox.showerror("错误", f"无法读取剪贴板内容: {e}")
            return None

    def copy_all_codes(self):
        codes = self.get_codes_from_input()
        if codes:
            pyperclip.copy("\n".join(codes))
            self.log("已将所有代码复制到剪贴板")
        else:
            messagebox.showwarning("错误", "待兑换区域没有有效代码")

    def confirm_clear_all(self):
        result = messagebox.askyesno("确认清除", "确定要清除所有输入的代码吗？")
        if result:
            self.code_text.delete("1.0", "end")
            self.update_line_count()

    def _append_log(self, text: str):
        self.log_text.configure(state="normal")
        self.log_text.insert(tk.END, text)
        self.log_text.see(tk.END)
        self.log_text.configure(state="disabled")

    def add_result_row(self, index: int, code: str, status: str, detail: str):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.root.after(0, self._insert_result_row, index, code, status, detail, now)

    def _insert_result_row(self, index: int, code: str, status: str, detail: str, now: str):
        self.tree.insert("", 0, values=(index, code, status, detail, now))
        if status in self.status_counts:
            self.status_counts[status] += 1
        else:
            self.status_counts["ERROR"] += 1
        self.update_summary()

    def update_summary(self):
        total = sum(self.status_counts.values())
        text = (
            f"已兑换总计: {total} | "
            f"SUCCESS: {self.status_counts['SUCCESS']} | "
            f"RECAPTCHA: {self.status_counts['RECAPTCHA']} | "
            f"DUPLICATE: {self.status_counts['DUPLICATE']} | "
            f"FAILED: {self.status_counts['FAILED']} | "
            f"TIMEOUT: {self.status_counts['TIMEOUT']} | "
            f"ERROR: {self.status_counts['ERROR']} | "
            f"STOPPED: {self.status_counts['STOPPED']}"
        )
        self.summary_var.set(text)

    def reset_runtime_ui(self):
        for item in self.tree.get_children():
            self.tree.delete(item)

        for key in self.status_counts:
            self.status_counts[key] = 0
        self.update_summary()

        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state="disabled")

    def get_codes_from_input(self) -> list[str]:
        raw = self.code_text.get("1.0", tk.END)
        return [line.strip() for line in raw.splitlines() if line.strip()]

    def stop_run(self):
        self.stop_requested = True
        self.log("已请求停止，当前 code 处理完后将中止。")

    def start_run(self):
        if self.worker_thread and self.worker_thread.is_alive():
            messagebox.showwarning("提示", "任务正在运行中。")
            return

        codes = self.get_codes_from_input()
        if not codes:
            messagebox.showwarning("提示", "请输入至少一条 code。")
            return

        try:
            start_delay = float(self.start_delay_var.get().strip())
            if start_delay < 0:
                raise ValueError
        except ValueError:
            messagebox.showerror("错误", "开始延迟必须是非负数字。")
            return

        self.reset_runtime_ui()
        self.stop_requested = False

        keyword = self.window_keyword_var.get().strip()
        if not keyword:
            messagebox.showwarning("提示", "请输入窗口标题关键字。")
            return

        mode = self.current_mode()
        self.set_mode_combo_enabled(False)

        self.worker_thread = threading.Thread(
            target=self.run_redeem_task,
            args=(codes, keyword, start_delay, mode),
            daemon=True,
        )
        self.worker_thread.start()

    def update_line_count(self, event=None):
        """更新行数实时统计"""
        raw = self.code_text.get("1.0", tk.END)
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        self.line_count_var.set(f"行数: {len(lines)}")
        self.code_text.edit_modified(False)

    def _finish_run_ui(self):
        self.set_mode_combo_enabled(True)

    def run_redeem_task(self, codes: list[str], keyword: str, start_delay: float, mode: str):
        ensure_dirs()
        backend = get_backend(mode)

        try:
            self.log(f"兑换模式: {MODE_LABELS.get(mode, mode)}")
            if mode == "game":
                self.log("游戏内模式：请确认已停在 SHOP → REDEEM。")
            self.log(f"读取到 {len(codes)} 个待处理 code。")
            self.log(f"{start_delay} 秒后开始。")
            self.log("将鼠标移动到左上角可触发 PyAutoGUI failsafe。")

            time.sleep(start_delay)

            window = backend.find_window(keyword)
            self.log(f"找到窗口: {window.title}")
            self.log(
                f"窗口位置: left={window.left}, top={window.top}, "
                f"width={window.width}, height={window.height}"
            )

            activate_window(window)
            region = backend.get_search_region(window)
            self.log(f"搜索区域: {region}")

            for i, code in enumerate(codes, start=1):
                if self.stop_requested:
                    self.log("任务已停止。")
                    self.add_result_row(i, code, "STOPPED", "用户请求停止，未处理")
                    append_result(code, "STOPPED", "用户请求停止，未处理")
                    continue

                self.log(f"[{i}/{len(codes)}] 开始处理: {code}")

                try:
                    status, detail = backend.process_code(code, region)
                    if status != "SUCCESS":
                        screenshot_path = save_debug_screenshot(code, status.lower(), region)
                        detail = f"{detail} | 截图: {screenshot_path}"
                        backend.on_non_success(code, status, region)

                except pyautogui.FailSafeException:
                    status = "STOPPED"
                    detail = "触发 PyAutoGUI failsafe，脚本终止"
                    self.log(detail)
                    self.add_result_row(i, code, status, detail)
                    append_result(code, status, detail)
                    append_failed_code(code)
                    break

                except Exception as e:
                    status = "ERROR"
                    screenshot_path = save_debug_screenshot(code, "exception", region)
                    detail = f"脚本异常: {e} | 截图: {screenshot_path}"
                    backend.on_non_success(code, status, region)

                append_result(code, status, detail)
                self.add_result_row(i, code, status, detail)

                if status == "SUCCESS":
                    self.remove_code_from_input(code)
                else:
                    if status == "FAILED":
                        self.remove_code_from_input(code)

                    is_new_failed = append_failed_code(code)
                    if is_new_failed:
                        self.log(f"[{i}/{len(codes)}] 已加入 failed_codes.txt: {code}")
                    else:
                        self.log(f"[{i}/{len(codes)}] failed_codes.txt 中已存在: {code}")

                if status == "SUCCESS":
                    self.log(f"[{i}/{len(codes)}] 已兑换: {code}")
                else:
                    self.log(f"[{i}/{len(codes)}] {status}: {code}")

                if self.stop_requested:
                    self.log("收到停止请求，任务结束。")
                    break

            self.log("任务完成。results.txt 已更新。")

        except Exception as e:
            self.log(f"运行失败: {e}")
            self.root.after(0, lambda: messagebox.showerror("运行失败", str(e)))
        finally:
            self.root.after(0, self._finish_run_ui)
