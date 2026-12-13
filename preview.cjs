// Generate contact sheets and thumbnails without modifying the original PNGs.
const fs = require("node:fs"),
  sharp = require("sharp");
async function main() {
  for (const folder of process.argv.slice(2)) {
    const images =
      folder === "angles" ? folder + "/full" : folder + "/data/images";
    const out = folder + "/preview";
    fs.mkdirSync(out, { recursive: true });
    const tiles = [];
    for (let i = 0; i < 20; i++) {
      const name = "view-" + String(i + 1).padStart(2, "0") + ".png";
      const thumb = out + "/" + name;
      await sharp(images + "/" + name)
        .resize(720, 480)
        .png()
        .toFile(thumb);
      tiles.push({
        input: await sharp(thumb).resize(420, 280).png().toBuffer(),
        left: 12 + (i % 4) * 432,
        top: 12 + Math.floor(i / 4) * 292,
      });
    }
    await sharp({
      create: { width: 1740, height: 1472, channels: 3, background: "#fff" },
    })
      .composite(tiles)
      .jpeg({ quality: 93 })
      .toFile(out + "/overview.jpg");
  }
}
main().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
