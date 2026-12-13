const fs = require("fs"),
  { render } = require("./scene.cjs");
const { angles, radii } = require("./route.json");
const views = angles.map((ang, i) => {
  const { svg, marks, pose, margin, minv, dirToBig } = render(ang, i, radii[i]);
  if (
    marks.aruco.length !== 9 ||
    marks.april.length !== 25 ||
    marks.cct.length !== 25 ||
    pose.position[2] !== 0.5 ||
    Math.abs(pose.rotation_world_to_camera[2][2]) > 1e-9 ||
    svg.includes("<text")
  )
    throw Error(pose.file);
  let stem = pose.file.slice(0, -4);
  fs.writeFileSync("source/" + stem + ".svg", svg);
  fs.writeFileSync("source/" + stem + ".json", JSON.stringify(marks));
  console.log(
    stem,
    ang,
    pose.visible_aruco_ids[0],
    minv.toFixed(2),
    dirToBig.toFixed(2),
    Math.round(margin),
    Math.round(pose.K[0][0]),
  );
  return pose;
});
const meta = {
  image_size_px: [3840, 2560],
  units: "H is the side length of the vertical AprilTag panel.",
  world:
    "Origin at the front left corner of the CCT top surface. X points toward the large panel, Y from the front to the rear, Z up.",
  camera:
    "Horizontal ideal pinhole. OpenCV convention: X right, Y down, Z forward. X_cam = R * (X_world - position). Zero distortion. Pixel coordinates from upper left image edge.",
  orbit:
    "Camera center = [0.44 + radius_H * sin(orbit_deg), 0.5 - radius_H * cos(orbit_deg), 0.5]. A single ArUco support is enabled in each view.",
  views,
};
fs.writeFileSync("poses.json", JSON.stringify(meta, null, 2));
