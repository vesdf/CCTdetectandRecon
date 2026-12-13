const fs = require("fs"),
  { target, keys } = require("./circular.cjs");
let svg = fs.readFileSync("calibration-5.svg", "utf8");
let layer = `<g font-family="Arial,Noto Sans CJK SC,Microsoft YaHei,sans-serif" fill="#142e46">
<g stroke="#457896" stroke-width="2.2" stroke-linecap="round" stroke-linejoin="round" fill="none">
<path d="M115 269H260L330 413"/><path d="M1255 213H1430L1541 278"/>
<path d="M1070 558V655"/>
</g>
<g fill="#256688"><circle cx="330" cy="413" r="6"/><circle cx="1541" cy="278" r="6"/><circle cx="1070" cy="655" r="6"/></g>
<g font-size="43" font-weight="bold">
<text x="110" y="126">ArUco <tspan dx="14" fill="#236583" font-size="34" font-weight="500">3 × 3　两块</tspan></text>
<text x="1250" y="126">AprilTag <tspan dx="12" fill="#236583" font-size="34" font-weight="500">5 × 5</tspan></text>
<text x="931" y="393">CCT <tspan dx="12" fill="#236583" font-size="34" font-weight="500">5 × 5</tspan></text>
</g>
<g font-size="29" fill="#3a536a">
<text x="111" y="180">边长 H/4 　中心高度 H/2</text>
<text x="111" y="228">倾角 50° 　内夹角 120°</text>
<text x="1251" y="181">边长 H　与底板垂直</text>
<text x="932" y="449">第三层分为 10 个扇区，每区 36°</text>
<text x="932" y="500">循环移位取最小值</text>
</g>
${target(25, (x, y) => [750 + x * 121, 431 + y * 121], 1.72)}
<text x="750" y="604" font-size="26" fill="#345570" text-anchor="middle" font-family="DejaVu Sans Mono,monospace">25 = 0000011001₂</text>
</g>`;
fs.writeFileSync("info-5.svg", svg.replace("</svg>", layer + "</svg>"));
let doc =
  '<svg xmlns="http://www.w3.org/2000/svg" width="2360" height="2000" viewBox="0 0 2360 2000"><title>CCT 5 × 5</title><rect width="2360" height="2000" fill="white"/>';
for (let i = 0; i < 25; i++) {
  let row = Math.floor(i / 5),
    col = i % 5,
    r = (0.352 / 5) * 2000;
  let cx = (0.07 + ((col + 0.5) * 1.04) / 5) * 2000,
    cy = (0.029 + ((row + 0.5) * 0.942) / 5) * 2000;
  doc += target(keys[i], (x, y) => [cx + r * x, cy + r * y], 1.87);
  doc +=
    '<text font-family="DejaVu Sans,Arial,sans-serif" fill="#101519" font-size="36" x="' +
    (cx + r * 0.93) +
    '" y="' +
    (cy + r * 0.98) +
    '">' +
    String(keys[i]).padStart(2, "0") +
    "</text>";
}
fs.writeFileSync("cct-5.svg", doc + "</svg>");
