import base64
import copy
import ctypes
import http.server
import json
import logging
import os
import sys
import tempfile
import threading
import time
import winsound
from ctypes import wintypes
from logging.handlers import RotatingFileHandler

import webview

import pet_window

APP_NAME = "伊布番茄钟"


def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def data_dir():
    path = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "EeveePomodoro")
    os.makedirs(path, exist_ok=True)
    return path


SETTINGS_FILE = os.path.join(data_dir(), "settings.json")
LOG_FILE = os.path.join(data_dir(), "app.log")

logger = logging.getLogger("eevee")
logger.setLevel(logging.INFO)
if not logger.handlers:
    try:
        handler = RotatingFileHandler(LOG_FILE, maxBytes=512 * 1024, backupCount=2, encoding="utf-8")
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s: %(message)s"))
        logger.addHandler(handler)
    except Exception:
        logger.addHandler(logging.NullHandler())

DEFAULT_SETTINGS = {
    "focus": 25,
    "short": 5,
    "long": 15,
    "rounds": 4,
    "autoBreak": True,
    "autoFocus": False,
    "sound": True,
    "topmost": False,
    "stats": {},
}

LIMITS = {
    "focus": (5, 120),
    "short": (1, 30),
    "long": (5, 60),
    "rounds": (2, 8),
}
BOOL_FIELDS = ("autoBreak", "autoFocus", "sound", "topmost")

WINDOW = None
MAIN_HWND = 0
SERVER = None
CLOSING = False
MUTEX_HANDLE = None
ACTIVATE_EVENT = None

MUTEX_NAME = "Local\\EeveePomodoro_SingleInstance_v1"
ACTIVATE_NAME = "Local\\EeveePomodoro_Activate_v1"
ERROR_ALREADY_EXISTS = 183
ASFW_ANY = 0xFFFFFFFF
SW_RESTORE = 9
SWP_NOSIZE = 0x0001
SWP_NOMOVE = 0x0002
SWP_NOACTIVATE = 0x0010
EVENT_MODIFY_STATE = 0x0002

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

user32.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetWindowRect.argtypes = (wintypes.HWND, ctypes.POINTER(wintypes.RECT))
user32.GetWindowRect.restype = wintypes.BOOL
user32.SetWindowPos.argtypes = (
    wintypes.HWND,
    wintypes.HWND,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    wintypes.UINT,
)
user32.SetWindowPos.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = (ctypes.c_int,)
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.GetSystemMetrics.argtypes = (ctypes.c_int,)
user32.GetSystemMetrics.restype = ctypes.c_int
user32.ShowWindow.argtypes = (wintypes.HWND, ctypes.c_int)
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = (wintypes.HWND,)
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.MessageBeep.argtypes = (wintypes.UINT,)
user32.MessageBeep.restype = wintypes.BOOL
user32.MessageBoxW.argtypes = (wintypes.HWND, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.UINT)
user32.MessageBoxW.restype = ctypes.c_int
user32.AllowSetForegroundWindow.argtypes = (wintypes.DWORD,)
user32.AllowSetForegroundWindow.restype = wintypes.BOOL

kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.CreateMutexW.restype = wintypes.HANDLE
kernel32.CreateEventW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.CreateEventW.restype = wintypes.HANDLE
kernel32.OpenEventW.argtypes = (wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR)
kernel32.OpenEventW.restype = wintypes.HANDLE
kernel32.SetEvent.argtypes = (wintypes.HANDLE,)
kernel32.SetEvent.restype = wintypes.BOOL
kernel32.WaitForSingleObject.argtypes = (wintypes.HANDLE, wintypes.DWORD)
kernel32.WaitForSingleObject.restype = wintypes.DWORD
kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
kernel32.CloseHandle.restype = wintypes.BOOL
kernel32.GetLastError.argtypes = ()
kernel32.GetLastError.restype = wintypes.DWORD


def _clamp_int(value, low, high, default):
    try:
        number = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, number))


