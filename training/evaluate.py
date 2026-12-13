"""Evaluate fixed-index CCT pose predictions and an optional known-anchor H diagnostic."""

import argparse
import json
from pathlib import Path

import cv2
import numpy as np

from make_rois import refine
from train import ROOT, get_yolo

# Board coordinates: +x right, +y down. The origins are at ID 25.
a = np.arange(10) * np.pi / 5
d = np.column_stack((np.sin(a), -np.cos(a)))
template = np.vstack((0.492 * d, 0.849 * d))
centers = (
    np.array([[(j - 2) * 0.208, (i - 2) * 0.1884] for i in range(5) for j in range(5)])
    / 0.0704
)
others = np.arange(25) != 12


def read_labels(path, size):
    if not path.stat().st_size:
        return np.empty((0, 4)), np.empty((0, 21, 2))
    data = np.loadtxt(path, dtype=np.float64, ndmin=2)
    assert data.shape == (25, 68)
    assert np.all(data[:, 0] == 0)
    box = data[:, 1:5].reshape(-1, 2, 2) * size
    box = np.concatenate(
        [box[:, 0] - 0.5 * box[:, 1], box[:, 0] + 0.5 * box[:, 1]], axis=1
    )
    kp = data[:, 5:].reshape(-1, 21, 3)
    assert np.all(kp[:, :, 2] == 2) and np.all(
        (kp[:, :, :2] >= 0) & (kp[:, :, :2] <= 1)
    )
    return box, kp[:, :, :2] * size


def extrapolate(kp, conf):
    # Only the 20 predicted intersections of the anchor are used to estimate H.
    good = (conf[1:] >= 0.5) & np.isfinite(kp[1:]).all(1)
    if good.sum() < 8:
        return None
    q = kp[1:][good].astype(float)
    origin = q.mean(0)
    h, inliers = cv2.findHomography(template[good], q - origin, cv2.RANSAC, 3.0)
    if h is None or inliers is None or inliers.sum() < 8:
        return None
    keep = np.where(good)[0][inliers.ravel().astype(bool)]
    if np.unique(keep % 10).size < 4 or np.linalg.matrix_rank(h) < 3:
        return None
    homogeneous = np.c_[centers[others], np.ones(24)] @ h.T
    if not np.isfinite(homogeneous).all() or np.min(homogeneous[:, 2]) <= 1e-8:
        return None
    return homogeneous[:, :2] / homogeneous[:, 2:] + origin


def matched_pairs(box, pred, scores):
    # One-to-one detection matches, descending box confidence and highest unused IoU.
    free = np.ones(len(box), dtype=bool)
    for j in np.argsort(-scores):
        b = pred[j]
        inter = np.maximum(
            0, np.minimum(box[:, 2:], b[2:]) - np.maximum(box[:, :2], b[:2])
        ).prod(1)
        union = (box[:, 2:] - box[:, :2]).prod(1) + (b[2:] - b[:2]).prod() - inter
        iou = np.where(free, inter / np.maximum(union, 1e-8), -1)
        i = int(np.argmax(iou))
        if iou[i] >= 0.5:
            free[i] = False
            yield i, j


def stats(x):
    if not len(x):
        return {"n": 0}
    e = np.array(x, dtype=float).reshape(-1)
    return {
        "n": len(e),
        "rmse_px": float(np.sqrt(np.mean(e**2))),
        "median_px": float(np.median(e)),
        "p95_px": float(np.percentile(e, 95)),
        "within_2px": float(np.mean(e <= 2)),
        "within_5px": float(np.mean(e <= 5)),
    }


