"""Prepare segregated inputs: only raw PNGs. Keep all annotations out of the detection directory."""

from pathlib import Path
import zipfile
import hashlib


def extract(base=Path("../output")):
    for group in ["Ratio", "Level"]:
        with zipfile.ZipFile(base / f"CCT-{group}-20.zip") as z:
            print(group, "using", z.filename)
            ref = Path("truth") / group / "ellipses.csv"
            ref.parent.mkdir(exist_ok=True, parents=True)
            ref.write_bytes(z.read("ellipses.csv"))
            for k in range(1, 21):
                n = f"images/view-{k:02d}.png"
                raw = z.read(n)
                p = Path("inputs") / group / n
                p.parent.mkdir(exist_ok=True, parents=True)
                p.write_bytes(raw)
                print(group, n, hashlib.sha256(raw).hexdigest())


if __name__ == "__main__":
    import sys

    extract(Path(sys.argv[1]) if len(sys.argv) > 1 else Path("../output"))
