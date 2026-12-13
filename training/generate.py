"""Procedural CCT board renderer and YOLO21 ground truth. No uploaded imagery needed."""

import argparse
import json
import math
import time
from multiprocessing import Pool
from pathlib import Path

import cv2 as cv
import numpy as np

ROOT = Path(__file__).resolve().parent
W, H = 1600, 1000
WH = np.array([W, H])
R = 0.0704
SPLITS = {"train": (320, 0, 21), "val": (40, 22, 25), "test": (40, 26, 29)}
BINS = (2.0, 3.0, 4.0, 5.0, 6.0, 7.0, 8.5)
C = np.array([[0.208 * (x - 2), 0.1884 * (y - 2)] for y in range(5) for x in range(5)])
BORDER = np.array([[-0.59, -0.5], [0.59, -0.5], [0.59, 0.5], [-0.59, 0.5]])
YAML = "train: images/train\nval: images/val\ntest: images/test\nnames:\n  0: cct\nkpt_shape: [21, 3]\n"


def unit(i):
    a = np.asarray(i) * np.pi / 5
    return np.stack([np.sin(a), -np.cos(a)], axis=-1)


KP = (
    np.vstack(
        [np.zeros((1, 2)), 0.492 * unit(np.arange(10)), 0.849 * unit(np.arange(10))]
    )
    * R
)


def project(pts, m):
    z = pts @ m[:, :2].T + m[:, 2]
    return z[..., :2] / z[..., 2:]


def paths():
    # Coordinates use the upper edge at y_min. 1 = black, zero = paper.
    shapes = []
    circle = unit(np.arange(160) / 16)
    for i, c in enumerate(C):
        bits = f"{2 * i + 1:010b}"

        def paint(p, b, c=c):
            shapes.append((p * R + c, b))

        for r, b in [(1.017, 1), (0.983, 0), (0.862, 1), (0.836, 0)]:
            paint(r * circle, b)
        for j in range(10):
            if bits[j] == "1":
                arc = unit(j + np.linspace(0, 1, 17))
                paint(np.vstack([0.85 * arc, 0.49 * arc[::-1]]), 1)
        for j in range(10):
            light = bits[j] == bits[j - 1] == "1"
            u = unit(j)
            v = np.array([-u[1], u[0]]) * (0.0105 if light else 0.0115)
            a, b = (0.502 * u, 0.839 * u) if light else (0.49 * u, 0.85 * u)
            paint(np.stack([a + v, b + v, b - v, a - v]), int(not light))
        for r, b in [(0.505, 1), (0.479, 0), (0.31, 1)]:
            paint(r * circle, b)
    sizes = np.cumsum([len(p) for p, b in shapes])
    return np.vstack([p for p, b in shapes]), list(
        zip([0, *sizes[:-1]], sizes, [b for p, b in shapes])
    )


V, PATHS = paths()


def geometry(m):
    physical = C[:, None, :] + KP
    pts = project(physical, m)
    # Dual projected conic gives analytic AABB and axes, including perspective center shift.
    q = C @ m[:, :2].T + m[:, 2]
    dual = q[:, :, None] * q[:, None, :] - (1.017 * R) ** 2 * (m[:, :2] @ m[:, :2].T)
    dual /= dual[:, 2:3, 2:3]
    mid = dual[:, :2, 2]
    cov = mid[:, :, None] * mid[:, None, :] - dual[:, :2, :2]
    axes = np.sqrt(np.linalg.eigvalsh(cov)) * 2
    box = np.c_[mid, 2 * np.sqrt(np.diagonal(cov, axis1=1, axis2=2))]
    return pts, box, axes


def camera(rng, split, bi):
    _, lo, hi = SPLITS[split]
    az = 30 * int(rng.integers(12)) + rng.uniform(lo, hi)
    ratio = rng.uniform(BINS[bi] + 0.045, BINS[bi + 1] - 0.045)
    dist = rng.uniform(2.35, 5.5)
    roll = rng.uniform(-14, 14)
    a, b = np.deg2rad([az, roll])
    x, y = np.cos(a), np.sin(a)
    u, v = np.cos(b), np.sin(b)
    g = math.sqrt(1 - 1 / ratio**2) / dist
    m = np.array([[x, y, 0], [-y / ratio, x / ratio, 0], [g * y, -g * x, 1.0]])
    m[:2] = np.array([[u, -v], [v, u]]) @ m[:2]
    p = project(BORDER, m)
    size = np.ptp(p, axis=0)
    scale = np.min((WH - 50) / size) * rng.uniform(0.72, 0.995)
    margin = WH - scale * size
    origin = margin * rng.uniform(0.14, 0.86, 2) - p.min(0) * scale
    m[:2] = m[:2] * scale + origin[:, None] * m[2]
    return m, az, roll, dist


