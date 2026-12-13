"""CCT detection on the supplied ideal rectilinear scene. No CCT grid coordinates used."""

from pathlib import Path
import json
import sys
import cv2 as cv
import numpy as np

cv.setNumThreads(1)


def decode_cct(bits):
    """Smallest unsigned codeword under circular shifts, black = 1."""
    if len(bits) != 10 or any(bit not in "01" for bit in bits):
        raise ValueError("CCT must contain ten binary digits")
    return min(int(bits[i:] + bits[:i], 2) for i in range(10))


def warp(H, p):
    q = p @ H[:, :2].T + H[:, 2]
    return q[..., :2] / q[..., 2:]


def candidates(img, G):
    # Use isolated black cores as seeds. Filter in the rectified plane.
    cs, tree = cv.findContours(
        (img < 123).astype("uint8"), cv.RETR_TREE, cv.CHAIN_APPROX_NONE
    )
    if tree is None:
        return
    for pts, h in zip(cs, tree[0]):
        if (
            h[2] != -1
            or not 20 <= len(pts) < 900
            or cv.contourArea(pts, oriented=True) >= -20
        ):
            continue
        pts = pts[:, 0].astype(float) + 0.5
        xy = warp(G, pts)
        if not np.isfinite(xy).all():
            continue
        x, y = xy.mean(axis=0)
        if not (-1.6 < x < 0.02 and abs(y) < 0.6):
            continue
        (x, y), (s, long_axis), _ = cv.fitEllipse(xy.astype("f"))
        if not 0.029 < s < 0.054 or long_axis > 1.32 * s:
            continue
        yield np.array([x, y])


def circle(img, H, G, seed):
    # In this design, the nominal ring radius in units of the panel edge is .0704.
    # Select dark pixels near the rim. Correct the area measure for foreshortening.
    r = 0.0704
    poly = warp(H, seed + 1.14 * r * np.array([[-1, -1], [-1, 1], [1, 1], [1, -1]]))
    x0, y0 = np.maximum(np.floor(poly.min(axis=0)).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(poly.max(axis=0)).astype(int), img.shape[::-1])
    cut = img[y0:y1, x0:x1]
    jy, jx = np.where(cut < 231)
    if len(jx) < 50:
        return
    uv = np.column_stack([jx + x0 + 0.5, jy + y0 + 0.5])
    xy = warp(G, uv)
    rel = (xy - seed) / r
    rad = np.linalg.norm(rel, axis=1)
    mask = (rad > 0.913) & (rad < 1.09)
    if mask.sum() < 70:
        return
    pts = rel[mask]
    pix = uv[mask]
    den = np.abs(pix @ G[2, :2] + G[2, 2])
    strength = np.clip((255.0 - cut[jy[mask], jx[mask]]) / 242.0, 0, 1)
    weights = strength * (np.median(den) / den) ** 3
    angles = np.arctan2(pts[:, 1], pts[:, 0])
    if (
        np.histogram(angles, bins=24, range=(-np.pi, np.pi), weights=weights)[0] > 1
    ).sum() < 21:
        return
    # Fit a general conic in local coordinates. No ground-truth center constraints.
    x, y = pts.T
    M = np.c_[x * x, 2 * x * y, y * y, 2 * x, 2 * y]
    w = np.sqrt(weights)
    a, b, c, d, e = np.linalg.lstsq(M * w[:, None], w, rcond=None)[0]
    Q = np.array([[a, b, d], [b, c, e], [d, e, -1.0]])
    if min(np.linalg.eigvalsh(Q[:2, :2])) < 0.75:
        return
    S = G.copy()
    S[:2] = (S[:2] - seed[:, None] * G[2]) / r
    Qimg = S.T @ Q @ S
    raw = -np.linalg.solve(Qimg[:2, :2], Qimg[:2, 2])
    # Rectified conic center, mapped back. Equivalent to the pole of the horizon.
    local = -np.linalg.solve(Q[:2, :2], Q[:2, 2])
    if np.linalg.norm(local) > 0.04:
        return  # Seed must also be the isolated central disk.
    physical = seed + r * local
    correct = warp(H, physical)
    size = np.sqrt((1 - local @ Q[:2, 2]) / np.linalg.eigvalsh(Q[:2, :2])).mean()
    # The zero direction follows the edges of the panel. Black is bit 1.
    theta = (np.arange(10)[:, None] + np.linspace(0.32, 0.68, 5)) * np.pi / 5
    vec = np.stack((np.sin(theta), np.cos(theta)), axis=-1)
    grid = (
        physical + vec[:, :, None, :] * np.linspace(0.59, 0.75, 5)[:, None] * r * size
    )
    uv = warp(H, grid).reshape(10, -1, 2).astype("f") - 0.5
    values = np.median(cv.remap(img, uv, None, cv.INTER_LINEAR), axis=1)
    bits = "".join("1" if v < 128 else "0" for v in values)
    ident = decode_cct(bits)
    if ident < 1 or ident > 49 or ident % 2 == 0:
        return
    return dict(
        id=ident,
        center=correct.tolist(),
        raw=raw.tolist(),
        bits=bits,
        contrast=float(min(abs(values - 128))),
        conic=Qimg.tolist(),
        axis_ratio=float(np.sqrt(np.linalg.cond(Qimg[:2, :2]))),
    )


def detect(img, P):
    H = P[:, [0, 1, 3]]
    G = np.linalg.inv(H)
    found = []
    for seed in candidates(img, G):
        rec = circle(img, H, G, seed)
        if rec:
            found.append(rec)
    return found


def run(src, out):
    for v in json.loads((src / "cameras.json").read_text())["views"]:
        imgpath = src / "images" / v["file"]
        img = cv.imread(str(imgpath), 0)
        file = out / (imgpath.name + ".json")
        rec = json.loads(file.read_text())
        reports = detect(img, np.array(rec["P"]))
        rec["detections"] = reports
        ids = [m["id"] for m in reports]
        print(
            out,
            imgpath.name,
            len(ids),
            "missing",
            sorted(set(range(1, 50, 2)) - set(ids)),
            "duplicates",
            [i for i in set(ids) if ids.count(i) > 1],
            flush=True,
        )
        file.write_text(json.dumps(rec))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
