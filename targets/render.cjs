const { chromium } = require("playwright"),
  fs = require("node:fs");
(async () => {
  const b = await chromium.launch(require("../chromium.cjs"));
  for (let stem of ["info-5", "cct-5", "calibration-5"]) {
    let svg = fs.readFileSync(stem + ".svg", "utf8"),
      h = +svg.match(/height="(\d+)"/)[1],
      w = +svg.match(/width="(\d+)"/)[1];
    let p = await b.newPage({
      viewport: { width: w, height: h },
      deviceScaleFactor: 2,
    });
    await p.setContent(
      "<style>body{margin:0}svg{display:block;width:100%;height:auto}</style>" +
        svg,
    );
    await p.screenshot({ path: stem + ".png" });
    await p.close();
    let q = await b.newPage({
      viewport: { width: 1400, height: Math.ceil((1400 * h) / w) },
    });
    await q.setContent(
      "<style>body{margin:0}svg{display:block;width:100%;height:auto}</style>" +
        svg,
    );
    await q.screenshot({ path: "test-" + stem + ".png" });
    await q.close();
  }
  await b.close();
})();
