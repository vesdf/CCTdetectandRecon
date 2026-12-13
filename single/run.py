"""One CCT experiment. Input folder contains only the 40 PNGs. No annotation access."""

import json
import hashlib
import sys
from pathlib import Path
import cv2 as cv
import numpy as np
from one import anchor, measure, intersect, estimate, proj, SRC, GRID
from subpixel import polish
from local import localize


def solve_points(uv):
    # Normalize using just the measured point set. Neither K nor a preliminary H enters the fit.
    avg = uv.mean(0)
    vals, U = np.linalg.eigh(np.cov(uv.T))
    B = (U * np.sqrt(vals)) @ U.T
    xy = (uv - avg) @ np.linalg.inv(B).T
    return estimate(avg, B, xy)


def isolate(img, c, B):
    # Keep only the one detected tag. Use its coarse affine frame to avoid touching other tags.
    mask = np.full_like(img, 255)
    radius = np.linalg.norm(B, axis=1) * 1.20
    x0, y0 = np.maximum(np.floor(c - radius).astype(int), 0)
    x1, y1 = np.minimum(np.ceil(c + radius).astype(int), img.shape[::-1])
    y, x = np.mgrid[y0:y1, x0:x1]
    inside = (
        np.linalg.norm(
            (np.stack([x + 0.5, y + 0.5], -1) - c) @ np.linalg.inv(B).T, axis=2
        )
        < 1.17
    )
    mask[y[inside], x[inside]] = img[y[inside], x[inside]]
    return mask


def infer(img):
    score, c, B = anchor(img)
    pts = intersect(*measure(img, c, B))
    first = estimate(c, B, pts)
    _, uv = polish(img, first, c, B)
    H = solve_points(uv)
    return dict(
        score=float(score),
        seed=c,
        basis=B,
        initial_H=first,
        points=uv,
        initial_points=c + pts @ B.T,
        H=H,
    )


def test(inputs=Path("inputs"), out=Path("results")):
    out.mkdir(exist_ok=True, parents=True)
    result = []
    for file in sorted(inputs.glob("*/images/view-*.png")):
        img = cv.imread(str(file), 0)
        full = infer(img)
        masked = infer(isolate(img, full["seed"], full["basis"]))
        H = masked["H"]
        diff = np.linalg.norm(proj(full["H"], GRID) - proj(H, GRID), axis=1).max()
        local = [localize(img, H, p) for p in GRID]
        report = {
            k: (val.tolist() if isinstance(val, np.ndarray) else val)
            for k, val in masked.items()
        }
        residual = np.linalg.norm(proj(H, SRC) - masked["points"], axis=1)
        report.update(
            group=file.parents[1].name,
            file=file.name,
            sha256=hashlib.sha256(file.read_bytes()).hexdigest(),
            isolation_max_px=float(diff),
            fit_rmse=float(np.sqrt(np.mean(residual**2))),
            initial=proj(masked["initial_H"], GRID).tolist(),
            direct=proj(H, GRID).tolist(),
            local=[xy.tolist() if xy is not None else None for xy in local],
        )
        result.append(report)
        print(
            report["group"],
            file.name,
            "intersections",
            round(report["fit_rmse"], 4),
            "mask_delta",
            round(diff, 7),
            "missing",
            sum(v is None for v in local),
            flush=True,
        )
    assert len(result) == 40
    (out / "predictions.json").write_text(json.dumps(result, indent=1))


if __name__ == "__main__":
    test(*map(Path, sys.argv[1:]))
