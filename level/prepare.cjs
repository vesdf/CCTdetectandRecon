const fs = require("node:fs");
const a = Array.from({ length: 10 }, (_, j) => 1 - 4.75 * j);
const angles = [...a, ...a.toReversed().map((x) => -180 - x)];
fs.writeFileSync(
  "route.json",
  JSON.stringify({ angles, radii: angles.map(() => 2.7) }),
);
