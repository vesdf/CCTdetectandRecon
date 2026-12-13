from pathlib import Path

folder = Path("results")
data = (folder / "viewer_data.json").read_text()
html = Path("template.html").read_text().replace("@@DATA@@", data)
(folder / "index.html").write_text(html, encoding="utf-8")
