"""Cut illustrations out of the gray sheets the art comes on (a dark glow
around each drawing): transparent background, real holes kept, clean edges."""
import numpy as np
from PIL import Image
from scipy import ndimage


def solid_mask(rgb):
    bg = np.median(np.concatenate([rgb[:40].reshape(-1, 3), rgb[-40:].reshape(-1, 3)]), axis=0)
    lum = rgb.mean(axis=2)
    dist = np.abs(rgb - bg).max(axis=2)
    # what differs from the gray, minus the dark glow around each drawing
    solid = (dist > 45) & ~((lum < bg.mean() - 10) & (dist < 75))
    solid = ndimage.binary_closing(solid, iterations=3)
    # fill specks inside the drawing, not its real holes (a lock's arch, a gear's middle,
    # the gap between an arm and the body): a real hole is the sheet's neutral gray
    # (or its darker glow); a spot of the drawing has color
    holes, _ = ndimage.label(ndimage.binary_fill_holes(solid) & ~solid)
    index = range(holes.max() + 1)
    sizes = ndimage.sum(np.ones_like(lum), holes, index)
    sat = rgb.max(axis=2) - rgb.min(axis=2)
    hole_sat = np.asarray(ndimage.median(sat, holes, index))
    fill = (sizes < 600) | (hole_sat > 20)
    solid |= fill[holes] & (holes > 0)
    return solid, dist, bg


def rgba(rgb, solid, dist, bg, min_part=400):
    """The drawing as RGBA, dropping specks smaller than min_part pixels."""
    labels, n = ndimage.label(solid)
    if n:
        sizes = ndimage.sum(solid, labels, range(n + 1))
        solid = (sizes >= min_part)[labels] & solid
    mask = ndimage.binary_dilation(solid, iterations=1)
    ramp = np.clip((dist - 20) / 50, 0, 1)
    alpha = np.where(ndimage.binary_erosion(mask, iterations=2), 1.0, ramp * mask)
    alpha = ndimage.gaussian_filter(alpha, 0.6)
    a = np.maximum(alpha, 1e-3)[..., None]
    color = np.clip((rgb - (1 - a) * bg) / a, 0, 255)
    im = Image.fromarray(np.dstack([color, alpha * 255]).astype(np.uint8), "RGBA")
    return im.crop(im.getbbox())


def grid(path, rows, cols, pad=12):
    """Each cell of a rows x cols sheet, cut out, row by row."""
    rgb = np.asarray(Image.open(path).convert("RGB")).astype(float)
    solid, dist, bg = solid_mask(rgb)
    h, w = solid.shape
    out = []
    for r in range(rows):
        for c in range(cols):
            box = (slice(r * h // rows, (r + 1) * h // rows), slice(c * w // cols, (c + 1) * w // cols))
            im = rgba(rgb[box], solid[box], dist[box], bg)
            padded = Image.new("RGBA", (im.width + 2 * pad, im.height + 2 * pad), (0, 0, 0, 0))
            padded.paste(im, (pad, pad))
            out.append(padded)
    return out
