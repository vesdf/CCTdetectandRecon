const assert = require("node:assert/strict");
const fmt = (n) => +n.toFixed(3);
const minimum = (id) =>
  Math.min(
    ...Array.from(
      { length: 10 },
      (_, i) => ((id >>> i) | (id << (10 - i))) & 1023,
    ),
  );
const keys = Array.from(
  new Set(Array.from({ length: 49 }, (_, i) => minimum(i + 1))),
).sort((a, b) => a - b);
assert.deepEqual(
  keys,
  Array.from({ length: 25 }, (_, i) => 2 * i + 1),
);
function target(id, map, weight = 1) {
  const bits = id.toString(2).padStart(10, "0"),
    black = "#080d12";
  const start = (i, r) =>
    map(Math.sin((i * Math.PI) / 5) * r, -Math.cos((i * Math.PI) / 5) * r)
      .map(fmt)
      .join(" ");
  const arc = (a, b, r, steps = 10) =>
    Array.from({ length: steps + 1 }, (_, i) =>
      start(a + ((b - a) * i) / steps, r),
    ).join("L");
  const circle = (r, fill, w, ring) =>
    '<path data-layer="' +
    ring +
    '" d="M' +
    arc(0, 10, r, 110) +
    'Z" fill="' +
    fill +
    '" stroke="' +
    black +
    '" stroke-width="' +
    fmt(w * weight) +
    '" stroke-linejoin="round"/>';
  let out = '<g data-code="' + id + '" data-bits="' + bits + '">';
  out += circle(1, "white", 2.65, 4);
  out += '<g data-layer="3" stroke-linejoin="round">';
  for (let i = 0; i < 10; i++) {
    let d = "M" + arc(i, i + 1, 0.849) + "L" + arc(i + 1, i, 0.492) + "Z";
    out +=
      '<path data-sector="' +
      i +
      '" data-bit="' +
      bits[i] +
      '" d="' +
      d +
      '" fill="' +
      (bits[i] === "1" ? black : "white") +
      '" stroke="' +
      black +
      '" stroke-width="' +
      fmt(1.55 * weight) +
      '"/>';
  }
  for (let i = 0; i < 10; i++)
    if (bits[i] === "1" && bits[(i + 9) % 10] === "1")
      out +=
        '<path d="M' +
        start(i, 0.5) +
        "L" +
        start(i, 0.842) +
        '" stroke="#edf1f4" stroke-width="' +
        fmt(1.42 * weight) +
        '"/>';
  out +=
    "</g>" +
    circle(0.849, "none", 1.98, 0).replace(
      'data-layer="0"',
      'data-outline="3"',
    ) +
    circle(0.492, "white", 1.97, 2) +
    circle(0.301, black, 1.35, 1) +
    "</g>";
  return out;
}
module.exports = { target, keys, minimum };
