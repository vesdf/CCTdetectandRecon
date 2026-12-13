"""Serve the generated experiment on localhost. Only allowlisted outputs are visible."""

from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
import argparse

BASE = Path(__file__).resolve().parent


def collect():
    files = {
        "/orbit/": BASE / "level/stage/orbit.html",
        "/orbit/scene.js": BASE / "level/scene.cjs",
        "/reconstruction/": BASE / "recon/viewer.html",
        "/boards/": BASE / "surfaces/viewer.html",
    }
    for name, folder in [
        ("ratio", "level/ratios"),
        ("level", "level"),
        ("views", "angles"),
    ]:
        root = BASE / folder
        files[f"/{name}/"] = root / "stage/index.html"
        files[f"/{name}/overview.jpg"] = root / "preview/overview.jpg"
        full = "full" if folder == "angles" else "data/images"
        for n in range(1, 21):
            for url, src, ext in [
                ("small", "preview", "png"),
                ("full", full, "png"),
                ("svg", "source", "svg"),
            ]:
                stem = f"view-{n:02d}.{ext}"
                files[f"/{name}/{url}/{stem}"] = root / src / stem
    for path in (BASE / "output").glob("*"):
        if path.name.startswith(("CCT-", "Calibration-")) and path.suffix in (
            ".glb",
            ".png",
            ".json",
            ".csv",
            ".zip",
        ):
            files["/download/" + path.name] = path
    return files


class ExperimentHandler(SimpleHTTPRequestHandler):
    extensions_map = {
        **SimpleHTTPRequestHandler.extensions_map,
        ".cjs": "text/javascript",
        ".glb": "model/gltf-binary",
    }

    def translate_path(self, path):
        return str(files.get(urlsplit(path).path, BASE / "__missing__"))

    def send_head(self):
        key = urlsplit(self.path).path
        if key == "/":
            self.send_response(302)
            self.send_header("Location", "/ratio/")
            self.end_headers()
            return None
        if key not in files or not files[key].is_file():
            self.send_error(404, "Run the corresponding pipeline stage first")
            return None
        return super().send_head()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--port", type=int, default=3030)
    port = parser.parse_args().port
    files = collect()
    with ThreadingHTTPServer(("127.0.0.1", port), ExperimentHandler) as srv:
        print(f"Experiment available at http://127.0.0.1:{port}/", flush=True)
        srv.serve_forever()