def paper(im, m, rng):
    corners = project(BORDER, m)
    lt = np.floor(corners.min(axis=0)).astype(int) - 2
    rt = np.ceil(corners.max(axis=0)).astype(int) + 2
    x, y = lt
    w, h = rt - lt
    assert x >= 0 and y >= 0 and rt[0] <= W and rt[1] <= H
    white = int(rng.integers(193, 255))
    black = int(rng.integers(4, 58))
    cv.fillConvexPoly(
        im,
        np.rint(corners + [4, 7]).astype("int32"),
        int(rng.integers(33, 104)),
        cv.LINE_AA,
    )
    bg = im[y : y + h, x : x + w]
    # Rasterize at 2x with 4 fractional bits and downsample. Coordinate origin is the image edge.
    tile = cv.resize(bg, (w * 2, h * 2), interpolation=cv.INTER_NEAREST)
    cv.fillConvexPoly(
        tile, np.rint((corners - lt) * 32 - 8).astype("int32"), white, shift=4
    )
    verts = np.rint((project(V, m) - lt) * 32 - 8).astype("int32")
    for start, end, dark in PATHS:
        cv.fillPoly(tile, [verts[start:end]], black if dark else white, shift=4)
    cv.resize(tile, (w, h), dst=bg, interpolation=cv.INTER_AREA)


def background(rng, negative):
    base = int(rng.integers(55, 231))
    canvas = cv.resize(
        np.clip(rng.normal(base, 16, (8, 12)), 0, 255).astype("uint8"),
        (W, H),
        interpolation=cv.INTER_CUBIC,
    )
    for _ in range(int(rng.integers(4, 14))):
        p = rng.integers([0, 0], WH)
        q = p + rng.integers([-250, -175], [280, 190])
        cv.rectangle(canvas, p, q, int(rng.integers(25, 226)), -1)
    if negative or rng.random() < 0.68:
        n = int(rng.choice([3, 4, 5]))
        step = int(rng.integers(46, 125))
        sz = n * step
        pad = step // 10
        board = np.full((sz, sz), rng.integers(190, 256), "uint8")
        dictionary = cv.aruco.getPredefinedDictionary(
            int(rng.choice([cv.aruco.DICT_APRILTAG_36h11, cv.aruco.DICT_4X4_50]))
        )
        for j in range(n * n):
            i, k = divmod(j, n)
            y = i * step + pad
            x = k * step + pad
            board[y : y + step - 2 * pad, x : x + step - 2 * pad] = (
                cv.aruco.generateImageMarker(dictionary, j, step - 2 * pad)
            )
        a, b = rng.integers([0, 0], WH - sz)
        canvas[b : b + sz, a : a + sz] = board
    for _ in range(int(rng.integers(10, 55) if negative else rng.integers(1, 7))):
        p = tuple(map(int, rng.integers(WH)))
        a = int(rng.integers(12, 102))
        b = int(rng.integers(4, a + 1))
        rot = int(rng.integers(180))
        for f in [1, 0.8, 0.29] if rng.random() < 0.5 else [1]:
            cv.ellipse(
                canvas,
                p,
                (int(a * f), int(b * f)),
                rot,
                0,
                360,
                int(rng.integers(5, 55)),
                int(rng.choice([-1, 2, 3, 4])),
                cv.LINE_AA,
            )
    return canvas


