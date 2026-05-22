"""ytviews system tray — chạy nền 24/7, double-click để mở dashboard."""
from __future__ import annotations

import subprocess
import sys
import threading
import webbrowser
from pathlib import Path

import pystray
from PIL import Image, ImageDraw

BASE_DIR = Path(__file__).resolve().parent
HOST = '127.0.0.1'
PORT = 8015
DASHBOARD_URL = f'http://{HOST}:{PORT}/dashboard'

_proc: subprocess.Popen | None = None
_lock = threading.Lock()


# ── icon ──────────────────────────────────────────────────────────────────────

def _make_icon(running: bool) -> Image.Image:
    sz = 64
    img = Image.new('RGBA', (sz, sz), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    bg = '#2563eb' if running else '#475569'
    d.rounded_rectangle([2, 2, sz - 2, sz - 2], radius=14, fill=bg)
    # play triangle
    d.polygon([(20, 18), (20, 46), (46, 32)], fill='white')
    # status dot
    dot = '#22c55e' if running else '#94a3b8'
    d.ellipse([43, 43, 59, 59], fill=dot, outline='white', width=2)
    return img


# ── server lifecycle ──────────────────────────────────────────────────────────

def _is_alive() -> bool:
    with _lock:
        return _proc is not None and _proc.poll() is None


def _start_server() -> None:
    global _proc
    with _lock:
        if _proc is not None and _proc.poll() is None:
            return
        _proc = subprocess.Popen(
            [sys.executable, '-m', 'uvicorn', 'app.main:app',
             '--host', HOST, '--port', str(PORT)],
            cwd=str(BASE_DIR),
            creationflags=subprocess.CREATE_NO_WINDOW,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )


def _stop_server() -> None:
    global _proc
    with _lock:
        if _proc is None:
            return
        _proc.terminate()
        try:
            _proc.wait(timeout=6)
        except subprocess.TimeoutExpired:
            _proc.kill()
        _proc = None


# ── tray menu actions ─────────────────────────────────────────────────────────

def _sync_icon(icon: pystray.Icon) -> None:
    running = _is_alive()
    icon.icon = _make_icon(running)
    icon.title = f'ytviews  {"🟢 Đang chạy" if running else "⚫ Đã dừng"}  (:{PORT})'


def _action_start(icon: pystray.Icon, _item) -> None:
    _start_server()
    _sync_icon(icon)


def _action_stop(icon: pystray.Icon, _item) -> None:
    _stop_server()
    _sync_icon(icon)


def _action_open(_icon, _item) -> None:
    webbrowser.open(DASHBOARD_URL)


def _action_exit(icon: pystray.Icon, _item) -> None:
    _stop_server()
    icon.stop()


# ── entry point ───────────────────────────────────────────────────────────────

def main() -> None:
    _start_server()

    menu = pystray.Menu(
        pystray.MenuItem('Mở Dashboard', _action_open, default=True),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Khởi động server', _action_start),
        pystray.MenuItem('Dừng server', _action_stop),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem('Thoát', _action_exit),
    )

    icon = pystray.Icon(
        name='ytviews',
        icon=_make_icon(True),
        title=f'ytviews  🟢 Đang chạy  (:{PORT})',
        menu=menu,
    )
    icon.run()


if __name__ == '__main__':
    main()
