"""Reproduce the CCT experiment from source; generated assets are git-ignored."""

import argparse
import os
from pathlib import Path
import shutil
import subprocess
import sys
from zipfile import ZipFile, ZIP_DEFLATED

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "output"
PYTHON = sys.executable
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")


def call(folder, *args):
    print(f"[{folder}]", *args, flush=True)
    subprocess.run(args, cwd=ROOT / folder, check=True)


def package(name, pairs):
    with ZipFile(OUT / name, "w", compression=ZIP_DEFLATED, compresslevel=2) as archive:
        for path, key in pairs:
            archive.write(path, key)


def zip_png(group, folder):
    data = folder / "data"
    files = sorted((data / "images").glob("view-*.png"))
    assert len(files) == 20
    package(
        f"CCT-{group}-20.zip",
        [(p, p.relative_to(data)) for p in files + sorted(data.glob("*.*"))],
    )
    package(
        f"CCT-{group}-vector.zip",
        [(p, p.name) for p in sorted((folder / "source").glob("*.svg"))],
    )
    for n in ["ellipses.csv", "cameras.json"]:
        shutil.copyfile(data / n, OUT / f"CCT-{group}-{n}")


def generate():
    call("level", "node", "prepare.cjs")
    for folder, group, script in [
        ("level", "Level", "make.cjs"),
        ("level/ratios", "Ratio", "run.cjs"),
    ]:
        base = ROOT / folder
        for target in ["source", "data/images", "stage"]:
            (base / target).mkdir(parents=True, exist_ok=True)
        call(folder, "node", script)
        call(folder, "node", str(ROOT / "level/render.cjs"), "data/images")
    call("level", "node", "export.cjs")
    for folder, group in [("level", "Level"), ("level/ratios", "Ratio")]:
        zip_png(group, ROOT / folder)
    call("level", "node", "gallery.cjs")
    call(".", "node", "preview.cjs", "level", "level/ratios")
    page = (ROOT / "level/common.html").read_text() + (
        ROOT / "level/spin.fragment"
    ).read_text()
    (ROOT / "level/stage/orbit.html").write_text(page)


def reconstruct():
    call(
        "recon", PYTHON, "run.py", "../level/ratios/data", "../level/data", "--evaluate"
    )
    call("recon", PYTHON, "build.py")


def surface(render):
    call("surfaces", PYTHON, "edges.py")
    call("surfaces", "node", "texture.cjs")
    call("surfaces", PYTHON, "verify.py")
    options = [] if render else ["--", "--quick"]
    call(
        "surfaces",
        os.environ.get("BLENDER", "blender"),
        "-b",
        "--factory-startup",
        "--python-exit-code",
        "1",
        "--python",
        str(ROOT / "surfaces/model.py"),
        *options,
    )
    call("surfaces", "node", "build.cjs")
    base = ROOT / "surfaces"
    parts = [
        (base / "viewer.html", "viewer.html"),
        (OUT / "CCT-Boards.glb", "CCT-Boards.glb"),
    ]
    parts += [
        (q, q.relative_to(base)) for q in sorted((base / "textures").glob("*.png"))
    ]
    parts += [
        (base / q, "data/" + q)
        for q in ["geometry.json", "observations.json", "decoded.json"]
    ]
    if render:
        parts.append((OUT / "CCT-Boards.png", "CCT-Boards.png"))
    package("CCT-Boards.zip", parts)


def extras():
    for script in ["build.cjs", "final-label.cjs", "render.cjs"]:
        call("targets", "node", script)
    base = ROOT / "angles"
    for n in ["source", "full"]:
        (base / n).mkdir(exist_ok=True)
    call("angles", "node", "project.cjs")
    call("angles", "node", "render.cjs", "full")
    call(".", "node", "preview.cjs", "angles")
    for ext, folder in [("png", "full"), ("svg", "source")]:
        package(
            f"Calibration-20-{ext.upper()}.zip",
            [(q, q.name) for q in sorted((base / folder).glob("*." + ext))],
        )
    shutil.copyfile(base / "poses.json", OUT / "Calibration-cameras.json")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "stage",
        choices=["generate", "recon", "model", "extras", "all"],
        nargs="?",
        default="all",
    )
    p.add_argument(
        "--render",
        action="store_true",
        help="Also render a 1600 by 1250 studio image in Blender Cycles",
    )
    args = p.parse_args()
    OUT.mkdir(exist_ok=True)
    if args.stage in ("generate", "all"):
        generate()
    if args.stage in ("recon", "all"):
        reconstruct()
    if args.stage in ("model", "all"):
        surface(args.render)
    if args.stage == "extras":
        extras()
