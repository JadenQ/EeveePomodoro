from PIL import Image, ImageDraw
import numpy as np
from scipy import ndimage

SRC = r"app\assets\eevee.png"
base = Image.open(SRC).convert("RGBA")
arr = np.array(base)

left_box = (100, 165, 150, 250)
right_box = (198, 172, 252, 260)

outline = (26, 22, 24)


def eye_mask(box):
    x0, y0, x1, y1 = box
    sub = arr[y0:y1, x0:x1]
    dark = (sub[:, :, 0] < 95) & (sub[:, :, 1] < 95) & (sub[:, :, 2] < 95) & (sub[:, :, 3] > 200)
    lab, n = ndimage.label(dark)
    if n == 0:
        return None
    sizes = ndimage.sum(dark, lab, range(1, n + 1))
    comp = (lab == (int(np.argmax(sizes)) + 1))
    full = np.zeros(arr.shape[:2], bool)
    full[y0:y1, x0:x1] = comp
    return full


def close_eye(im, box, arc_up):
    mask = eye_mask(box)
    if mask is None:
        return im
    data = np.array(im)
    ys, xs = np.nonzero(mask)
    cx, cy = int(xs.mean()), int(ys.mean())
    ex = int((xs.max() - xs.min()) / 2) + 7
    ey = int((ys.max() - ys.min()) / 2) + 8
    yy, xx = np.ogrid[: data.shape[0], : data.shape[1]]
    ellipse = ((xx - cx) / ex) ** 2 + ((yy - cy) / ey) ** 2 <= 1.0
    ring = (((xx - cx) / (ex + 10)) ** 2 + ((yy - cy) / (ey + 10)) ** 2 <= 1.0) & ~ellipse
    fur_px = data[ring & (data[:, :, 0] > 150) & (data[:, :, 0] < 245) & (data[:, :, 3] > 200)]
    color = tuple(int(v) for v in np.median(fur_px[:, :3], axis=0)) if len(fur_px) else (218, 141, 21)
    data[ellipse] = color + (255,)
    out = Image.fromarray(data)
    draw = ImageDraw.Draw(out)
    if arc_up:
        draw.arc((cx - ex + 2, cy - 10, cx + ex - 2, cy + 16), start=205, end=335, fill=outline, width=7)
    else:
        draw.arc((cx - ex + 2, cy - 16, cx + ex - 2, cy + 10), start=25, end=155, fill=outline, width=7)
    return out


happy = close_eye(close_eye(base, left_box, True), right_box, True)
happy.save(r"app\assets\eevee_happy.png")
sleepy = close_eye(close_eye(base, left_box, False), right_box, False)
sleepy.save(r"app\assets\eevee_sleepy.png")
print("frames done")
