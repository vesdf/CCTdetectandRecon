"""Audit all images and poses using an independent circle sampler and one-marker homographies."""

import argparse
import hashlib
import json
from collections import Counter
from pathlib import Path

import cv2 as cv
import numpy as np
from PIL import Image

from generate import BINS, ROOT, SPLITS, H, W


def audit(data, tiny=False):
    seen = set()
    records = [
        json.loads(line) for line in (data / "frames.jsonl").read_text().splitlines()
    ]
    stats = {}
    max_h = max_box = max_kp = 0.0
    counts = Counter()
    effects = Counter()
    ratios = []
    minors = []
    theta = np.arange(10) * np.pi / 5
    model = np.vstack(
        [
            np.zeros((1, 2)),
            *[np.c_[r * np.sin(theta), -r * np.cos(theta)] for r in [0.492, 0.849]],
        ]
    )
    grid = np.mgrid[0:5, 0:5].reshape(2, -1)[::-1].T - [2, 2]
    grid = grid * [0.208, 0.1884] / 0.0704
    t = np.arange(768) * np.pi / 384
    ring = grid[:, None, :] + 1.017 * np.stack([np.sin(t), np.cos(t)], axis=1)

    def project(points, m):
        return cv.perspectiveTransform(points.reshape(-1, 1, 2), m).reshape(
            points.shape
        )

    for r in records:
        name, s, bi = r["name"], r["split"], r["bin"]
        img = data / "images" / s / (name + ".jpg")
        label = data / "labels" / s / (name + ".txt")
        digest = hashlib.sha256(img.read_bytes()).hexdigest()
        assert digest not in seen, name
        seen.add(digest)
        with Image.open(img) as im:
            assert im.size == (W, H)
            im.verify()
        counts[s, bi] += 1
        effects[r["effect"]] += 1
        x = stats.setdefault(
            s,
            {
                "positive": 0,
                "negative": 0,
                "occluded_images": 0,
                "masked_keypoints": 0,
                "instances": 0,
            },
        )
        if bi < 0:
            assert not label.read_text().strip()
            x["negative"] += 1
            continue
        x["positive"] += 1
        _, lo, hi = SPLITS[s]
        assert lo - 1e-5 <= r["az"] % 30 <= hi + 1e-5
        assert BINS[bi] <= r["ratios"][12] < BINS[bi + 1]
        ratios.extend(r["ratios"])
        minors.extend(r["minor_px"])
        y = np.loadtxt(label, ndmin=2)
        assert y.shape == (25, 68) and np.all(y[:, 0] == 0)
        assert np.isfinite(y).all()
        x["instances"] += len(y)
        xy, wh = np.split(y[:, 1:5] * [W, H, W, H], 2, axis=1)
        assert (
            (wh > 0).all()
            and (xy - wh / 2 >= 0).all()
            and (xy + wh / 2 <= [W, H]).all()
        )
        xyz = y[:, 5:].reshape(25, 21, 3)
        p = xyz[:, :, :2] * [W, H]
        vis = xyz[:, :, 2] == 2
        assert (~vis).sum() == r["masked"] and np.all(xyz[~vis] == 0)
        x["masked_keypoints"] += r["masked"]
        x["occluded_images"] += int(r["masked"] > 0)
        m = np.array(r["matrix"]) @ np.diag([0.0704, 0.0704, 1.0])
        gt = project(grid[:, None] + model, m)
        if r["occluder"] is not None:
            x1, y1, x2, y2 = r["occluder"]
            hidden = ((gt >= [x1, y1]) & (gt < [x2, y2])).all(2)
            assert (hidden == ~vis).all()
        assert np.all(p[vis] > 0) and np.all(p[vis] < [W, H])
        max_kp = max(max_kp, float(np.linalg.norm(gt[vis] - p[vis], axis=1).max()))
        edge = project(ring, m)
        max_box = max(
            max_box,
            float(abs(edge.min(1) - xy + wh / 2).max()),
            float(abs(edge.max(1) - xy - wh / 2).max()),
        )
        keep = vis[12, 1:]
        anchor = p[12, 1:][keep]
        avg = anchor.mean(0)
        fit, _ = cv.findHomography(model[1:][keep], anchor - avg, 0)
        valid = vis[:, 0]
        valid[12] = False
        max_h = max(
            max_h,
            float(
                np.linalg.norm(
                    project(grid[valid], fit) + avg - p[valid, 0], axis=1
                ).max()
            ),
        )
    for s, (n, _, _) in SPLITS.items():
        if tiny:
            n = 4 if s == "train" else 1
        assert all(counts[s, b] == n for b in range(6))
        assert counts[s, -1] == max(1, 6 * n // 10)
        for folder, ext in [("images", "jpg"), ("labels", "txt")]:
            assert (
                len(list((data / folder / s).glob("*." + ext))) == n * 6 + counts[s, -1]
            )
    assert max_kp < 0.00001 and max_box < 0.01 and max_h < 0.05, (
        max_kp,
        max_box,
        max_h,
    )
    summary = {
        "splits": stats,
        "images": len(seen),
        "instances": len(ratios),
        "keypoint_slots": len(ratios) * 21,
        "keypoints_supervised": len(ratios) * 21
        - sum(v["masked_keypoints"] for v in stats.values()),
        "ratio_range": [min(ratios), max(ratios)],
        "minor_range_px": [min(minors), max(minors)],
        "illumination": effects,
        "bin_edges": BINS,
        "central_code_per_bin": [sum(counts[s, b] for s in SPLITS) for b in range(6)],
        "max_keypoint_check_px": max_kp,
        "max_bbox_check_px": max_box,
        "max_H_label_consistency_px": max_h,
    }
    print(json.dumps(summary, indent=2))
    (data / "audit.json").write_text(json.dumps(summary, indent=2) + "\n")


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--data", type=Path, default=ROOT / "data")
    p.add_argument("--tiny", action="store_true")
    args = p.parse_args()
    audit(args.data, args.tiny)
