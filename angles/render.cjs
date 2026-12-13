const { chromium } = require("playwright"),
  fs = require("node:fs");
(async () => {
  const b = await chromium.launch(require("../chromium.cjs"));
  let out = process.argv[2] || "preview",
    list = process.argv.slice(3).map((x) => +x);
  const w = out === "preview" ? 720 : 3840,
    h = (w * 2) / 3;
  const p = await b.newPage({ viewport: { width: w, height: h } });
  for (let j of list.length
    ? list
    : Array.from({ length: 20 }, (_, i) => i + 1)) {
    const file = "view-" + String(j).padStart(2, "0");
    let svg = fs.readFileSync("source/" + file + ".svg", "utf8");
    if (
      svg.includes("<text") ||
      svg.includes("NaN") ||
      !svg.match(/data-id=/g) ||
      svg.match(/data-id=/g).length !== 43 ||
      svg.match(/data-sector=/g).length !== 250
    )
      throw Error("check " + j);
    await p.setContent(
      "<style>body{margin:0}svg{display:block;width:100%;height:auto}</style>" +
        svg,
    );
    await p.screenshot({ path: out + "/" + file + ".png", timeout: 60000 });
    console.log(file);
  }
  await b.close();
})().catch((e) => {
  console.log(e);
  process.exit(1);
});
