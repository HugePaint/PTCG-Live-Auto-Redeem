from __future__ import annotations

import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

import pyautogui

from automation import activate_window, find_game_window, get_client_region
from config import BATCH_SIZE, MAIN_WINDOW_TITLE, START_DELAY, WINDOW_TITLE_KEYWORD
from debug_window import DebugWindow
from game_flow import GameRedeemFlow
from logger_utils import append_failed_code, append_result, ensure_dirs


class RedeemApp:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title(MAIN_WINDOW_TITLE)
        self.root.geometry("1200x800")

        self.stop_requested = False
        self.worker_thread = None
        self.status_counts = {
            "SUCCESS": 0,
            "PENDING": 0,
            "DUPLICATE": 0,
            "FAILED": 0,
            "TIMEOUT": 0,
            "ERROR": 0,
            "STOPPED": 0,
            "UNCOLLECTED": 0,
        }

        self.build_ui()

    def build_ui(self):
        self.build_menu()

        top_frame = ttk.Frame(self.root, padding=10)
        top_frame.pack(fill="x")

        ttk.Label(top_frame, text="窗口标题关键字:").grid(row=0, column=0, sticky="w")
        self.window_keyword_var = tk.StringVar(value=WINDOW_TITLE_KEYWORD)
        self.window_keyword_entry = ttk.Entry(top_frame, textvariable=self.window_keyword_var, width=36)
        self.window_keyword_entry.grid(row=0, column=1, sticky="we", padx=(6, 12))

        ttk.Label(top_frame, text="开始延迟(秒):").grid(row=0, column=2, sticky="w")
        self.start_delay_var = tk.StringVar(value=str(START_DELAY))
        self.start_delay_entry = ttk.Entry(top_frame, textvariable=self.start_delay_var, width=8)
        self.start_delay_entry.grid(row=0, column=3, sticky="w", padx=(6, 12))

        ttk.Label(top_frame, text="批量大小:").grid(row=0, column=4, sticky="w")
        self.batch_size_var = tk.StringVar(value=str(BATCH_SIZE))
        self.batch_size_entry = ttk.Entry(top_frame, textvariable=self.batch_size_var, width=6)
        self.batch_size_entry.grid(row=0, column=5, sticky="w", padx=(6, 12))

        self.verbose_var = tk.BooleanVar(value=True)
        ttk.Checkbutton(top_frame, text="详细调试", variable=self.verbose_var).grid(
            row=0, column=6, sticky="w", padx=(6, 12)
        )

        self.start_button = ttk.Button(top_frame, text="开始兑换", command=self.start_run)
        self.start_button.grid(row=0, column=7, padx=6)

        self.stop_button = ttk.Button(top_frame, text="停止", command=self.stop_run)
        self.stop_button.grid(row=0, column=8, padx=6)

        self.clear_button = ttk.Button(top_frame, text="清空输入", command=self.clear_input)
        self.clear_button.grid(row=0, column=9, padx=6)

        top_frame.columnconfigure(1, weight=1)

        debug_frame = ttk.LabelFrame(self.root, text="运行状态", padding=8)
        debug_frame.pack(fill="x", padx=10, pady=(0, 8))
        self.runtime_var = tk.StringVar(
            value="步骤: idle | pending: 0/10 | code: - | anomaly: 0 | OCR: -"
        )
        ttk.Label(debug_frame, textvariable=self.runtime_var, wraplength=1100, justify="left").pack(
            anchor="w"
        )

        input_frame = ttk.LabelFrame(self.root, text="待兑换 Code（每行一个）", padding=10)
        input_frame.pack(fill="both", expand=False, padx=10, pady=(0, 10))

        input_toolbar = ttk.Frame(input_frame)
        input_toolbar.pack(fill="x", pady=(0, 6))

        self.line_count_var = tk.StringVar(value="总数: 0")
        ttk.Label(input_toolbar, textvariable=self.line_count_var).pack(side="left")

        button_group = ttk.Frame(input_toolbar)
        button_group.pack(side="right")

        ttk.Button(button_group, text="清除全部", command=self.confirm_clear_all).pack(
            side="right", padx=(6, 0)
        )
        ttk.Button(button_group, text="复制全部", command=self.copy_all_codes).pack(
            side="right", padx=(6, 0)
        )
        ttk.Button(button_group, text="从剪贴板粘贴", command=self.paste_from_clipboard).pack(
            side="right"
        )

        self.code_text = tk.Text(input_frame, height=10, wrap="none")
        self.code_text.pack(fill="both", expand=True)
        self.code_text.bind("<<Modified>>", self.update_line_count)

        status_frame = ttk.Frame(self.root, padding=(10, 0, 10, 10))
        status_frame.pack(fill="x")

        self.summary_var = tk.StringVar(
            value=(
                "总计: 0 | SUCCESS: 0 | PENDING: 0 | DUPLICATE: 0 | FAILED: 0 | "
                "ERROR: 0 | STOPPED: 0 | UNCOLLECTED: 0"
            )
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
        self.tree.column("detail", width=280, anchor="w")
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

        self._row_ids: dict[str, str] = {}

    def build_menu(self):
        menubar = tk.Menu(self.root)
        debug_menu = tk.Menu(menubar, tearoff=0)
        debug_menu.add_command(label="坐标与 OCR 调试", command=self.open_debug_window)
        menubar.add_cascade(label="调试", menu=debug_menu)
        self.root.config(menu=menubar)

    def open_debug_window(self):
        DebugWindow(
            self.root,
            log_callback=self.log,
            window_keyword_getter=lambda: self.window_keyword_var.get().strip(),
        )

    def clear_input(self):
        self.code_text.delete("1.0", tk.END)

    def log(self, message: str):
        now = datetime.now().strftime("%H:%M:%S")
        full = f"[{now}] {message}\n"
        self.root.after(0, self._append_log, full)

    def update_runtime_status(self, state: dict):
        ocr = (state.get("last_ocr") or "-")[:80]
        text = (
            f"步骤: {state.get('step', '-')} | "
            f"pending: {state.get('pending', 0)}/{state.get('batch_size', BATCH_SIZE)} | "
            f"code: {state.get('code') or '-'} | "
            f"anomaly: {state.get('anomaly_count', 0)} | "
            f"OCR: {ocr}"
        )
        self.root.after(0, self.runtime_var.set, text)

    def paste_from_clipboard(self):
        try:
            import pyperclip

            code = pyperclip.paste().strip()
        except Exception as e:
            messagebox.showerror("错误", f"无法读取剪贴板内容: {e}")
            return
        if code:
            self.code_text.insert(tk.END, code + "\n")
            self.update_line_count()
            self.log("已从剪贴板粘贴代码")
        else:
            messagebox.showwarning("错误", "剪贴板没有有效的代码")

    def copy_all_codes(self):
        codes = self.get_codes_from_input()
        if not codes:
            messagebox.showwarning("错误", "待兑换区域没有有效代码")
            return
        import pyperclip

        pyperclip.copy("\n".join(codes))
        self.log("已将所有代码复制到剪贴板")

    def confirm_clear_all(self):
        if messagebox.askyesno("确认清除", "确定要清除所有输入的代码吗？"):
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
        item_id = self.tree.insert("", 0, values=(index, code, status, detail, now))
        self._row_ids[code] = item_id
        if status in self.status_counts:
            self.status_counts[status] += 1
        else:
            self.status_counts["ERROR"] += 1
        self.update_summary()

    def update_result_row(self, code: str, status: str, detail: str):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.root.after(0, self._update_result_row, code, status, detail, now)

    def _update_result_row(self, code: str, status: str, detail: str, now: str):
        item_id = self._row_ids.get(code)
        if item_id and self.tree.exists(item_id):
            values = list(self.tree.item(item_id, "values"))
            old_status = values[2] if len(values) > 2 else ""
            if old_status in self.status_counts and self.status_counts[old_status] > 0:
                self.status_counts[old_status] -= 1
            values[2] = status
            values[3] = detail
            values[4] = now
            self.tree.item(item_id, values=values)
        else:
            self._insert_result_row(0, code, status, detail, now)
            return
        if status in self.status_counts:
            self.status_counts[status] += 1
        else:
            self.status_counts["ERROR"] += 1
        self.update_summary()

    def update_summary(self):
        total = sum(self.status_counts.values())
        text = (
            f"总计: {total} | "
            f"SUCCESS: {self.status_counts['SUCCESS']} | "
            f"PENDING: {self.status_counts['PENDING']} | "
            f"DUPLICATE: {self.status_counts['DUPLICATE']} | "
            f"FAILED: {self.status_counts['FAILED']} | "
            f"ERROR: {self.status_counts['ERROR']} | "
            f"STOPPED: {self.status_counts['STOPPED']} | "
            f"UNCOLLECTED: {self.status_counts['UNCOLLECTED']}"
        )
        self.summary_var.set(text)

    def reset_runtime_ui(self):
        for item in self.tree.get_children():
            self.tree.delete(item)
        self._row_ids.clear()
        for key in self.status_counts:
            self.status_counts[key] = 0
        self.update_summary()
        self.runtime_var.set("步骤: idle | pending: 0/10 | code: - | anomaly: 0 | OCR: -")
        self.log_text.configure(state="normal")
        self.log_text.delete("1.0", tk.END)
        self.log_text.configure(state="disabled")

    def get_codes_from_input(self) -> list[str]:
        raw = self.code_text.get("1.0", tk.END)
        return [line.strip() for line in raw.splitlines() if line.strip()]

    def remove_code_from_input(self, code: str):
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

    def stop_run(self):
        self.stop_requested = True
        self.log("已请求停止，当前步骤结束后将中止。")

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

        try:
            batch_size = int(self.batch_size_var.get().strip())
            if batch_size < 1:
                raise ValueError
        except ValueError:
            messagebox.showerror("错误", "批量大小必须是正整数。")
            return

        keyword = self.window_keyword_var.get().strip()
        if not keyword:
            messagebox.showwarning("提示", "请输入窗口标题关键字。")
            return

        self.reset_runtime_ui()
        self.stop_requested = False
        verbose = bool(self.verbose_var.get())

        self.worker_thread = threading.Thread(
            target=self.run_redeem_task,
            args=(codes, keyword, start_delay, batch_size, verbose),
            daemon=True,
        )
        self.worker_thread.start()

    def update_line_count(self, event=None):
        raw = self.code_text.get("1.0", tk.END)
        lines = [line.strip() for line in raw.splitlines() if line.strip()]
        self.line_count_var.set(f"行数: {len(lines)}")
        self.code_text.edit_modified(False)

    def _handle_terminal_status(self, index: int, code: str, status: str, detail: str):
        append_result(code, status, detail)
        self.add_result_row(index, code, status, detail)
        if status in ("SUCCESS", "FAILED"):
            self.remove_code_from_input(code)
        if status not in ("SUCCESS", "PENDING", "STOPPED"):
            is_new = append_failed_code(code)
            if is_new:
                self.log(f"已加入 failed_codes.txt: {code}")

    def run_redeem_task(
        self,
        codes: list[str],
        keyword: str,
        start_delay: float,
        batch_size: int,
        verbose: bool,
    ):
        ensure_dirs()
        try:
            self.log("游戏内定点点击模式：请确认已停在 SHOP → REDEEM（建议 1280×720）。")
            self.log(f"读取到 {len(codes)} 个待处理 code，批量大小={batch_size}。")
            self.log(f"{start_delay} 秒后开始。")
            self.log("将鼠标移动到左上角可触发 PyAutoGUI failsafe。")
            time.sleep(start_delay)

            window = find_game_window(keyword)
            self.log(f"找到窗口: {window.title}")
            self.log(
                f"窗口: left={window.left}, top={window.top}, "
                f"width={window.width}, height={window.height}"
            )
            activate_window(window)
            region = get_client_region(window)
            self.log(f"客户区: {region}")

            flow = GameRedeemFlow(
                region,
                log=self.log,
                on_status=self.update_runtime_status,
                should_stop=lambda: self.stop_requested,
                verbose=verbose,
                batch_size=batch_size,
            )

            code_index: dict[str, int] = {}
            last_index = 0
            abort_reason: str | None = None

            for i, code in enumerate(codes, start=1):
                if self.stop_requested:
                    self.log("任务已停止。")
                    abort_reason = "用户停止"
                    break

                code_index[code] = i
                last_index = i
                self.log(f"[{i}/{len(codes)}] 提交: {code}")
                try:
                    status, detail = flow.submit_one(code)
                except pyautogui.FailSafeException:
                    self.log("触发 PyAutoGUI failsafe，脚本终止")
                    self._handle_terminal_status(i, code, "STOPPED", "failsafe")
                    abort_reason = "failsafe"
                    break

                if status == "PENDING":
                    append_result(code, status, detail)
                    self.add_result_row(i, code, status, detail)
                    self.log(f"[{i}/{len(codes)}] PENDING: {code}")
                else:
                    self._handle_terminal_status(i, code, status, detail)
                    self.log(f"[{i}/{len(codes)}] {status}: {code}")

                if status == "STOPPED" or self.stop_requested:
                    abort_reason = abort_reason or (
                        "failsafe" if status == "STOPPED" else "用户停止"
                    )
                    break

                if flow.should_collect():
                    self.log(f"pending 已满 {batch_size}，开始领取链…")
                    self._finalize_batch(flow, code_index)

            if flow.pending_codes:
                if abort_reason or self.stop_requested:
                    reason = abort_reason or "用户停止"
                    self.log(f"冲刷未领取 pending → UNCOLLECTED（{reason}）")
                    self._finalize_uncollected(flow, code_index, reason)
                else:
                    self.log(f"列表结束，领取剩余 {len(flow.pending_codes)} 个…")
                    self._finalize_batch(flow, code_index)

            if abort_reason or self.stop_requested:
                stop_detail = (
                    "failsafe，未处理"
                    if abort_reason == "failsafe"
                    else "用户请求停止，未处理"
                )
                for i, code in enumerate(codes, start=1):
                    if i <= last_index:
                        continue
                    self._handle_terminal_status(i, code, "STOPPED", stop_detail)

            self.log("任务完成。results.txt / anomaly_log.txt 已更新。")
        except Exception as e:
            self.log(f"运行失败: {e}")
            self.root.after(0, lambda: messagebox.showerror("运行失败", str(e)))

    def _apply_batch_results(
        self,
        results: list[tuple[str, str, str]],
        code_index: dict[str, int],
    ):
        for code, status, detail in results:
            append_result(code, status, detail)
            self.update_result_row(code, status, detail)
            if status == "SUCCESS":
                self.remove_code_from_input(code)
                self.log(f"SUCCESS: {code}")
            else:
                append_failed_code(code)
                self.log(f"{status}: {code} | {detail}")

    def _finalize_uncollected(
        self,
        flow: GameRedeemFlow,
        code_index: dict[str, int],
        reason: str,
    ):
        results = flow.flush_pending_uncollected(reason)
        self._apply_batch_results(results, code_index)

    def _finalize_batch(self, flow: GameRedeemFlow, code_index: dict[str, int]):
        try:
            results = flow.collect_batch()
        except pyautogui.FailSafeException:
            self.log("领取链触发 failsafe")
            if flow.pending_codes:
                self._finalize_uncollected(flow, code_index, "failsafe")
            return
        self._apply_batch_results(results, code_index)
