"""Export original-pixel detections for one image. Does not read ground truth or decode IDs."""

import argparse
import json
from pathlib import Path

from make_rois import refine
from train import get_yolo


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("image", type=Path)
    p.add_argument("--weights", type=Path, required=True)
    p.add_argument("--roi-weights", type=Path)
    p.add_argument("--imgsz", type=int, default=1536)
    p.add_argument("--roi-imgsz", type=int, default=256)
    p.add_argument("--conf", type=float, default=0.25)
    p.add_argument("--device", default="cpu")
    p.add_argument("--out", type=Path, default=Path("predictions.json"))
    a = p.parse_args()
    YOLO = get_yolo()
    model = YOLO(a.weights)
    assert list(model.model.kpt_shape) == [21, 3]
    r = (
        model.predict(
            str(a.image),
            imgsz=a.imgsz,
            conf=a.conf,
            iou=0.7,
            device=a.device,
            verbose=False,
            save=False,
        )[0]
        .cpu()
        .numpy()
    )
    if a.roi_weights:
        roi = YOLO(a.roi_weights)
        assert list(roi.model.kpt_shape) == [21, 3]
        k = refine(roi, r.orig_img, r.boxes.xyxy, a.device, a.roi_imgsz)
    else:
        k = dict(enumerate(r.keypoints.data))
    annotations = [
        {
            "xyxy": box.tolist(),
            "box_conf": float(r.boxes.conf[i]),
            "keypoints_xyc": k[i].tolist() if i in k else None,
        }
        for i, box in enumerate(r.boxes.xyxy)
    ]
    export = {
        "image": a.image.name,
        "height": r.orig_shape[0],
        "width": r.orig_shape[1],
        "roi": bool(a.roi_weights),
        "detections": annotations,
    }
    a.out.write_text(
        json.dumps(export, indent=2, allow_nan=False) + "\n", encoding="utf-8"
    )
    print(f"{len(annotations)} boxes, {len(k)} poses, saved to {a.out}")


if __name__ == "__main__":
    main()
