import numpy as np
from PIL import Image
from scipy import ndimage

base = Image.open(r"app\assets\eevee.png").convert("RGBA")
arr = np.array(base)
alpha = arr[:, :, 3]
rgb = arr[:, :, :3].astype(int)
opaque = alpha > 128
dark = (rgb[:, :, 0] < 100) & (rgb[:, :, 1] < 100) & (rgb[:, :, 2] < 100) & opaque
fill = opaque & ~dark
lab, _ = ndimage.label(fill)
tail_fill = lab == lab[330, 390]

d_tail = ndimage.distance_transform_edt(~tail_fill)
d_other = ndimage.distance_transform_edt(~(fill & ~tail_fill))
outline_near_tail = dark & (d_tail <= 6) & (d_tail < d_other)
tail_mask = (tail_fill | outline_near_tail) & (alpha > 0)
tail_layer = np.where(tail_mask[..., None], arr, 0).astype(np.uint8)

tail_mask = ndimage.binary_dilation(tail_mask, iterations=2) & (alpha > 0)
body_mask = (alpha > 0) & ~tail_mask
body_layer = np.where(body_mask[..., None], arr, 0).astype(np.uint8)
base_rest = np.where((~tail_mask)[..., None], arr, 0).astype(np.uint8)

body_d = ndimage.distance_transform_edt(~body_mask)
grow = (body_d > 0) & (body_d <= 10) & ~tail_mask & opaque
nearest = ndimage.distance_transform_edt(~body_mask, return_indices=True)[1]
fill_layer = arr.copy()
fill_layer[:, :, 3] = 0
ys, xs = np.nonzero(grow)
fill_layer[ys, xs] = arr[nearest[0][ys, xs], nearest[1][ys, xs]]
fill_layer[:, :, 3] = np.where(opaque, fill_layer[:, :, 3], 0)


def rotate_layer(layer, deg, pivot=(300, 420)):
    prem = layer.astype(np.float32)
    al = prem[:, :, 3:4] / 255.0
    pm = prem[:, :, :3] * al
    th = np.deg2rad(deg)
    cos, sin = np.cos(th), np.sin(th)
    mat = np.array([[cos, sin], [-sin, cos]])
    piv = np.array([pivot[1], pivot[0]])
    off = piv - mat @ piv
    out_pm = np.stack(
        [ndimage.affine_transform(pm[:, :, k], mat, offset=off, order=1, mode="constant", cval=0) for k in range(3)],
        axis=-1,
    )
    out_a = np.clip(ndimage.affine_transform(prem[:, :, 3], mat, offset=off, order=1, mode="constant", cval=0), 0, 255)
    safe = np.maximum(out_a, 1e-6)[..., None] / 255.0
    return np.dstack([np.clip(out_pm / safe, 0, 255), out_a]).astype(np.uint8)


for deg, name in [(4.0, "wag1"), (-4.0, "wag3")]:
    rotated = Image.fromarray(rotate_layer(tail_layer, deg))
    comp = Image.alpha_composite(Image.fromarray(base_rest), Image.fromarray(fill_layer))
    comp = Image.alpha_composite(comp, rotated)
    comp = Image.alpha_composite(comp, Image.fromarray(body_layer))
    comp.save(rf"app\assets\eevee_{name}.png")
    diff = np.any(np.array(comp) != arr, axis=-1)
    ys, xs = np.nonzero(diff)
    print(name, "diff bbox", xs.min(), xs.max(), ys.min(), ys.max(), "px", len(ys))

print("wag frames done")
