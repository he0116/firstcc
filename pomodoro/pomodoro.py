import tkinter as tk
from tkinter import ttk
import threading
import time
import winsound
import sys

try:
    import pystray
    from PIL import Image, ImageDraw
    HAS_TRAY = True
except ImportError:
    HAS_TRAY = False

# ── 颜色主题 ──────────────────────────────────────────────────────────────────
BG       = "#1e1e2e"
CARD     = "#2a2a3e"
PRIMARY  = "#e63946"
SHORT_C  = "#2a9d8f"
LONG_C   = "#457b9d"
TEXT     = "#f1faee"
SUBTEXT  = "#a8b4c0"
BORDER   = "#3a3a5e"

MODE_COLOR = {"番茄": PRIMARY, "短休息": SHORT_C, "长休息": LONG_C}
MODE_LABEL = {"番茄": "专注工作中…", "短休息": "短暂休息", "长休息": "长时间休息"}
MODE_DONE  = {
    "番茄":  ("番茄完成！🎉", "专注结束，休息一下吧"),
    "短休息": ("休息结束！💪", "准备开始下一个番茄"),
    "长休息": ("充电完毕！🚀", "精力充沛，继续加油"),
}


class Task:
    def __init__(self, name: str):
        self.name      = name
        self.pomodoros = 0
        self.done      = False


