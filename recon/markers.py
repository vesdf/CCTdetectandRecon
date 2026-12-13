from pathlib import Path
import cv2 as cv
import numpy as np
import json
import sys

cv.setNumThreads(1)
A = cv.aruco
corners = np.array([[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]])


def board(ids):
    # Origin is the middle of the lower edge of the vertical panel. Unit = panel side.
    m = np.array([[(i % 5 - 2), (i // 5 - 2)] for i in ids])
    p = (m[:, None, :] + 0.777 * corners) / 5.08
    y, z = -p.reshape(-1, 2).T
    return np.column_stack([0 * y, y, z + 0.5])


def detector(dic):
    p = A.DetectorParameters()
    p.adaptiveThreshWinSizeMax = 43
    p.adaptiveThreshWinSizeStep = 10
    p.minMarkerPerimeterRate = 0.012
    p.minCornerDistanceRate = 0.015
    return A.ArucoDetector(A.getPredefinedDictionary(dic), p)


def refine(img, quad):
    # Fit straight lines to the four outside edges of each marker. Convert from
    # OpenCV pixel centers to continuous coordinates from the upper left edge.
    q = np.asarray(quad, dtype=float).reshape(-1, 4, 2)
    e = np.roll(q, -1, axis=1) - q
    n = e[:, :, [1, 0]] * [-1.0, 1.0]
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    delta = np.arange(-3.0, 3.01, 0.25)
    path = q[:, :, None, :] + np.linspace(0.14, 0.86, 51)[:, None] * e[:, :, None, :]
    sample = path[:, :, :, None, :] + delta[:, None] * n[:, :, None, None, :]
    u, v = sample.reshape(-1, len(delta), 2).astype("f").transpose(2, 0, 1)
    val = cv.remap(img, u, v, cv.INTER_LINEAR).astype(float).reshape(sample.shape[:-1])
    wt = (-np.diff(val, axis=3)).clip(0)
    dist = (wt @ (delta[1:] - 0.125)) / (wt.sum(axis=-1) + 1.0e-8)
    pts = path + dist[:, :, :, None] * n[:, :, None, :]
    centers = pts.mean(axis=2, keepdims=True)
    _, _, V = np.linalg.svd(pts - centers, full_matrices=False)
    normal = V[:, :, -1, :]
    L = np.concatenate(
        [normal, -(normal * centers[:, :, 0, :]).sum(axis=2, keepdims=True)], axis=2
    )
    pt = np.cross(np.roll(L, 1, axis=1), L)
    return pt[:, :, :2] / pt[:, :, 2:] + 0.5


def find(d, img, sz):
    quads, ids, _ = d.detectMarkers(img)
    if ids is None:
        raise ValueError("no tags")
    cand = {int(k): q for k, q in zip(ids.ravel(), quads) if k < sz}
    return dict(zip(cand, refine(img, list(cand.values()))))


def pose(img, K, detectors):
    april = find(detectors[0], img, 25)
    aruco = find(detectors[1], img, 18)
    obj = board(april)
    pixels = np.stack(list(april.values())).reshape(-1, 2)
    ok, rv, t = cv.solvePnP(obj, pixels, K, None, flags=cv.SOLVEPNP_ITERATIVE)
    assert ok
    rv, t = cv.solvePnPRefineLM(obj, pixels, K, None, rv, t)
    R = cv.Rodrigues(rv)[0]
    P = K @ np.c_[R, t]
    assert (obj @ R[2] + t[2] > 0).all()
    err = np.linalg.norm(
        cv.projectPoints(obj, rv, t, K, None)[0].reshape(-1, 2) - pixels, axis=1
    )
    return dict(
        P=P.tolist(),
        R=R.tolist(),
        C=(-R.T @ t.ravel()).tolist(),
        tag_error=np.mean(err).item(),
        aruco={k: q.tolist() for k, q in aruco.items()},
        april={k: q.tolist() for k, q in april.items()},
    )


def run(src, out):
    dets = detector(A.DICT_APRILTAG_36H11), detector(A.DICT_4X4_50)
    out.mkdir(exist_ok=True, parents=True)
    for v in json.loads((src / "cameras.json").read_text())["views"]:
        name = v["file"]
        if Path(name).name != name or not name.endswith(".png"):
            raise ValueError("Expected a local PNG file name")
        img = cv.imread(str(src / "images" / name), 0)
        if img is None:
            raise FileNotFoundError(src / "images" / name)
        rec = pose(img, np.array(v["K"], float), dets)
        print(
            src,
            name,
            len(rec["april"]),
            len(rec["aruco"]),
            round(rec["tag_error"], 4),
            np.round(rec["C"], 5),
            flush=True,
        )
        (out / (name + ".json")).write_text(json.dumps(rec))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
