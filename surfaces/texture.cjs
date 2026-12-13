"use strict";
const sharp = require("sharp"),
  fs = require("fs"),
  geo = require("./geometry.json");
const names = ["CCT", "AprilTag", "ArUco-A", "ArUco-B"];
const sub = (x, y) => x.map((z, i) => z - y[i]),
  dot = (x, y) => x.reduce((s, k, i) => s + y[i] * k, 0),
  cross = ([a, b, c], [d, e, f]) => [
    b * f - c * e,
    c * d - a * f,
    a * e - b * d,
  ],
  len = (x) => Math.sqrt(dot(x, x)),
  unit = (x) => x.map((q) => q / len(x));
const planes = geo.planes.map((q, i) => {
  let u = sub(q[1], q[0]),
    v = sub(q[3], q[0]),
    n = unit(cross(v, u)),
    o = q[0],
    mid = q[0].map((x, j) => (x + q[2][j]) * 0.5);
  let h = [2000, 2000, 540, 540][i],
    w = Math.round((h * len(u)) / len(v)),
    name = names[i];
  let poses = geo.views
    .filter((frame) => i < 2 || frame.small === (i === 2 ? "A" : "B"))
    .map((f) => {
      const k = sub(f.C, mid),
        oblique = dot(n, k) / len(k),
        focal = f.f / len(k),
        quality = oblique * focal;
      return { name: f.id, quality, oblique };
    })
    .sort((a, b) => b.quality - a.quality)
    .slice(0, [12, 10, 8, 8][i]);
  console.log(
    name,
    poses.map((f) => [f.name, Math.round(f.quality)]),
  );
  return { o, u, v, n, h, w, name, poses, tex: new Float32Array(4 * w * h) };
});
function accumulate(g, im, width, height, frame, index) {
  const sel = g.poses.find((f) => f.name === frame.id);
  if (!sel) return;
  let { o, u, v, n, h, w, tex } = g,
    P = frame.P;
  let rows = P.map((row) => [
    dot(o, row) + row[3],
    dot(u, row) / w,
    dot(v, row) / h,
  ]);
  let [[x0, dx, ex], [y0, dy, ey], [z0, dz, ez]] = rows;
  let quality = sel.quality / g.poses[0].quality;
  let depth = z0 + (w * dz + h * ez) * 0.5;
  // Weight observations by footprint on the board. All coordinates are edge-based.
  for (let j = 0, k = 0; j < h; j++) {
    let x = x0 + ex * (j + 0.5) + dx * 0.5,
      y = y0 + ey * (j + 0.5) + dy * 0.5,
      z = z0 + ez * (j + 0.5) + dz * 0.5;
    for (let i = 0; i < w; i++, k += 4, x += dx, y += dy, z += dz) {
      let X = x / z - 0.5,
        Y = y / z - 0.5,
        ix = X | 0,
        iy = Y | 0;
      if (ix < 0 || iy < 0 || ix >= width - 1 || iy >= height - 1) continue;
      let ax = X - ix,
        ay = Y - iy,
        l = 3 * (iy * width + ix),
        b = l + 3 * width;
      let a00 = (1 - ax) * (1 - ay),
        a01 = ax * (1 - ay),
        a10 = (1 - ax) * ay,
        a11 = ax * ay;
      let s = quality * (depth / z) ** 2,
        weight = s * s * s;
      for (let c = 0; c < 3; c++) {
        let val =
          im[l + c] * a00 +
          im[l + 3 + c] * a01 +
          im[b + c] * a10 +
          im[b + 3 + c] * a11;
        tex[k + c] += val * weight;
      }
      tex[k + 3] += weight;
    }
  }
}
async function run() {
  fs.mkdirSync("textures", { recursive: true });
  const inputs = [];
  for (let fr of geo.views) {
    let used = planes.map((g) => g.poses.some((e) => e.name === fr.id));
    if (!used.some(Boolean)) continue;
    const { data, info } = await sharp(fr.src)
      .removeAlpha()
      .raw()
      .toBuffer({ resolveWithObject: true });
    if (info.channels !== 3) throw Error("unexpected PNG pixel format");
    for (let i = 0; i < 4; i++)
      if (used[i]) accumulate(planes[i], data, info.width, info.height, fr, i);
    inputs.push({ view: fr.id, boards: names.filter((_, i) => used[i]) });
  }
  fs.writeFileSync("observations.json", JSON.stringify(inputs, null, 2));
  for (let { tex, w, h, name } of planes) {
    let bytes = Buffer.alloc(w * h * 3);
    for (let k = 0, j = 0; k < tex.length; k += 4, j += 3) {
      if (tex[k + 3] === 0) throw Error("unobserved surface");
      for (let c = 0; c < 3; c++)
        bytes[j + c] = Math.round(tex[k + c] / tex[k + 3]);
    }
    const im = sharp(bytes, { raw: { width: w, height: h, channels: 3 } });
    await im
      .clone()
      .png()
      .toFile("textures/" + name + ".png");
    await im
      .clone()
      .resize({ width: Math.min(640, w) })
      .png()
      .toFile(name + "-check.png");
  }
}
run().catch((e) => {
  console.error(e);
  process.exitCode = 1;
});