def _normalize_settings(saved):
    saved = saved if isinstance(saved, dict) else {}
    clean = copy.deepcopy(DEFAULT_SETTINGS)
    for key, (low, high) in LIMITS.items():
        clean[key] = _clamp_int(saved.get(key), low, high, DEFAULT_SETTINGS[key])
    for key in BOOL_FIELDS:
        value = saved.get(key)
        clean[key] = value if isinstance(value, bool) else DEFAULT_SETTINGS[key]

    stats = saved.get("stats")
    stats = stats if isinstance(stats, dict) else {}
    day = stats.get("day") if isinstance(stats.get("day"), str) else ""
    clean["stats"] = {
        "day": day[:32],
        "count": _clamp_int(stats.get("count"), 0, 100000, 0),
        "minutes": _clamp_int(stats.get("minutes"), 0, 10000000, 0),
        "round": _clamp_int(stats.get("round"), 1, clean["rounds"], 1),
    }
    return clean


def _window_hwnd(force=False):
    global MAIN_HWND
    if MAIN_HWND and not force:
        return MAIN_HWND
    if WINDOW is not None:
        try:
            MAIN_HWND = int(WINDOW.native.Handle.ToInt64())
        except Exception:
            logger.debug("main window handle is not ready", exc_info=True)
    return MAIN_HWND


def _activate_main():
    if WINDOW is None or CLOSING:
        return
    try:
        WINDOW.restore()
    except Exception:
        try:
            WINDOW.show()
        except Exception:
            logger.debug("failed to restore main window", exc_info=True)
    hwnd = _window_hwnd()
    if hwnd:
        user32.ShowWindow(hwnd, SW_RESTORE)
        user32.SetForegroundWindow(hwnd)


def _on_closing():
    global CLOSING
    CLOSING = True
    pet_window.close_active(wait=False)


def acquire_single_instance():
    global MUTEX_HANDLE, ACTIVATE_EVENT
    MUTEX_HANDLE = kernel32.CreateMutexW(None, False, MUTEX_NAME)
    if not MUTEX_HANDLE:
        logger.warning("CreateMutexW failed; continuing without single-instance guard")
        return True
    if kernel32.GetLastError() == ERROR_ALREADY_EXISTS:
        event = kernel32.OpenEventW(EVENT_MODIFY_STATE, False, ACTIVATE_NAME)
        if event:
            try:
                user32.AllowSetForegroundWindow(ASFW_ANY)
                kernel32.SetEvent(event)
            finally:
                kernel32.CloseHandle(event)
        return False
    ACTIVATE_EVENT = kernel32.CreateEventW(None, False, False, ACTIVATE_NAME)
    return True


def _start_activation_listener():
    if not ACTIVATE_EVENT:
        return

    def wait_loop():
        while not CLOSING:
            result = kernel32.WaitForSingleObject(ACTIVATE_EVENT, 1000)
            if result == 0:
                try:
                    _activate_main()
                except Exception:
                    logger.exception("failed to activate existing window")

    threading.Thread(target=wait_loop, name="eevee-activate", daemon=True).start()


