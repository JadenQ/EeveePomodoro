import ctypes
import math
import os
import threading
import time
from ctypes import wintypes

from PIL import Image, ImageChops, ImageDraw, ImageFilter, ImageFont

W, H = 380, 400
PET_W, PET_H = 158, 178
PET_X, PET_Y = 206, 206

COL_CREAM = (255, 250, 240, 255)
COL_LINE = (232, 162, 92, 255)
COL_TITLE = (201, 106, 36, 255)
COL_TEXT = (92, 67, 38, 255)
COL_SUB = (160, 128, 85, 255)

user32 = ctypes.windll.user32
gdi32 = ctypes.windll.gdi32
kernel32 = ctypes.windll.kernel32

LRESULT = ctypes.c_ssize_t
WPARAM = ctypes.c_size_t
LPARAM = ctypes.c_ssize_t
HWND = wintypes.HWND
UINT = wintypes.UINT

WNDPROC = ctypes.WINFUNCTYPE(LRESULT, HWND, UINT, WPARAM, LPARAM)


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


WS_EX_LAYERED = 0x80000
WS_EX_TOPMOST = 0x8
WS_EX_TOOLWINDOW = 0x80
WS_POPUP = 0x80000000
SW_SHOWNOACTIVATE = 4
ULW_ALPHA = 2
AC_SRC_ALPHA = 1
WM_DESTROY = 2
WM_TIMER = 0x113
WM_LBUTTONDOWN = 0x201
WM_NCHITTEST = 0x84
HTTRANSPARENT = -1

user32.DefWindowProcW.argtypes = (HWND, UINT, WPARAM, LPARAM)
user32.DefWindowProcW.restype = LRESULT
user32.CreateWindowExW.argtypes = (
    wintypes.DWORD, wintypes.LPCWSTR, wintypes.LPCWSTR, wintypes.DWORD,
    ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
    HWND, wintypes.HMENU, wintypes.HINSTANCE, wintypes.LPVOID,
)
user32.CreateWindowExW.restype = HWND
user32.UpdateLayeredWindow.argtypes = (
    HWND, wintypes.HDC, ctypes.POINTER(wintypes.POINT), ctypes.POINTER(wintypes.SIZE),
    wintypes.HDC, ctypes.POINTER(wintypes.POINT), wintypes.DWORD,
    ctypes.POINTER(BLENDFUNCTION), wintypes.DWORD,
)
user32.UpdateLayeredWindow.restype = wintypes.BOOL
gdi32.CreateDIBSection.argtypes = (
    wintypes.HDC, ctypes.POINTER(BITMAPINFOHEADER), wintypes.UINT,
    ctypes.POINTER(ctypes.c_void_p), wintypes.HANDLE, wintypes.DWORD,
)
gdi32.CreateDIBSection.restype = wintypes.HBITMAP
gdi32.SelectObject.argtypes = (wintypes.HDC, wintypes.HGDIOBJ)
gdi32.SelectObject.restype = wintypes.HGDIOBJ


