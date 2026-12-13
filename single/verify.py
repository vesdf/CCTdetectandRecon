"""Recompute the primary homography using only the 20 exported intersections."""

from pathlib import Path
import csv, json
import numpy as np
from run import solve_points
from one import GRID, proj

results = Path("results")
observations = list(csv.DictReader((results / "intersections.csv").open()))
runs = json.loads((results / "predictions.json").read_text())
assert len(runs) == 40 and len(observations) == 800
for r in runs:
    key = (r["group"], r["file"])
    uv = np.array(
        [
            [float(o["x_px"]), float(o["y_px"])]
            for o in observations
            if (o["group"], o["file"]) == key
        ]
    )
    assert uv.shape == (20, 2)
    assert r["isolation_max_px"] < 1.0e-6
    estimates = proj(solve_points(uv), GRID)
    np.testing.assert_allclose(estimates, r["direct"], rtol=0, atol=1e-5)
    assert len(r["direct"]) == 24
print(
    "40 homographies reconstructed from 800 intersection records. Isolation test passed."
)
