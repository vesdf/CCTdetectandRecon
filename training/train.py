"""Fine-tune a pretrained YOLO11 pose model on CCT targets."""

import argparse
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def get_yolo():
    os.environ.setdefault("YOLO_CONFIG_DIR", str(ROOT / ".config"))
    Path(os.environ["YOLO_CONFIG_DIR"]).mkdir(parents=True, exist_ok=True)
    from ultralytics import YOLO, settings

    settings.update(
        {
            k: False
            for k in (
                "sync",
                "hub",
                "wandb",
                "comet",
                "mlflow",
                "clearml",
                "neptune",
                "raytune",
                "tensorboard",
                "dvc",
            )
            if k in settings
        }
    )
    return YOLO


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--model", default="yolo11n-pose.pt")
    p.add_argument("--data", type=Path, default=ROOT / "data/data.yaml")
    p.add_argument("--device", default="0", help="0 for first CUDA GPU, cpu, or mps")
    p.add_argument("--imgsz", type=int, default=1280)
    p.add_argument("--epochs", type=int, default=40)
    p.add_argument("--batch", type=int, default=4)
    p.add_argument("--workers", type=int, default=2)
    p.add_argument("--name", default="cct21")
    p.add_argument(
        "--rect",
        action="store_true",
        help="Rectangular batches for speed, disables random shuffling",
    )
    p.add_argument(
        "--cache", action="store_true", help="Cache resized training images in RAM"
    )
    p.add_argument(
        "--smoke",
        action="store_true",
        help="one CPU epoch with 640 px inputs for a pipeline check",
    )
    p.add_argument("--project", type=Path, default=ROOT / "runs")
    p.add_argument("--resume", type=Path, help="Path to unfinished last.pt")
    a = p.parse_args()
    if a.smoke:
        a.device, a.imgsz, a.epochs, a.batch, a.workers, a.name = (
            "cpu",
            640,
            1,
            2,
            0,
            "smoke",
        )
    YOLO = get_yolo()
    model = YOLO(str(a.resume or a.model))
    assert model.task == "pose"
    model.train(
        data=str(a.data.resolve()),
        imgsz=a.imgsz,
        device=a.device,
        batch=a.batch,
        epochs=a.epochs,
        workers=a.workers,
        project=str(a.project.resolve()),
        resume=bool(a.resume),
        name=a.name,
        seed=42,
        deterministic=True,
        amp=a.device not in ("cpu", "mps"),
        rect=a.smoke or a.rect,
        nbs=a.batch if a.smoke else 8,
        plots=False,
        cache="ram" if a.cache else False,
        patience=12,
        optimizer="AdamW",
        lr0=0.001,
        warmup_epochs=0.0 if a.smoke else 3.0,
        fliplr=0.0,
        flipud=0.0,
        mosaic=0.0,
        close_mosaic=0,
        mixup=0.0,
        copy_paste=0.0,
        scale=0.055,
        translate=0.012,
        degrees=2.0,
        shear=0.0,
        perspective=0.0,
        hsv_h=0.0,
        hsv_s=0.05,
        hsv_v=0.25,
    )
    path = model.trainer.best
    assert path.is_file()
    check = YOLO(path)
    assert list(check.model.kpt_shape) == [21, 3]
    print("Verified model", path, "keypoint shape", check.model.kpt_shape)


if __name__ == "__main__":
    main()
