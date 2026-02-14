# -*- coding: utf-8 -*-
"""
Графический интерфейс: кнопки «Запустить» / «Остановить» и вывод логов.
Запуск основного скрипта в subprocess, остановка по кнопке.
"""

import json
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

# Файл для сохранения настроек GUI при закрытии (восстановление при следующем запуске)
GUI_SETTINGS_FILE = os.path.join(SCRIPT_DIR, "gui_settings.json")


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
        self.root.minsize(500, 480)
        self.root.geometry("700x580")

        self.cwd = SCRIPT_DIR
        self.base_env = os.environ.copy()
        self._proc = None
        self.read_thread = None
        self.log_queue = queue.Queue()

        # Настройки прокси
        self.use_proxy_var = tk.BooleanVar(value=False)
        self.proxy_file_path: str | None = None

        # Режим регистрации: по почте / по номеру
        self.reg_mode_var = tk.StringVar(value="email")
        self.mode_frame = tk.Frame(self.root, padx=10, pady=5)
        self.mode_frame.pack(fill=tk.X)
        tk.Label(self.mode_frame, text="Регистрация:").pack(side=tk.LEFT)
        tk.Radiobutton(
            self.mode_frame,
            text="По почте (AnyMessage)",
            variable=self.reg_mode_var,
            value="email",
            command=self.on_reg_mode_change,
        ).pack(side=tk.LEFT, padx=(10, 5))
        tk.Radiobutton(
            self.mode_frame,
            text="По номеру (Grizzly SMS)",
            variable=self.reg_mode_var,
            value="phone",
            command=self.on_reg_mode_change,
        ).pack(side=tk.LEFT, padx=(0, 5))

        # Домены для почты (видимы при режиме email)
        self.domains_frame = tk.Frame(self.root, padx=10, pady=5)
        self.domains_frame.pack(fill=tk.X)
        self.domains_label = tk.Label(
            self.domains_frame,
            text="Домены для почты (через запятую, пусто = все доступные):",
        )
        self.domains_label.pack(side=tk.LEFT)
        self.domains_entry = tk.Entry(self.domains_frame, width=50)
        self.domains_entry.pack(side=tk.LEFT, padx=(10, 0), fill=tk.X, expand=True)

        # Блок для режима «по номеру»: страна и макс. цена (видимы при режиме phone)
        self.phone_frame = tk.Frame(self.root, padx=10, pady=5)
        self.phone_frame.pack(fill=tk.X)
        tk.Label(self.phone_frame, text="Страна (код или any):").pack(side=tk.LEFT)
        self.phone_country_var = tk.StringVar(value="any")
        self.phone_country_entry = tk.Entry(self.phone_frame, textvariable=self.phone_country_var, width=12)
        self.phone_country_entry.pack(side=tk.LEFT, padx=(10, 15))
        tk.Label(self.phone_frame, text="Макс. цена:").pack(side=tk.LEFT, padx=(0, 5))
        self.phone_max_price_var = tk.StringVar(value="")
        self.phone_max_price_entry = tk.Entry(self.phone_frame, textvariable=self.phone_max_price_var, width=8)
        self.phone_max_price_entry.pack(side=tk.LEFT, padx=(0, 0))
        self.phone_frame.pack_forget()  # по умолчанию скрыт (режим email)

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
        self.stats_success_label = tk.Label(self.btn_frame, text="Успешно: 0", fg="green")
        self.stats_success_label.pack(side=tk.LEFT, padx=(10, 0))
        self.stats_fail_label = tk.Label(self.btn_frame, text="Неуспешно: 0", fg="gray")
        self.stats_fail_label.pack(side=tk.LEFT, padx=(5, 0))
        self.stats_code_not_received_label = tk.Label(self.btn_frame, text="Код не пришёл: 0", fg="orange")
        self.stats_code_not_received_label.pack(side=tk.LEFT, padx=(5, 0))
        self.stats_number_linked_label = tk.Label(self.btn_frame, text="Номер занят: 0", fg="orange")
        self.stats_number_linked_label.pack(side=tk.LEFT, padx=(5, 0))

        # Блок настроек прокси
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

        # Восстановление сохранённых настроек (после создания всех виджетов)
        self._load_gui_settings()

        # Периодическое автосохранение (на случай остановки без закрытия окна)
        self._schedule_autosave()

    def _schedule_autosave(self):
        """Запланировать следующее автосохранение настроек через N сек."""
        try:
            interval_ms = config.GUI_SETTINGS_AUTOSAVE_INTERVAL_SEC * 1000
            self.root.after(interval_ms, self._autosave_tick)
        except Exception:
            pass

    def _autosave_tick(self):
        """Вызвать сохранение и снова запланировать автосохранение (если окно живо)."""
        try:
            if self.root.winfo_exists():
                self._save_gui_settings()
                self._schedule_autosave()
        except Exception:
            pass

    def _load_gui_settings(self):
        """Загрузить настройки из gui_settings.json и применить к виджетам."""
        if not os.path.isfile(GUI_SETTINGS_FILE):
            return
        try:
            with open(GUI_SETTINGS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
        except (json.JSONDecodeError, OSError) as e:
            import sys
            print("[GUI] Не удалось загрузить настройки из %s: %s" % (GUI_SETTINGS_FILE, e), file=sys.stderr)
            return
        if not isinstance(data, dict):
            return
        # Режим регистрации
        reg_mode = data.get("reg_mode")
        if reg_mode in ("email", "phone"):
            self.reg_mode_var.set(reg_mode)
            self.on_reg_mode_change()
        # Домены для почты
        if "domains" in data and data["domains"] is not None:
            self.domains_entry.delete(0, tk.END)
            self.domains_entry.insert(0, data["domains"])
        # Страна и макс. цена (режим phone)
        if "phone_country" in data and data["phone_country"] is not None:
            self.phone_country_var.set(data["phone_country"])
        if "phone_max_price" in data and data["phone_max_price"] is not None:
            self.phone_max_price_var.set(data["phone_max_price"])
        # Количество потоков (с проверкой диапазона)
        threads_val = data.get("threads")
        if threads_val is not None:
            try:
                n = int(threads_val)
                if config.FB_THREADS_MIN <= n <= config.FB_THREADS_MAX:
                    self.threads_var.set(str(n))
            except (ValueError, TypeError):
                pass
        # Прокси
        use_proxy = data.get("use_proxy", False)
        self.use_proxy_var.set(bool(use_proxy))
        proxy_path = data.get("proxy_file_path") or ""
        if proxy_path and isinstance(proxy_path, str):
            self.proxy_file_path = proxy_path
            short = os.path.basename(proxy_path)
            self.proxy_label.config(text=short, fg="black")
        if use_proxy:
            self.proxy_btn.config(state=tk.NORMAL)
        else:
            self.proxy_btn.config(state=tk.DISABLED)
        # Размер/позиция окна (опционально)
        geometry = data.get("geometry")
        if geometry and isinstance(geometry, str):
            try:
                self.root.geometry(geometry)
            except Exception:
                pass

    def _save_gui_settings(self):
        """Сохранить текущие настройки в gui_settings.json."""
        data = {
            "reg_mode": self.reg_mode_var.get().strip().lower() or "email",
            "domains": self.domains_entry.get().strip(),
            "phone_country": self.phone_country_var.get().strip() or "any",
            "phone_max_price": self.phone_max_price_var.get().strip(),
            "threads": self.threads_var.get().strip() or "1",
            "use_proxy": self.use_proxy_var.get(),
            "proxy_file_path": self.proxy_file_path or "",
            "geometry": self.root.geometry(),
        }
        try:
            with open(GUI_SETTINGS_FILE, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=2)
        except OSError as e:
            import sys
            print("[GUI] Не удалось сохранить настройки в %s: %s" % (GUI_SETTINGS_FILE, e), file=sys.stderr)

    def on_reg_mode_change(self):
        """Показать блок доменов (email) или блок страна/макс.цена (phone)."""
        if self.reg_mode_var.get() == "phone":
            self.domains_frame.pack_forget()
            self.phone_frame.pack(fill=tk.X)
        else:
            self.phone_frame.pack_forget()
            self.domains_frame.pack(fill=tk.X)

    def on_start(self):
        self.btn_start.config(state=tk.DISABLED)
        self.btn_stop.config(state=tk.NORMAL)
        self.status_label.config(text="Запущено", fg="green")
        self.stats_success_label.config(text="Успешно: 0")
        self.stats_fail_label.config(text="Неуспешно: 0")
        self.stats_code_not_received_label.config(text="Код не пришёл: 0")
        self.stats_number_linked_label.config(text="Номер занят: 0")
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
        reg_mode = self.reg_mode_var.get().strip().lower() or "email"
        env[config.FB_REG_MODE_ENV] = reg_mode
        if reg_mode == "phone":
            env.pop(config.FB_EMAIL_DOMAINS_ENV, None)
            country = self.phone_country_var.get().strip() or "any"
            max_price = self.phone_max_price_var.get().strip()
            env[config.FB_PHONE_COUNTRY_ENV] = country
            env[config.FB_PHONE_MAX_PRICE_ENV] = max_price
            self.append_log(f"\n[Режим: по номеру, страна=%s, макс.цена=%s]\n" % (country, max_price or "—"))
            if not env.get(config.GRIZZLY_API_KEY_ENV):
                self.append_log("\n[Ошибка: для режима «по номеру» задайте %s в .env]\n" % config.GRIZZLY_API_KEY_ENV)
                self.btn_start.config(state=tk.NORMAL)
                self.btn_stop.config(state=tk.DISABLED)
                self.status_label.config(text="Остановлено", fg="gray")
                return
        else:
            domains_val = self.domains_entry.get().strip()
            if domains_val:
                env[config.FB_EMAIL_DOMAINS_ENV] = domains_val
                self.append_log(f"\n[Домены почты: {domains_val[:60]}{'…' if len(domains_val) > 60 else ''}]\n")
            else:
                env.pop(config.FB_EMAIL_DOMAINS_ENV, None)
            env.pop(config.FB_PHONE_COUNTRY_ENV, None)
            env.pop(config.FB_PHONE_MAX_PRICE_ENV, None)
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
        self._save_gui_settings()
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
                    line = msg[1]
                    # Строка [FB_STATS] success fail code_not_received number_linked — обновляем счётчики, в лог не пишем
                    if config.FB_STATS_PREFIX and line.strip().startswith(config.FB_STATS_PREFIX):
                        try:
                            parts = line.strip().split()
                            if len(parts) >= 3:
                                success = int(parts[1])
                                fail = int(parts[2])
                                self.stats_success_label.config(text=f"Успешно: {success}")
                                self.stats_fail_label.config(text=f"Неуспешно: {fail}")
                            if len(parts) >= 4:
                                code_not_received = int(parts[3])
                                self.stats_code_not_received_label.config(text=f"Код не пришёл: {code_not_received}")
                            if len(parts) >= 5:
                                number_linked = int(parts[4])
                                self.stats_number_linked_label.config(text=f"Номер занят: {number_linked}")
                        except (ValueError, IndexError):
                            pass
                    else:
                        self.append_log(line)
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
