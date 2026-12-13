from pathlib import Path
import numpy as np
import json
import cv2 as cv

cv.setNumThreads(1)
s = json.load(open("../recon/result/scene.json"))


def norm(x):
    return x / np.linalg.norm(x)


planes = [
    np.array(q)
    for q in [
        s["estimated_grid_extent"],
        s["large"],
        s["plates"][0]["corners"],
        s["plates"][1]["corners"],
    ]
]
origin = planes[0].mean(axis=0)
U = norm(planes[0][1] - planes[0][0])
V = norm(planes[0][3] - planes[0][0])
planes[0] = origin + np.array(
    [[-0.59, -0.5], [0.59, -0.5], [0.59, 0.5], [-0.59, 0.5]]
) @ np.array([U, V])
frames = []
for p in s["cameras"]:
    name, fn = p["image"].split("/")
    folder = Path("../level/ratios/data" if name == "Ratio" else "../level/data")
    pars = json.load(open(folder / "cameras.json"))["views"]
    k = np.array(next(v for v in pars if v["file"] == fn)["K"])
    r = np.array(p["R"])
    c = np.array(p["center"])
    P = k @ np.column_stack((r, -r @ c))
    frames.append(
        dict(
            id=p["image"],
            src=str(folder / "images" / fn),
            P=P.tolist(),
            C=c.tolist(),
            f=k[0, 0],
            small="A" if c[1] < 0.5 else "B",
        )
    )


def scan(frame, img, ctr, tangent, along, a, b):
    # Project lines near the predicted border. Median across the line suppresses outliers.
    t = np.linspace(-0.4, 0.4, 93)
    vals = np.arange(a, b + 0.00001, 0.0001)
    q = ctr + t[:, None, None] * tangent + vals[:, None] * along
    P = np.array(frame["P"])
    q = q @ P[:, :3].T + P[:, 3]
    uv = (q[..., :2] / q[..., 2:] - 0.5).astype("f")
    p = cv.remap(img, uv, None, cv.INTER_LINEAR)
    return vals, np.median(p, axis=0)


obs = []
for i, fr in enumerate(frames):
    if i not in (
        0,
        1,
        2,
        3,
        5,
        6,
        9,
        10,
        13,
        14,
        17,
        18,
        22,
        25,
        28,
        29,
        30,
        31,
        34,
        37,
    ):
        continue
    img = cv.imread(fr["src"], 0)
    c = np.array(fr["C"])
    for axis in [0, 1]:
        if axis == 0 and c[0] > -0.22:
            continue
        if axis == 0:
            m = np.array([0, 0.5, 0])
            t = np.array([0, 0.96, 0])
            n = np.array([-1.0, 0, 0])
        else:
            m = np.array([0.59, float(c[1] > 0.5), 0])
            t = np.array([1.10, 0, 0])
            n = np.array([0.0, np.sign(c[1] - 0.5), 0])
        v, p = scan(fr, img, m, t, n, -0.013, 0.013)
        edge = v[p.argmin()]
        w, f = scan(fr, img, m, t, np.array([0.0, 0.0, -1.0]), 0.009, 0.028)
        d = w[f.argmin()]
        obs.append((axis, int(m[1]), edge, d))

for key in [(0, 0), (1, 0), (1, 1)]:
    vs = np.array([r[2:] for r in obs if r[:2] == key])
    print(key, "edge,side", len(vs), np.quantile(vs, [0.1, 0.5, 0.9], axis=0))
# The model uses nominal dimensions. The edge estimates above are a cross-check.
json.dump(
    {"planes": [p.tolist() for p in planes], "views": frames},
    open("geometry.json", "w"),
)
