"""ytviews Desktop App — cửa sổ điều khiển server, thu nhỏ về tray."""
from __future__ import annotations

import logging
import queue
import sys
import threading
import webbrowser
import winreg
from pathlib import Path

import pystray
import uvicorn
from PIL import Image, ImageDraw, ImageTk
import tkinter as tk

# ── paths ─────────────────────────────────────────────────────────────────────
if getattr(sys, 'frozen', False):
    BASE_DIR = Path(sys.executable).parent
else:
    BASE_DIR = Path(__file__).resolve().parent.parent

HOST = '127.0.0.1'
PORT = 8015
DASHBOARD_URL = f'http://{HOST}:{PORT}/dashboard'
STARTUP_NAME = 'ytviews'
STARTUP_KEY = r'SOFTWARE\Microsoft\Windows\CurrentVersion\Run'

# ── palette ───────────────────────────────────────────────────────────────────
BG    = '#0f172a'
BG2   = '#1e293b'
BG3   = '#334155'
FG    = '#f1f5f9'
FG2   = '#94a3b8'
GREEN = '#22c55e'
RED   = '#ef4444'
BLUE  = '#3b82f6'
AMBER = '#f59e0b'


def _make_icon(running: bool, size: int = 64) -> Image.Image:
    img = Image.new('RGBA', (size, size), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([2, 2, size - 2, size - 2], radius=size // 5,
                         fill='#2563eb' if running else '#475569')
    m = size // 3
    d.polygon([(m, m - 2), (m, size - m + 2), (size - m + 2, size // 2)], fill='white')
    r = size // 8
    cx, cy = size - r - 3, size - r - 3
    dot = '#22c55e' if running else '#64748b'
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=dot, outline='white', width=max(1, size // 32))
    return img


# ── log handler ───────────────────────────────────────────────────────────────

class _QueueHandler(logging.Handler):
    """Push uvicorn / app log records into a Queue for the GUI to display."""

    def __init__(self, q: queue.Queue[str]) -> None:
        super().__init__()
        self._q = q
        self.setFormatter(logging.Formatter('%(levelname)-5s  %(message)s'))

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self._q.put_nowait(self.format(record))
        except Exception:
            pass


# ── App ───────────────────────────────────────────────────────────────────────

class App:
    def __init__(self):
        self._server: uvicorn.Server | None = None
        self._server_thread: threading.Thread | None = None
        self._lock = threading.Lock()
        self._log_q: queue.Queue[str] = queue.Queue()
        self._tray: pystray.Icon | None = None
        self._alive = True
        self._build_window()
        self._wire_log_handler()
        self._start_server()
        self._root.after(400, self._poll_logs)
        self._root.after(2500, self._poll_status)

    # ── UI ────────────────────────────────────────────────────────────────────

    def _build_window(self):
        r = tk.Tk()
        r.title('ytviews')
        r.geometry('520x540')
        r.resizable(False, False)
        r.configure(bg=BG)
        r.protocol('WM_DELETE_WINDOW', self._on_close)
        self._root = r

        try:
            ico_path = BASE_DIR / 'ytviews.ico'
            if ico_path.exists():
                r.iconbitmap(str(ico_path))
            else:
                _ico = ImageTk.PhotoImage(_make_icon(True, 32))
                r.iconphoto(True, _ico)
                r._icon_ref = _ico
        except Exception:
            pass

        # header
        hdr = tk.Frame(r, bg='#172554', padx=20, pady=14)
        hdr.pack(fill='x')
        tk.Label(hdr, text='▶  ytviews', bg='#172554', fg=FG,
                 font=('Segoe UI', 17, 'bold')).pack(side='left')
        tk.Label(hdr, text='Bảng điều khiển chăm kênh', bg='#172554', fg=FG2,
                 font=('Segoe UI', 10)).pack(side='left', padx=14, pady=(5, 0))

        # status card
        card = tk.Frame(r, bg=BG2, padx=18, pady=14)
        card.pack(fill='x', padx=16, pady=(14, 0))

        row = tk.Frame(card, bg=BG2)
        row.pack(fill='x')
        tk.Label(row, text='Trạng thái', bg=BG2, fg=FG2,
                 font=('Segoe UI', 10)).pack(side='left')
        self._dot = tk.Label(row, text='●', bg=BG2, fg=AMBER, font=('Segoe UI', 15))
        self._dot.pack(side='left', padx=(10, 4))
        self._status_lbl = tk.Label(row, text='Đang khởi động…', bg=BG2, fg=AMBER,
                                    font=('Segoe UI', 10, 'bold'))
        self._status_lbl.pack(side='left')

        row2 = tk.Frame(card, bg=BG2)
        row2.pack(fill='x', pady=(8, 0))
        tk.Label(row2, text='Dashboard', bg=BG2, fg=FG2,
                 font=('Segoe UI', 10)).pack(side='left')
        lnk = tk.Label(row2, text=DASHBOARD_URL, bg=BG2, fg=BLUE,
                        font=('Segoe UI', 10, 'underline'), cursor='hand2')
        lnk.pack(side='left', padx=(10, 0))
        lnk.bind('<Button-1>', lambda _: self._open_dashboard())

        # buttons
        btns = tk.Frame(r, bg=BG)
        btns.pack(fill='x', padx=16, pady=12)

        self._btn_toggle = tk.Button(
            btns, text='Dừng server', width=18, pady=9,
            bg=RED, fg='white', font=('Segoe UI', 10, 'bold'),
            relief='flat', cursor='hand2', bd=0,
            activebackground='#b91c1c', activeforeground='white',
            command=self._toggle_server,
        )
        self._btn_toggle.pack(side='left', padx=(0, 8))

        tk.Button(
            btns, text='Mở Dashboard', width=16, pady=9,
            bg=BLUE, fg='white', font=('Segoe UI', 10, 'bold'),
            relief='flat', cursor='hand2', bd=0,
            activebackground='#1d4ed8', activeforeground='white',
            command=self._open_dashboard,
        ).pack(side='left', padx=(0, 8))

        tk.Button(
            btns, text='Thu nhỏ', width=10, pady=9,
            bg=BG3, fg=FG, font=('Segoe UI', 10),
            relief='flat', cursor='hand2', bd=0,
            activebackground='#475569', activeforeground=FG,
            command=self._minimize_to_tray,
        ).pack(side='left')

        # log
        tk.Label(r, text='Log server', bg=BG, fg=FG2,
                 font=('Segoe UI', 9), anchor='w').pack(fill='x', padx=16, pady=(4, 2))

        log_wrap = tk.Frame(r, bg=BG)
        log_wrap.pack(fill='both', expand=True, padx=16)

        self._log_box = tk.Text(
            log_wrap, bg='#020817', fg='#86efac',
            font=('Consolas', 9), relief='flat', state='disabled',
            wrap='word', padx=10, pady=8, insertbackground=FG,
        )
        sb = tk.Scrollbar(log_wrap, command=self._log_box.yview,
                          bg=BG2, troughcolor=BG, width=10)
        self._log_box.configure(yscrollcommand=sb.set)
        sb.pack(side='right', fill='y')
        self._log_box.pack(side='left', fill='both', expand=True)

        # footer
        foot = tk.Frame(r, bg=BG2, padx=16, pady=9)
        foot.pack(fill='x', side='bottom', pady=(8, 0))

        self._startup_var = tk.BooleanVar(value=self._check_startup())
        tk.Checkbutton(
            foot, text='Tự khởi động cùng Windows',
            variable=self._startup_var, command=self._toggle_startup,
            bg=BG2, fg=FG2, selectcolor=BG3,
            activebackground=BG2, activeforeground=FG,
            font=('Segoe UI', 9),
        ).pack(side='left')

        tk.Label(foot, text=f':{PORT}', bg=BG2, fg=BG3,
                 font=('Segoe UI', 9)).pack(side='right')

    # ── log handler wiring ────────────────────────────────────────────────────

    def _wire_log_handler(self):
        handler = _QueueHandler(self._log_q)
        for name in ('uvicorn', 'uvicorn.error', 'uvicorn.access',
                     'ytviews', 'ytviews.scheduler'):
            lgr = logging.getLogger(name)
            if not any(isinstance(h, _QueueHandler) for h in lgr.handlers):
                lgr.addHandler(handler)
                lgr.setLevel(logging.INFO)

    # ── server ────────────────────────────────────────────────────────────────

    def _is_running(self) -> bool:
        with self._lock:
            return (
                self._server is not None
                and getattr(self._server, 'started', False)
                and self._server_thread is not None
                and self._server_thread.is_alive()
            )

    def _start_server(self):
        with self._lock:
            if self._server_thread is not None and self._server_thread.is_alive():
                return
            cfg = uvicorn.Config(
                'app.main:app',
                host=HOST,
                port=PORT,
                log_level='info',
                loop='asyncio',
            )
            self._server = uvicorn.Server(cfg)
            self._server_thread = threading.Thread(
                target=self._server.run, daemon=True, name='uvicorn',
            )
            self._server_thread.start()
        self._log_q.put(f'[desktop] Khởi động server tại {DASHBOARD_URL}…')
        self._sync_ui()

    def _stop_server(self):
        with self._lock:
            if self._server is None:
                return
            self._server.should_exit = True
            if self._server_thread:
                self._server_thread.join(timeout=8)
            self._server = None
            self._server_thread = None
        self._log_q.put('[desktop] Server đã dừng')
        self._sync_ui()

    def _toggle_server(self):
        if self._is_running():
            self._stop_server()
        else:
            self._start_server()

    # ── logs ─────────────────────────────────────────────────────────────────

    def _poll_logs(self):
        try:
            while True:
                line = self._log_q.get_nowait()
                self._append_log(line)
        except queue.Empty:
            pass
        if self._alive:
            self._root.after(300, self._poll_logs)

    def _append_log(self, text: str):
        box = self._log_box
        box.configure(state='normal')
        box.insert('end', text + '\n')
        lines = int(box.index('end-1c').split('.')[0])
        if lines > 300:
            box.delete('1.0', f'{lines - 300}.0')
        box.see('end')
        box.configure(state='disabled')

    # ── status sync ───────────────────────────────────────────────────────────

    def _sync_ui(self):
        running = self._is_running()
        starting = (
            self._server_thread is not None
            and self._server_thread.is_alive()
            and not running
        )
        if running:
            self._dot.configure(fg=GREEN)
            self._status_lbl.configure(text='Đang chạy', fg=GREEN)
            self._btn_toggle.configure(text='Dừng server', bg=RED,
                                        activebackground='#b91c1c')
        elif starting:
            self._dot.configure(fg=AMBER)
            self._status_lbl.configure(text='Đang khởi động…', fg=AMBER)
            self._btn_toggle.configure(text='Đang khởi động…', bg='#78716c',
                                        activebackground='#57534e')
        else:
            self._dot.configure(fg='#475569')
            self._status_lbl.configure(text='Đã dừng', fg='#475569')
            self._btn_toggle.configure(text='Khởi động server', bg='#16a34a',
                                        activebackground='#15803d')
        if self._tray:
            self._tray.icon = _make_icon(running)
            self._tray.title = f'ytviews — {"Đang chạy" if running else "Đã dừng"}'

    def _poll_status(self):
        self._sync_ui()
        if self._alive:
            self._root.after(2000, self._poll_status)

    # ── tray ──────────────────────────────────────────────────────────────────

    def _minimize_to_tray(self):
        self._root.withdraw()
        if self._tray is None:
            self._tray = pystray.Icon(
                'ytviews', _make_icon(self._is_running()), 'ytviews',
                menu=pystray.Menu(
                    pystray.MenuItem('Mở cửa sổ', self._show_window, default=True),
                    pystray.MenuItem('Mở Dashboard',
                                     lambda *_: webbrowser.open(DASHBOARD_URL)),
                    pystray.Menu.SEPARATOR,
                    pystray.MenuItem('Thoát', self._exit_app),
                ),
            )
            threading.Thread(target=self._tray.run, daemon=True).start()

    def _show_window(self, *_):
        self._root.deiconify()
        self._root.lift()
        self._root.focus_force()

    # ── startup registry ─────────────────────────────────────────────────────

    def _check_startup(self) -> bool:
        try:
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY)
            winreg.QueryValueEx(k, STARTUP_NAME)
            winreg.CloseKey(k)
            return True
        except Exception:
            return False

    def _toggle_startup(self):
        try:
            k = winreg.OpenKey(winreg.HKEY_CURRENT_USER, STARTUP_KEY, 0,
                                winreg.KEY_SET_VALUE)
            if self._startup_var.get():
                if getattr(sys, 'frozen', False):
                    cmd = f'"{sys.executable}"'
                else:
                    pythonw = Path(sys.executable).parent / 'pythonw.exe'
                    pyw = BASE_DIR / 'ytviews.pyw'
                    cmd = f'"{pythonw}" "{pyw}"'
                winreg.SetValueEx(k, STARTUP_NAME, 0, winreg.REG_SZ, cmd)
                self._append_log('[startup] Đã thêm vào Windows startup')
            else:
                try:
                    winreg.DeleteValue(k, STARTUP_NAME)
                    self._append_log('[startup] Đã xóa khỏi Windows startup')
                except FileNotFoundError:
                    pass
            winreg.CloseKey(k)
        except Exception as e:
            self._append_log(f'[startup error] {e}')

    # ── lifecycle ─────────────────────────────────────────────────────────────

    def _open_dashboard(self):
        webbrowser.open(DASHBOARD_URL)

    def _on_close(self):
        self._minimize_to_tray()

    def _exit_app(self, *_):
        self._alive = False
        self._stop_server()
        if self._tray:
            self._tray.stop()
        self._root.destroy()

    def run(self):
        self._root.mainloop()


def main():
    app = App()
    app.run()


if __name__ == '__main__':
    main()
