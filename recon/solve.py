"""Multi-view triangulation with an AprilTag reference and two separate ArUco panels."""

import json
import csv
from pathlib import Path
from collections import defaultdict
from scipy.optimize import least_squares
import numpy as np
from markers import corners, board

SHIFT = np.array([1.18, 0.5, 0.0])  # conversion to dataset coordinate origin


def triang(track):
    if len(track) < 2:
        raise ValueError("Triangulation needs at least two distinct views")
    pts = np.array([i[1] for i in track])
    P = np.array([i[0] for i in track])
    A = (P[:, :2, :] - pts[:, :, None] * P[:, 2:, :]).reshape(-1, 4)
    A /= np.linalg.norm(A[:, :3], axis=1, keepdims=True)
    v = np.linalg.svd(A, full_matrices=False)[2][-1]

    def err(x):
        co = P @ np.r_[x, 1.0]
        return (co[:, :2] / co[:, 2:] - pts).ravel()

    x = least_squares(err, v[:3] / v[3], loss="soft_l1", f_scale=0.25).x
    assert np.all((P @ np.r_[x, 1.0])[:, 2] > 0)
    return x + SHIFT, np.linalg.norm(err(x).reshape(-1, 2), axis=1)


def fit_plate(xyz):
    xy = (
        np.array([[i % 3 - 1, i // 3 - 1] for i in range(9)])[:, None, :]
        + corners * 0.747
    ).reshape(-1, 2) / 3.08
    ctr = xyz.mean(axis=0)
    U, D, Vt = np.linalg.svd(xy.T @ (xyz - ctr), full_matrices=False)
    ax = U @ Vt
    norm = np.cross(ax[1], ax[0])
    size = D.sum() / (xy**2).sum()
    return dict(
        center=ctr.tolist(),
        normal=norm.tolist(),
        corners=(ctr + size * corners @ ax).tolist(),
        side=float(size),
        tilt_deg=float(np.degrees(np.arccos(norm[2]))),
    )


def table(path, rows):
    with open(path, "w", newline="", encoding="utf-8") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def solve(out=Path("result")):
    out.mkdir(exist_ok=True)
    tags = defaultdict(list)
    cct = defaultdict(list)
    raw = defaultdict(list)
    records = []
    cameras = []
    for group in ["Ratio", "Level"]:
        for file in sorted(Path(group).glob("*.png.json")):
            view = json.loads(file.read_text())
            P = np.array(view["P"])
            C = np.array(view["C"]) + SHIFT
            camera_id = group + "/" + file.stem
            cameras.append(
                dict(
                    image=camera_id,
                    center=C.tolist(),
                    R=view["R"],
                    tag_mean_px=view["tag_error"],
                )
            )
            ids = [d["id"] for d in view["detections"]]
            if len(set(ids)) != len(ids):
                raise ValueError("ambiguous ID in " + camera_id)
            for d in view["detections"]:
                raw[d["id"]].append((P, d["raw"]))
                cct[d["id"]].append((P, d["center"]))
                records.append(
                    dict(
                        group=group,
                        file=file.stem,
                        id=d["id"],
                        code=d["bits"],
                        x_px=d["center"][0],
                        y_px=d["center"][1],
                        ellipse_x_px=d["raw"][0],
                        ellipse_y_px=d["raw"][1],
                        measured_ring_ratio=d["axis_ratio"],
                    )
                )
            for k, quad in view["aruco"].items():
                for j, pt in enumerate(quad):
                    tags[int(k), j].append((P, pt))
    if set(cct) != set(range(1, 50, 2)):
        raise ValueError("Incomplete CCT grid or unexpected ID. Check the input views.")
    if len(tags) != 72:
        raise ValueError("Both ArUco boards must be observed.")
    table(
        out / "detections.csv",
        sorted(records, key=lambda r: (r["group"], r["file"], r["id"])),
    )
    cloud = []
    residuals = []
    for k in sorted(cct):
        pt, err = triang(cct[k])
        naive, _ = triang(raw[k])
        residuals.extend(err.tolist())
        cloud.append(
            dict(
                id=k,
                views=len(err),
                x_H=pt[0],
                y_H=pt[1],
                z_H=pt[2],
                rmse_px=np.sqrt(np.mean(err**2)),
                uncorrected_x_H=naive[0],
                uncorrected_y_H=naive[1],
                uncorrected_z_H=naive[2],
            )
        )
    table(out / "cct_3d.csv", cloud)
    xyz = np.array([[triang(tags[k, j])[0] for j in range(4)] for k in range(18)])
    sides = [fit_plate(xyz[i : i + 9].reshape(-1, 3)) for i in (0, 9)]
    angle = 180 - np.degrees(np.arccos(np.dot(sides[0]["normal"], sides[1]["normal"])))
    floor = np.array([[r["x_H"], r["y_H"], r["z_H"]] for r in cloud])
    _, _, v = np.linalg.svd(floor - floor.mean(axis=0), full_matrices=False)
    n = v[-1] * np.sign(v[-1, 2])
    # Fit grid over the reconstructed points only for rendering and spacing checks.
    idx = np.array([[i % 5 - 2, i // 5 - 2, 1] for i in range(25)])
    U, V, O = np.linalg.lstsq(idx, floor, rcond=None)[0]
    base = O + corners @ np.stack((U, V)) * 5
    large = SHIFT + [0, 0, 0.5] + corners @ np.array([[0, -1, 0], [0, 0, -1]])
    scene = dict(
        cct=cloud,
        aruco=xyz.tolist(),
        plates=sides,
        interior_deg=angle,
        april=(board(range(25)) + SHIFT).reshape(-1, 4, 3).tolist(),
        large=large.tolist(),
        estimated_grid_extent=base.tolist(),
        cameras=cameras,
        grid_spacing=[np.linalg.norm(U), np.linalg.norm(V)],
        grid_normal=n.tolist(),
        grid_plane_rms=np.sqrt(np.mean(((floor - floor.mean(axis=0)) @ n) ** 2)),
        reprojection_rmse=np.sqrt(np.mean(np.square(residuals))),
    )
    (out / "scene.json").write_text(json.dumps(scene, indent=2))
    with open(out / "sparse.ply", "w") as f:
        parts = [
            (floor, "0 151 160"),
            (xyz.reshape(-1, 3), "224 111 45"),
            (np.array(scene["april"]).reshape(-1, 3), "72 106 190"),
        ]
        print(
            "ply\nformat ascii 1.0\ncomment H units. Teal CCT, orange ArUco, blue fixed AprilTag reference.\nelement vertex",
            sum(len(arr) for arr, c in parts),
            file=f,
        )
        print(
            "property double x\nproperty double y\nproperty double z\nproperty uchar red\nproperty uchar green\nproperty uchar blue\nend_header",
            file=f,
        )
        for arr, c in parts:
            for row in arr:
                print(*row, c, file=f)
    print(
        "sides",
        sides,
        "inner angle",
        angle,
        "grid",
        scene["grid_spacing"],
        "rmse(px)",
        scene["reprojection_rmse"],
    )


if __name__ == "__main__":
    solve()
