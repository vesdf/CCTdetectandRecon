"""Verify a complete run, including the images embedded in the binary glTF."""

from pathlib import Path
from zipfile import ZipFile
import json
import struct

root = Path(__file__).resolve().parents[1]
result = root / "recon/result"
stats = json.loads((result / "summary.json").read_text())
scene = json.loads((result / "scene.json").read_text())
assert stats["within_1px_correct_id"] == stats["n_truth"] == 1000
assert stats["error_2d"]["after_px"]["rmse"] < 0.1
assert stats["error_3d"]["after_H"]["rmse"] < 1e-4
assert len(scene["cct"]) == 25 and all(t["views"] == 40 for t in scene["cct"])
assert abs(scene["interior_deg"] - 120) < 0.05
out = root / "output"
glb = (out / "CCT-Boards.glb").read_bytes()
magic, version, length, n, kind = struct.unpack_from("<4sIII4s", glb)
assert (magic, version, length, kind) == (b"glTF", 2, len(glb), b"JSON")
data = json.loads(glb[20 : 20 + n])
assert {item["name"] for item in data["images"]} == {
    "AprilTag",
    "ArUco-A",
    "ArUco-B",
    "CCT",
}
for image in data["images"]:
    view = data["bufferViews"][image["bufferView"]]
    start = 28 + n + view.get("byteOffset", 0)
    assert (
        glb[start : start + view["byteLength"]]
        == (root / "surfaces/textures" / (image["name"] + ".png")).read_bytes()
    )
for n in ["Level-20", "Ratio-20", "Reconstruction", "Boards"]:
    with ZipFile(out / f"CCT-{n}.zip") as z:
        assert z.testzip() is None
        if n.endswith("-20"):
            assert len([k for k in z.namelist() if k.endswith(".png")]) == 20
print(
    "Verified 1,000 matches, 25 triangulated points, 4 embedded textures and 4 archives."
)
