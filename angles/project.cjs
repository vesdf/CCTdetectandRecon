const fs = require("node:fs"),
  D = require("../targets/dict.json");
const { target, keys } = require("../targets/circular.cjs");
const cameras = require("./cameras.json");
const assert = require("node:assert/strict");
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
const height = cos(50 * rad),
  side = M.sqrt(0.75 - height * height);
const stands = [-1, 1].map((j, i) => ({
  c: [small, 0.5 - gap * j, H],
  n: [side, 0.5 * j, height],
  j,
  i,
}));
for (let t of stands) {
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
const W = 1920,
  L = 1280;
const box = (pts, off) => [...pts, ...pts.map((p) => add(p, off))];
const all = [
  ...box(base, [0, 0, -0.018]),
  ...box(big, [0.018, 0, 0]),
  ...stands.flatMap((t) => [
    ...box(q(t.c, t.u, t.v, sw, sw), s(t.n, -0.013)),
    ...box(
      q([small - 0.029, t.c[1], 0.014], X, Y, 0.15, 0.133),
      [0, 0, -0.032],
    ),
  ]),
];
function render(eye, index) {
  let aim = [0.406, 0.5, 0.325],
    fwd = unit(sub(aim, eye));
  let pin = eye[3],
    roll = 0;
  if (eye.length > 3) {
    eye = eye.slice(0, 3);
    fwd = unit(sub(aim, eye));
  }
  let right, down, fx, screen, cx, cy;
  // Center each capture optically by re-aiming the pinhole camera.
  for (let j = 0; j < 12; j++) {
    if (index === 19) fwd = [0, 0, -1];
    let prefer = pin === undefined ? null : [cos(pin * rad), sin(pin * rad), 0];
    let baseX = prefer
        ? unit(sub(prefer, s(fwd, dot(prefer, fwd))))
        : unit(cross(fwd, Z)),
      baseY = unit(cross(fwd, baseX));
    right = add(s(baseX, cos(rad * roll)), s(baseY, sin(rad * roll)));
    down = unit(cross(fwd, right));
    screen = (p) => {
      let r = sub(p, eye);
      return [dot(r, right) / dot(fwd, r), dot(r, down) / dot(fwd, r)];
    };
    let arr = all.map(screen),
      xx = arr.map((p) => p[0]),
      yy = arr.map((p) => p[1]);
    let l = M.min(...xx),
      r = M.max(...xx),
      t = M.min(...yy),
      b = M.max(...yy);
    cx = (r + l) / 2;
    cy = (b + t) / 2;
    fx = M.min((W - 206) / (r - l), (L - 161) / (b - t));
    if (j < 11) fwd = unit(lin(fwd, right, down, cx * 0.78, cy * 0.78));
  }
  let pr = (p) => {
    let [x, y] = screen(p);
    return [fmt(x * fx + W / 2), fmt(y * fx + L / 2)];
  };
  if (index === 19) {
    fx = M.min(
      (W / 2 - 104) / M.max(...all.map((p) => M.abs(screen(p)[0]))),
      (L / 2 - 80) / M.max(...all.map((p) => M.abs(screen(p)[1]))),
    );
  }
  const file = "view-" + String(index + 1).padStart(2, "0");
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
    'stroke="#617386" stroke-opacity=".51" stroke-width=".79" stroke-linejoin="round"';
  const pcolor = (N) => {
    let l = dot(N, [-0.33, -0.235, 0.55]);
    return (
      "rgb(" + [159, 173, 185].map((v) => M.round(v + l * 73)).join(",") + ")"
    );
  };
  function slab(pts, offset, f, post = false) {
    let bottom = pts.map((p) => add(p, offset));
    let mean = s(pts.reduce(add), 0.25);
    let sides = [];
    for (let i = 0; i < 4; i++) {
      let j = (i + 1) % 4,
        p = pts[i],
        q = pts[j],
        n = unit(cross(sub(q, p), offset));
      if (dot(n, sub(p, mean)) < 0) n = s(n, -1);
      if (dot(n, sub(eye, p)) > 0)
        sides.push([[p, q, bottom[j], bottom[i]], n]);
    }
    for (let [side, n] of sides) {
      let dark = dot(n, [-0.53, -0.67, 0.61]) < 0;
      poly(
        side,
        post ? (dark ? url("metalD") : url("metal")) : pcolor(n),
        edge,
      );
    }
    if (dot(offset, sub(eye, mean)) < 0) poly(pts, f, edge);
    else poly(bottom, "#a3b0be", edge);
  }
  function cast(pts, off, blur, opacity) {
    poly(
      pts.map((t) => add(t, off)),
      "#18334b",
      'opacity="' + opacity + '" filter="url(#blur' + blur + ')"',
    );
  }
  const marks = { april: [], aruco: [], cct: [] };
  function grid(c, u, v, n, len, type, first) {
    let gap = len / (n + 0.08),
      sqr = gap * (type === "april" ? 0.777 : 0.747);
    push('<g data-type="' + type + '">');
    for (let i = 0; i < n; i++)
      for (let j = 0; j < n; j++) {
        let id = first + i * n + j,
          bits = D[type][id],
          sz = bits.length,
          cell = sqr / (sz + 2),
          ctr = lin(c, u, v, (j - (n - 1) / 2) * gap, (i - (n - 1) / 2) * gap);
        let d = path(q(ctr, u, v, sqr, sqr));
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
        marks[type].push({ id, corners: q(ctr, u, v, sqr, sqr).map(pr) });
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
  function arc(c, r, a = 0, b = 2 * pi, steps = 48) {
    let out = [];
    for (let j = 0; j <= steps; j++) {
      let h = a + ((b - a) * j) / steps;
      out.push([c[0] + r * sin(h), c[1] + r * cos(h), c[2]]);
    }
    return out;
  }
  function cct(c, r, id) {
    let render = (u, v) => pr([c[0] + r * u, c[1] - r * v, 0]);
    const x = sub(render(1, 0), render(-1, 0)),
      y = sub(render(0, 1), render(0, -1));
    let rr = 0.5 * M.sqrt(M.abs(x[0] * y[1] - x[1] * y[0]));
    push(target(id, render, rr / 74));
    let samples = Array.from({ length: 10 }, (_, n) =>
      render(
        0.669 * sin(((n + 0.5) * pi) / 5),
        -0.669 * cos(((n + 0.5) * pi) / 5),
      ),
    );
    marks.cct.push({ id, center: pr(c), samples });
  }
  function support(t) {
    let [x, y, z] = t.c,
      xp = x - 0.029;
    let foot = q([xp, y, 0.014], X, s(Y, -1), 0.15, 0.133);
    slab(foot, [0, 0, -0.032], url("alum"), true);
    for (let i of [-1, 1])
      for (let j of [-1, 1]) {
        let p = [xp + i * 0.054, y + j * 0.047, 0.014];
        poly(arc(p, 0.008), "#e4ecf0", edge);
        poly(arc(p, 0.0045, 0, 2 * pi, 6), "#59636c");
      }
    let post = (z0, z1, dx, dy) =>
      slab(
        q([xp, y, z1], X, s(Y, -1), dx, dy),
        [0, 0, z0 - z1],
        url("alum"),
        true,
      );
    post(0.014, 0.04, 0.068, 0.068);
    post(0.04, 0.427, 0.038, 0.038);
    for (let axis of [X, Y]) {
      let b = axis === X ? Y : X;
      let sign = M.sign(dot(axis, sub(eye, [xp, y, 0.22])));
      for (let dx of [-0.011, 0, 0.011])
        poly(
          q(
            lin([xp, y, 0.229], axis, b, 0.0192 * sign, dx),
            b,
            Z,
            0.0029,
            0.377,
          ),
          "#556775",
          'opacity=".6"',
        );
    }
    post(0.418, 0.466, 0.061, 0.062);
    const pts = q(t.c, t.u, t.v, sw, sw);
    slab(pts, s(t.n, -0.013), url("white"));
    if (dot(t.n, sub(eye, t.c)) > 0)
      grid(t.c, t.u, t.v, 3, sw, "aruco", 9 * t.i);
  }
  push(
    '<svg xmlns="http://www.w3.org/2000/svg" width="' +
      2 * W +
      '" height="' +
      2 * L +
      '" viewBox="0 0 ' +
      W +
      " " +
      L +
      '">',
  );
  push(
    "<defs>" +
      grad("white", ["#fff", "#fcfdff", "#e8eef3"]) +
      grad(
        "floor",
        ["#edf2f7", "#ffffff", "#fff", "#f4f7f9", "#eef2f5"],
        0.23,
        1,
      ) +
      grad("plate", ["#fff", "#fdfefe", "#f0f4f7", "#e5ebf0"], 0.15, 1) +
      grad("alum", ["#b5c3cc", "#f0f4f7", "#b5bfc6"]) +
      grad(
        "metal",
        ["#8e9da9", "#e6ecf0", "#cbd4da", "#b2bdc7", "#9eacb9"],
        1,
        0.02,
      ) +
      grad(
        "metalD",
        ["#687789", "#a8b8c2", "#95a6b3", "#8293a3", "#657888"],
        1,
        0,
      ) +
      grad("bg", ["#fcfdfe", "#f1f5f9", "#e6ecf2"], 0.28, 1),
  );
  for (let b of [3, 6, 12, 24, 45])
    push(
      '<filter id="blur' +
        b +
        '" x="-125%" y="-180%" width="355%" height="460%" color-interpolation-filters="sRGB"><feGaussianBlur stdDeviation="' +
        b +
        '"/></filter>',
    );
  push('</defs><rect width="100%" height="100%" fill="url(#bg)"/>');
  cast(base, [0.035, 0.031, -0.031], 45, 0.19);
  cast(base, [0.005, 0.011, -0.021], 12, 0.22);
  cast(base, [0.001, 0, -0.019], 3, 0.24);
  let wallfoot = q([width + 0.024, 0.5, -0.018], X, Y, 0.1, 1.002);
  cast(wallfoot, [0.077, 0.061, 0], 45, 0.13);
  for (let t of stands) {
    let [x, y] = t.c,
      foot = q([x - 0.029, y, 0.014], X, s(Y, -1), 0.15, 0.133);
    cast(
      q([x + 0.058, y + 0.031, -0.018], X, Y, 0.23, 0.12),
      [0, 0, 0],
      24,
      0.13,
    );
    cast(
      q([x + 0.112, y + 0.06, -0.018], X, Y, 0.16, 0.16),
      [0, 0, 0],
      45,
      0.1,
    );
    cast(foot, [0.011, 0.004, -0.031], 12, 0.2);
    cast(foot, [0, 0, -0.032], 3, 0.26);
  }
  slab(base, [0, 0, -0.018], url("floor"));
  // Soft contact shading at the perpendicular joint.
  push(
    '<clipPath id="baseClip"><path d="' +
      path(base) +
      '"/></clipPath><g clip-path="url(#baseClip)">',
  );
  for (let [w, b, opacity] of [
    [0.052, 24, 0.084],
    [0.022, 6, 0.12],
    [0.005, 3, 0.2],
  ])
    cast(q([width, 0.5, 0], X, Y, w, 1.04), [0, 0, 0], b, opacity);
  push("</g>");
  let id = 0;
  push('<g data-type="CCT">');
  for (let i = 0; i < 5; i++)
    for (let j = 0; j < 5; j++)
      cct(
        [
          0.07 + ((j + 0.5) * (width - 0.14)) / 5,
          0.971 - ((i + 0.5) * 0.942) / 5,
          0,
        ],
        0.352 / 5,
        keys[id++],
      );
  push("</g>");
  slab(big, [0.018, 0, 0], url("plate"));
  grid([width, 0.5, 0.5], s(Y, -1), s(Z, -1), 5, 1, "april", 0);
  [...stands].sort((a, b) => dot(fwd, sub(b.c, a.c))).forEach(support);
  push("</svg>");
  fs.writeFileSync("source/" + file + ".svg", a.join("\n"));
  fs.writeFileSync("source/" + file + ".json", JSON.stringify(marks));
  let margin = M.min(
    ...all.map((p) => {
      let [x, y] = pr(p);
      return M.min(x, W - x, y, L - y);
    }),
  );
  if (margin < 55) throw Error(file + " crop " + margin);
  const minv = M.min(...stands.map((t) => dot(unit(sub(eye, t.c)), t.n)));
  const dirToBig = dot(unit(sub(eye, [width, 0.5, 0.5])), [-1, 0, 0]);
  console.log(
    file,
    "min cos",
    minv.toFixed(2),
    dirToBig.toFixed(2),
    "fx",
    M.round(2 * fx),
  );
  return {
    file: file + ".png",
    position: eye,
    rotation_world_to_camera: [right, down, fwd],
    K: [
      [fx * 2, 0, W],
      [0, fx * 2, L],
      [0, 0, 1],
    ],
    elevation_deg: fmt(M.asin(-fwd[2]) / rad),
    azimuth_deg: fmt(M.atan2(-fwd[0], fwd[1]) / rad),
  };
}
const views = cameras.map(render);
fs.writeFileSync(
  "poses.json",
  JSON.stringify(
    {
      image_size_px: [W * 2, L * 2],
      units: "H, the side length of the large board",
      world:
        "Origin at the front left corner of the top face of CCT. X toward AprilTag, Y away into the scene in view 01, Z up.",
      camera:
        "OpenCV pinhole, +X right, +Y down, +Z forward. X_cam = R * (X_world - position). Zero distortion.",
      views,
    },
    null,
    2,
  ),
);
