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

    def bubble(self, title, message, action):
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
            ("later", "稍后", (q(182), q(128), q(300), q(164))),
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
        draw.text((q(28), q(174)), "点击伊布也可以收起哦", font=self.hint_font, fill=COL_SUB)
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(shadow)
        sdraw.ellipse((q(236), q(368), q(348), q(386)), fill=(120, 80, 40, 60))
        shadow = shadow.filter(ImageFilter.GaussianBlur(max(2, q(6))))
        img.alpha_composite(shadow)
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
    def __init__(self, assets, title, message, action, on_go):
        self.assets = assets
        self.base = assets.bubble(title, message, action)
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
        self.go_box = tuple(assets.q(v) for v in (28, 128, 172, 164))
        self.later_box = tuple(assets.q(v) for v in (182, 128, 300, 164))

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

    def _wndproc(self, hwnd, msg, wparam, lparam):
        key = _hwnd_int(hwnd)
        if msg == WM_TIMER:
            self._render()
            if time.monotonic() - self.start > 20:
                user32.PostMessageW(hwnd, WM_CLOSE, 0, 0)
            return 0
        if msg == WM_CLOSE:
            user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_LBUTTONDOWN:
            mx = ctypes.c_short(lparam & 0xFFFF).value
            my = ctypes.c_short((lparam >> 16) & 0xFFFF).value
            hit_go = self.go_box[0] <= mx <= self.go_box[2] and self.go_box[1] <= my <= self.go_box[3]
            user32.DestroyWindow(hwnd)
            if hit_go:
                threading.Thread(target=self._run_go, name="eevee-pet-action", daemon=True).start()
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


def close_active(wait=False):
    global _active
    with _active_lock:
        win = _active
    if win is None:
        return
    win.close()
    if wait and win.thread is not None:
        win.thread.join(timeout=2.0)
