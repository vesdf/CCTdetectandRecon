"""Regenerate the complete 40-image dataset from the original two simulation ZIPs."""

import argparse
import csv
import json
from collections import Counter
from io import BytesIO, StringIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parent
R = 0.352 / 5
ANGLE = np.arange(10) * np.pi / 5
RAYS = np.column_stack([np.sin(ANGLE), np.cos(ANGLE), np.zeros(10)])
OFFSETS = np.vstack([np.zeros((1, 3)), 0.492 * R * RAYS, 0.849 * R * RAYS])
SPLITS = ("train", "val", "test")


def split_for(angle):
    # All five distances at each held-out Ratio azimuth stay together.
    if -18 <= angle <= -8:
        return "val"
    if -153 <= angle <= -143:
        return "test"
    return "train"


def project(cam, xyz):
    rotated = (xyz - np.array(cam["position"])) @ np.array(
        cam["rotation_world_to_camera"]
    ).T
    assert (rotated[:, 2] > 0).all()
    pixel = rotated @ np.array(cam["K"]).T
    return pixel[:, :2] / pixel[:, 2:]


def generate(src, out):
    assert not (out / "images").exists(), (
        "Choose an empty output directory to prevent stale or overwritten data."
    )
    manifest = []
    for group in ("Level", "Ratio"):
        with ZipFile(src / f"CCT-{group}-20.zip") as z:
            cameras = json.loads(z.read("cameras.json"))
            size = np.array(cameras["image_size_px"])
            table = list(
                csv.DictReader(StringIO(z.read("ellipses.csv").decode("utf-8-sig")))
            )
            for cam in cameras["views"]:
                name = cam["file"]
                az = cam["orbit_deg"]
                split = split_for(az)
                key = f"{group}_{Path(name).stem}"
                image = z.read("images/" + name)
                with Image.open(BytesIO(image)) as im:
                    assert tuple(size) == im.size
                    im.verify()
                rows = sorted(
                    [x for x in table if x["file"] == name], key=lambda x: int(x["id"])
                )
                assert [int(x["id"]) for x in rows] == list(range(1, 50, 2))
                labels = []
                for index, row in enumerate(rows):
                    center = np.array([float(row[f"world_{a}_H"]) for a in "xyz"])
                    k = project(cam, center + OFFSETS)
                    reference = [float(row[f"projected_center_{a}_px"]) for a in "xy"]
                    assert np.linalg.norm(k[0] - reference) < 1e-5
                    lo, hi = np.array(
                        [
                            [float(row[f"{a}{s}_px"]) for a in "xy"]
                            for s in ("min", "max")
                        ]
                    )
                    assert (lo >= 0).all() and (hi <= size).all()
                    assert (k >= lo).all() and (k <= hi).all()
                    box = np.r_[0.5 * (lo + hi) / size, (hi - lo) / size]
                    line = ["0", *(f"{v:.10f}" for v in box)]
                    for x, y in k / size:
                        line.extend([f"{x:.10f}", f"{y:.10f}", "2"])
                    assert len(line) == 68
                    labels.append(" ".join(line))
                    manifest.append(
                        {
                            "image": key + ".png",
                            "split": split,
                            "azimuth_deg": az,
                            "line_index": index,
                            "id": int(row["id"]),
                            "row": int(row["row"]),
                            "col": int(row["col"]),
                            "short_axis_px": row["minor_diameter_px"],
                            "axis_ratio": row["major_minor"],
                        }
                    )
                for kind in ["images", "labels"]:
                    (out / kind / split).mkdir(exist_ok=True, parents=True)
                (out / "images" / split / (key + ".png")).write_bytes(image)
                (out / "labels" / split / (key + ".txt")).write_text(
                    "\n".join(labels) + "\n", encoding="utf-8"
                )
    count = Counter(t["split"] for t in manifest)
    assert count == {"train": 600, "val": 200, "test": 200}, count
    with (out / "instances.csv").open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=manifest[0])
        writer.writeheader()
        writer.writerows(manifest)
    (out / "data.yaml").write_text(
        "train: images/train\nval: images/val\ntest: images/test\nnames:\n  0: cct\nkpt_shape: [21, 3]\n",
        encoding="utf-8",
    )
    print("CCT instances", dict(count))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "source",
        type=Path,
        help="Directory containing CCT-Level-20.zip and CCT-Ratio-20.zip",
    )
    parser.add_argument("--out", type=Path, default=ROOT / "data")
    args = parser.parse_args()
    generate(args.source, args.out)
