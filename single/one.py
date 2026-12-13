"""One-marker inference using original images only. Image origin is the upper left edge."""

import cv2 as cv
import numpy as np
from math import pi

cv.setNumThreads(1)
R = 0.0704
D = 2 * pi / 10
CODE = np.array([int(i) for i in f"{25:010b}"])


def vec(th):
    return np.stack([np.sin(th), -np.cos(th)], -1)


def proj(H, p):
    h = np.asarray(p) @ H[:, :2].T + H[:, 2]
    return h[..., :2] / h[..., 2:]


def read(img, p):
    uv = (p.reshape(-1, 2) - 0.5).astype(np.float32)
    return (
        cv.remap(img, uv.reshape(-1, 1, 2), None, cv.INTER_LINEAR, borderValue=255)
        .reshape(p.shape[:-1])
        .astype(float)
    )


def seeds(img):
    contours, tree = cv.findContours(
        (img < 128).astype("uint8"), cv.RETR_TREE, cv.CHAIN_APPROX_NONE
    )
    if tree is None:
        return
    for points, link in zip(contours, tree[0]):
        if (
            link[2] != -1
            or not 26 < len(points) < 500
            or cv.contourArea(points, oriented=True) > -56
        ):
            continue
        center, diam, deg = cv.fitEllipse(points)
        b, a = diam
        if not (5 <= b < 80 and 22 < a < 190 and 1.2 < a / b < 13):
            continue
        if not 0.90 < abs(cv.contourArea(points)) / (pi * a * b / 4) < 1.10:
            continue
        t = np.deg2rad(deg)
        # Construct an approximate affine frame from the single black disk.
        B = np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]]) * (
            (np.array(diam) + 0.9) / 0.62
        )
        o = np.array(center) + 0.5
        x, y = np.rint(o).astype(int)
        w = int(a * 0.7 + 4)
        if y < w or x < w or x + w >= img.shape[1] or y + w >= img.shape[0]:
            continue
        box = img[y - w : y + w, x - w : x + w]
        jj, ii = np.where(box < 250)
        u = np.c_[ii + x - w + 0.5, jj + y - w + 0.5]
        inside = np.linalg.norm((u - o) @ np.linalg.inv(B).T, axis=1) < 0.394
        f = (255.0 - box[jj[inside], ii[inside]]) / 243
        u = u[inside]
        if len(u) < 30:
            continue
        o = np.average(u, axis=0, weights=f)
        cov = (u - o).T @ ((u - o) * f[:, None]) / f.sum()
        eig, U = np.linalg.eigh(cov)
        B = (U * (np.sqrt(eig - 0.08) * 2 / 0.31)) @ U.T
        if not np.isfinite(B).all():
            continue
        yield o, B