def score(args):
    model = get_yolo()(args.weights)
    assert list(model.model.kpt_shape) == [21, 3]
    roi = get_yolo()(args.roi_weights) if args.roi_weights else None
    if roi is not None:
        assert list(roi.model.kpt_shape) == [21, 3]
    files = sorted(
        p
        for p in (args.data / "images" / args.split).iterdir()
        if p.suffix.lower() in {".png", ".jpg", ".jpeg"}
    )
    assert files
    centers_err, intersections_err, herr = [], [], []
    num_det = num_anchor = raw_matches = 0
    per_keypoint = [[] for k in range(21)]
    details = []
    n_gt = n_neg = negative_images_with_boxes = detections_on_empty = 0
    poses_total = 0
    quality = {}
    bins = {}
    metadata = args.data / "frames.jsonl"
    if metadata.exists():
        quality = {
            r["name"]: r["bin"]
            for r in map(json.loads, metadata.read_text().splitlines())
        }
    for i in range(-1, 6):
        bins[i] = {"target_count": 0, "errors": [], "sectors": []}

    for f in files:
        result = (
            model.predict(
                str(f),
                device=args.device,
                imgsz=args.imgsz,
                conf=args.conf,
                iou=0.7,
                verbose=False,
                save=False,
            )[0]
            .cpu()
            .numpy()
        )
        boxes = result.boxes.xyxy
        keypoints = result.keypoints.data
        scores = result.boxes.conf
        num_det += len(scores)
        selected = (
            refine(roi, result.orig_img, boxes, args.device, args.roi_imgsz)
            if roi is not None
            else dict(enumerate(keypoints))
        )
        gtbox, gtk = read_labels(
            args.data / "labels" / args.split / (f.stem + ".txt"),
            result.orig_shape[::-1],
        )
        poses_total += len(selected)
        n_gt += len(gtbox)
        if len(gtbox) == 0:
            detections_on_empty += len(scores)
            n_neg += 1
            negative_images_with_boxes += int(len(scores) > 0)
            details.append(
                {
                    "image": f.name,
                    "predictions": len(scores),
                    "matches": 0,
                    "negative": True,
                }
            )
            continue
        group = bins[quality.get(f.stem, -1)]
        group["target_count"] += len(gtbox)
        pairs = list(matched_pairs(gtbox, boxes, scores))
        raw_matches += len(pairs)
        pairs = [(i, j) for i, j in pairs if j in selected]
        item = {
            "image": f.name,
            "predictions": len(scores),
            "matches": len(pairs),
            "anchor_matched": False,
            "H_accepted": False,
        }
        for i, j in pairs:
            # All 21 outputs count in coordinate error, even at low point confidence.
            kp = selected[j][:, :2]
            e = np.linalg.norm(kp - gtk[i], axis=1)
            group["errors"].append(e[0])
            group["sectors"].extend(e[1:])
            centers_err.append(e[0])
            intersections_err.extend(e[1:])
            for k, err in enumerate(e):
                per_keypoint[k].append(err)
            if i == 12:
                # Ground truth used for association, not coordinate estimation. No ID decoder here.
                num_anchor += 1
                item["anchor_matched"] = True
                hp = extrapolate(kp, selected[j][:, 2])
                if hp is not None:
                    he = np.linalg.norm(hp - gtk[others, 0], axis=1)
                    item["H_accepted"] = True
                    item["H_rmse_px"] = float(np.sqrt(np.mean(he**2)))
                    herr.extend(he)
        details.append(item)
    return {
        "split": args.split,
        "roi_stage": roi is not None,
        "roi_imgsz": args.roi_imgsz if roi else None,
        "detector_matched": raw_matches,
        "imgsz": args.imgsz,
        "box_conf": args.conf,
        "box_iou_match": 0.5,
        "images": len(files),
        "gt": n_gt,
        "blank_images": n_neg,
        "blank_images_with_detections": negative_images_with_boxes,
        "box_predictions_on_blank_images": detections_on_empty,
        "pose_predictions": poses_total,
        "pose_precision": len(centers_err) / poses_total if poses_total else None,
        "by_center_ratio_bin": {
            str(k): {
                "gt": g["target_count"],
                "K0": stats(g["errors"]),
                "K1_K20": stats(g["sectors"]),
            }
            for k, g in bins.items()
            if g["target_count"]
        },
        "predictions": num_det,
        "matched": len(centers_err),
        "recall": len(centers_err) / max(1, n_gt),
        "precision": raw_matches / num_det if num_det else None,
        "detector_recall": raw_matches / max(1, n_gt),
        "matched_K0": stats(centers_err),
        "matched_K1_K20": stats(intersections_err),
        "inner_K1_K10": stats([x for k in per_keypoint[1:11] for x in k]),
        "outer_K11_K20": stats([x for k in per_keypoint[11:] for x in k]),
        "per_keypoint": {f"K{k}": stats(v) for k, v in enumerate(per_keypoint)},
        "oracle_ID25_matched": num_anchor,
        "oracle_ID25_H_accepted": len(herr) // 24,
        "oracle_ID25_H_24": stats(herr),
        "per_image": details,
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=ROOT / "data")
    p.add_argument("--weights", type=Path)
    p.add_argument("--roi-weights", type=Path, help="optional second-stage pose model")
    p.add_argument("--roi-imgsz", type=int, default=256)
    p.add_argument("--device", default="cpu")
    p.add_argument("--imgsz", type=int, default=1280)
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--split", choices=["val", "test"], default="val")
    p.add_argument("--out", type=Path)
    args = p.parse_args()
    if not args.weights:
        p.error("pass --weights")
    metrics = score(args)
    s = json.dumps(metrics, indent=2, allow_nan=False)
    print(
        json.dumps(
            {
                k: v
                for k, v in metrics.items()
                if k not in ("per_keypoint", "per_image", "by_center_ratio_bin")
            },
            indent=2,
        )
    )
    if args.out:
        args.out.write_text(s + "\n", encoding="utf-8")
