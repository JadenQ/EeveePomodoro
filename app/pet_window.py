import ctypes
import logging
import math
import os
import threading
import time
from ctypes import wintypes

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

logger = logging.getLogger("eevee.pet")

BASE_W, BASE_H = 380, 400
BASE_PET_W, BASE_PET_H = 158, 178
BASE_PET_X, BASE_PET_Y = 206, 206

COL_CREAM = (255, 250, 240, 255)
COL_LINE = (232, 162, 92, 255)
COL_TITLE = (201, 106, 36, 255)
COL_TEXT = (92, 67, 38, 255)
COL_SUB = (160, 128, 85, 255)

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)

LRESULT = ctypes.c_ssize_t
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t
UINT = wintypes.UINT
HWND = wintypes.HWND
WNDPROC = ctypes.WINFUNCTYPE(LRESULT, HWND, UINT, WPARAM, LPARAM)
UINT_PTR = ctypes.c_size_t


class WNDCLASSW(ctypes.Structure):
    _fields_ = [
        ("style", UINT),
        ("lpfnWndProc", WNDPROC),
        ("cbClsExtra", ctypes.c_int),
        ("cbWndExtra", ctypes.c_int),
        ("hInstance", wintypes.HINSTANCE),
        ("hIcon", wintypes.HICON),
        ("hCursor", wintypes.HANDLE),
        ("hbrBackground", wintypes.HBRUSH),
        ("lpszMenuName", wintypes.LPCWSTR),
        ("lpszClassName", wintypes.LPCWSTR),
    ]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [
        ("biSize", wintypes.DWORD),
        ("biWidth", ctypes.c_long),
        ("biHeight", ctypes.c_long),
        ("biPlanes", wintypes.WORD),
        ("biBitCount", wintypes.WORD),
        ("biCompression", wintypes.DWORD),
        ("biSizeImage", wintypes.DWORD),
        ("biXPelsPerMeter", ctypes.c_long),
        ("biYPelsPerMeter", ctypes.c_long),
        ("biClrUsed", wintypes.DWORD),
        ("biClrImportant", wintypes.DWORD),
    ]


class BLENDFUNCTION(ctypes.Structure):
    _fields_ = [
        ("BlendOp", ctypes.c_ubyte),
        ("BlendFlags", ctypes.c_ubyte),
        ("SourceConstantAlpha", ctypes.c_ubyte),
        ("AlphaFormat", ctypes.c_ubyte),
    ]


WS_EX_LAYERED = 0x00080000
WS_EX_TOPMOST = 0x00000008
WS_EX_TOOLWINDOW = 0x00000080
WS_POPUP = 0x80000000
SW_SHOWNOACTIVATE = 4
ULW_ALPHA = 2
AC_SRC_ALPHA = 1
WM_CLOSE = 0x0010
WM_DESTROY = 0x0002
WM_NCDESTROY = 0x0082
WM_TIMER = 0x0113
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_MOUSEMOVE = 0x0200
WM_CAPTURECHANGED = 0x0215
WM_NCHITTEST = 0x0084
HTTRANSPARENT = -1
SPI_GETWORKAREA = 0x0030
LOGPIXELSX = 88
ERROR_CLASS_ALREADY_EXISTS = 1410

