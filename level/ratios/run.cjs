const { render } = require("../scene.cjs"),
  { project } = require("../conic.cjs"),
  fs = require("fs");
const seeds = [-12, -30, -150, -168],
  goals = [3, 4, 5, 6, 8];
const meta = require("../poses.json");
meta.views = [];
for (let j = 0; j < 5; j++)
  for (let k = 0; k < 4; k++) {
    let target = goals[j],
      ang = seeds[k],
      i = 4 * j + k,
      start = 1.025,
      end = 4.5;
    for (let iter = 0; iter < 6; iter++) {
      let R = (start + end) / 2;
      const measure = project(render(ang, i, R).pose, 12).ratio;
      if (measure < target) start = R;
      else end = R;
    }
    let rr = (start + end) / 2;
    for (let n = 0; n < 4; n++)
      rr += (target - project(render(ang, i, rr).pose, 12).ratio) / 2;
    let { svg, pose, marks, margin, minv, dirToBig } = render(ang, i, rr);
    const value = project(pose, 12).ratio;
    pose.target_ratio_id25 = target;
    if (
      Math.abs(value - target) > 0.00002 ||
      marks.aruco.length !== 9 ||
      marks.april.length !== 25 ||
      marks.cct.length !== 25 ||
      /NaN|<text/.test(svg)
    )
      throw Error(pose.file);
    let stem = pose.file.slice(0, -4);
    fs.writeFileSync("source/" + stem + ".svg", svg);
    fs.writeFileSync("source/" + stem + ".json", JSON.stringify(marks));
    console.log(
      stem,
      ang,
      rr.toFixed(3),
      value.toFixed(5),
      minv.toFixed(2),
      dirToBig.toFixed(2),
    );
    meta.views.push(pose);
  }
fs.writeFileSync("poses.json", JSON.stringify(meta, null, 2));
