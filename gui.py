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
from tkinter import scrolledtext, font as tkfont, filedialog

# Подгружаем .env до запуска subprocess, чтобы дочерний процесс унаследовал переменные
from dotenv import load_dotenv
import config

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
        self.base_env = os.environ.copy()
        self._proc = None
        self.read_thread = None
        self.log_queue = queue.Queue()

        # Настройки прокси
        self.use_proxy_var = tk.BooleanVar(value=False)
        self.proxy_file_path: str | None = None

        # Домены для почты (через запятую; пусто = все доступные)
        self.domains_frame = tk.Frame(self.root, padx=10, pady=5)
        self.domains_frame.pack(fill=tk.X)
        self.domains_label = tk.Label(
            self.domains_frame,
            text="Домены для почты (через запятую, пусто = все доступные):",
        )
        self.domains_label.pack(side=tk.LEFT)
        self.domains_entry = tk.Entry(self.domains_frame, width=50)
        self.domains_entry.pack(side=tk.LEFT, padx=(10, 0), fill=tk.X, expand=True)

        # Количество одновременных потоков (1–10)
        self.threads_frame = tk.Frame(self.root, padx=10, pady=5)
        self.threads_frame.pack(fill=tk.X)
        self.threads_label = tk.Label(self.threads_frame, text="Количество потоков:")
        self.threads_label.pack(side=tk.LEFT)
        self.threads_var = tk.StringVar(value="1")
        self.threads_spin = tk.Spinbox(
            self.threads_frame,
            from_=config.FB_THREADS_MIN,
            to=config.FB_THREADS_MAX,
            textvariable=self.threads_var,
            width=5,
        )
        self.threads_spin.pack(side=tk.LEFT, padx=(10, 0))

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

        # Блок настроек прокси
        # В некоторых версиях Tkinter нельзя передавать кортеж в pady, используем одно значение
        self.proxy_frame = tk.Frame(self.root, padx=10, pady=5)
        self.proxy_frame.pack(fill=tk.X)

        self.proxy_check = tk.Checkbutton(
            self.proxy_frame,
            text="Использовать прокси (SOCKS5, файл ip:port:login:password)",
            variable=self.use_proxy_var,
            command=self.on_proxy_toggle,
        )
        self.proxy_check.pack(side=tk.LEFT)

        self.proxy_btn = tk.Button(
            self.proxy_frame,
            text="Выбрать файл...",
            command=self.choose_proxy_file,
            state=tk.DISABLED,
        )
        self.proxy_btn.pack(side=tk.LEFT, padx=(10, 0))

        self.proxy_label = tk.Label(self.proxy_frame, text="Файл не выбран", fg="gray")
        self.proxy_label.pack(side=tk.LEFT, padx=(10, 0))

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

        # Готовим окружение для subprocess (прокси, домены, потоки)
        env = self.base_env.copy()
        try:
            n_threads = max(
                config.FB_THREADS_MIN,
                min(config.FB_THREADS_MAX, int(self.threads_var.get().strip() or "1")),
            )
        except (ValueError, TypeError):
            n_threads = 1
        env[config.FB_THREADS_ENV] = str(n_threads)
        if n_threads > 1:
            self.append_log(f"\n[Потоков: {n_threads}]\n")
        domains_val = self.domains_entry.get().strip()
        if domains_val:
            env[config.FB_EMAIL_DOMAINS_ENV] = domains_val
            self.append_log(f"\n[Домены почты: {domains_val[:60]}{'…' if len(domains_val) > 60 else ''}]\n")
        else:
            env.pop(config.FB_EMAIL_DOMAINS_ENV, None)
        if self.use_proxy_var.get():
            if self.proxy_file_path:
                env[config.PROXY_USE_ENV] = "1"
                env[config.PROXY_FILE_ENV] = self.proxy_file_path
                self.append_log(f"\n[Прокси: файл {self.proxy_file_path}]\n")
            else:
                self.append_log("\n[Ошибка: включены прокси, но файл не выбран]\n")
                self.btn_start.config(state=tk.NORMAL)
                self.btn_stop.config(state=tk.DISABLED)
                self.status_label.config(text="Остановлено", fg="gray")
                return
        else:
            env.pop(config.PROXY_USE_ENV, None)
            env.pop(config.PROXY_FILE_ENV, None)

        self.read_thread = threading.Thread(
            target=run_registration_subprocess,
            args=(self.log_queue, self.cwd, env),
            daemon=True,
        )
        self.read_thread.start()

    def on_proxy_toggle(self):
        use = self.use_proxy_var.get()
        if use:
            self.proxy_btn.config(state=tk.NORMAL)
        else:
            self.proxy_btn.config(state=tk.DISABLED)
            self.proxy_label.config(text="Файл не выбран", fg="gray")
            self.proxy_file_path = None

    def choose_proxy_file(self):
        path = filedialog.askopenfilename(
            title="Выберите файл с прокси",
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")],
        )
        if path:
            self.proxy_file_path = path
            short = os.path.basename(path)
            self.proxy_label.config(text=short, fg="black")
        else:
            self.proxy_file_path = None
            self.proxy_label.config(text="Файл не выбран", fg="gray")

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