user32.DefWindowProcW.argtypes = (HWND, UINT, WPARAM, LPARAM)
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.argtypes = (
    wintypes.DWORD,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.DWORD,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    ctypes.c_int,
    HWND,
    wintypes.HMENU,
    wintypes.HINSTANCE,
    wintypes.LPVOID,
)
user32.CreateWindowExW.restype = HWND
user32.RegisterClassW.argtypes = (ctypes.POINTER(WNDCLASSW),)
user32.RegisterClassW.restype = ctypes.c_ushort
user32.LoadCursorW.argtypes = (wintypes.HINSTANCE, ctypes.c_void_p)
user32.LoadCursorW.restype = wintypes.HANDLE
user32.GetDC.argtypes = (HWND,)
user32.GetDC.restype = wintypes.HDC
user32.ReleaseDC.argtypes = (HWND, wintypes.HDC)
user32.ReleaseDC.restype = ctypes.c_int
user32.ShowWindow.argtypes = (HWND, ctypes.c_int)
user32.ShowWindow.restype = wintypes.BOOL
user32.SetTimer.argtypes = (HWND, UINT_PTR, UINT, ctypes.c_void_p)
user32.SetTimer.restype = UINT_PTR
user32.KillTimer.argtypes = (HWND, UINT_PTR)
user32.KillTimer.restype = wintypes.BOOL
user32.DestroyWindow.argtypes = (HWND,)
user32.DestroyWindow.restype = wintypes.BOOL
user32.PostMessageW.argtypes = (HWND, UINT, WPARAM, LPARAM)
user32.PostMessageW.restype = wintypes.BOOL
user32.PostQuitMessage.argtypes = (ctypes.c_int,)
user32.PostQuitMessage.restype = None
user32.GetMessageW.argtypes = (ctypes.POINTER(wintypes.MSG), HWND, UINT, UINT)
user32.GetMessageW.restype = ctypes.c_int
user32.TranslateMessage.argtypes = (ctypes.POINTER(wintypes.MSG),)
user32.TranslateMessage.restype = wintypes.BOOL
user32.DispatchMessageW.argtypes = (ctypes.POINTER(wintypes.MSG),)
user32.DispatchMessageW.restype = LRESULT
user32.GetSystemMetrics.argtypes = (ctypes.c_int,)
user32.SetCapture.argtypes = (HWND,)
user32.SetCapture.restype = HWND
user32.ReleaseCapture.argtypes = ()
user32.ReleaseCapture.restype = wintypes.BOOL
user32.GetCursorPos.argtypes = (ctypes.POINTER(wintypes.POINT),)
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetSystemMetrics.restype = ctypes.c_int
user32.SystemParametersInfoW.argtypes = (UINT, UINT, wintypes.LPVOID, UINT)
user32.SystemParametersInfoW.restype = wintypes.BOOL
user32.UpdateLayeredWindow.argtypes = (
    HWND,
    wintypes.HDC,
    ctypes.POINTER(wintypes.POINT),
    ctypes.POINTER(wintypes.SIZE),
    wintypes.HDC,
    ctypes.POINTER(wintypes.POINT),
    wintypes.DWORD,
    ctypes.POINTER(BLENDFUNCTION),
    wintypes.DWORD,
)
user32.UpdateLayeredWindow.restype = wintypes.BOOL

try:
    user32.GetDpiForSystem.argtypes = ()
    user32.GetDpiForSystem.restype = UINT
except AttributeError:
    pass

gdi32.CreateCompatibleDC.argtypes = (wintypes.HDC,)
gdi32.CreateCompatibleDC.restype = wintypes.HDC
gdi32.DeleteDC.argtypes = (wintypes.HDC,)
gdi32.DeleteDC.restype = wintypes.BOOL
gdi32.CreateDIBSection.argtypes = (
    wintypes.HDC,
    ctypes.POINTER(BITMAPINFOHEADER),
    UINT,
    ctypes.POINTER(ctypes.c_void_p),
    wintypes.HANDLE,
    wintypes.DWORD,
)
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = (wintypes.HDC, wintypes.HGDIOBJ)
gdi32.SelectObject.restype = wintypes.HGDIOBJ
gdi32.DeleteObject.argtypes = (wintypes.HGDIOBJ,)
gdi32.DeleteObject.restype = wintypes.BOOL
gdi32.GetDeviceCaps.argtypes = (wintypes.HDC, ctypes.c_int)
gdi32.GetDeviceCaps.restype = ctypes.c_int

kernel32.GetModuleHandleW.argtypes = (wintypes.LPCWSTR,)
kernel32.GetModuleHandleW.restype = wintypes.HMODULE
kernel32.GetLastError.argtypes = ()
kernel32.GetLastError.restype = wintypes.DWORD