class Api:
    def __init__(self):
        self._settings_lock = threading.Lock()
        self._save_seq = 0
        self._drag_lock = threading.Lock()
        self._dragging = False
        self._title_lock = threading.Lock()
        self._last_title = ""

    def _read_settings_unlocked(self):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else {}
        except FileNotFoundError:
            return {}
        except Exception:
            logger.exception("failed to read settings")
            return {}

    def load_settings(self):
        with self._settings_lock:
            return _normalize_settings(self._read_settings_unlocked())

    def save_settings(self, settings, seq=0):
        if not isinstance(settings, dict):
            return False
        try:
            seq = int(seq or 0)
        except (TypeError, ValueError):
            seq = 0
        with self._settings_lock:
            if seq and seq < self._save_seq:
                return False
            if seq:
                self._save_seq = max(self._save_seq, seq)
            base = self._read_settings_unlocked()
            for key in DEFAULT_SETTINGS:
                if key in settings:
                    base[key] = settings[key]
            clean = _normalize_settings(base)
            temp_name = None
            try:
                fd, temp_name = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=os.path.dirname(SETTINGS_FILE))
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(clean, handle, ensure_ascii=False, indent=2)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_name, SETTINGS_FILE)
                temp_name = None
                return True
            except Exception:
                logger.exception("failed to save settings")
                return False
            finally:
                if temp_name and os.path.exists(temp_name):
                    try:
                        os.remove(temp_name)
                    except OSError:
                        logger.debug("failed to remove settings temp file", exc_info=True)

    def set_topmost(self, on):
        try:
            hwnd = _window_hwnd()
            if not hwnd:
                return False
            insert_after = wintypes.HWND(-1) if bool(on) else wintypes.HWND(-2)
            user32.SetWindowPos(hwnd, insert_after, 0, 0, 0, 0, SWP_NOMOVE | SWP_NOSIZE | SWP_NOACTIVATE)
            return True
        except Exception:
            logger.exception("failed to set topmost")
            return False

    def minimize(self):
        if WINDOW is not None:
            WINDOW.minimize()

    def start_drag(self):
        with self._drag_lock:
            if self._dragging:
                return
            self._dragging = True
        threading.Thread(target=self._drag_loop, name="eevee-drag", daemon=True).start()

    def _drag_loop(self):
        try:
            hwnd = _window_hwnd()
            if not hwnd:
                return
            origin = wintypes.POINT()
            if not user32.GetCursorPos(ctypes.byref(origin)):
                return
            rect = wintypes.RECT()
            if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
                return
            button = 0x02 if user32.GetSystemMetrics(23) else 0x01
            while user32.GetAsyncKeyState(button) & 0x8000:
                pos = wintypes.POINT()
                if not user32.GetCursorPos(ctypes.byref(pos)):
                    break
                user32.SetWindowPos(
                    hwnd,
                    None,
                    rect.left + pos.x - origin.x,
                    rect.top + pos.y - origin.y,
                    0,
                    0,
                    SWP_NOSIZE | SWP_NOACTIVATE | 0x0004,
                )
                time.sleep(0.008)
        except Exception:
            logger.exception("window drag failed")
        finally:
            with self._drag_lock:
                self._dragging = False

    def close(self):
        global CLOSING
        CLOSING = True
        pet_window.close_active(wait=False)
        if WINDOW is not None:
            WINDOW.destroy()

    def chime(self, kind):
        def play():
            try:
                notes = (880, 1108, 1318) if kind == "focus" else (1318, 1108, 880)
                for freq in notes:
                    winsound.Beep(freq, 160)
            except Exception:
                logger.debug("chime failed", exc_info=True)

        threading.Thread(target=play, name="eevee-chime", daemon=True).start()

    def notify(self, title, message):
        try:
            user32.MessageBeep(0x40)
        except Exception:
            logger.debug("notification beep failed", exc_info=True)

    def set_title(self, title):
        title = str(title or "")[:120]
        with self._title_lock:
            if title == self._last_title:
                return
            self._last_title = title
        if WINDOW is not None and not CLOSING:
            try:
                WINDOW.set_title(title)
            except Exception:
                logger.debug("failed to set window title", exc_info=True)

    def show_main(self):
        _activate_main()

    def show_pet(self, message, kind, auto_started=False, next_mode="focus"):
        if CLOSING:
            return
        kind = "focus" if kind == "focus" else "break"
        next_mode = next_mode if next_mode in ("focus", "short", "long") else "focus"
        auto_started = bool(auto_started)
        if kind == "focus":
            title = "布伊！番茄完成啦"
            action = "看看主窗" if auto_started else "开始休息"
        else:
            title = "布伊～休息结束啦"
            action = "看看主窗" if auto_started else "继续专注"

        def on_go():
            if auto_started:
                _activate_main()
                return
            if WINDOW is None or CLOSING:
                return
            script = "window.petAction && window.petAction(%s);" % json.dumps(next_mode, ensure_ascii=False)
            WINDOW.evaluate_js(script)

        try:
            pet_window.show(resource_path("assets"), title, str(message), action, on_go)
        except Exception:
            logger.exception("failed to show pet window")


