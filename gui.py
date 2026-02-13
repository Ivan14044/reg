# -*- coding: utf-8 -*-
"""
Графический интерфейс: кнопки «Запустить» / «Остановить» и вывод логов.
Запуск основного скрипта в subprocess, остановка по кнопке.
"""

import os
import queue
import subprocess
import sys
import threading
import tkinter as tk
from tkinter import scrolledtext, font as tkfont

# Подгружаем .env до запуска subprocess, чтобы дочерний процесс унаследовал переменные
from dotenv import load_dotenv
SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
load_dotenv(os.path.join(SCRIPT_DIR, ".env"))


def run_registration_subprocess(log_queue: queue.Queue, cwd: str, env: dict):
    """Запуск main.py в subprocess; stdout в log_queue; первым в очередь — процесс для остановки."""
    try:
        proc = subprocess.Popen(
            [sys.executable, "main.py"],
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            bufsize=1,
            text=True,
            encoding="utf-8",
            errors="replace",
        )
        log_queue.put(("proc", proc))
        for line in iter(proc.stdout.readline, ""):
            log_queue.put(("out", line))
        proc.wait()
        log_queue.put(("done", proc.returncode))
    except Exception as e:
        log_queue.put(("err", str(e)))


class App:
    def __init__(self):
        self.root = tk.Tk()
        self.root.title("Регистрация Facebook")
        self.root.minsize(500, 400)
        self.root.geometry("700x500")

        self.cwd = SCRIPT_DIR
        self.env = os.environ.copy()
        self._proc = None
        self.read_thread = None
        self.log_queue = queue.Queue()

        # Кнопки
        self.btn_frame = tk.Frame(self.root, padx=10, pady=10)
        self.btn_frame.pack(fill=tk.X)

        self.btn_start = tk.Button(
            self.btn_frame,
            text="Запустить",
            command=self.on_start,
            width=12,
            font=tkfont.Font(size=11),
        )
        self.btn_start.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_stop = tk.Button(
            self.btn_frame,
            text="Остановить",
            command=self.on_stop,
            state=tk.DISABLED,
            width=12,
            font=tkfont.Font(size=11),
        )
        self.btn_stop.pack(side=tk.LEFT)

        self.status_label = tk.Label(self.btn_frame, text="Остановлено", fg="gray")
        self.status_label.pack(side=tk.LEFT, padx=20)

        # Лог
        self.log_label = tk.Label(self.root, text="Лог:", anchor=tk.W)
        self.log_label.pack(fill=tk.X, padx=10, pady=(0, 2))
        self.log_text = scrolledtext.ScrolledText(
            self.root,
            wrap=tk.WORD,
            font=("Consolas", 10),
            state=tk.DISABLED,
            bg="#1e1e1e",
            fg="#d4d4d4",
            insertbackground="white",
        )
        self.log_text.pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)
        self.root.after(100, self.poll_log_queue)

    def on_start(self):
        self.btn_start.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL)
        self.status_label.config(text="Запущено", fg="green")
        self.log_queue = queue.Queue()
        self.read_thread = threading.Thread(
            target=run_registration_subprocess,
            args=(self.log_queue, self.cwd, self.env),
            daemon=True,
        )
        self.read_thread.start()

    def on_stop(self):
        if self._proc is not None:
            try:
                self._proc.terminate()
            except Exception:
                pass
            self._proc = None
        self.btn_stop.config(state=tk.DISABLED)
        self.btn_start.config(state=tk.NORMAL)
        self.status_label.config(text="Остановлено", fg="gray")
        self.append_log("\n[Остановлено пользователем]\n")

    def on_close(self):
        if getattr(self, "_proc", None) is not None:
            try:
                self._proc.terminate()
            except Exception:
                pass
        self.root.destroy()

    def append_log(self, text: str):
        self.log_text.config(state=tk.NORMAL)
        self.log_text.insert(tk.END, text)
        self.log_text.see(tk.END)
        self.log_text.config(state=tk.DISABLED)

    def poll_log_queue(self):
        try:
            while True:
                msg = self.log_queue.get_nowait()
                if msg[0] == "proc":
                    self._proc = msg[1]
                elif msg[0] == "out":
                    self.append_log(msg[1])
                elif msg[0] == "done":
                    self._proc = None
                    self.btn_stop.config(state=tk.DISABLED)
                    self.btn_start.config(state=tk.NORMAL)
                    self.status_label.config(text="Остановлено", fg="gray")
                    self.append_log("\n[Процесс завершён с кодом %s]\n" % msg[1])
                elif msg[0] == "err":
                    self.append_log("\n[Ошибка: %s]\n" % msg[1])
                    self.btn_stop.config(state=tk.DISABLED)
                    self.btn_start.config(state=tk.NORMAL)
                    self.status_label.config(text="Ошибка", fg="red")
        except queue.Empty:
            pass
        self.root.after(100, self.poll_log_queue)

    def run(self):
        self.root.mainloop()


if __name__ == "__main__":
    App().run()
