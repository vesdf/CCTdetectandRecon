"""Independent scoring of frozen results, using projected physical centers as reference."""

from pathlib import Path
import numpy as np
import csv
import json
import sys
import zipfile
import io
import hashlib
from one import SRC, IDS, GRID, proj


def write(file, rows):
    with file.open("w", newline="", encoding="utf-8") as handle:
        table = csv.DictWriter(handle, fieldnames=list(rows[0]))
        table.writeheader()
        table.writerows(rows)


def rms(e):
    return float(np.sqrt(np.mean(np.square(e))))


def stat(e):
    e = np.asarray(e, float)
    v = e[np.isfinite(e)]
    return dict(
        n=int(e.size),
        valid=int(v.size),
        mean=float(v.mean()),
        med=float(np.median(v)),
        rmse=rms(v),
        p95=float(np.percentile(v, 95)),
        max=float(v.max()),
        **{f"lt{a}": int((v < a).sum()) for a in [0.1, 1, 2, 5, 10, 20]},
    )


def truth(base):
    gt = {}
    for name in ("Ratio", "Level"):
        archive = base / f"CCT-{name}-20.zip"
        if archive.exists():
            with zipfile.ZipFile(archive) as z:
                raw = z.read("ellipses.csv")
        else:
            raw = (base / name / "ellipses.csv").read_bytes()
        for r in csv.DictReader(io.StringIO(raw.decode("utf-8-sig"))):
            gt[name, r["file"], int(r["id"])] = np.array(
                [
                    float(r[k])
                    for k in [
                        "projected_center_x_px",
                        "projected_center_y_px",
                        "major_minor",
                        "minor_diameter_px",
                    ]
                ]
            )
    return gt


def assess(base=Path("truth"), out=Path("results")):
    data = json.loads((out / "predictions.json").read_text())
    gt = truth(base)
    methods = ["initial", "direct", "local"]
    assert len(data) == 40
    err = {m: [] for m in methods}
    points = []
    frames = []
    intersections = []
    cache = []
    groups = []
    target = []
    seed_dist = []
    for r in data:
        key = r["group"], r["file"]
        if (Path("inputs") / key[0] / "images" / key[1]).exists():
            assert (
                hashlib.sha256(
                    (Path("inputs") / key[0] / "images" / key[1]).read_bytes()
                ).hexdigest()
                == r["sha256"]
            )
        truthpts = np.stack([gt[key + (i,)] for i in IDS])
        ref = truthpts[:, :2]
        anchor = gt[key + (25,)]
        center = proj(np.array(r["H"]), [0.0, 0.0])
        seed_dist.append(np.linalg.norm(center - anchor[:2]))
        groups.append(key[0])
        group = "Level" if key[0] == "Level" else f"Ratio-{anchor[2]:.0f}"
        target.append(group)
        obs = dict(
            group=key[0],
            file=key[1],
            anchor_id=25,
            anchor_ratio=anchor[2],
            anchor_minor_px=anchor[3],
            center_err=seed_dist[-1],
            fit_rmse=r["fit_rmse"],
            isolation_max_px=r["isolation_max_px"],
        )
        inter = np.array(r["points"])
        reproj = proj(np.array(r["H"]), SRC)
        for k in range(20):
            intersections.append(
                dict(
                    group=key[0],
                    file=key[1],
                    ring="inner" if k < 10 else "outer",
                    spoke=k % 10,
                    x_R=SRC[k, 0],
                    y_R=SRC[k, 1],
                    x_px=inter[k, 0],
                    y_px=inter[k, 1],
                    reproj_error_px=np.linalg.norm(reproj[k] - inter[k]),
                )
            )
        for m in methods:
            pred = np.array([p if p is not None else [np.nan, np.nan] for p in r[m]])
            e = np.linalg.norm(pred - ref, axis=1)
            err[m].append(e)
            t = stat(e)
            for metric in ["valid", "rmse", "med", "p95", "max", "lt1", "lt5", "lt10"]:
                obs[m + "_" + metric] = t[metric]
        frames.append(obs)
        view = {
            k: r[k]
            for k in [
                "group",
                "file",
                "points",
                "initial_points",
                "initial",
                "direct",
                "local",
                "fit_rmse",
            ]
        }
        view.update(gt=ref.tolist(), center=anchor[:2].tolist(), ratio=anchor[2])
        cache.append(view)
        for j, k in enumerate(IDS):
            row = dict(
                group=key[0],
                file=key[1],
                id=int(k),
                dx_R=GRID[j, 0],
                dy_R=GRID[j, 1],
                gt_x=ref[j, 0],
                gt_y=ref[j, 1],
                ratio=truthpts[j, 2],
                minor_px=truthpts[j, 3],
            )
            for m in methods:
                val = r[m][j]
                row[m + "_x"], row[m + "_y"] = val if val is not None else (None, None)
                row[m + "_error_px"] = err[m][-1][j]
            points.append(row)
    assert len(set((p["group"], p["file"], p["id"]) for p in points)) == 960
    summary = {
        "anchor_center": stat(seed_dist),
        "fit_RMSE": rms([r["fit_rmse"] for r in data]),
        "max_mask_change": max(r["isolation_max_px"] for r in data),
    }
    group_table = []
    per_id = []
    for m in methods:
        e = np.array(err[m])
        print(m, stat(e))
        summary[m] = stat(e)
        summary[m]["full_views_below"] = {
            str(a): int((e.max(1) < a).sum()) for a in [0.1, 1, 2, 5, 10, 20]
        }
        i, j = np.unravel_index(np.nanargmax(e), e.shape)
        summary[m]["worst"] = [data[i]["group"], data[i]["file"], int(IDS[j])]
        print(summary[m]["full_views_below"], summary[m]["worst"])
        for title, idx in [
            ("all", np.ones(len(data), bool)),
            ("Level", np.array(groups) == "Level"),
            ("Ratio", np.array(groups) == "Ratio"),
        ] + [
            ("Ratio-" + str(n), np.array(target) == "Ratio-" + str(n))
            for n in [3, 4, 5, 6, 8]
        ]:
            group_table.append(dict(group=title, method=m, **stat(e[idx])))
        for title, idx in [("adjacent", [15, 23, 27, 35]), ("corners", [1, 9, 41, 49])]:
            summary[m][title] = stat(e[:, np.isin(IDS, idx)])
            print(title, summary[m][title]["rmse"])
        for j, k in enumerate(IDS):
            per_id.append(dict(id=int(k), method=m, **stat(e[:, j])))
    write(out / "errors.csv", points)
    write(out / "per_image.csv", frames)
    write(out / "per_id.csv", per_id)
    write(out / "groups.csv", group_table)
    write(out / "intersections.csv", intersections)
    (out / "summary.json").write_text(json.dumps(summary, indent=2))
    (out / "viewer_data.json").write_text(
        json.dumps(
            dict(views=cache, summary=summary, ids=IDS.tolist()), separators=(",", ":")
        )
    )


if __name__ == "__main__":
    assess(*map(Path, sys.argv[1:]))
