# -*- coding: utf-8 -*-
"""
Локальный прокси-мост для SOCKS5-прокси с авторизацией.

Chrome не передаёт логин/пароль в --proxy-server. Мост слушает на 127.0.0.1
без авторизации и проксирует трафик на upstream SOCKS5 с user/password.

Формат proxy dict: host, port, user, password (все строки).
Запуск pproxy в отдельном потоке с asyncio.run() (совместимость с Python 3.14).
"""

import socket
import threading
import time
from typing import Callable
from urllib.parse import quote


def start_bridge(proxy: dict) -> tuple[int, Callable[[], None]]:
    """Запустить локальный SOCKS5-мост на 127.0.0.1, проксирующий на proxy с авторизацией.

    proxy — dict с ключами host, port, user, password.
    Возвращает (local_port, stop_callback). stop_callback нужно вызвать после driver.quit().
    """
    host = proxy.get("host", "").strip()
    port = proxy.get("port", "").strip()
    user = (proxy.get("user") or "").strip()
    password = (proxy.get("password") or "").strip()
    if not all((host, port, user, password)):
        raise ValueError("proxy_bridge: для моста нужны host, port, user, password")

    # Свободный порт на localhost
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        local_port = s.getsockname()[1]

    # pproxy: авторизация upstream задаётся суффиксом #user:password
    user_enc = quote(user, safe="")
    password_enc = quote(password, safe="")
    upstream_uri = f"socks5://{host}:{port}#{user_enc}:{password_enc}"
    listen_uri = f"socks5://127.0.0.1:{local_port}"

    loop_ref: list = []
    stop_evt_ref: list = []
    bridge_thread = threading.Thread(
        target=_run_bridge,
        args=(listen_uri, upstream_uri, loop_ref, stop_evt_ref),
        daemon=True,
    )
    bridge_thread.start()

    # Даём мосту время забиндиться до того, как Chrome начнёт подключаться
    time.sleep(1)
    if not loop_ref:
        raise RuntimeError("proxy_bridge: мост не запустился (проверьте установку pproxy)")

    def stop_callback() -> None:
        try:
            if loop_ref and stop_evt_ref and stop_evt_ref[0] is not None and loop_ref[0] is not None:
                loop_ref[0].call_soon_threadsafe(stop_evt_ref[0].set)
            if bridge_thread.is_alive():
                bridge_thread.join(timeout=5)
        except Exception:
            pass

    return (local_port, stop_callback)


def _run_bridge(
    listen_uri: str,
    upstream_uri: str,
    loop_ref: list,
    stop_evt_ref: list,
) -> None:
    """Точка входа потока: asyncio.run() с мостом pproxy."""
    import asyncio

    import pproxy

    async def main() -> None:
        loop = asyncio.get_running_loop()
        loop_ref.append(loop)
        stop_evt = asyncio.Event()
        stop_evt_ref.append(stop_evt)

        listen_option = pproxy.Server(listen_uri)
        remote = pproxy.Connection(upstream_uri)
        args = dict(rserver=[remote])

        server = await listen_option.start_server(args)
        await stop_evt.wait()
        server.close()
        await server.wait_closed()

    asyncio.run(main())
