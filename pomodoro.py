"""
Pomodoro Timer — a clean desktop productivity timer.
Zero dependencies beyond the Python standard library.
"""

import tkinter as tk
from tkinter import ttk
import winsound
from enum import Enum, auto


class State(Enum):
    IDLE = auto()
    RUNNING = auto()
    PAUSED = auto()


class Mode(Enum):
    WORK = auto()
    SHORT_BREAK = auto()
    LONG_BREAK = auto()


# ── colour & style constants ────────────────────────────────────────────────
WORK_COLOUR = "#E34F33"       # tomato
BREAK_COLOUR = "#4CAF50"      # green
BG_COLOUR = "#1E1E1E"
FG_COLOUR = "#E0E0E0"
BTN_BG = "#2D2D2D"
BTN_FG = "#E0E0E0"
ENTRY_BG = "#2D2D2D"
PROGRESS_TROUGH = "#2D2D2D"
FONT_LARGE = ("Segoe UI", 56, "bold")
FONT_MEDIUM = ("Segoe UI", 12)
FONT_SMALL = ("Segoe UI", 10)


class PomodoroApp(tk.Tk):
    def __init__(self):
        super().__init__()

        # ── timer state ─────────────────────────────────────────────────────
        self._state = State.IDLE
        self._mode = Mode.WORK
        self._remaining_sec = 0
        self._total_sec = 0
        self._session_count = 0            # completed work sessions
        self._after_id: str | None = None  # tk after callback id
        self._always_on_top = tk.BooleanVar(value=False)

        # ── configurable durations (seconds) ────────────────────────────────
        self._work_sec = 25 * 60
        self._short_break_sec = 5 * 60
        self._long_break_sec = 15 * 60

        # ── build UI ────────────────────────────────────────────────────────
        self.title("番茄闹钟")
        self.geometry("380x480")
        self.resizable(False, False)
        self.configure(bg=BG_COLOUR)

        self._build_ui()

        # apply initial mode state
        self._switch_mode(Mode.WORK, reset_timer=True)

        # subtle highlight when the window is "flashed" for notifications
        self._flash_jobs: list[str] = []

    # ── UI construction ─────────────────────────────────────────────────────

    def _build_ui(self):
        # title / mode label
        self._mode_label = tk.Label(
            self, text="", font=("Segoe UI", 14, "bold"),
            fg=WORK_COLOUR, bg=BG_COLOUR,
        )
        self._mode_label.pack(pady=(20, 0))

        # countdown
        self._timer_label = tk.Label(
            self, text="25:00", font=FONT_LARGE,
            fg=FG_COLOUR, bg=BG_COLOUR,
        )
        self._timer_label.pack(pady=(8, 4))

        # progress bar
        style = ttk.Style(self)
        style.theme_use("clam")
        style.configure(
            "Pomodoro.Horizontal.TProgressbar",
            troughcolor=PROGRESS_TROUGH,
            background=WORK_COLOUR,
            borderwidth=0,
            lightcolor=WORK_COLOUR,
            darkcolor=WORK_COLOUR,
        )
        self._progress = ttk.Progressbar(
            self, style="Pomodoro.Horizontal.TProgressbar",
            length=300, mode="determinate", maximum=1000,
        )
        self._progress.pack(pady=(0, 12))

        # session counter
        self._counter_label = tk.Label(
            self, text="已完成: 0 个番茄", font=FONT_SMALL,
            fg="#888", bg=BG_COLOUR,
        )
        self._counter_label.pack(pady=(0, 12))

        # control buttons
        btn_frame = tk.Frame(self, bg=BG_COLOUR)
        btn_frame.pack(pady=(0, 10))

        self._start_btn = tk.Button(
            btn_frame, text="开始", font=FONT_MEDIUM,
            width=8, bg=BTN_BG, fg=BTN_FG, relief="flat",
            activebackground="#3D3D3D", activeforeground=BTN_FG,
            command=self._on_start,
        )
        self._start_btn.pack(side=tk.LEFT, padx=4)

        self._pause_btn = tk.Button(
            btn_frame, text="暂停", font=FONT_MEDIUM,
            width=8, bg=BTN_BG, fg=BTN_FG, relief="flat",
            activebackground="#3D3D3D", activeforeground=BTN_FG,
            command=self._on_pause, state=tk.DISABLED,
        )
        self._pause_btn.pack(side=tk.LEFT, padx=4)

        self._reset_btn = tk.Button(
            btn_frame, text="重置", font=FONT_MEDIUM,
            width=8, bg=BTN_BG, fg=BTN_FG, relief="flat",
            activebackground="#3D3D3D", activeforeground=BTN_FG,
            command=self._on_reset,
        )
        self._reset_btn.pack(side=tk.LEFT, padx=4)

        # ── settings section ────────────────────────────────────────────────
        sep = ttk.Separator(self, orient="horizontal")
        sep.pack(fill="x", padx=30, pady=(16, 12))

        settings_frame = tk.Frame(self, bg=BG_COLOUR)
        settings_frame.pack()

        # work duration
        tk.Label(
            settings_frame, text="工作时间 (分钟)", font=FONT_SMALL,
            fg=FG_COLOUR, bg=BG_COLOUR,
        ).grid(row=0, column=0, sticky="w", padx=(0, 8), pady=4)

        self._work_var = tk.IntVar(value=25)
        work_spin = tk.Spinbox(
            settings_frame, from_=1, to=120, textvariable=self._work_var,
            width=5, font=FONT_SMALL, bg=ENTRY_BG, fg=BTN_FG,
            buttonbackground=BTN_BG, relief="flat",
            command=self._on_settings_changed,
        )
        work_spin.grid(row=0, column=1, sticky="e", pady=4)

        # short break duration
        tk.Label(
            settings_frame, text="短休息 (分钟)", font=FONT_SMALL,
            fg=FG_COLOUR, bg=BG_COLOUR,
        ).grid(row=1, column=0, sticky="w", padx=(0, 8), pady=4)

        self._break_var = tk.IntVar(value=5)
        break_spin = tk.Spinbox(
            settings_frame, from_=1, to=60, textvariable=self._break_var,
            width=5, font=FONT_SMALL, bg=ENTRY_BG, fg=BTN_FG,
            buttonbackground=BTN_BG, relief="flat",
            command=self._on_settings_changed,
        )
        break_spin.grid(row=1, column=1, sticky="e", pady=4)

        # long break duration
        tk.Label(
            settings_frame, text="长休息 (分钟)", font=FONT_SMALL,
            fg=FG_COLOUR, bg=BG_COLOUR,
        ).grid(row=2, column=0, sticky="w", padx=(0, 8), pady=4)

        self._long_break_var = tk.IntVar(value=15)
        long_spin = tk.Spinbox(
            settings_frame, from_=1, to=60, textvariable=self._long_break_var,
            width=5, font=FONT_SMALL, bg=ENTRY_BG, fg=BTN_FG,
            buttonbackground=BTN_BG, relief="flat",
            command=self._on_settings_changed,
        )
        long_spin.grid(row=2, column=1, sticky="e", pady=4)

        # always-on-top toggle
        top_frame = tk.Frame(self, bg=BG_COLOUR)
        top_frame.pack(pady=(12, 0))

        self._top_check = tk.Checkbutton(
            top_frame, text="窗口置顶", variable=self._always_on_top,
            font=FONT_SMALL, fg=FG_COLOUR, bg=BG_COLOUR,
            selectcolor=BTN_BG, activebackground=BG_COLOUR,
            activeforeground=FG_COLOUR,
            command=self._on_top_toggle,
        )
        self._top_check.pack()

    # ── mode switching ──────────────────────────────────────────────────────

    def _switch_mode(self, mode: Mode, *, reset_timer: bool):
        self._mode = mode
        if mode == Mode.WORK:
            self._total_sec = self._work_sec
            colour = WORK_COLOUR
            self._mode_label.config(text="🍅 工作中", fg=colour)
            self.title("番茄闹钟 — 工作中")
        elif mode == Mode.SHORT_BREAK:
            self._total_sec = self._short_break_sec
            colour = BREAK_COLOUR
            self._mode_label.config(text="☕ 短休息", fg=colour)
            self.title("番茄闹钟 — 短休息")
        else:
            self._total_sec = self._long_break_sec
            colour = BREAK_COLOUR
            self._mode_label.config(text="☕ 长休息", fg=colour)
            self.title("番茄闹钟 — 长休息")

        if reset_timer:
            self._remaining_sec = self._total_sec

        self._progress["maximum"] = self._total_sec
        self._progress["value"] = 0

        # update progress bar colour
        style = ttk.Style(self)
        style.configure(
            "Pomodoro.Horizontal.TProgressbar",
            background=colour, lightcolor=colour, darkcolor=colour,
        )

        self._update_display()

    # ── display helpers ─────────────────────────────────────────────────────

    def _update_display(self):
        """Refresh the countdown label and progress bar."""
        m, s = divmod(self._remaining_sec, 60)
        self._timer_label.config(text=f"{m:02d}:{s:02d}")

        elapsed = self._total_sec - self._remaining_sec
        self._progress["value"] = elapsed

    def _set_controls(self, *, start_text: str, start_state: str,
                      pause_text: str, pause_state: str):
        self._start_btn.config(text=start_text, state=start_state)
        self._pause_btn.config(text=pause_text, state=pause_state)

    # ── timer loop (tk after, no threading) ─────────────────────────────────

    def _tick(self):
        """Called every 200 ms while running."""
        if self._state != State.RUNNING:
            return

        self._remaining_sec = max(0, self._remaining_sec - 1)
        self._update_display()

        if self._remaining_sec <= 0:
            self._on_complete()
        else:
            self._after_id = self.after(1000, self._tick)

    def _start_timer(self):
        self._after_id = self.after(1000, self._tick)

    def _stop_timer(self):
        if self._after_id is not None:
            self.after_cancel(self._after_id)
            self._after_id = None

    # ── button handlers ─────────────────────────────────────────────────────

    def _on_start(self):
        if self._state == State.IDLE:
            self._state = State.RUNNING
            self._set_controls(
                start_text="开始", start_state=tk.DISABLED,
                pause_text="暂停", pause_state=tk.NORMAL,
            )
            self._start_timer()
        elif self._state == State.PAUSED:
            # resume
            self._state = State.RUNNING
            self._set_controls(
                start_text="开始", start_state=tk.DISABLED,
                pause_text="暂停", pause_state=tk.NORMAL,
            )
            self._start_timer()

    def _on_pause(self):
        if self._state != State.RUNNING:
            return
        self._state = State.PAUSED
        self._stop_timer()
        self._set_controls(
            start_text="继续", start_state=tk.NORMAL,
            pause_text="暂停", pause_state=tk.DISABLED,
        )

    def _on_reset(self):
        self._state = State.IDLE
        self._stop_timer()
        self._switch_mode(self._mode, reset_timer=True)
        self._set_controls(
            start_text="开始", start_state=tk.NORMAL,
            pause_text="暂停", pause_state=tk.DISABLED,
        )

    def _on_complete(self):
        """Called when the countdown reaches zero."""
        self._state = State.IDLE
        self._stop_timer()
        self._flash_window()
        self._play_sound()

        if self._mode == Mode.WORK:
            self._session_count += 1
            self._counter_label.config(
                text=f"已完成: {self._session_count} 个番茄",
            )
            # long break every 4 sessions
            if self._session_count % 4 == 0:
                self._switch_mode(Mode.LONG_BREAK, reset_timer=True)
            else:
                self._switch_mode(Mode.SHORT_BREAK, reset_timer=True)
            # auto-start break after a short delay so the user sees the alert
            self.after(800, self._auto_start_if_idle)
        else:
            self._switch_mode(Mode.WORK, reset_timer=True)
            self.after(800, self._auto_start_if_idle)

        self._set_controls(
            start_text="开始", start_state=tk.NORMAL,
            pause_text="暂停", pause_state=tk.DISABLED,
        )

    def _auto_start_if_idle(self):
        """Auto-start the next phase if the user hasn't intervened."""
        if self._state == State.IDLE:
            self._on_start()

    # ── notifications ───────────────────────────────────────────────────────

    def _play_sound(self):
        for _ in range(3):
            winsound.Beep(880, 150)
            winsound.Beep(1100, 200)

    def _flash_window(self):
        """Briefly flash the taskbar icon to get the user's attention."""
        self.attributes("-topmost", True)
        self.after(150, self._unflash)

    def _unflash(self):
        if not self._always_on_top.get():
            self.attributes("-topmost", False)

    # ── settings handlers ───────────────────────────────────────────────────

    def _on_settings_changed(self):
        self._work_sec = self._work_var.get() * 60
        self._short_break_sec = self._break_var.get() * 60
        self._long_break_sec = self._long_break_var.get() * 60
        if self._state == State.IDLE:
            self._switch_mode(self._mode, reset_timer=True)

    def _on_top_toggle(self):
        self.attributes("-topmost", self._always_on_top.get())


# ── entry point ─────────────────────────────────────────────────────────────

if __name__ == "__main__":
    app = PomodoroApp()
    app.mainloop()