class PomodoroApp:
    MODES = {"番茄": 25 * 60, "短休息": 5 * 60, "长休息": 15 * 60}

    def __init__(self):
        self.root = tk.Tk()
        self.root.title("🍅 番茄时钟")
        self.root.configure(bg=BG)
        self.root.resizable(False, False)
        self.root.protocol("WM_DELETE_WINDOW", self._on_close)

        # 居中显示
        w, h = 420, 660
        sw = self.root.winfo_screenwidth()
        sh = self.root.winfo_screenheight()
        self.root.geometry(f"{w}x{h}+{(sw-w)//2}+{(sh-h)//2}")

        # 状态
        self._mode       = "番茄"
        self._time_left  = self.MODES["番茄"]
        self._total_time = self.MODES["番茄"]
        self._running    = False
        self._after_id   = None
        self.pomodoro_count = 0
        self.tasks: list[Task] = []

        self._build_ui()

        if HAS_TRAY:
            self._build_tray()

        self.root.mainloop()

    # ── UI 构建 ───────────────────────────────────────────────────────────────

    def _build_ui(self):
        self._build_mode_bar()
        self._build_timer_card()
        self._build_task_section()

    def _build_mode_bar(self):
        bar = tk.Frame(self.root, bg=BG)
        bar.pack(fill=tk.X, padx=20, pady=(20, 0))

        self._mode_btns: dict[str, tk.Button] = {}
        for mode in self.MODES:
            btn = tk.Button(
                bar, text=mode,
                font=("Microsoft YaHei UI", 11, "bold"),
                relief="flat", bd=0, padx=18, pady=8, cursor="hand2",
                command=lambda m=mode: self._set_mode(m),
            )
            btn.pack(side=tk.LEFT, padx=3)
            self._mode_btns[mode] = btn

        self._refresh_mode_bar()

    def _build_timer_card(self):
        card = tk.Frame(self.root, bg=CARD, highlightbackground=BORDER,
                        highlightthickness=1)
        card.pack(fill=tk.X, padx=20, pady=16)

        # 大时钟数字
        self._timer_var = tk.StringVar(value="25:00")
        tk.Label(card, textvariable=self._timer_var,
                 font=("Consolas", 76, "bold"), bg=CARD, fg=TEXT
                 ).pack(pady=(28, 2))

        # 模式副标题
        self._mode_lbl = tk.Label(card, text=MODE_LABEL["番茄"],
                                  font=("Microsoft YaHei UI", 12),
                                  bg=CARD, fg=SUBTEXT)
        self._mode_lbl.pack()

        # 进度条
        style = ttk.Style()
        style.theme_use("clam")
        style.configure("P.Horizontal.TProgressbar",
                        background=PRIMARY, troughcolor=BG,
                        borderwidth=0, thickness=5)
        self._progress = ttk.Progressbar(card, style="P.Horizontal.TProgressbar",
                                         length=370, mode="determinate",
                                         maximum=100, value=0)
        self._progress.pack(pady=(14, 10))

        # 番茄计数
        self._count_var = tk.StringVar(value="今日番茄：0 🍅")
        tk.Label(card, textvariable=self._count_var,
                 font=("Microsoft YaHei UI", 11), bg=CARD, fg=SUBTEXT
                 ).pack(pady=(0, 10))

        # 控制按钮
        btn_row = tk.Frame(card, bg=CARD)
        btn_row.pack(pady=(0, 28))

        self._start_btn = tk.Button(
            btn_row, text="▶  开始",
            font=("Microsoft YaHei UI", 13, "bold"),
            bg=PRIMARY, fg=TEXT, relief="flat", bd=0,
            padx=30, pady=10, cursor="hand2",
            command=self._toggle,
        )
        self._start_btn.pack(side=tk.LEFT, padx=6)

        tk.Button(
            btn_row, text="↺  重置",
            font=("Microsoft YaHei UI", 13), bg=CARD, fg=SUBTEXT,
            relief="flat", bd=0, padx=20, pady=10, cursor="hand2",
            command=self._reset,
        ).pack(side=tk.LEFT, padx=6)

    def _build_task_section(self):
        # 标题
        hdr = tk.Frame(self.root, bg=BG)
        hdr.pack(fill=tk.X, padx=20, pady=(0, 8))
        tk.Label(hdr, text="今日任务", font=("Microsoft YaHei UI", 13, "bold"),
                 bg=BG, fg=TEXT).pack(side=tk.LEFT)

        # 输入框
        inp = tk.Frame(self.root, bg=BG)
        inp.pack(fill=tk.X, padx=20, pady=(0, 8))

        self._task_entry = tk.Entry(
            inp, font=("Microsoft YaHei UI", 11),
            bg=CARD, fg=TEXT, insertbackground=TEXT,
            relief="flat", bd=0, highlightthickness=1,
            highlightbackground=BORDER, highlightcolor=PRIMARY,
        )
        self._task_entry.pack(side=tk.LEFT, fill=tk.X, expand=True,
                               ipady=8, padx=(0, 8))
        self._task_entry.bind("<Return>", lambda _: self._add_task())

        tk.Button(
            inp, text="添加", font=("Microsoft YaHei UI", 11, "bold"),
            bg=PRIMARY, fg=TEXT, relief="flat", bd=0,
            padx=14, pady=6, cursor="hand2",
            command=self._add_task,
        ).pack(side=tk.RIGHT)

        # 任务列表
        list_frame = tk.Frame(self.root, bg=CARD, highlightbackground=BORDER,
                               highlightthickness=1)
        list_frame.pack(fill=tk.BOTH, expand=True, padx=20, pady=(0, 4))

        scrollbar = tk.Scrollbar(list_frame, bg=CARD, troughcolor=CARD,
                                  relief="flat")
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)

        self._lb = tk.Listbox(
            list_frame, bg=CARD, fg=TEXT,
            selectbackground=PRIMARY, selectforeground=TEXT,
            font=("Microsoft YaHei UI", 11),
            relief="flat", bd=0, activestyle="none",
            highlightthickness=0, yscrollcommand=scrollbar.set,
        )
        self._lb.pack(fill=tk.BOTH, expand=True, padx=8, pady=8)
        scrollbar.config(command=self._lb.yview)

        self._lb.bind("<Double-Button-1>", lambda _: self._toggle_task())
        self._lb.bind("<Delete>", lambda _: self._delete_task())

        tk.Label(self.root, text="双击 完成/取消 | Del 删除",
                 font=("Microsoft YaHei UI", 9), bg=BG, fg=SUBTEXT
                 ).pack(pady=(2, 10))

    # ── 计时器逻辑 ────────────────────────────────────────────────────────────

    def _set_mode(self, mode: str):
        if self._running:
            return
        self._mode = mode
        self._time_left = self.MODES[mode]
        self._total_time = self.MODES[mode]
        self._progress["value"] = 0
        self._mode_lbl.config(text=MODE_LABEL[mode])
        color = MODE_COLOR[mode]
        self._start_btn.config(bg=color)
        style = ttk.Style()
        style.configure("P.Horizontal.TProgressbar", background=color)
        self._update_display()
        self._refresh_mode_bar()

    def _toggle(self):
        if self._running:
            self._pause()
        else:
            self._start()

    def _start(self):
        self._running = True
        self._start_btn.config(text="⏸  暂停")
        self._tick()

    def _pause(self):
        self._running = False
        self._start_btn.config(text="▶  继续")
        if self._after_id:
            self.root.after_cancel(self._after_id)

    def _reset(self):
        self._running = False
        if self._after_id:
            self.root.after_cancel(self._after_id)
        self._time_left  = self.MODES[self._mode]
        self._total_time = self.MODES[self._mode]
        self._progress["value"] = 0
        self._start_btn.config(text="▶  开始")
        self._update_display()

    def _tick(self):
        if not self._running:
            return
        if self._time_left > 0:
            self._time_left -= 1
            elapsed = self._total_time - self._time_left
            self._progress["value"] = elapsed / self._total_time * 100
            self._update_display()
            self._after_id = self.root.after(1000, self._tick)
        else:
            self._complete()

    def _complete(self):
        self._running = False
        self._progress["value"] = 100
        self._start_btn.config(text="▶  开始")

        if self._mode == "番茄":
            self.pomodoro_count += 1
            self._count_var.set(f"今日番茄：{self.pomodoro_count} 🍅")
            sel = self._lb.curselection()
            if sel:
                i = sel[0]
                if i < len(self.tasks):
                    self.tasks[i].pomodoros += 1
                    self._refresh_lb()

        self._play_sound()
        self._notify()

    def _play_sound(self):
        def _beep():
            for freq, dur in [(880, 200), (1100, 200), (1320, 400)]:
                winsound.Beep(freq, dur)
                time.sleep(0.05)
        threading.Thread(target=_beep, daemon=True).start()

    def _notify(self):
        title, msg = MODE_DONE[self._mode]
        old_title = self.root.title()
        self.root.title(f"✅ {title}")
        self.root.after(4000, lambda: self.root.title(old_title))
        self.root.lift()
        self.root.attributes("-topmost", True)
        self.root.after(3000, lambda: self.root.attributes("-topmost", False))

    def _update_display(self):
        m, s = divmod(self._time_left, 60)
        self._timer_var.set(f"{m:02d}:{s:02d}")

    def _refresh_mode_bar(self):
        color = MODE_COLOR[self._mode]
        for mode, btn in self._mode_btns.items():
            if mode == self._mode:
                btn.config(bg=color, fg=TEXT)
            else:
                btn.config(bg=CARD, fg=SUBTEXT)

    # ── 任务逻辑 ──────────────────────────────────────────────────────────────

    def _add_task(self):
        name = self._task_entry.get().strip()
        if not name:
            return
        self.tasks.append(Task(name))
        self._task_entry.delete(0, tk.END)
        self._refresh_lb()

    def _toggle_task(self):
        sel = self._lb.curselection()
        if not sel:
            return
        i = sel[0]
        if i < len(self.tasks):
            self.tasks[i].done = not self.tasks[i].done
            self._refresh_lb()
            self._lb.selection_set(i)

    def _delete_task(self):
        sel = self._lb.curselection()
        if not sel:
            return
        i = sel[0]
        if i < len(self.tasks):
            self.tasks.pop(i)
            self._refresh_lb()

    def _refresh_lb(self):
        self._lb.delete(0, tk.END)
        for i, t in enumerate(self.tasks):
            mark = "✓" if t.done else "○"
            pomo = f"  🍅×{t.pomodoros}" if t.pomodoros else ""
            self._lb.insert(tk.END, f"  {mark}  {t.name}{pomo}")
            if t.done:
                self._lb.itemconfig(i, fg="#55556a")

    # ── 系统托盘 ──────────────────────────────────────────────────────────────

    def _build_tray(self):
        try:
            img = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
            d = ImageDraw.Draw(img)
            d.ellipse([4, 4, 60, 60], fill="#e63946")
            d.ellipse([22, 10, 42, 24], fill="#c8e6c9")  # 叶子

            menu = pystray.Menu(
                pystray.MenuItem("显示窗口", self._show_window, default=True),
                pystray.Menu.SEPARATOR,
                pystray.MenuItem("退出", self._quit),
            )
            self._tray = pystray.Icon("pomodoro", img, "番茄时钟", menu)
            threading.Thread(target=self._tray.run, daemon=True).start()
        except Exception as e:
            print(f"[托盘] 初始化失败: {e}")

    def _show_window(self):
        self.root.after(0, self.root.deiconify)
        self.root.after(0, self.root.lift)

    def _on_close(self):
        if HAS_TRAY:
            self.root.withdraw()
        else:
            self._quit()

    def _quit(self):
        if HAS_TRAY:
            try:
                self._tray.stop()
            except Exception:
                pass
        self.root.destroy()


if __name__ == "__main__":
    PomodoroApp()
