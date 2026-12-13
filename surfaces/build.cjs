const fs = require("fs"),
  es = require("esbuild"),
  sharp = require("sharp");
async function build() {
  let source = fs.readFileSync("app.js", "utf8"),
    g = require("./geometry.json");
  const fallback = (
    await sharp(
      fs.existsSync("../output/CCT-Boards.png")
        ? "../output/CCT-Boards.png"
        : "../docs/boards.png",
    )
      .resize(1050)
      .jpeg({ quality: 90 })
      .toBuffer()
  ).toString("base64");
  source = source
    .replace(
      "__CCT_INPUTS__",
      JSON.stringify({ planes: g.planes, views: g.views.slice(0, 4) }),
    )
    .replace("@@FALLBACK@@", "data:image/jpeg;base64," + fallback);
  const code = es.buildSync({
    stdin: { contents: source, resolveDir: process.cwd() },
    bundle: true,
    write: false,
    minify: true,
    legalComments: "none",
    format: "iife",
    platform: "browser",
    target: "es2020",
  }).outputFiles[0].text;
  const html = fs
    .readFileSync("template.html", "utf8")
    .replace("@@APP@@", () => code)
    .replace(
      "@@GLB@@",
      fs.readFileSync("../output/CCT-Boards.glb").toString("base64"),
    )
    .replace(
      "</html>",
      () =>
        "<!--\n" +
        fs.readFileSync("../node_modules/three/LICENSE", "utf8") +
        "\n--></html>",
    );
  fs.writeFileSync("viewer.html", html);
}
build();
