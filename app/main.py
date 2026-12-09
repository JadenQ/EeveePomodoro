import base64
import ctypes
import http.server
import json
import os
import sys
import threading
import time
import winsound

import webview

import pet_window


def resource_path(name):
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    return os.path.join(base, name)


def data_dir():
    path = os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "EeveePomodoro")
    os.makedirs(path, exist_ok=True)
    return path


SETTINGS_FILE = os.path.join(data_dir(), "settings.json")

WINDOW = None


class _Point(ctypes.Structure):
    _fields_ = [("x", ctypes.c_long), ("y", ctypes.c_long)]


class _Rect(ctypes.Structure):
    _fields_ = [("left", ctypes.c_long), ("top", ctypes.c_long), ("right", ctypes.c_long), ("bottom", ctypes.c_long)]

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


class Api:
    dragging = False

    def load_settings(self):
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as handle:
                saved = json.load(handle)
            merged = dict(DEFAULT_SETTINGS)
            merged.update({k: v for k, v in saved.items() if k in DEFAULT_SETTINGS})
            return merged
        except Exception:
            return dict(DEFAULT_SETTINGS)

    def save_settings(self, settings):
        try:
            clean = {k: settings[k] for k in DEFAULT_SETTINGS if k in settings}
            with open(SETTINGS_FILE, "w", encoding="utf-8") as handle:
                json.dump(clean, handle, ensure_ascii=False, indent=2)
        except Exception:
            pass

    def set_topmost(self, on):
        if WINDOW:
            WINDOW.on_top = bool(on)

    def minimize(self):
        if WINDOW:
            WINDOW.minimize()

    def start_drag(self):
        if self.dragging or not WINDOW:
            return
        self.dragging = True
        threading.Thread(target=self._drag_loop, daemon=True).start()

    def _drag_loop(self):
        user32 = ctypes.windll.user32
        try:
            hwnd = int(WINDOW.native.Handle.ToInt64())
            origin = _Point()
            user32.GetCursorPos(ctypes.byref(origin))
            rect = _Rect()
            user32.GetWindowRect(hwnd, ctypes.byref(rect))
            while user32.GetAsyncKeyState(0x01) & 0x8000:
                pos = _Point()
                user32.GetCursorPos(ctypes.byref(pos))
                user32.SetWindowPos(
                    hwnd, None,
                    rect.left + pos.x - origin.x,
                    rect.top + pos.y - origin.y,
                    0, 0, 0x0001 | 0x0004 | 0x0010,
                )
                time.sleep(0.008)
        except Exception:
            pass
        finally:
            self.dragging = False

    def close(self):
        if WINDOW:
            WINDOW.destroy()

    def chime(self, kind):
        def play():
            try:
                if kind == "focus":
                    for freq in (880, 1108, 1318):
                        winsound.Beep(freq, 160)
                else:
                    for freq in (1318, 1108, 880):
                        winsound.Beep(freq, 160)
            except Exception:
                pass

        threading.Thread(target=play, daemon=True).start()

    def notify(self, title, message):
        try:
            import ctypes

            ctypes.windll.user32.MessageBeep(0x40)
        except Exception:
            pass
        if WINDOW:
            WINDOW.set_title(f"{title} · 伊布番茄钟")

    def show_pet(self, message, kind):
        title = "布伊！番茄完成啦" if kind == "focus" else "布伊～休息结束咯"
        action = "开始休息" if kind == "focus" else "继续专注"

        def on_go():
            if WINDOW:
                try:
                    WINDOW.evaluate_js("if (!running) start();")
                except Exception:
                    pass

        pet_window.show(resource_path("assets"), title, message, action, on_go)


def build_html():
    with open(resource_path(os.path.join("assets", "index.html")), "r", encoding="utf-8") as handle:
        html = handle.read()
    for token, filename in (
        ("__EEVEE__", "eevee.png"),
        ("__EEVEE_HAPPY__", "eevee_happy.png"),
        ("__EEVEE_SLEEPY__", "eevee_sleepy.png"),
        ("__EEVEE_WAG0__", "eevee_wag0.png"),
        ("__EEVEE_WAG1__", "eevee_wag1.png"),
        ("__EEVEE_WAG2__", "eevee_wag2.png"),
        ("__EEVEE_WAG3__", "eevee_wag3.png"),
    ):
        with open(resource_path(os.path.join("assets", filename)), "rb") as handle:
            encoded = base64.b64encode(handle.read()).decode("ascii")
        html = html.replace(token, f"data:image/png;base64,{encoded}")
    with open(resource_path(os.path.join("assets", "baloo800.woff2")), "rb") as handle:
        encoded = base64.b64encode(handle.read()).decode("ascii")
    html = html.replace("__BALOO__", f"data:font/woff2;base64,{encoded}")
    return html


def serve_html(html):
    payload = html.encode("utf-8")

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(payload)))
            self.end_headers()
            self.wfile.write(payload)

        def log_message(self, *args):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_address[1]}/"


def main():
    global WINDOW
    api = Api()
    WINDOW = webview.create_window(
        "伊布番茄钟",
        url=serve_html(build_html()),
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
    webview.start(gui="edgechromium")


if __name__ == "__main__":
    main()
