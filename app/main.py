import base64
import copy
import ctypes
import http.server
import json
import logging
import math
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
    "kegelEnabled": False,
    "kegelInterval": 60,
    "kegelSound": True,
    "stats": {},
}

LIMITS = {
    "focus": (5, 120),
    "short": (1, 30),
    "long": (5, 60),
    "rounds": (2, 8),
    "kegelInterval": (15, 240),
}
BOOL_FIELDS = ("autoBreak", "autoFocus", "sound", "topmost", "kegelEnabled", "kegelSound")

SLOW_HOLD = 5.0
SLOW_RELAX = 5.0
FAST_SQUEEZE = 1.0
FAST_RELAX = 1.0
SLOW_REPS = 5
FAST_REPS = 5
SESSION_SECONDS = SLOW_REPS * (SLOW_HOLD + SLOW_RELAX) + FAST_REPS * (FAST_SQUEEZE + FAST_RELAX)
SNOOZE_SECONDS = 10 * 60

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
    if isinstance(value, bool):
        return default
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
    clean["kegelInterval"] = max(15, min(240, int(round(clean["kegelInterval"] / 15.0)) * 15))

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
    COACH.stop(notify=False, wait=False)
    pet_window.close_active(wait=False)


def _push_kegel_state(state):
    if WINDOW is None or CLOSING:
        return
    try:
        WINDOW.evaluate_js("window.kegelState && window.kegelState(%s);" % json.dumps(state, ensure_ascii=False))
    except Exception:
        logger.debug("failed to push kegel state", exc_info=True)


def _play_tone(freq, ms):
    try:
        winsound.Beep(freq, ms)
    except Exception:
        logger.debug("tone failed", exc_info=True)


class KegelCoach:
    def __init__(self):
        self._lock = threading.Lock()
        self._stop_event = threading.Event()
        self._thread = None
        self._win = None
        self._scheduler = None
        self._next_due = None
        self._settings_provider = None
        self.running = False
        self.done = False
        self._last_push = None

    def attach(self, settings_provider):
        self._settings_provider = settings_provider

    def _sound_on(self):
        try:
            return bool(self._settings_provider().get("kegelSound", True))
        except Exception:
            return True

    def start(self):
        if CLOSING:
            return False
        previous = None
        with self._lock:
            if self.running and not self.done:
                return False
            if self.running:
                previous = self._thread
                self._stop_event.set()
        if previous is not None and previous is not threading.current_thread():
            previous.join(timeout=5.0)
        with self._lock:
            if self.running:
                return False
            self.running = True
            self.done = False
            self._last_push = None
            self._stop_event.clear()
            self._thread = threading.Thread(target=self._run, name="eevee-kegel", daemon=True)
            self._thread.start()
        return True

    def stop(self, notify=True, wait=True):
        with self._lock:
            if not self.running:
                return False
            self._stop_event.set()
            thread = self._thread
            win = self._win
        if win is not None:
            win.close()
        if wait and thread is not None and thread is not threading.current_thread():
            thread.join(timeout=1.5)
        if notify:
            _push_kegel_state({"phase": "idle"})
        return True

    def _emit(self, phase, rep, reps, mode, left, duration):
        win = self._win
        if win is None:
            return
        progress = 1.0 - (left / duration if duration > 0 else 0.0)
        win.set_state(
            {
                "phase": phase,
                "rep": rep,
                "reps": reps,
                "mode": mode,
                "left": left,
                "progress": max(0.0, min(1.0, progress)),
            }
        )

    def _run(self):
        last_key = None
        win = None
        try:
            win = pet_window.show_coach(
                resource_path("assets"),
                lambda: self.stop(),
                initial_state={"phase": "hold", "rep": 1, "reps": SLOW_REPS, "mode": "slow", "left": SLOW_HOLD, "progress": 0.0},
            )
            win.max_lifetime = SESSION_SECONDS + 12.0
            with self._lock:
                if self._stop_event.is_set():
                    return
                self._win = win
            segments = []
            for rep in range(1, SLOW_REPS + 1):
                segments.append(("hold", rep, SLOW_REPS, "slow", SLOW_HOLD, 660))
                segments.append(("relax", rep, SLOW_REPS, "slow", SLOW_RELAX, 440))
            for rep in range(1, FAST_REPS + 1):
                segments.append(("squeeze", rep, FAST_REPS, "fast", FAST_SQUEEZE, 880))
                segments.append(("relax", rep, FAST_REPS, "fast", FAST_RELAX, 520))
            for phase, rep, reps, mode, duration, tone in segments:
                if self._stop_event.is_set() or win.cancelled or win._destroyed:
                    return
                key = (phase, rep, mode)
                if key != last_key:
                    last_key = key
                    self._last_push = None
                    _push_kegel_state({"phase": phase, "rep": rep, "reps": reps, "mode": mode, "left": duration})
                    if self._sound_on():
                        threading.Thread(target=_play_tone, args=(tone, 90), daemon=True).start()
                end = time.monotonic() + duration
                while True:
                    if self._stop_event.is_set() or win.cancelled or win._destroyed:
                        return
                    left = end - time.monotonic()
                    if left <= 0:
                        break
                    self._emit(phase, rep, reps, mode, left, duration)
                    push_key = (phase, rep, int(math.ceil(left)))
                    if push_key != self._last_push:
                        self._last_push = push_key
                        _push_kegel_state({"phase": phase, "rep": rep, "reps": reps, "mode": mode, "left": left})
                    self._stop_event.wait(0.08)
            if self._stop_event.is_set() or win.cancelled or win._destroyed:
                return
            self.done = True
            self._emit("done", SLOW_REPS + FAST_REPS, SLOW_REPS + FAST_REPS, "slow", 0.0, 1.0)
            _push_kegel_state({"phase": "done", "rep": SLOW_REPS + FAST_REPS, "reps": SLOW_REPS + FAST_REPS, "mode": "slow", "left": 0})
            if self._sound_on():
                threading.Thread(target=_play_tone, args=(1046, 200), daemon=True).start()
            self._stop_event.wait(3.0)
        except Exception:
            logger.exception("kegel session failed")
        finally:
            if win is not None:
                win.close()
            with self._lock:
                self.running = False
                self.done = False
                self._win = None
                self._thread = None
                self._next_due = time.monotonic() + self._interval_seconds()
            _push_kegel_state({"phase": "idle"})

    def _interval_seconds(self):
        try:
            settings = self._settings_provider()
            return max(15, min(240, int(settings.get("kegelInterval", 60)))) * 60
        except Exception:
            return 3600

    def settings_changed(self):
        with self._lock:
            self._next_due = None

    def snooze(self):
        with self._lock:
            self._next_due = time.monotonic() + SNOOZE_SECONDS

    def start_scheduler(self):
        if self._scheduler is not None:
            return
        self._scheduler = threading.Thread(target=self._schedule_loop, name="eevee-kegel-sched", daemon=True)
        self._scheduler.start()

    def _schedule_loop(self):
        while not CLOSING:
            time.sleep(1.0)
            if CLOSING:
                return
            try:
                try:
                    settings = self._settings_provider()
                except Exception:
                    continue
                if not settings.get("kegelEnabled"):
                    with self._lock:
                        self._next_due = None
                    continue
                if self.running:
                    continue
                now = time.monotonic()
                with self._lock:
                    due = self._next_due
                    if due is None:
                        self._next_due = now + self._interval_seconds()
                        continue
                    if now < due:
                        continue
                    if pet_window.has_active():
                        self._next_due = now + 30.0
                        continue
                    self._next_due = now + self._interval_seconds()
                self._show_offer()
            except Exception:
                logger.exception("kegel scheduler tick failed")

    def _show_offer(self):
        def on_go():
            self.start()

        def on_later():
            self.snooze()

        try:
            pet_window.show_offer(
                resource_path("assets"),
                "伊布～活动一下嘛",
                "久坐啦，跟伊布做一组盆底肌小运动吧，只要一分钟～",
                on_go,
                on_later,
            )
            if self._sound_on():
                threading.Thread(target=_play_tone, args=(784, 120), daemon=True).start()
        except Exception:
            logger.exception("failed to show kegel offer")


