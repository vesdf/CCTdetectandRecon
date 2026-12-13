"""Run AFTER reconstruction. Truth is only loaded in this evaluation script."""

import csv
import json
import sys
import numpy as np
from pathlib import Path
from solve import table


def rmse(q):
    return float(np.sqrt(np.mean(np.square(q))))


def stats(q):
    return dict(
        count=len(q),
        median=float(np.median(q)),
        rmse=rmse(q),
        p95=float(np.percentile(q, 95)),
        maximum=float(max(q)),
    )


def evaluate(ratio, level, out=Path("result")):
    gt = {}
    centers = {}
    cameras = {}
    for mode, src in [("Ratio", ratio), ("Level", level)]:
        for d in csv.DictReader(open(src / "ellipses.csv")):
            xy = [float(d["projected_center_" + a + "_px"]) for a in "xy"]
            k = int(d["id"])
            gt[mode, d["file"], k] = (
                np.array(xy),
                float(d["major_minor"]),
                float(d["minor_diameter_px"]),
            )
            centers[k] = np.array([float(d["world_" + a + "_H"]) for a in "xyz"])
        for d in json.loads((src / "cameras.json").read_text())["views"]:
            cameras[mode + "/" + d["file"]] = np.array(d["position"])
    observations = []
    for row in csv.DictReader(open(out / "detections.csv")):
        pos, r, b = gt[row["group"], row["file"], int(row["id"])]
        for key, pre in [("before_px", "ellipse_"), ("after_px", "")]:
            row[key] = float(
                np.linalg.norm(
                    pos - np.array([float(row[pre + a + "_px"]) for a in "xy"])
                )
            )
        row.update(true_ratio=r, true_minor_px=b)
        observations.append(row)
    table(out / "errors_2d.csv", observations)
    scene = json.loads((out / "scene.json").read_text())
    cct = scene["cct"]
    for row in cct:
        for key, pre in [("before_H", "uncorrected_"), ("after_H", "")]:
            row[key] = float(
                np.linalg.norm(
                    centers[row["id"]] - np.array([row[pre + a + "_H"] for a in "xyz"])
                )
            )
    table(out / "errors_3d.csv", cct)
    e = [np.linalg.norm(cameras[c["image"]] - c["center"]) for c in scene["cameras"]]
    report = {
        "n_truth": len(gt),
        "within_1px_correct_id": sum(r["after_px"] < 1 for r in observations),
        "camera_error_H": stats(e),
        "error_2d": {
            k: stats([r[k] for r in observations]) for k in ["before_px", "after_px"]
        },
        "error_3d": {k: stats([r[k] for r in cct]) for k in ["before_H", "after_H"]},
    }
    groups = []
    for a, b in [(1, 3), (3, 4), (4, 5), (5, 6), (6, 8), (8, 10)]:
        subset = [r for r in observations if a <= r["true_ratio"] < b]
        groups.append(
            dict(
                ratio_from=a,
                ratio_until=b,
                n=len(subset),
                minor_median_px=np.median([r["true_minor_px"] for r in subset]),
                before_rmse_px=rmse([r["before_px"] for r in subset]),
                after_rmse_px=rmse([r["after_px"] for r in subset]),
            )
        )
    table(out / "bins.csv", groups)
    (out / "summary.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    evaluate(Path(sys.argv[1]), Path(sys.argv[2]))
