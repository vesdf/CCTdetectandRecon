"""Optional single-CCT crops. Keep the same camera split as the full-frame model."""

import argparse
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent
SIDE = 256


def crop(image, box, rng=None):
    """Return crop, crop origin in original pixels, original pixels per crop pixel."""
    box = np.asarray(box, dtype=float)
    extent = box[2:] - box[:2]
    center = 0.5 * (box[:2] + box[2:])
    pad = 1.40
    if rng is not None:
        pad = rng.uniform(1.30, 1.50, 2)
        center += rng.uniform(-0.055, 0.055, 2) * extent
    size = np.maximum(extent * pad, 2.0)
    origin = center - size / 2
    units = size / SIDE
    # Coordinates refer to pixel edges. OpenCV samples pixel centers at integer indices.
    m = np.c_[np.diag(units), origin + 0.5 * units - 0.5]
    patch = cv2.warpAffine(
        image,
        m,
        (SIDE, SIDE),
        flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP,
        borderValue=(114, 114, 114),
    )
    return patch, origin, units


def refine(model, image, boxes, device, imgsz=SIDE):
    """Use only predicted boxes. Never use the label files here."""
    out = {}
    for offset in range(0, len(boxes), 16):
        batch = [crop(image, b) for b in boxes[offset : offset + 16]]
        predictions = model.predict(
            [item[0] for item in batch],
            imgsz=imgsz,
            device=device,
            conf=0.25,
            iou=0.7,
            save=False,
            verbose=False,
        )
        for i, (pred, (_, origin, units)) in enumerate(zip(predictions, batch)):
            if len(pred.boxes) == 0:
                continue
            det = pred.cpu().numpy()
            centers = det.boxes.xywh[:, :2]
            dist = np.linalg.norm(centers / SIDE - 0.5, axis=1)
            candidates = np.flatnonzero(dist < 0.25)
            if not len(candidates):
                continue
            best = candidates[np.argmax(det.boxes.conf[candidates])]
            kp = det.keypoints.data[best].copy()
            kp[:, :2] = kp[:, :2] * units + origin
            out[offset + i] = kp
    return out


def make(data, out):
    if (out / "images").exists():
        raise FileExistsError("Choose an empty output directory")
    rng = np.random.default_rng(42)
    cv2.setNumThreads(1)
    for split, n in [("train", 600), ("val", 200), ("test", 200)]:
        for folder in ("images", "labels"):
            (out / folder / split).mkdir(parents=True, exist_ok=True)
        count = 0
        for path in sorted((data / "images" / split).glob("*.png")):
            image = cv2.imread(str(path))
            wh = np.array(image.shape[1::-1])
            labels = np.loadtxt(data / "labels" / split / (path.stem + ".txt"), ndmin=2)
            for i, row in enumerate(labels):
                xy, sz = row[1:5].reshape(2, 2) * wh
                rect = np.r_[xy - sz / 2, xy + sz / 2]
                patch, origin, units = crop(
                    image, rect, rng if split == "train" else None
                )
                box = np.r_[(xy - origin) / (units * SIDE), sz / (units * SIDE)]
                p = row[5:].reshape(-1, 3)
                keypoints = (p[:, :2] * wh - origin) / (units * SIDE)
                assert np.allclose(keypoints * SIDE * units + origin, p[:, :2] * wh)
                assert np.all((keypoints >= 0) & (keypoints <= 1))
                line = ["0", *(f"{x:.10f}" for x in box)]
                for (x, y), v in zip(keypoints, p[:, 2]):
                    line.extend([f"{x:.10f}", f"{y:.10f}", str(int(v))])
                name = f"{path.stem}_{2 * i + 1:02d}"
                assert cv2.imwrite(str(out / "images" / split / (name + ".png")), patch)
                (out / "labels" / split / (name + ".txt")).write_text(
                    " ".join(line) + "\n", encoding="utf-8"
                )
                count += 1
        assert count == n
        print(split, count)
    (out / "data.yaml").write_bytes((data / "data.yaml").read_bytes())


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--data", type=Path, default=ROOT / "data")
    p.add_argument("--out", type=Path, default=ROOT / "roi")
    args = p.parse_args()
    make(args.data, args.out)
