from PIL import Image, ImageChops, ImageDraw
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

focus = base.copy()
fd = ImageDraw.Draw(focus)
fd.arc((104, 150, 146, 176), start=200, end=320, fill=outline, width=5)
fd.arc((204, 154, 246, 180), start=220, end=340, fill=outline, width=5)
focus.save(r"app\assets\eevee_focus.png")

hold = happy.copy()
hold.save(r"app\assets\eevee_hold.png")

blush = hold.copy()
overlay = Image.new("RGBA", blush.size, (0, 0, 0, 0))
od = ImageDraw.Draw(overlay)
for cx, cy in [(108, 258), (246, 264)]:
    for radius in range(30, 0, -1):
        alpha = int(235 * (1 - radius / 30.0) ** 1.1)
        od.ellipse(
            (cx - radius * 1.45, cy - radius * 0.85, cx + radius * 1.45, cy + radius * 0.85),
            fill=(248, 82, 96, alpha),
        )
overlay.putalpha(ImageChops.multiply(overlay.getchannel("A"), hold.getchannel("A")))
blush = Image.alpha_composite(blush, overlay)
bd = ImageDraw.Draw(blush)
fur = np.array(blush)
for cx, cy in [(108, 258), (246, 264)]:
    for offset in (-12, 0, 12):
        x0, y0 = cx + offset - 7, cy + 12
        x1, y1 = cx + offset + 7, cy - 12
        steps = 24
        for step in range(steps + 1):
            px = int(round(x0 + (x1 - x0) * step / steps))
            py = int(round(y0 + (y1 - y0) * step / steps))
            if 0 <= px < fur.shape[1] and 0 <= py < fur.shape[0]:
                red, green, blue, alpha = fur[py, px]
                if alpha > 200 and int(red) > 150 and int(green) > 60 and int(blue) < 120:
                    bd.ellipse((px - 2, py - 2, px + 2, py + 2), fill=(214, 48, 66, 150))
blush.save(r"app\assets\eevee_blush.png")

relax = sleepy.copy()
rd = ImageDraw.Draw(relax)
rd.arc((150, 252, 186, 272), start=20, end=160, fill=outline, width=4)
relax.save(r"app\assets\eevee_relax.png")
print("frames done")