def optics(im, rng, seed):
    mask = np.zeros((100, 160), np.uint8)
    effect = str(rng.choice(["none", "shadow", "glare"], p=[0.32, 0.42, 0.26]))
    if effect != "none":
        point = tuple(int(x) for x in rng.integers([20, 12], [140, 88]))
        cv.ellipse(
            mask,
            point,
            (int(rng.integers(28, 123)), int(rng.integers(7, 28))),
            float(rng.uniform(-65, 65)),
            0,
            360,
            int(rng.integers(60, 152)),
            -1,
        )
        fade = cv.resize(cv.GaussianBlur(mask, (0, 0), rng.uniform(2, 11)), (W, H))
        mixed = cv.multiply(im, 255 - fade, scale=1 / 255)
        im = cv.add(mixed, fade) if effect == "glare" else mixed
    gamma = rng.uniform(0.75, 1.36)
    lut = np.round((np.arange(256) / 255) ** gamma * 255).astype("uint8")
    im = cv.LUT(im, lut)
    sigma = float(rng.uniform(0.15, 1.25))
    im = cv.GaussianBlur(im, (7, 7), sigma)
    motion = 0
    if rng.random() < 0.24:
        motion = int(rng.choice([3, 5, 7]))
        kern = np.zeros((motion, motion), np.float32)
        v = np.round(unit(rng.uniform(0, 10)) * (motion // 2)).astype(int)
        cv.line(kern, motion // 2 - v, motion // 2 + v, 1, 1)
        im = cv.filter2D(im, -1, kern / kern.sum())
    noise = float(rng.uniform(0.3, 5.8))
    cv.setRNGSeed(seed % 2147483647)
    ns = np.empty_like(im, dtype=np.int16)
    cv.randn(ns, 0, noise)
    cv.add(im, ns, dst=im, dtype=cv.CV_8U)
    # Camera color cast after grayscale optics.
    gains = rng.uniform(0.89, 1.07, 3)
    im = cv.merge(
        [cv.LUT(im, np.clip(np.arange(256) * t, 0, 255).astype("uint8")) for t in gains]
    )
    return im, {
        "effect": effect,
        "gamma": round(gamma, 3),
        "blur": round(sigma, 3),
        "motion": motion,
        "noise": round(noise, 3),
    }


def render(job):
    out, split, bi, index, seed = job
    rng = np.random.default_rng(seed)
    cv.setNumThreads(1)
    neg = bi < 0
    name = split + ("_neg" if neg else f"_b{bi}") + f"_{index:04d}"
    im = background(rng, neg)
    meta = {"name": name, "split": split, "bin": bi, "seed": seed}
    lines = []
    if not neg:
        m, az, roll, dist = camera(rng, split, bi)
        paper(im, m, rng)
        p, boxes, axes = geometry(m)
        visible = np.ones((25, 21), bool)
        rect = None
        if split == "train" and rng.random() < 0.18:
            # A small opaque rectangular occluder, excluding fully hidden points from the pose loss.
            target = int(rng.integers(25))
            k = p[target, int(rng.integers(1, 21))]
            delta = rng.uniform(0.04, 0.17, 2) * boxes[target, 2:]
            a, b = np.floor(k - delta).astype(int), np.ceil(k + delta).astype(int)
            hidden = ((p >= a) & (p < b)).all(2)
            if hidden.sum(1).max() <= 9:
                cv.rectangle(im, a, b - 1, int(rng.integers(22, 177)), -1)
                visible = ~hidden
                rect = np.r_[a, b].tolist()
        meta.update(
            az=round(az, 6),
            roll=round(roll, 6),
            distance=round(dist, 6),
            matrix=m.tolist(),
            minor_px=axes[:, 0].round(4).tolist(),
            ratios=(axes[:, 1] / axes[:, 0]).round(5).tolist(),
            occluder=rect,
            masked=int((~visible).sum()),
        )
        bnorm = boxes / np.tile(WH, 2)
        norm = p / WH
        assert np.all(norm > 0) and np.all(norm < 1)
        for xywh, pts, vis in zip(bnorm, norm, visible):
            parts = ["0", *(f"{x:.9f}" for x in xywh)]
            for (x, y), valid in zip(pts, vis):
                parts.append(f"{x:.9f} {y:.9f} 2" if valid else "0 0 0")
            lines.append(" ".join(parts))
    im, info = optics(im, rng, seed)
    quality = int(rng.integers(76, 97))
    meta.update(**info, jpeg=quality)
    assert cv.imwrite(
        str(out / "images" / split / (name + ".jpg")),
        im,
        [cv.IMWRITE_JPEG_QUALITY, quality],
    )
    (out / "labels" / split / (name + ".txt")).write_text(
        "".join(row + "\n" for row in lines)
    )
    return meta


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, default=ROOT / "data")
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--seed", type=int, default=20261213)
    p.add_argument("--tiny", action="store_true")
    a = p.parse_args()
    out = a.out
    if out.exists() and any(out.iterdir()):
        raise FileExistsError("Select an empty --out directory")
    jobs = []
    for si, (split, (n, _, _)) in enumerate(SPLITS.items()):
        for folder in ["images", "labels"]:
            (out / folder / split).mkdir(parents=True, exist_ok=True)
        n = (4 if split == "train" else 1) if a.tiny else n
        for i in range(n):
            for bi in range(6):
                jobs.append((out, split, bi, i, a.seed + si * 100000 + i * 10 + bi))
        for i in range(max(1, 6 * n // 10)):
            jobs.append((out, split, -1, i, a.seed + si * 100000 + 90000 + i))
    (out / "data.yaml").write_text(YAML)
    start = time.time()
    with Pool(a.workers) as pool, (out / "frames.jsonl").open("w") as outlog:
        for i, result in enumerate(pool.imap(render, jobs, chunksize=2), 1):
            outlog.write(json.dumps(result, separators=(",", ":")) + "\n")
            if i % 100 == 0 or i == len(jobs):
                print(i, len(jobs), round(time.time() - start, 1), flush=True)


if __name__ == "__main__":
    main()
