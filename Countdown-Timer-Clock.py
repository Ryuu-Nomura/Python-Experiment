#!/usr/bin/env python3
"""A small desktop countdown timer for Python 3 with Tk installed."""

import tkinter as tk
from tkinter import ttk


class TimerApp:
    def __init__(self, root: tk.Tk) -> None:
        self.root = root
        self.root.title("COUNTDOWN")
        self.root.resizable(False, False)

        self.hours = tk.StringVar(value="0")
        self.minutes = tk.StringVar(value="0")
        self.seconds = tk.StringVar(value="0")
        self.remaining = 0
        self.running = False
        self.after_id: str | None = None

        frame = ttk.Frame(root, padding=18)
        frame.grid()

        ttk.Label(frame, text="Countdown", font=("Sans", 16, "bold")).grid(
            row=0, column=0, columnspan=3, pady=(0, 12)
        )

        self.entries: list[ttk.Entry] = []
        for column, (label, variable) in enumerate(
            (("Hours", self.hours), ("Minutes", self.minutes), ("Seconds", self.seconds))
        ):
            ttk.Label(frame, text=label).grid(row=1, column=column, padx=5)
            entry = ttk.Entry(frame, textvariable=variable, width=7, justify="center")
            entry.grid(row=2, column=column, padx=5, pady=(3, 14))
            self.entries.append(entry)

        self.display = ttk.Label(frame, text="00:06:00", font=("Monospace", 28, "bold"))
        self.display.grid(row=3, column=0, columnspan=3, pady=(0, 14))

        self.start_button = ttk.Button(frame, text="Start", command=self.start)
        self.start_button.grid(row=4, column=0, padx=4)
        ttk.Button(frame, text="Reset", command=self.reset).grid(row=4, column=1, padx=4)
        ttk.Button(frame, text="Close", command=root.destroy).grid(row=4, column=2, padx=4)

        for variable in (self.hours, self.minutes, self.seconds):
            variable.trace_add("write", self.preview)
        self.preview()
        self.entries[1].focus_set()
        self.entries[1].selection_range(0, tk.END)

    def read_duration(self) -> int:
        try:
            hours = max(0, int(self.hours.get() or 0))
            minutes = max(0, int(self.minutes.get() or 0))
            seconds = max(0, int(self.seconds.get() or 0))
        except ValueError:
            return 0
        return hours * 3600 + minutes * 60 + seconds

    def format_time(self, total: int) -> str:
        hours, remainder = divmod(total, 3600)
        minutes, seconds = divmod(remainder, 60)
        return f"{hours:02}:{minutes:02}:{seconds:02}"

    def preview(self, *_: object) -> None:
        if not self.running:
            self.display.config(text=self.format_time(self.read_duration()))

    def start(self) -> None:
        if self.running:
            self.pause()
            return
        self.remaining = self.read_duration() if self.remaining <= 0 else self.remaining
        if self.remaining <= 0:
            return
        self.running = True
        self.start_button.config(text="Pause")
        for entry in self.entries:
            entry.config(state="disabled")
        self.tick()

    def pause(self) -> None:
        self.running = False
        self.start_button.config(text="Start")
        if self.after_id:
            self.root.after_cancel(self.after_id)
            self.after_id = None
        for entry in self.entries:
            entry.config(state="normal")

    def tick(self) -> None:
        self.display.config(text=self.format_time(self.remaining))
        if self.remaining <= 0:
            self.finish()
            return
        self.remaining -= 1
        self.after_id = self.root.after(1000, self.tick)

    def finish(self) -> None:
        self.running = False
        self.after_id = None
        self.start_button.config(text="Start")
        for entry in self.entries:
            entry.config(state="normal")
        self.root.bell()
        self.root.title("Timer Finished")
        self.root.after(1200, lambda: self.root.title("Simple Timer"))

    def reset(self) -> None:
        self.pause()
        self.remaining = 0
        self.preview()


if __name__ == "__main__":
    root = tk.Tk()
    TimerApp(root)
    root.mainloop()
