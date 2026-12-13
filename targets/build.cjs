const fs = require("fs"),
  D = require("./dict.json");
const M = Math,
  pi = M.PI,
  rad = pi / 180,
  sin = M.sin,
  cos = M.cos,
  fmt = (x) => +x.toFixed(3),
  add = (a, b) => a.map((v, i) => v + b[i]),
  s = (a, k) => a.map((v) => v * k),
  sub = (a, b) => add(a, s(b, -1)),
  dot = (a, b) => a.reduce((v, y, i) => v + y * b[i], 0),
  cross = ([a, b, c], [x, y, z]) => [
    b * z - c * y,
    c * x - a * z,
    a * y - b * x,
  ],
  unit = (a) => s(a, 1 / M.sqrt(dot(a, a))),
  lin = (a, b, c, t, h) => add(add(a, s(b, t)), s(c, h));
const X = [1, 0, 0],
  Y = [0, 1, 0],
  Z = [0, 0, 1],
  width = 1.18,
  small = -0.302,
  sw = 0.25,
  H = 0.5,
  gap = 0.255;
const eye = [0.408, -0.7, 1.845],
  focus = [0.408, 0.52, 0.28],
  dir = unit(sub(focus, eye)),
  right = unit(cross(dir, Z)),
  up = unit(cross(right, dir));
function point(p) {
  let r = sub(p, eye);
  let dep = dot(dir, r) + 0.18 * (p[2] - 0.31);
  return [dot(r, right) / dep, -dot(r, up) / dep];
}
const height = cos(50 * rad),
  side = M.sqrt(0.75 - height * height),
  k = M.sqrt(0.75),
  axis = [side / k, 0, height / k],
  top = [-height / k, 0, side / k];
let mirrors = [-1, 1].map((j, i) => ({
  c: [small, 0.5 - gap * j, H],
  n: [side, 0.5 * j, height],
  u: add(s(Y, k), s(axis, -0.5 * j)),
  v: s(top, -1),
  j,
  i,
}));
for (let t of mirrors) {
  t.u = unit(cross(Z, t.n));
  t.v = cross(t.u, t.n);
}
const q = (c, u, v, w, h) => [
  lin(c, u, v, -w / 2, -h / 2),
  lin(c, u, v, w / 2, -h / 2),
  lin(c, u, v, w / 2, h / 2),
  lin(c, u, v, -w / 2, h / 2),
];
const base = q([width / 2, 0.5, 0], X, s(Y, -1), width, 1),
  big = q([width, 0.5, 0.5], s(Y, -1), s(Z, -1), 1, 1);
let all = [
  ...base,
  ...big,
  ...mirrors.flatMap((t) => [
    ...q(t.c, t.u, t.v, sw, sw),
    ...q([small - 0.018, t.c[1], 0], X, Y, 0.14, 0.132),
  ]),
].map(point);
let ext = (i) => {
  let a = all.map((p) => p[i]);
  return [M.min(...a), M.max(...a)];
};
let [xmin, xmax] = ext(0),
  [ymin, ymax] = ext(1),
  W = 2060,
  scale = (W - 230) / (xmax - xmin),
  L = M.round((ymax - ymin) * scale + 218);
const pr = (p) => {
  let [x, y] = point(p);
  return [fmt((x - xmin) * scale + 110), fmt((y - ymin) * scale + 92)];
};
console.log(
  W,
  L,
  mirrors,
  "dihedral",
  180 - M.acos(dot(...mirrors.map((m) => m.n))) / rad,
  "tilt",
  M.acos(height) / rad,
);
console.log(
  "base",
  base.map(pr),
  "wall",
  big.map(pr),
  "small",
  mirrors.map((t) => q(t.c, t.u, t.v, sw, sw).map(pr)),
);
let a = [],
  push = (str) => a.push(str);
const path = (pts) => "M" + pts.map((p) => pr(p).join(" ")).join("L") + "Z",
  poly = (pts, f, attrs = "") =>
    push('<path d="' + path(pts) + '" fill="' + f + '" ' + attrs + "/>");