def build_html():
    with open(resource_path(os.path.join("assets", "index.html")), "r", encoding="utf-8") as handle:
        html = handle.read()
    for token, filename in (
        ("__EEVEE__", "eevee.png"),
        ("__EEVEE_HAPPY__", "eevee_happy.png"),
        ("__EEVEE_SLEEPY__", "eevee_sleepy.png"),
        ("__EEVEE_WAG1__", "eevee_wag1.png"),
        ("__EEVEE_WAG3__", "eevee_wag3.png"),
    ):
        with open(resource_path(os.path.join("assets", filename)), "rb") as handle:
            encoded = base64.b64encode(handle.read()).decode("ascii")
        html = html.replace(token, f"data:image/png;base64,{encoded}")
    with open(resource_path(os.path.join("assets", "baloo800.woff2")), "rb") as handle:
        encoded = base64.b64encode(handle.read()).decode("ascii")
    html = html.replace("__BALOO__", f"data:font/woff2;base64,{encoded}")
    logger.info("built html: %.1f KB", len(html.encode("utf-8")) / 1024)
    return html


def serve_html(html):
    payload = html.encode("utf-8")

    class Handler(http.server.BaseHTTPRequestHandler):
        protocol_version = "HTTP/1.1"

        def _send(self, status, body=b"", content_type="text/plain; charset=utf-8"):
            self.send_response(status)
            if body:
                self.send_header("Content-Type", content_type)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            if body:
                self.wfile.write(body)

        def do_GET(self):
            path = self.path.split("?", 1)[0]
            if path in ("/", "/index.html"):
                self._send(200, payload, "text/html; charset=utf-8")
            elif path == "/favicon.ico":
                self._send(204)
            else:
                self._send(404, b"Not found")

        def log_message(self, fmt, *args):
            logger.debug("http: " + fmt, *args)

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.daemon_threads = True
    threading.Thread(target=server.serve_forever, name="eevee-http", daemon=True).start()
    return server, f"http://127.0.0.1:{server.server_address[1]}/"


def main():
    global WINDOW, SERVER, CLOSING
    if not acquire_single_instance():
        return
    _start_activation_listener()
    api = Api()
    server, url = serve_html(build_html())
    SERVER = server
    WINDOW = webview.create_window(
        APP_NAME,
        url=url,
        js_api=api,
        width=420,
        height=700,
        frameless=True,
        easy_drag=False,
        transparent=True,
        resizable=False,
        background_color="#FFF6EA",
        text_select=False,
    )
    WINDOW.events.closing += _on_closing

    def on_start():
        _window_hwnd(force=True)
        try:
            if api.load_settings().get("topmost"):
                api.set_topmost(True)
        except Exception:
            logger.exception("failed to restore topmost setting")

    try:
        webview.start(on_start, gui="edgechromium")
    except Exception:
        logger.exception("failed to start webview")
        try:
            user32.MessageBoxW(
                None,
                "启动失败：请确认已安装 Microsoft Edge WebView2 Runtime。\n\n"
                "下载地址：https://go.microsoft.com/fwlink/p/?LinkId=2124703",
                APP_NAME,
                0x10,
            )
        except Exception:
            pass
    finally:
        CLOSING = True
        pet_window.close_active(wait=True)
        if SERVER is not None:
            try:
                SERVER.shutdown()
                SERVER.server_close()
            except Exception:
                logger.debug("http server shutdown failed", exc_info=True)
        logger.info("application exited")


if __name__ == "__main__":
    main()