# Coarse cyclic registration from the anchor's binary sectors alone.
N = 360
TH = np.arange(N) * 2 * pi / N
sig = CODE[np.arange(N) * 10 // N].astype(float)


def anchors(img):
    refs = vec(TH)[:, None] * np.linspace(0.575, 0.76, 6)[:, None]
    for c, B in seeds(img):
        q = read(img, c + refs @ B.T)
        ink = np.clip((255 - q.mean(1)) / 243, 0, 1)
        scores = np.fft.ifft(np.fft.fft(ink) * np.fft.fft(sig).conj()).real
        j = np.argmax(scores)
        err = np.mean(np.abs(ink - np.roll(sig, j)))
        if err > 0.18:
            continue
        t = (j - 0.5) * 2 * pi / N
        A = B @ np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
        yield err, c, A


def anchor(img):
    cand = sorted(anchors(img), key=lambda v: v[0])
    if not cand:
        raise ValueError("no ID 25 anchor")
    return cand[0]


# Relative design axes are X right, Y down, measured in nominal code radii.
RADII = np.array([0.492, 0.849])
RAYS = vec(np.arange(10) * D)
NORM = vec(np.arange(10) * D + pi / 2)
SRC = np.vstack([r * RAYS for r in RADII])
IDS = np.array([i for i in range(1, 50, 2) if i != 25])
GRID = (
    np.array([[(k % 5 - 2) * 0.208, (k // 5 - 2) * 0.1884] for k in (IDS - 1) // 2]) / R
)


def profile_location(X, line, prev, nxt, width):
    # For white/white, find the dark stroke's centroid. For black/black use its negative.
    # When only one side is black, the visible contour is offset by half a stroke.
    if prev == nxt:
        w = line if not prev else 1 - line
        return (w @ X) / np.maximum(w.sum(axis=1), 0.0001)
    y = line if nxt else 1 - line
    j = np.clip(np.argmax(y >= 0.5, axis=1), 1, len(X) - 1)
    idx = np.arange(len(j))
    s = np.clip(
        (0.5 - y[idx, j - 1]) / np.maximum(y[idx, j] - y[idx, j - 1], 1e-6), 0, 1
    )
    return X[j - 1] + s * (X[1] - X[0]) + (1 if nxt else -1) * width


def ink_at(img, c, B, qs):
    pix = read(img, c + qs @ B.T)
    return np.clip((255 - pix) / 243.0, 0, 1)


def conic_fit(p):
    x, y = p.T
    M = np.c_[x * x, 2 * x * y, y * y, 2 * x, 2 * y]
    w = np.ones(len(p))
    for _ in range(5):
        coef = np.linalg.lstsq(M * w[:, None], w, rcond=None)[0]
        err = M @ coef - 1
        w = (1 + (err / max(0.002, 2.5 * np.median(np.abs(err)))) ** 2) ** (-0.5)
    a, b, c, d, e = coef
    return np.array([[a, b, d], [b, c, e], [d, e, -1.0]])


def measure(img, c, B):
    # Ring and stroke centerlines are measured in an affine frame for conditioning.
    # Fit curves separately. Neither one homography nor camera pose is assumed here.
    rings = []
    for ix, r in enumerate(RADII):
        pts = []
        X = np.linspace(-0.092, 0.092, 81)
        for k, bit in enumerate(CODE):
            U = vec((k + np.linspace(0.22, 0.78, 36)) * D)
            p = U[:, None, :] * (r + X)[:, None]
            y = ink_at(img, c, B, p)
            v = profile_location(X, y, bit * ix, bit * (1 - ix), 0.013)
            pts.append(U * (r + v[:, None]))
        rings.append(conic_fit(np.vstack(pts)))
    strokes = []
    for k in range(10):
        X = np.linspace(-0.105, 0.105, 85)
        a = np.linspace(0.58, 0.76, 41)
        p = a[:, None, None] * RAYS[k] + X[:, None] * NORM[k]
        y = ink_at(img, c, B, p)
        v = profile_location(X, y, CODE[k - 1], CODE[k], 0.0115)
        strokes.append(np.c_[a, v])
    return rings, strokes


def intersect(rings, strokes):
    result = np.empty((2, 10, 2))
    for k in range(5):
        line = np.vstack([strokes[k], -strokes[k + 5]])
        t, h = line.T
        slope, offset = np.polyfit(t, h, 1)
        v = np.r_[RAYS[k] + slope * NORM[k], 0.0]
        o = np.r_[offset * NORM[k], 1.0]
        for j, C in enumerate(rings):
            a, b, c0 = v @ C @ v, 2 * v @ C @ o, o @ C @ o
            for sign, l in [(1, k), (-1, k + 5)]:
                result[j, l] = (
                    o + v * ((-b + sign * np.sqrt(b * b - 4 * a * c0)) / (2 * a))
                )[:2]
    return result.reshape(-1, 2)


def estimate(c, B, points):
    # Normalized coordinates avoid weighting the major axis more than the minor.
    M, _ = cv.findHomography(SRC, points, method=0)
    return np.vstack((np.column_stack((B, c)), [0.0, 0.0, 1.0])) @ M
