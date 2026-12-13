import cv2 as c
import numpy as np
import json
from pathlib import Path

c.setNumThreads(1)
sc = json.load(open("../recon/result/scene.json"))
log = {}
for name, di, valid in [
    ("AprilTag", c.aruco.DICT_APRILTAG_36H11, range(25)),
    ("ArUco-A", c.aruco.DICT_4X4_50, range(9)),
    ("ArUco-B", c.aruco.DICT_4X4_50, range(9, 18)),
]:
    im = c.imread("textures/" + name + ".png", 0)
    q, ids, _ = c.aruco.ArucoDetector(
        c.aruco.getPredefinedDictionary(di)
    ).detectMarkers(im)
    order = [
        int(id[0])
        for p, id in sorted(
            zip(q, ids),
            key=lambda i: (
                round(i[0][0, :, 1].mean() / len(im) * np.sqrt(len(valid)) - 0.5),
                i[0][0, :, 0].mean(),
            ),
        )
    ]
    print(name, order)
    assert order == list(valid)
    log[name] = order
im = c.imread("textures/CCT.png", 0)
ids = []
for cell in sc["cct"]:
    cx = cell["x_H"] * 2000
    cy = (1.0 - cell["y_H"]) * 2000

    def probe(t, r):
        return im[
            (cy - np.cos(t) * r * 2000).astype(int),
            (cx + np.sin(t) * r * 2000).astype(int),
        ]

    ang = (np.arange(10) + 0.5) * np.pi / 5
    fills = probe(ang, 0.047)
    bits = "".join(str(int(v < 128)) for v in fills)
    id = min(int(bits[k:] + bits[:k], 2) for k in range(10))
    assert id == cell["id"], (id, cell["id"])
    assert np.all(probe(ang, 0.012) < 64)
    assert np.all(probe(ang, 0.027) > 200)
    assert np.all(probe(ang, 0.065) > 199)
    ids.append(id)
log["CCT"] = ids
print("CCT", ids, "total", sum(len(c) for c in log.values()))
Path("decoded.json").write_text(json.dumps(log, indent=2))