FONT_BOLD = next(
    (p for p in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf") if os.path.exists(p)),
    None,
)
FONT_REG = next(
    (p for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf") if os.path.exists(p)),
    None,
)


def _font(path, size):
    try:
        return ImageFont.truetype(path, size)
    except Exception:
        return ImageFont.load_default()


def _rounded(draw, box, radius, fill, outline=None, width=1):
    draw.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)


def _wrap(draw, text, font, max_w):
    lines, line = [], ""
    for ch in text:
        trial = line + ch
        if draw.textlength(trial, font=font) <= max_w:
            line = trial
        else:
            lines.append(line)
            line = ch
    if line:
        lines.append(line)
    return lines


def _hwnd_int(hwnd):
    if not hwnd:
        return 0
    try:
        return int(hwnd)
    except (TypeError, ValueError):
        return 0


def _dpi_scale():
    dpi = 96
    try:
        dpi = int(user32.GetDpiForSystem()) or 96
    except Exception:
        screen = user32.GetDC(None)
        if screen:
            try:
                dpi = int(gdi32.GetDeviceCaps(screen, LOGPIXELSX)) or 96
            finally:
                user32.ReleaseDC(None, screen)
    return max(1.0, min(2.5, dpi / 96.0))


class PetAssets:
    _cache = {}
    _cache_lock = threading.Lock()

    def __init__(self, assets_dir, scale):
        self.scale = scale
        self.W = self.q(BASE_W)
        self.H = self.q(BASE_H)
        self.PET_W = self.q(BASE_PET_W)
        self.PET_H = self.q(BASE_PET_H)
        self.PET_X = self.q(BASE_PET_X)
        self.PET_Y = self.q(BASE_PET_Y)

        def load(name, size):
            with Image.open(os.path.join(assets_dir, name)) as source:
                return source.convert("RGBA").resize(size, Image.LANCZOS)

        normal = load("eevee.png", (self.PET_W, self.PET_H))
        self.pet = [
            normal,
            load("eevee_wag1.png", (self.PET_W, self.PET_H)),
            normal,
            load("eevee_wag3.png", (self.PET_W, self.PET_H)),
        ]
        self.happy = load("eevee_happy.png", (self.PET_W, self.PET_H))

        def load_optional(name, fallback):
            try:
                return load(name, (self.PET_W, self.PET_H))
            except FileNotFoundError:
                return fallback

        self.focus = load_optional("eevee_focus.png", normal)
        self.hold = load_optional("eevee_hold.png", self.happy)
        self.blush = load_optional("eevee_blush.png", self.hold)
        self.relax = load_optional("eevee_relax.png", normal)
        self.shadow = self._make_shadow()
        self.count_font = _font(FONT_BOLD, max(12, self.q(28)))
        self.title_font = _font(FONT_BOLD, max(9, self.q(17)))
        self.msg_font = _font(FONT_REG, max(8, self.q(14)))
        self.btn_font = _font(FONT_BOLD, max(8, self.q(14)))
        self.hint_font = _font(FONT_REG, max(7, self.q(11)))

    @classmethod
    def get(cls, assets_dir, scale):
        key = (os.path.abspath(assets_dir), round(scale, 3))
        with cls._cache_lock:
            assets = cls._cache.get(key)
            if assets is None:
                assets = cls(assets_dir, scale)
                cls._cache[key] = assets
            return assets

    def q(self, value):
        return int(round(value * self.scale))

    def _make_shadow(self):
        q = self.q
        shadow = Image.new("RGBA", (self.W, self.H), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(shadow)
        sdraw.ellipse((q(236), q(368), q(348), q(386)), fill=(120, 80, 40, 60))
        return shadow.filter(ImageFilter.GaussianBlur(max(2, q(6))))

    def bubble(self, title, message, action, later_label="稍后"):
        W, H, q = self.W, self.H, self.q
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        border = max(1, q(3))
        _rounded(draw, (q(10), q(10), q(318), q(202)), q(24), COL_CREAM, COL_LINE, border)
        draw.polygon([(q(238), q(200)), (q(268), q(200)), (q(250), q(222))], fill=COL_CREAM)
        draw.line([(q(238), q(200)), (q(250), q(222)), (q(268), q(200))], fill=COL_LINE, width=border)
        draw.rectangle((q(240), q(196), q(266), q(202)), fill=COL_CREAM)
        draw.text((q(28), q(24)), title, font=self.title_font, fill=COL_TITLE)
        y = q(52)
        for line in _wrap(draw, message, self.msg_font, q(266))[:3]:
            draw.text((q(28), y), line, font=self.msg_font, fill=COL_TEXT)
            y += q(22)
        actions = [
            ("go", action, (q(28), q(128), q(172), q(164))),
            ("later", later_label, (q(182), q(128), q(300), q(164))),
        ]
        for kind, label, box in actions:
            if kind == "go":
                _rounded(draw, box, q(18), (232, 131, 58, 255))
                tw = draw.textlength(label, font=self.btn_font)
                draw.text(((box[0] + box[2] - tw) / 2, box[1] + q(8)), label, font=self.btn_font, fill=(255, 255, 255, 255))
            else:
                _rounded(draw, box, q(18), (243, 231, 211, 255))
                tw = draw.textlength(label, font=self.btn_font)
                draw.text(((box[0] + box[2] - tw) / 2, box[1] + q(8)), label, font=self.btn_font, fill=(138, 106, 69, 255))
        draw.text((q(28), q(174)), "点伊布收起 · 拖动可移动", font=self.hint_font, fill=COL_SUB)
        return img

    def coach_back(self):
        W, H, q = self.W, self.H, self.q
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        border = max(1, q(3))
        _rounded(draw, (q(10), q(10), q(318), q(202)), q(24), COL_CREAM, COL_LINE, border)
        draw.polygon([(q(238), q(200)), (q(268), q(200)), (q(250), q(222))], fill=COL_CREAM)
        draw.line([(q(238), q(200)), (q(250), q(222)), (q(268), q(200))], fill=COL_LINE, width=border)
        draw.rectangle((q(240), q(196), q(266), q(202)), fill=COL_CREAM)
        return img


def _ease_out(t):
    return 1 - (1 - t) ** 3


_CLASS_NAME = "EeveePetWndV2"
_class_ready = False
_class_lock = threading.Lock()
_instances = {}
_instances_lock = threading.Lock()
_active = None
_active_lock = threading.Lock()


def _dispatch(hwnd, msg, wparam, lparam):
    key = _hwnd_int(hwnd)
    with _instances_lock:
        instance = _instances.get(key)
    if instance is not None:
        try:
            return instance._wndproc(hwnd, msg, wparam, lparam)
        except Exception:
            logger.exception("pet wndproc failed")
            return 0
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


_GLOBAL_WNDPROC = WNDPROC(_dispatch)


def _ensure_class():
    global _class_ready
    with _class_lock:
        if _class_ready:
            return True
        hinst = kernel32.GetModuleHandleW(None)
        if not hinst:
            logger.error("GetModuleHandleW failed")
            return False
        wc = WNDCLASSW()
        wc.style = 0
        wc.lpfnWndProc = _GLOBAL_WNDPROC
        wc.hInstance = hinst
        wc.hCursor = user32.LoadCursorW(None, 32512)
        wc.lpszClassName = _CLASS_NAME
        atom = user32.RegisterClassW(ctypes.byref(wc))
        if not atom:
            error = ctypes.get_last_error() or kernel32.GetLastError()
            if error != ERROR_CLASS_ALREADY_EXISTS:
                logger.error("RegisterClassW failed: %s", error)
                return False
        _class_ready = True
        return True


class PetWindow:
    def __init__(self, assets, title, message, action, on_go, later_label="稍后"):
        self.assets = assets
        self.base = None if title is None else assets.bubble(title, message, action, later_label)
        self.on_go = on_go
        self.hwnd = None
        self.start = time.monotonic()
        self.hbmp = None
        self.memdc = None
        self._old_bmp = None
        self.bits = None
        self.thread = None
        self.alpha = None
        self.x = 0
        self.y = 0
        self.cancelled = False
        self._destroyed = False
        self.on_later = None
        self._drag = None
        self.go_box = tuple(assets.q(v) for v in (28, 128, 172, 164))
        self.later_box = tuple(assets.q(v) for v in (182, 128, 300, 164))

    def lifetime(self):
        return 20.0

    def is_alive(self):
        return bool(self.hwnd) and not self._destroyed and not self.cancelled

    def handle_click(self, mx, my):
        hit_go = self.go_box[0] <= mx <= self.go_box[2] and self.go_box[1] <= my <= self.go_box[3]
        hit_later = self.later_box[0] <= mx <= self.later_box[2] and self.later_box[1] <= my <= self.later_box[3]
        user32.DestroyWindow(self.hwnd)
        if hit_go:
            threading.Thread(target=self._run_go, name="eevee-pet-action", daemon=True).start()
        elif hit_later and self.on_later:
            threading.Thread(target=self._run_later, name="eevee-pet-later", daemon=True).start()

    def _button_hit(self, mx, my):
        for box in (self.go_box, self.later_box):
            if box[0] <= mx <= box[2] and box[1] <= my <= box[3]:
                return True
        return False

    def _start_drag(self, mx, my):
        self._drag = (self.x + mx, self.y + my, self.x, self.y, False)
        user32.SetCapture(self.hwnd)

    def _move_drag(self, cx, cy):
        if self._drag is None:
            return
        start_x, start_y, origin_x, origin_y, moved = self._drag
        dx = (self.x + cx) - start_x
        dy = (self.y + cy) - start_y
        if not moved and dx * dx + dy * dy < 36:
            return
        self._drag = (start_x, start_y, origin_x, origin_y, True)
        self.x = origin_x + dx
        self.y = origin_y + dy
        self._render()

    def _end_drag(self, mx, my):
        drag = self._drag
        self._drag = None
        user32.ReleaseCapture()
        if drag is None:
            self.handle_click(mx, my)
        elif not drag[4]:
            self.handle_click(mx, my)

    def show(self):
        self.thread = threading.Thread(target=self._run, name="eevee-pet", daemon=True)
        self.thread.start()

    def close(self):
        self.cancelled = True
        hwnd = self.hwnd
        if hwnd:
            user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)

    def _premultiply(self, img):
        alpha = img.getchannel("A")
        prem = ImageChops.multiply(img.convert("RGB"), Image.merge("RGB", (alpha, alpha, alpha))).convert("RGBA")
        prem.putalpha(alpha)
        return prem.tobytes("raw", "BGRA")

    def _frame(self):
        elapsed = time.monotonic() - self.start
        img = self.base.copy()
        fade = 1.0
        if elapsed < 0.35:
            fade = elapsed / 0.35
        if elapsed > 19.0:
            fade = max(0.0, (20.0 - elapsed) / 1.0)
        enter = min(1.0, max(0.0, elapsed / 0.9))
        slide = (1 - _ease_out(enter)) * self.assets.q(120)
        hop = math.sin(enter * math.pi) * self.assets.q(20)
        bob = math.sin(elapsed * 2.4) * self.assets.q(3) if enter >= 1 else 0
        wag = self.assets.pet[int(elapsed * 2.6) % 4]
        if elapsed < 2.4 and int(elapsed * 6) % 2 == 0:
            wag = self.assets.happy
        if int(slide) > 0:
            shifted = Image.new("RGBA", self.base.size, (0, 0, 0, 0))
            shifted.paste(self.assets.shadow, (int(slide), 0))
            img.alpha_composite(shifted)
        else:
            img.alpha_composite(self.assets.shadow)
        x = self.assets.PET_X + slide
        y = self.assets.PET_Y - hop + bob
        img.alpha_composite(wag, (int(x), int(y)))
        self.alpha = img.getchannel("A").tobytes()
        return img, fade

    def _render(self):
        if not self.bits or not self.memdc:
            return
        img, fade = self._frame()
        data = self._premultiply(img)
        ctypes.memmove(self.bits, data, len(data))
        screen = user32.GetDC(None)
        if not screen:
            return
        try:
            pt_dst = wintypes.POINT(self.x, self.y)
            pt_src = wintypes.POINT(0, 0)
            size = wintypes.SIZE(self.assets.W, self.assets.H)
            blend = BLENDFUNCTION(0, 0, max(0, min(255, int(fade * 255))), AC_SRC_ALPHA)
            user32.UpdateLayeredWindow(
                self.hwnd,
                screen,
                ctypes.byref(pt_dst),
                ctypes.byref(size),
                self.memdc,
                ctypes.byref(pt_src),
                0,
                ctypes.byref(blend),
                ULW_ALPHA,
            )
        finally:
            user32.ReleaseDC(None, screen)

    def _run_go(self):
        if not self.on_go:
            return
        try:
            self.on_go()
        except Exception:
            logger.exception("pet on_go failed")

    def _run_later(self):
        try:
            self.on_later()
        except Exception:
            logger.exception("pet on_later failed")

    def _wndproc(self, hwnd, msg, wparam, lparam):
        key = _hwnd_int(hwnd)
        if msg == WM_TIMER:
            self._render()
            if time.monotonic() - self.start > self.lifetime():
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            return 0
        if msg == WM_CLOSE:
            user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_LBUTTONDOWN:
            mx = ctypes.c_short(lparam & 0xFFFF).value
            my = ctypes.c_short((lparam >> 16) & 0xFFFF).value
            if self._button_hit(mx, my):
                self.handle_click(mx, my)
            else:
                self._start_drag(mx, my)
            return 0
        if msg == WM_MOUSEMOVE:
            mx = ctypes.c_short(lparam & 0xFFFF).value
            my = ctypes.c_short((lparam >> 16) & 0xFFFF).value
            self._move_drag(mx, my)
            return 0
        if msg == WM_LBUTTONUP:
            mx = ctypes.c_short(lparam & 0xFFFF).value
            my = ctypes.c_short((lparam >> 16) & 0xFFFF).value
            self._end_drag(mx, my)
            return 0
        if msg == WM_CAPTURECHANGED:
            self._drag = None
            return 0
        if msg == WM_NCHITTEST:
            sx = ctypes.c_short(lparam & 0xFFFF).value
            sy = ctypes.c_short((lparam >> 16) & 0xFFFF).value
            cx, cy = sx - self.x, sy - self.y
            if not (0 <= cx < self.assets.W and 0 <= cy < self.assets.H) or self.alpha is None:
                return HTTRANSPARENT
            if self.alpha[cy * self.assets.W + cx] < 24:
                return HTTRANSPARENT
            return 1
        if msg == WM_DESTROY:
            user32.KillTimer(hwnd, 1)
            user32.PostQuitMessage(0)
            return 0
        if msg == WM_NCDESTROY:
            self._destroyed = True
            with _instances_lock:
                _instances.pop(key, None)
            global _active
            with _active_lock:
                if _active is self:
                    _active = None
            return user32.DefWindowProcW(hwnd, msg, wparam, lparam)
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _cleanup_gdi(self):
        if self.memdc:
            if self._old_bmp:
                gdi32.SelectObject(self.memdc, self._old_bmp)
                self._old_bmp = None
            if self.hbmp:
                gdi32.DeleteObject(self.hbmp)
                self.hbmp = None
            gdi32.DeleteDC(self.memdc)
            self.memdc = None
        self.bits = None

    def _run(self):
        if self.cancelled:
            return
        if not _ensure_class():
            return
        hinst = kernel32.GetModuleHandleW(None)
        if not hinst:
            return
        work = wintypes.RECT()
        ok = user32.SystemParametersInfoW(SPI_GETWORKAREA, 0, ctypes.byref(work), 0)
        if not ok or work.right <= work.left or work.bottom <= work.top:
            work.left = 0
            work.top = 0
            work.right = user32.GetSystemMetrics(0)
            work.bottom = user32.GetSystemMetrics(1)
        self.x = max(work.left, work.right - self.assets.W - self.assets.q(28))
        self.y = max(work.top, work.bottom - self.assets.H - self.assets.q(16))
        ex = WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW
        self.hwnd = user32.CreateWindowExW(
            ex,
            _CLASS_NAME,
            "伊布",
            WS_POPUP,
            self.x,
            self.y,
            self.assets.W,
            self.assets.H,
            None,
            None,
            hinst,
            None,
        )
        if not self.hwnd:
            logger.error("CreateWindowExW failed: %s", ctypes.get_last_error())
            return
        if self.cancelled:
            user32.DestroyWindow(self.hwnd)
            return
        with _instances_lock:
            _instances[_hwnd_int(self.hwnd)] = self
        try:
            screen = user32.GetDC(None)
            if not screen:
                logger.error("GetDC failed")
                return
            try:
                self.memdc = gdi32.CreateCompatibleDC(screen)
                bmi = BITMAPINFOHEADER()
                bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
                bmi.biWidth = self.assets.W
                bmi.biHeight = -self.assets.H
                bmi.biPlanes = 1
                bmi.biBitCount = 32
                bmi.biCompression = 0
                bits = ctypes.c_void_p()
                self.hbmp = gdi32.CreateDIBSection(screen, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
                if not self.memdc or not self.hbmp or not bits.value:
                    logger.error("GDI surface setup failed")
                    return
                self.bits = bits
                self._old_bmp = gdi32.SelectObject(self.memdc, self.hbmp)
            finally:
                user32.ReleaseDC(None, screen)

            self._render()
            user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
            user32.SetTimer(self.hwnd, 1, 40, None)
            msg = wintypes.MSG()
            while True:
                result = user32.GetMessageW(ctypes.byref(msg), None, 0, 0)
                if result <= 0:
                    break
                user32.TranslateMessage(ctypes.byref(msg))
                user32.DispatchMessageW(ctypes.byref(msg))
        finally:
            if self.hwnd and not self._destroyed:
                user32.DestroyWindow(self.hwnd)
            self._cleanup_gdi()


def show(assets_dir, title, message, action, on_go):
    global _active
    assets = PetAssets.get(assets_dir, _dpi_scale())
    win = PetWindow(assets, title, message, action, on_go)
    with _active_lock:
        previous = _active
        _active = win
    if previous is not None:
        previous.close()
    win.show()
    return win


def show_offer(assets_dir, title, message, on_go, on_later):
    global _active
    assets = PetAssets.get(assets_dir, _dpi_scale())
    win = PetWindow(assets, title, message, "跟伊布练一组", on_go, later_label="10分钟后")
    win.on_later = on_later
    with _active_lock:
        previous = _active
        _active = win
    if previous is not None:
        previous.close()
    win.show()
    return win


class CoachPetWindow(PetWindow):
    def __init__(self, assets):
        super().__init__(assets, None, "", "", None)
        self.base = assets.coach_back()
        self._state_lock = threading.Lock()
        self._state = None
        self._cache_key = None
        self._cache_img = None
        self.on_stop = None
        self.max_lifetime = 300.0
        self.done_at = None

    def set_state(self, state):
        with self._state_lock:
            self._state = dict(state) if state else None

    def lifetime(self):
        return self.max_lifetime

    def handle_click(self, mx, my):
        q = self.assets.q
        if q(182) <= mx <= q(300) and q(158) <= my <= q(190):
            user32.DestroyWindow(self.hwnd)
            if self.on_stop:
                threading.Thread(target=self._run_stop, name="eevee-coach-stop", daemon=True).start()

    def _button_hit(self, mx, my):
        q = self.assets.q
        return q(182) <= mx <= q(300) and q(158) <= my <= q(190)

    def _run_stop(self):
        try:
            self.on_stop()
        except Exception:
            logger.exception("coach on_stop failed")

    def _bubble(self, state):
        assets = self.assets
        q = assets.q
        phase = state.get("phase", "squeeze")
        left = max(0.0, float(state.get("left", 0.0)))
        progress = max(0.0, min(1.0, float(state.get("progress", 0.0))))
        key = (
            phase,
            int(state.get("rep", 0)),
            int(state.get("reps", 0)),
            state.get("mode", "slow"),
            int(math.ceil(left)),
            round(progress, 3),
        )
        if key == self._cache_key and self._cache_img is not None:
            return self._cache_img
        img = self.base.copy()
        draw = ImageDraw.Draw(img)
        if phase == "done":
            title = "伊布～一组完成啦"
            message = "盆底肌锻炼完成，今天也元气满满！"
        elif phase == "relax":
            title = "伊布～放松休息"
            message = "快放松～" if state.get("mode") == "fast" else "完全放松，正常呼吸～"
            count_text = str(int(math.ceil(left)))
            count_color = (111, 160, 92, 255)
        elif phase == "hold":
            title = "伊布～保持住"
            message = "像憋住小便一样轻轻收紧，别憋气"
            count_text = str(int(math.ceil(left)))
            count_color = (217, 111, 38, 255)
        else:
            title = "伊布！收紧开始"
            message = "快收紧！"
            count_text = str(int(math.ceil(left)))
            count_color = (217, 111, 38, 255)
        draw.text((q(28), q(22)), title, font=assets.title_font, fill=COL_TITLE)
        draw.text((q(28), q(50)), message, font=assets.msg_font, fill=COL_TEXT)
        rep = int(state.get("rep", 0))
        reps = int(state.get("reps", 0))
        mode_label = "慢节奏" if state.get("mode", "slow") == "slow" else "快节奏"
        if phase != "done" and reps > 0:
            draw.text((q(28), q(76)), f"{mode_label} · 第 {rep}/{reps} 次", font=assets.msg_font, fill=COL_SUB)
        if phase == "done":
            badge = (q(264), q(60), q(302), q(98))
            draw.ellipse(badge, fill=(111, 160, 92, 255))
            draw.line(
                [(q(273), q(80)), (q(281), q(88)), (q(294), q(70))],
                fill=(255, 255, 255, 255),
                width=max(2, q(4)),
                joint="curve",
            )
        else:
            tw = draw.textlength(count_text, font=assets.count_font)
            draw.text((q(300) - tw, q(66)), count_text, font=assets.count_font, fill=count_color)
            draw.text((q(300) - draw.textlength("秒", font=assets.hint_font), q(96)), "秒", font=assets.hint_font, fill=COL_SUB)
        track = (q(28), q(118), q(300), q(128))
        _rounded(draw, track, q(5), (243, 231, 211, 255))
        fill_w = int((track[2] - track[0]) * progress)
        if fill_w > q(6):
            bar_color = (163, 204, 143, 255) if phase in ("relax", "done") else (232, 131, 58, 255)
            _rounded(draw, (track[0], track[1], track[0] + fill_w, track[3]), q(5), bar_color)
        stop_box = (q(182), q(158), q(300), q(190))
        _rounded(draw, stop_box, q(16), (243, 231, 211, 255))
        label = "收起" if phase == "done" else "结束"
        tw = draw.textlength(label, font=assets.btn_font)
        draw.text(((stop_box[0] + stop_box[2] - tw) / 2, stop_box[1] + q(7)), label, font=assets.btn_font, fill=(138, 106, 69, 255))
        hint = "点伊布或收起都可以哦" if phase == "done" else "拖动伊布可移动位置"
        draw.text((q(28), q(166)), hint, font=assets.hint_font, fill=COL_SUB)
        self._cache_key = key
        self._cache_img = img
        return img

    def _frame(self):
        elapsed = time.monotonic() - self.start
        with self._state_lock:
            state = dict(self._state) if self._state else {"phase": "hold", "left": 5.0, "rep": 1, "reps": 5, "mode": "slow", "progress": 0.0}
        img = self._bubble(state)
        fade = 1.0
        if elapsed < 0.35:
            fade = elapsed / 0.35
        if state.get("phase") == "done":
            if self.done_at is None:
                self.done_at = time.monotonic()
            since_done = time.monotonic() - self.done_at
            if since_done > 2.0:
                fade = max(0.0, 1.0 - (since_done - 2.0) / 0.8)
        enter = min(1.0, max(0.0, elapsed / 0.9))
        slide = (1 - _ease_out(enter)) * self.assets.q(120)
        hop = math.sin(enter * math.pi) * self.assets.q(20)
        phase = state.get("phase", "squeeze")
        left = max(0.0, float(state.get("left", 0.0)))
        if phase == "hold":
            late_rep = int(state.get("rep", 0)) >= int(state.get("reps", 0)) - 1
            if late_rep and left <= 2.0:
                strength = max(0.0, min(1.0, (2.0 - left) / 1.3))
                face = self._blush_face(strength)
            else:
                face = self.assets.hold
            bob = math.sin(elapsed * 3.0) * self.assets.q(1)
        elif phase == "relax":
            face = self.assets.relax
            bob = math.sin(elapsed * 1.6) * self.assets.q(3)
        elif phase == "done":
            face = self.assets.happy
            bob = math.sin(elapsed * 2.4) * self.assets.q(3)
        else:
            face = self.assets.focus
            bob = math.sin(elapsed * 6.0) * self.assets.q(2)
        x = self.assets.PET_X + slide
        y = self.assets.PET_Y - hop + bob
        img = img.copy()
        if int(slide) > 0:
            shifted = Image.new("RGBA", img.size, (0, 0, 0, 0))
            shifted.paste(self.assets.shadow, (int(slide), 0))
            img.alpha_composite(shifted)
        else:
            img.alpha_composite(self.assets.shadow)
        img.alpha_composite(face, (int(x), int(y)))
        self.alpha = img.getchannel("A").tobytes()
        return img, fade

    def _blush_face(self, strength):
        key = round(strength * 12) / 12
        if key <= 0.0:
            return self.assets.hold
        if key >= 1.0:
            return self.assets.blush
        cache = getattr(self, "_blush_cache", None)
        if cache is None:
            cache = {}
            self._blush_cache = cache
        if key in cache:
            return cache[key]
        face = Image.blend(self.assets.hold, self.assets.blush, key)
        cache[key] = face
        return face


def show_coach(assets_dir, on_stop, initial_state=None):
    global _active
    assets = PetAssets.get(assets_dir, _dpi_scale())
    win = CoachPetWindow(assets)
    win.on_stop = on_stop
    if initial_state:
        win.set_state(initial_state)
    with _active_lock:
        previous = _active
        _active = win
    if previous is not None:
        previous.close()
    win.show()
    return win


def close_active(wait=False):
    global _active
    with _active_lock:
        win = _active
    if win is None:
        return
    win.close()
    if wait and win.thread is not None:
        win.thread.join(timeout=2.0)


def has_active():
    with _active_lock:
        win = _active
    return win is not None and win.is_alive()
