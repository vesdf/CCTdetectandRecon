// Run after the pipeline and starting serve.py. Pass --extras if extras were also built.
const { chromium } = require("playwright");
const assert = require("node:assert/strict");
const base = "http://127.0.0.1:" + (process.env.CCT_PORT || "3030");
async function main() {
  const b = await chromium.launch(require("../chromium.cjs"));
  try {
    const p = await b.newPage({ viewport: { width: 1100, height: 840 } });
    p.setDefaultTimeout(12000);
    const errors = [];
    p.on("pageerror", (e) => errors.push(String(e)));
    p.on("response", (r) => {
      if (r.status() >= 400 && !r.url().endsWith("favicon.ico"))
        errors.push(r.url());
    });
    const pages = ["ratio", "level", "orbit", "reconstruction", "boards"];
    if (process.argv.includes("--extras")) pages.push("views");
    for (const name of pages) {
      const r = await p.goto(base + "/" + name + "/");
      assert.equal(r.status(), 200);
      if (["level", "ratio", "views"].includes(name)) {
        assert.equal(await p.locator("article").count(), 20);
        if (name === "ratio") {
          await p.locator('[data-choose="5"]').click();
          assert.equal(await p.locator("article:visible").count(), 4);
        }
        await p.locator("article:visible button").first().click();
        assert.equal(
          await p.locator("#large").evaluate(async (im) => {
            await im.decode();
            return im.naturalWidth;
          }),
          3840,
        );
      }
      if (name === "orbit")
        assert.equal(await p.locator("#model [data-code]").count(), 25);
      if (name === "reconstruction") {
        await p.selectOption("#pick", "25");
        await p.waitForFunction(() =>
          document.getElementById("difference").textContent.includes("ID 25"),
        );
      }
      if (name === "boards") {
        await p.waitForSelector("[data-ready]");
        assert.equal(await p.locator("#tiles img").count(), 4);
        if ((await p.locator("#stage").getAttribute("data-ready")) === "3d") {
          await p.locator('[data-eye="b"]').click();
          assert.equal(await p.locator("#which").inputValue(), "B");
        }
      }
      console.log("checked", name);
    }
    assert.deepEqual(errors, []);
  } finally {
    await b.close();
  }
}
main().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
