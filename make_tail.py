from PIL import Image
import numpy as np

base = Image.open(r"app\assets\eevee.png").convert("RGBA")
arr = np.array(base).astype(np.float32)
h, w = arr.shape[:2]

cut = np.array([330, 325, 318, 308, 300, 295, 292, 288, 285, 284, 282, 280, 278, 276, 272, 268], dtype=float)
ys = np.arange(195, 355, 10)
boundary = np.interp(np.arange(h), ys, cut, left=cut[0], right=cut[-1])

yy, xxm = np.mgrid[0:h, 0:w]
ramp = np.clip((xxm - boundary[:, None]) / 34.0, 0, 1) ** 1.6
active = (xxm > boundary[:, None]) & (yy >= 190) & (yy <= 415)
ramp = np.where(active, ramp, 0)


def warp(amount):
    dx = amount * ramp
    src_x = np.clip(xxm - dx, 0, w - 1.001)
    x0 = np.floor(src_x).astype(int)
    x1 = np.clip(x0 + 1, 0, w - 1)
    t = (src_x - x0)[..., None]
    out = arr[yy, x0] * (1 - t) + arr[yy, x1] * t
    out = np.where(ramp[..., None] > 0, out, arr)
    return Image.fromarray(np.clip(out, 0, 255).astype(np.uint8))


frames = [warp(a) for a in (0, -13, 0, 13)]
for i, f in enumerate(frames):
    f.save(rf"app\assets\eevee_wag{i}.png")

preview = Image.new("RGBA", (w * 4, h), (255, 255, 255, 255))
for i, f in enumerate(frames):
    preview.paste(f, (i * w, 0), f)
preview.thumbnail((1200, 400))
preview.convert("RGB").save("wag_preview.png")
print("wag frames done")
