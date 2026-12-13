"""Two-stage training orchestration. GPU required unless the explicit CPU check is selected."""

import argparse
import json
import subprocess
import sys
import time
import zipfile
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def device_check():
    import torch

    if not torch.cuda.is_available():
        raise RuntimeError(
            "没有分配 CUDA GPU。请在 Colab 的“更改运行时类型”选择免费 GPU，确认额度后再运行。"
        )
    print(
        torch.cuda.get_device_name(0),
        round(torch.cuda.get_device_properties(0).total_memory / 2**30, 1),
        "GiB",
        flush=True,
    )


def command(script, *args, log):
    """Limit notebook output while retaining the full training log."""
    cmd = [sys.executable, "-u", str(ROOT / script), *map(str, args)]
    print(" ".join(cmd), flush=True)
    log.parent.mkdir(exist_ok=True, parents=True)
    last = 0.0
    tail = deque(maxlen=16)
    with (
        log.open("a") as fp,
        subprocess.Popen(
            cmd,
            cwd=ROOT,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            errors="replace",
        ) as proc,
    ):
        for line in proc.stdout:
            fp.write(line)
            tail.append(line.strip())
            if time.monotonic() - last > 40 and line.strip():
                print(line.strip()[:200], flush=True)
                fp.flush()
                last = time.monotonic()
        if proc.wait():
            raise RuntimeError(f"See {log}\n" + "\n".join(tail))
    print("\n".join(list(tail)[-2:]), flush=True)


def build(data, roi, run, tiny=False, per_frame=5):
    flag = ["--tiny"] if tiny else []
    if not (data / "frames.jsonl").exists():
        command("generate.py", "--out", data, *flag, log=run / "render.log")
    command("verify.py", "--data", data, *flag, log=run / "audit.log")
    report = json.loads((data / "audit.json").read_text())
    print("Images", report["images"], "CCT", report["instances"], flush=True)
    if not (roi / "data.yaml").is_file():
        command(
            "make_rois.py",
            "--data",
            data,
            "--out",
            roi,
            "--per-frame",
            per_frame,
            log=run / "rois.log",
        )
    for split, part in report["splits"].items():
        expected = part["positive"] * per_frame
        assert (
            len(list((roi / "labels" / split).glob("*.txt")))
            == len(list((roi / "images" / split).glob("*.jpg")))
            == expected
        )
    return report


def fit(name, data, run, model, device, epochs, imgsz, batch, workers):
    best = run / name / "weights/best.pt"
    last = run / name / "weights/last.pt"
    complete = run / name / "finished.json"
    if complete.exists() and best.is_file():
        print("Already complete", best)
        return best
    args = [
        "--model",
        model,
        "--device",
        device,
        "--data",
        data / "data.yaml",
        "--name",
        name,
        "--project",
        run,
        "--epochs",
        epochs,
        "--imgsz",
        imgsz,
        "--batch",
        batch,
        "--workers",
        workers,
    ]
    if last.is_file():
        args += ["--resume", last]
    elif (run / name).exists():
        raise RuntimeError(
            f"Unfinished run without a checkpoint in {run / name}. Use a new --run path."
        )
    command("train.py", *args, log=run / f"{name}.log")
    assert best.is_file()
    complete.write_text(
        json.dumps(
            {"stage": name, "maximum_epochs": epochs, "imgsz": imgsz, "batch": batch}
        )
    )
    return best


def test(data, run, full, local, device, sz, rsz):
    common = [
        "--data",
        data,
        "--weights",
        full,
        "--split",
        "test",
        "--device",
        device,
        "--imgsz",
        sz,
    ]
    for stage, options in [
        ("full", []),
        ("two_stage", ["--roi-weights", local, "--roi-imgsz", rsz]),
    ]:
        fn = run / (stage + "_test.json")
        command(
            "evaluate.py",
            *common,
            *options,
            "--out",
            fn,
            log=run / (stage + "_test.log"),
        )
        metrics = json.loads(fn.read_text())
        print(
            stage,
            {
                k: metrics[k]
                for k in (
                    "gt",
                    "matched",
                    "precision",
                    "recall",
                    "matched_K0",
                    "matched_K1_K20",
                    "oracle_ID25_H_accepted",
                    "oracle_ID25_H_24",
                )
            },
            flush=True,
        )


def archive(data, run, stage):
    dst = run.parent / (run.name + "-" + stage + ".zip")
    with zipfile.ZipFile(
        dst, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=2
    ) as z:
        for p in run.rglob("*"):
            if p.is_file() and p.suffix in {".pt", ".csv", ".yaml", ".json", ".log"}:
                z.write(p, p.relative_to(run))
        for p in (data / "audit.json", data / "data.yaml"):
            z.write(p, p.name)
    print("Saved", dst, flush=True)
    return dst


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--run", type=Path)
    parser.add_argument("--cpu-check", action="store_true")
    parser.add_argument("--model", default="yolo11n-pose.pt")
    args = parser.parse_args()
    tiny = args.cpu_check
    if not tiny:
        device_check()
    work = ROOT / "smoke" if tiny else ROOT
    run = (args.run or work / "runs").resolve()
    data, roi = work / "data", work / "roi"
    build(data, roi, run, tiny)
    device = "cpu" if tiny else "0"
    f, r = (416, 128) if tiny else (1280, 256)
    a = fit(
        "full", data, run, args.model, device, 1 if tiny else 30, f, 4, 0 if tiny else 2
    )
    archive(data, run, "full")
    b = fit(
        "roi",
        roi,
        run,
        args.model,
        device,
        1 if tiny else 35,
        r,
        8 if tiny else 32,
        0 if tiny else 2,
    )
    archive(data, run, "both")
    test(data, run, a, b, device, f, r)
    archive(data, run, "results")


if __name__ == "__main__":
    main()