COACH = KegelCoach()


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
        self._settings_cache = None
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
            if self._settings_cache is None:
                self._settings_cache = _normalize_settings(self._read_settings_unlocked())
            return copy.deepcopy(self._settings_cache)

    def save_settings(self, settings, seq=0):
        if not isinstance(settings, dict):
            return False
        try:
            seq = int(seq or 0)
        except (TypeError, ValueError):
            seq = 0
        kegel_changed = False
        with self._settings_lock:
            if seq and seq < self._save_seq:
                return False
            if seq:
                self._save_seq = max(self._save_seq, seq)
            previous = self._read_settings_unlocked()
            base = dict(previous)
            for key in DEFAULT_SETTINGS:
                if key in settings:
                    base[key] = settings[key]
            clean = _normalize_settings(base)
            current = _normalize_settings(previous)
            kegel_changed = any(clean[k] != current[k] for k in ("kegelEnabled", "kegelInterval"))
            temp_name = None
            try:
                fd, temp_name = tempfile.mkstemp(prefix=".settings-", suffix=".tmp", dir=os.path.dirname(SETTINGS_FILE))
                with os.fdopen(fd, "w", encoding="utf-8") as handle:
                    json.dump(clean, handle, ensure_ascii=False, indent=2)
                    handle.flush()
                    os.fsync(handle.fileno())
                os.replace(temp_name, SETTINGS_FILE)
                temp_name = None
                self._settings_cache = clean
                if kegel_changed:
                    COACH.settings_changed()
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
        COACH.stop(notify=False)
        pet_window.close_active(wait=False)
        if WINDOW is not None:
            WINDOW.destroy()

    def kegel_start(self):
        return COACH.start()

    def kegel_stop(self):
        return COACH.stop()

    def kegel_snooze(self):
        COACH.snooze()
        return True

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
        if COACH.running:
            logger.info("pet reminder skipped: kegel session active")
            return
        kind = "focus" if kind == "focus" else "break"
        next_mode = next_mode if next_mode in ("focus", "short", "long") else "focus"
        auto_started = bool(auto_started)
        if kind == "focus":
            title = "伊布！番茄完成啦"
            action = "看看主窗" if auto_started else "开始休息"
        else:
            title = "伊布～休息结束啦"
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
    COACH.attach(api.load_settings)
    COACH.start_scheduler()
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
        COACH.stop(notify=False)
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
