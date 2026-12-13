const { sqrt, hypot, atan2, cos, sin, PI } = Math;
const dot = (a, b) => a.reduce((sum, z, i) => sum + z * b[i], 0);
const radius = (0.352 / 5) * 1.017;
function project(pose, i) {
  const { position: eye, rotation_world_to_camera: R, K } = pose;
  const f = K[0][0],
    u = K[0][2],
    v = K[1][2],
    r = radius;
  const center = [
    0.07 + (((i % 5) + 0.5) * 1.04) / 5,
    0.971 - ((Math.floor(i / 5) + 0.5) * 0.942) / 5,
    0,
  ];
  const [x, h, d] = R.map((l) =>
    dot(
      l,
      center.map((v, k) => v - eye[k]),
    ),
  );
  const denom = d * d - r * r;
  const a = h * h,
    b = -h * x,
    c = x * x + denom;
  const lambdaPlus = (a + c + hypot(a - c, 2 * b)) / 2,
    lambdaMinus = (a * denom) / lambdaPlus;
  const k = (a * r * r) / denom;
  const major = 2 * f * sqrt(k / lambdaMinus),
    minor = 2 * f * sqrt(k / lambdaPlus);
  const t = atan2(-2 * b, c - a) / 2;
  const ex = (f * x * d) / denom + u,
    ey = (f * h * d) / denom + v;
  const w = hypot(major * cos(t), minor * sin(t)),
    height = hypot(major * sin(t), minor * cos(t));
  return {
    center,
    x: ex,
    y: ey,
    major,
    minor,
    ratio: major / minor,
    angle: (180 + (t * 180) / PI) % 180,
    px: (f * x) / d + u,
    py: (f * h) / d + v,
    xmin: ex - w / 2,
    ymin: ey - height / 2,
    xmax: ex + w / 2,
    ymax: ey + height / 2,
  };
}
module.exports = { project, radius };