FONT_BOLD = next((p for p in (r"C:\Windows\Fonts\msyhbd.ttc", r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf") if os.path.exists(p)), None)
FONT_REG = next((p for p in (r"C:\Windows\Fonts\msyh.ttc", r"C:\Windows\Fonts\simhei.ttf") if os.path.exists(p)), None)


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


class PetAssets:
    def __init__(self, assets_dir):
        def load(name, size):
            img = Image.open(os.path.join(assets_dir, name)).convert("RGBA")
            img.thumbnail((size[0] * 3, size[1] * 3), Image.LANCZOS)
            return img.resize(size, Image.LANCZOS)

        self.pet = [load(f"eevee_wag{i}.png", (PET_W, PET_H)) for i in range(4)]
        self.happy = load("eevee_happy.png", (PET_W, PET_H))
        self.title_font = _font(FONT_BOLD, 17)
        self.msg_font = _font(FONT_REG, 14)
        self.btn_font = _font(FONT_BOLD, 14)
        self.hint_font = _font(FONT_REG, 11)

    def bubble(self, title, message, action):
        img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        draw = ImageDraw.Draw(img)
        _rounded(draw, (10, 10, 318, 202), 24, COL_CREAM, COL_LINE, 3)
        draw.polygon([(238, 200), (268, 200), (250, 222)], fill=COL_CREAM)
        draw.line([(238, 200), (250, 222), (268, 200)], fill=COL_LINE, width=3)
        draw.rectangle((240, 196, 266, 202), fill=COL_CREAM)
        draw.text((28, 24), title, font=self.title_font, fill=COL_TITLE)
        y = 52
        for line in _wrap(draw, message, self.msg_font, 266)[:3]:
            draw.text((28, y), line, font=self.msg_font, fill=COL_TEXT)
            y += 22
        actions = [("go", action, (28, 128, 172, 164)), ("later", "稍后", (182, 128, 300, 164))]
        for kind, label, box in actions:
            if kind == "go":
                _rounded(draw, box, 18, (232, 131, 58, 255))
                tw = draw.textlength(label, font=self.btn_font)
                draw.text(((box[0] + box[2] - tw) / 2, box[1] + 8), label, font=self.btn_font, fill=(255, 255, 255, 255))
            else:
                _rounded(draw, box, 18, (243, 231, 211, 255))
                tw = draw.textlength(label, font=self.btn_font)
                draw.text(((box[0] + box[2] - tw) / 2, box[1] + 8), label, font=self.btn_font, fill=(138, 106, 69, 255))
        draw.text((28, 174), "点击伊布也可以收起哦", font=self.hint_font, fill=COL_SUB)
        shadow = Image.new("RGBA", (W, H), (0, 0, 0, 0))
        sdraw = ImageDraw.Draw(shadow)
        sdraw.ellipse((236, 368, 348, 386), fill=(120, 80, 40, 60))
        shadow = shadow.filter(ImageFilter.GaussianBlur(6))
        img.alpha_composite(shadow)
        return img


def _ease_out(t):
    return 1 - (1 - t) ** 3


class PetWindow:
    def __init__(self, assets_dir, title, message, action, on_go):
        self.assets = PetAssets(assets_dir)
        self.base = self.assets.bubble(title, message, action)
        self.on_go = on_go
        self.cls = "EeveePetWnd"
        self.hwnd = None
        self.start = time.time()
        self.hbmp = None
        self.memdc = None
        self.bits = None
        self.thread = None
        self.visible = False
        self.button_hover = None
        self._keep = []
        self.alpha = None

    def show(self):
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def _premultiply(self, img):
        a = img.getchannel("A")
        prem = ImageChops.multiply(img.convert("RGB"), Image.merge("RGB", (a, a, a))).convert("RGBA")
        prem.putalpha(a)
        return prem.tobytes("raw", "BGRA")

    def _frame(self):
        t = time.time() - self.start
        img = self.base.copy()
        alpha = 1.0
        if t < 0.35:
            alpha = t / 0.35
        if t > 19.0:
            alpha = max(0.0, (20.0 - t) / 1.0)
        enter = min(1.0, t / 0.9)
        slide = (1 - _ease_out(enter)) * 120
        hop = math.sin(enter * math.pi) * 20
        bob = math.sin(t * 2.4) * 3 if enter >= 1 else 0
        wag = self.assets.pet[int(t * 2.6) % 4]
        if t < 2.4 and int(t * 6) % 2 == 0:
            wag = self.assets.happy
        x = PET_X + slide
        y = PET_Y - hop + bob
        img.alpha_composite(wag, (int(x), int(y)))
        if alpha < 1.0:
            a = img.getchannel("A").point(lambda v: int(v * alpha))
            img.putalpha(a)
        self.alpha = img.getchannel("A").tobytes()
        return img

    def _render(self):
        img = self._frame()
        data = self._premultiply(img)
        ctypes.memmove(self.bits, data, len(data))
        screen = user32.GetDC(0)
        pt_dst = wintypes.POINT(self.x, self.y)
        pt_src = wintypes.POINT(0, 0)
        size = wintypes.SIZE(W, H)
        blend = BLENDFUNCTION(0, 0, 255, AC_SRC_ALPHA)
        user32.UpdateLayeredWindow(self.hwnd, screen, ctypes.byref(pt_dst), ctypes.byref(size),
                                   self.memdc, ctypes.byref(pt_src), 0, ctypes.byref(blend), ULW_ALPHA)
        user32.ReleaseDC(0, screen)

    def _wndproc(self, hwnd, msg, wparam, lparam):
        if msg == WM_TIMER:
            self._render()
            if time.time() - self.start > 20:
                user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_LBUTTONDOWN:
            mx = ctypes.c_short(lparam & 0xFFFF).value
            my = ctypes.c_short((lparam >> 16) & 0xFFFF).value
            if 128 <= my <= 164:
                if 28 <= mx <= 172:
                    if self.on_go:
                        self.on_go()
                    user32.DestroyWindow(hwnd)
                elif 182 <= mx <= 300:
                    user32.DestroyWindow(hwnd)
            else:
                user32.DestroyWindow(hwnd)
            return 0
        if msg == WM_NCHITTEST:
            sx = ctypes.c_short(lparam & 0xFFFF).value
            sy = ctypes.c_short((lparam >> 16) & 0xFFFF).value
            cx, cy = sx - self.x, sy - self.y
            if not (0 <= cx < W and 0 <= cy < H) or self.alpha is None:
                return HTTRANSPARENT
            if self.alpha[cy * W + cx] < 24:
                return HTTRANSPARENT
            return 1
        if msg == WM_DESTROY:
            user32.KillTimer(hwnd, 1)
            user32.PostQuitMessage(0)
            return 0
        return user32.DefWindowProcW(hwnd, msg, wparam, lparam)

    def _run(self):
        wndproc = WNDPROC(self._wndproc)
        self._keep.append(wndproc)
        hinst = kernel32.GetModuleHandleW(None)
        wc = WNDCLASSW()
        wc.style = 0
        wc.lpfnWndProc = wndproc
        wc.hInstance = hinst
        wc.hCursor = user32.LoadCursorW(None, 32512)
        wc.lpszClassName = self.cls
        user32.RegisterClassW(ctypes.byref(wc))

        sw = user32.GetSystemMetrics(0)
        sh = user32.GetSystemMetrics(1)
        self.x = max(0, sw - W - 28)
        self.y = max(0, sh - H - 60)

        ex = WS_EX_LAYERED | WS_EX_TOPMOST | WS_EX_TOOLWINDOW
        self.hwnd = user32.CreateWindowExW(ex, self.cls, "伊布", WS_POPUP, self.x, self.y, W, H, None, None, hinst, None)
        if not self.hwnd:
            return

        screen = user32.GetDC(0)
        self.memdc = gdi32.CreateCompatibleDC(screen)
        bmi = BITMAPINFOHEADER()
        bmi.biSize = ctypes.sizeof(BITMAPINFOHEADER)
        bmi.biWidth = W
        bmi.biHeight = -H
        bmi.biPlanes = 1
        bmi.biBitCount = 32
        bmi.biCompression = 0
        bits = ctypes.c_void_p()
        self.hbmp = gdi32.CreateDIBSection(screen, ctypes.byref(bmi), 0, ctypes.byref(bits), None, 0)
        gdi32.SelectObject(self.memdc, self.hbmp)
        self.bits = bits
        user32.ReleaseDC(0, screen)

        self._render()
        user32.ShowWindow(self.hwnd, SW_SHOWNOACTIVATE)
        user32.SetTimer(self.hwnd, 1, 33, None)
        msg = wintypes.MSG()
        while user32.GetMessageW(ctypes.byref(msg), None, 0, 0) > 0:
            user32.TranslateMessage(ctypes.byref(msg))
            user32.DispatchMessageW(ctypes.byref(msg))


def show(assets_dir, title, message, action, on_go):
    win = PetWindow(assets_dir, title, message, action, on_go)
    win.show()
    return win
