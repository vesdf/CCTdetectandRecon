"""Pass two unpacked dataset directories, in the order Ratio, Level."""

from pathlib import Path
import argparse
import markers
import circles
import solve
import evaluate

if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("ratio", type=Path)
    p.add_argument("level", type=Path)
    p.add_argument("--evaluate", action="store_true")
    args = p.parse_args()
    for src, name in [(args.ratio, "Ratio"), (args.level, "Level")]:
        out = Path(name)
        if src.resolve() == out.resolve():
            raise ValueError("Keep input datasets outside this code directory")
        if list(out.glob("*.png.json")) and not (out / ".cct_cache").exists():
            raise FileExistsError("Use a separate working directory for " + str(out))
        # Refuse stale caches if the input set has changed.
        import json

        current = {
            v["file"] + ".json"
            for v in json.loads((src / "cameras.json").read_text())["views"]
        }
        if any(x.name not in current for x in out.glob("*.png.json")):
            raise ValueError("Stale cache, please run in a new working directory")
        out.mkdir(exist_ok=True)
        (out / ".cct_cache").touch()
        markers.run(src, out)
        circles.run(src, out)
    solve.solve()
    if args.evaluate:
        evaluate.evaluate(args.ratio, args.level)
