from pathlib import Path
import base64
import csv
import json
import zipfile

page = Path("page.html").read_text()
data = [
    {
        k: float(r[k])
        for k in [
            "id",
            "x_px",
            "y_px",
            "ellipse_x_px",
            "ellipse_y_px",
            "before_px",
            "after_px",
            "true_minor_px",
            "true_ratio",
        ]
    }
    for r in csv.DictReader(open("result/errors_2d.csv"))
    if r["group"] == "Ratio" and r["file"] == "view-02.png"
]
rows = ""
for r in csv.DictReader(open("result/bins.csv")):
    cells = [
        r["ratio_from"] + "–" + r["ratio_until"],
        r["n"],
        "%.1f px" % float(r["minor_median_px"]),
        "%.3f px" % float(r["before_rmse_px"]),
        "%.3f px" % float(r["after_rmse_px"]),
    ]
    rows += "<tr>" + "".join("<td>" + v + "</td>" for v in cells) + "</tr>"
page = (
    page.replace("@@BINS@@", rows)
    .replace("@@DOTS@@", json.dumps(data))
    .replace("@@SCENE@@", Path("result/scene.json").read_text())
    .replace(
        "@@PHOTO@@",
        base64.b64encode(
            Path("../level/ratios/data/images/view-02.png").read_bytes()
        ).decode(),
    )
)
summary = json.loads(Path("result/summary.json").read_text())
scene = json.loads(Path("result/scene.json").read_text())
values = {
    "COUNT": f"{summary['within_1px_correct_id']:,} / {summary['n_truth']:,}",
    "ERR": f"{summary['error_2d']['after_px']['rmse']:.3f} px",
    "REPROJ": f"{scene['reprojection_rmse']:.3f} px",
    "ANGLE": f"{scene['interior_deg']:.2f}°",
    "XYZ": f"{summary['error_3d']['after_H']['rmse']:.3g} H",
}
for key, val in values.items():
    page = page.replace("@@" + key + "@@", val)
Path("viewer.html").write_text(page, encoding="utf-8")
with zipfile.ZipFile(
    "../output/CCT-Reconstruction.zip", "w", compression=zipfile.ZIP_DEFLATED
) as z:
    for f in [
        "run.py",
        "markers.py",
        "circles.py",
        "solve.py",
        "evaluate.py",
        "../requirements.txt",
        "viewer.html",
        "../README.md",
    ]:
        if Path(f).exists():
            z.write(f, Path(f).name)
    for f in sorted(Path("result").iterdir()):
        z.write(f)
