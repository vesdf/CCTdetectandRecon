"""Independent, optional second pass. H remains frozen and no other IDs are decoded."""

import numpy as np
import cv2 as cv
from one import proj


def localize(img, H, p):
    inv = np.linalg.inv(H)
    # Look inside one predicted marker-sized window, far short of the 2.68R center spacing.
    outline = proj(H, p + np.array([[-1, -1], [-1, 1], [1, -1], [1, 1]]))
    x0, y0 = np.maximum(np.floor(outline.min(0)).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(outline.max(0)).astype(int), img.shape[::-1])
    if x1 <= x0 or y1 <= y0:
        return None
    patch = img[y0:y1, x0:x1]
    contours, _ = cv.findContours(
        np.uint8(patch < 125), cv.RETR_LIST, cv.CHAIN_APPROX_NONE
    )
    opts = []
    for c in contours:
        if len(c) < 14 or cv.contourArea(c, oriented=True) >= -30:
            continue
        pts = proj(inv, c[:, 0, :] + np.array([x0 + 0.5, y0 + 0.5])) - p
        (a, b), (d, D), ang = cv.fitEllipse(pts.astype("f"))
        dist = np.hypot(a, b)
        if not (0.4 < d < 0.8 and 0.42 < D < 0.85 and D < 1.6 * d and dist < 0.7):
            continue
        coverage = abs(cv.contourArea(pts.astype("f"))) / (np.pi * d * D / 4)
        if not 0.87 < coverage < 1.1:
            continue
        opts.append((dist + abs(d - 0.59) + abs(D - 0.59), a, b))
    if not opts:
        return None
    _, a, b = min(opts)
    y, x = np.where(patch < 250)
    uv = np.c_[x + x0 + 0.5, y + y0 + 0.5]
    src = proj(inv, uv)
    center = p + [a, b]
    for _ in range(3):
        mask = np.linalg.norm(src - center, axis=1) < 0.39
        if mask.sum() < 30:
            return None
        # Area-weighted center of the isolated central disk in rectified coordinates.
        den = np.abs(uv[mask] @ inv[2, :2] + inv[2, 2])
        w = (255.0 - patch[y[mask], x[mask]]) / den**3
        center = np.average(src[mask], axis=0, weights=w)
    return proj(H, center)