const grad = (id, colors, x = 1, y = 1) =>
  '<linearGradient id="' +
  id +
  '" x2="' +
  x +
  '" y2="' +
  y +
  '">' +
  colors
    .map(
      (x, i) =>
        '<stop offset="' +
        fmt(i / (colors.length - 1)) +
        '" stop-color="' +
        x +
        '"/>',
    )
    .join("") +
  "</linearGradient>";
const url = (f) => "url(#" + f + ")";
const edge =
  'stroke="#637386" stroke-opacity=".38" stroke-width=".95" stroke-linejoin="round"';
function slab(
  pts,
  offset,
  f,
  mat = ["#c5cdd3", "#84939e", "#9eabb5", "#c5cdd3"],
) {
  let b = pts.map((p) => add(p, offset));
  poly(b, mat[2], edge);
  for (let i = 0; i < 4; i++) {
    let j = (i + 1) % 4;
    poly([pts[i], pts[j], b[j], b[i]], mat[i], edge);
  }
  poly(pts, f, edge);
}
function cast(pts, off, blur, opacity) {
  poly(
    pts.map((t) => add(t, off)),
    "#12293f",
    'opacity="' + opacity + '" filter="url(#blur' + blur + ')"',
  );
}
function grid(c, u, v, n, len, type, first) {
  let gap = len / (n + 0.08),
    box = gap * (type === "april" ? 0.777 : 0.747);
  push('<g data-type="' + type + '">');
  for (let i = 0; i < n; i++)
    for (let j = 0; j < n; j++) {
      let id = first + i * n + j,
        bits = D[type][id],
        sz = bits.length,
        cell = box / (sz + 2),
        ctr = lin(c, u, v, (j - (n - 1) / 2) * gap, (i - (n - 1) / 2) * gap);
      let d = path(q(ctr, u, v, box, box));
      bits.forEach((row, yy) => {
        for (let xx = 0; xx < sz; xx++) {
          if (!row[xx]) continue;
          let end = xx + 1;
          while (row[end]) end++;
          d += path(
            q(
              lin(
                ctr,
                u,
                v,
                ((xx + end - sz) * cell) / 2,
                (yy + 0.5 - sz / 2) * cell,
              ),
              u,
              v,
              (end - xx) * cell,
              cell,
            ),
          );
          xx = end - 1;
        }
      });
      push(
        '<path data-id="' +
          id +
          '" d="' +
          d +
          '" fill-rule="evenodd" fill="#0b1016"/>',
      );
    }
  push("</g>");
}
function arc(c, r, a = 0, b = 2 * pi, steps = 80) {
  let out = [];
  for (let j = 0; j <= steps; j++) {
    let h = a + ((b - a) * j) / steps;
    out.push([c[0] + r * sin(h), c[1] + r * cos(h), c[2]]);
  }
  return out;
}
const { target, keys } = require("./circular.cjs");
function cct(c, r, id) {
  let render = (u, v) => pr([c[0] + r * u, c[1] - r * v, 0]);
  let rr = (render(1, 0)[0] - render(-1, 0)[0]) / 2;
  push(target(id, render, rr / 76));
  const P = pr([c[0] + r * 0.97, c[1] - r * 0.92, 0.0001]),
    x = pr([c[0] + r * 1.98, c[1] - r * 0.92, 0.0001]),
    y = pr([c[0] + r * 0.97, c[1] - r * 1.92, 0.0001]);
  let mat = [
    ...sub(x, P).map((x) => fmt(x / 100)),
    ...sub(y, P).map((x) => fmt(x / 100)),
    ...P,
  ];
  push(
    '<text transform="matrix(' +
      mat.join(" ") +
      ')" font-size="29" font-weight="500" fill="#142d45" font-family="DejaVu Sans,Arial,sans-serif">' +
      String(id).padStart(2, "0") +
      "</text>",
  );
}
function rack(t) {
  let [x, y, z] = t.c,
    xp = x - 0.029;
  let foot = q([xp, y, 0.014], X, s(Y, -1), 0.15, 0.133);
  cast(foot, [0.014, -0.001, -0.022], 12, 0.16);
  cast(foot, [0.002, 0, -0.022], 4, 0.34);
  cast(
    q([xp + 0.21, y + 0.072, -0.012], X, Y, 0.39, 0.049),
    [0, 0, 0],
    19,
    0.13,
  );
  slab(foot, [0, 0, -0.032], url("alum"));
  for (let i of [-1, 1])
    for (let j of [-1, 1]) {
      let p = [xp + i * 0.054, y + j * 0.047, 0.014];
      poly(arc(p, 0.008, 0, 2 * pi, 24), "#e4ecf0", edge);
      poly(arc(p, 0.0045, 0, 2 * pi, 6), "#59636c");
    }
  let post = (z0, z1, dx, dy, fill) => {
    let corners = q([xp, y, z1], X, s(Y, -1), dx, dy);
    slab(corners, [0, 0, z0 - z1], url("alum"), [
      "#657684",
      "#748898",
      fill,
      "#8b9ca9",
    ]);
  };
  post(0.014, 0.04, 0.068, 0.068, url("post"));
  post(0.04, 0.463, 0.038, 0.038, url("post"));
  post(0.418, 0.482, 0.061, 0.062, url("post"));
  for (let dx of [-0.011, 0, 0.011])
    poly(
      q([xp + dx, y - 0.0192, 0.227], X, Z, 0.0029, 0.372),
      "#536575",
      'opacity=".75"',
    );
  const pts = q(t.c, t.u, t.v, sw, sw);
  slab(pts, s(t.n, -0.013), url("white"));
  grid(t.c, t.u, t.v, 3, sw, "aruco", 9 * t.i);
}
function make(n) {
  a = [];
  push(
    '<svg xmlns="http://www.w3.org/2000/svg" width="' +
      W +
      '" height="' +
      L +
      '" viewBox="0 0 ' +
      W +
      " " +
      L +
      '"><title>AprilTag · ' +
      n +
      "×" +
      n +
      " CCT · 双 ArUco 标定架</title>",
  );
  push(
    "<defs>" +
      grad("white", ["#ffffff", "#fcfdff", "#eaf0f4"]) +
      grad(
        "floor",
        ["#f0f4f7", "#ffffff", "#fff", "#f5f7fa", "#dce3e9"],
        1,
        0.12,
      ) +
      grad("plate", ["#fbfcfd", "#ffffff", "#f4f8fb", "#e4ebf0"], 0.08, 1) +
      grad("alum", ["#b5c3cc", "#f0f4f7", "#b5bfc6"]) +
      grad(
        "post",
        ["#738390", "#dee4e9", "#9babb5", "#d0d7dc", "#718393"],
        1,
        0,
      ) +
      grad("bg", ["#fcfdfe", "#f4f7fa", "#e6ecf2"], 0.3, 1) +
      grad("joint", ["#354858", "#cfd8df", "#ffffff"], 1, 0),
  );
  for (let b of [4, 12, 19, 42])
    push(
      '<filter id="blur' +
        b +
        '" filterUnits="userSpaceOnUse" x="-200" y="-200" width="' +
        (W + 400) +
        '" height="' +
        (L + 400) +
        '"><feGaussianBlur stdDeviation="' +
        b +
        '"/></filter>',
    );
  push('</defs><rect width="100%" height="100%" fill="url(#bg)"/>');
  cast(base, [0.03, 0.018, -0.039], 42, 0.17);
  cast(base, [0, 0.003, -0.024], 12, 0.24);
  cast(base, [0.003, 0.001, -0.019], 4, 0.18);
  slab(base, [0, 0, -0.018], url("floor"));
  let id = 0;
  push('<g data-type="CCT">');
  for (let i = 0; i < n; i++)
    for (let j = 0; j < n; j++) {
      let center = [
        0.07 + ((j + 0.5) * (width - 0.14)) / n,
        0.971 - ((i + 0.5) * 0.942) / n,
        0,
      ];
      cct(center, 0.352 / n, keys[id++]);
    }
  push("</g>");
  slab(big, [0.018, 0, 0], url("plate"));
  grid([width, 0.5, 0.5], s(Y, -1), s(Z, -1), 5, 1, "april", 0);
  mirrors.forEach(rack);
  push("</svg>");
  fs.writeFileSync("calibration-" + n + ".svg", a.join("\n"));
}
make(5);
