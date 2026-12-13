const fs = require("node:fs"),
  assert = require("node:assert/strict"),
  path = require("node:path");
const { project, radius } = require("./conic.cjs"),
  g = (x, n = 6) => +x.toFixed(n);
const files = [
  [".", "CCT-Level"],
  ["ratios", "CCT-Ratio"],
];
for (let [root, id] of files) {
  const meta = JSON.parse(fs.readFileSync(root + "/poses.json")),
    group = id === "CCT-Ratio";
  let samples = [],
    summary = [],
    rolling = 0,
    maxErr = 0;
  const out = root + "/data";
  fs.mkdirSync(out, { recursive: true });
  let csv = (file, rows) =>
    fs.writeFileSync(
      out + "/" + file + ".csv",
      Object.keys(rows[0]).join(",") +
        "\r\n" +
        rows.map((row) => Object.values(row).join(",")).join("\r\n") +
        "\r\n",
    );
  const buckets = Array.from({ length: 9 }, (_, i) => ({
    min_inclusive: i + 1,
    max_exclusive: i + 2,
    count: 0,
  }));
  let actual = [];
  for (let pose of meta.views) {
    let a = JSON.parse(
      fs.readFileSync(root + "/source/" + pose.file.replace(".png", ".json")),
    );
    assert.equal(a.cct.length, 25);
    assert.equal(a.april.length, 25);
    assert.equal(a.aruco.length, 9);
    assert.equal(pose.position[2], 0.5);
    assert.equal(pose.pitch_deg, 0);
    let ratios = [];
    for (let i = 0; i < 25; i++) {
      const p = project(pose, i),
        j = a.cct[i];
      assert.equal(j.id, 2 * i + 1);
      assert(
        p.xmin > 0 &&
          p.ymin > 0 &&
          p.xmax < 3840 &&
          p.ymax < 2560 &&
          p.major > p.minor,
      );
      const t = (p.angle * Math.PI) / 180,
        co = Math.cos(t),
        sn = Math.sin(t);
      for (let [u, v] of j.outline) {
        let dx = u * 2 - p.x,
          dy = v * 2 - p.y;
        let d = Math.abs(
          Math.hypot(
            (dx * co + dy * sn) / (p.major * 0.5),
            (-dx * sn + dy * co) / (p.minor * 0.5),
          ) - 1,
        );
        maxErr = Math.max(maxErr, d);
        assert(d < 0.0002);
      }
      assert(
        Math.hypot(p.px - j.center[0] * 2, p.py - j.center[1] * 2) < 0.002,
      );
      rolling += j.outline.length;
      ratios.push(p.ratio);
      actual.push(p);
      const bin = buckets.find(
        (b) =>
          g(p.ratio, 6) >= b.min_inclusive && g(p.ratio, 6) < b.max_exclusive,
      );
      if (!bin) throw Error("uncovered " + p.ratio);
      bin.count++;
      samples.push({
        file: pose.file,
        id: j.id,
        row: Math.floor(i / 5) + 1,
        col: (i % 5) + 1,
        ellipse_cx_px: g(p.x),
        ellipse_cy_px: g(p.y),
        major_diameter_px: g(p.major),
        minor_diameter_px: g(p.minor),
        major_minor: g(p.ratio, 6),
        minor_major: g(1 / p.ratio, 8),
        major_angle_cw_deg: g(p.angle),
        projected_center_x_px: g(p.px),
        projected_center_y_px: g(p.py),
        xmin_px: g(p.xmin),
        ymin_px: g(p.ymin),
        xmax_px: g(p.xmax),
        ymax_px: g(p.ymax),
        world_x_H: g(p.center[0]),
        world_y_H: g(p.center[1]),
        world_z_H: 0,
      });
    }
    summary.push({
      file: pose.file,
      orbit_deg: pose.orbit_deg,
      radius_H: g(pose.radius_H),
      height_H: 0.5,
      pitch_deg: 0,
      aruco: pose.visible_aruco_ids[0] === 0 ? "A" : "B",
      center_id: 25,
      center_major_minor: g(ratios[12]),
      min_major_minor: g(Math.min(...ratios)),
      median_major_minor: g([...ratios].sort((a, b) => a - b)[12]),
      max_major_minor: g(Math.max(...ratios)),
      count: 25,
    });
  }
  assert.equal(samples.length, 500);
  assert.equal(new Set(samples.map((z) => z.file + "_" + z.id)).size, 500);
  csv("ellipses", samples);
  csv("images", summary);
  csv("ratio_histogram", buckets);
  fs.copyFileSync(root + "/poses.json", out + "/cameras.json");
  let min = Math.min(...actual.map((p) => p.ratio)).toFixed(3),
    max = Math.max(...actual.map((p) => p.ratio)).toFixed(3);
  let note = [
    group ? "CCT 轴比对照组" : "CCT 固定半径平视组",
    "",
    "20 张无标注图像，3840 × 2560 像素。每张图有 25 个 CCT，合计 500 条几何真值。图像文件名按组独立编号，跨组使用时请同时保留组名。",
    group
      ? "通过改变相机到环绕中心的距离，把中央 25 号码的外轮廓长短轴比依次设为 3、4、5、6、8。每档 4 张，按 −12°、−30°、−150°、−168° 取景。只控制 25 号码，整张图的其余圆码均按各自投影独立计算。"
      : "相机按半径 2.70H 的水平圆弧在两侧各取 10 个机位。两段均以 4.75° 为步长，避开大板背面和小板侧背面。",
    "H 为 AprilTag 大板的边长。相机高度和小板中心高度均为 0.50H，俯仰与滚转均为 0°。按取景范围调节虚拟焦距，逐图内外参数见 cameras.json。",
    "每张仅显示一块 3×3 的 ArUco 小板及支架。一侧为 ID 0–8，另一侧为 ID 9–17，字典 DICT_4X4_50。大板用 DICT_APRILTAG_36h11 编号 0–24。底板为 5×5 四层圆码，第三层 10 个扇区，从板面正视图上方顺时针读，黑 1 白 0，循环移位取最小值。位置 ID 为 1–49 中的 25 个奇数。",
    "",
    "文件说明",
    "images/ 内为原始 PNG。ellipses.csv 每行是一个圆码。images.csv 按图像汇总。ratio_histogram.csv 按长轴除以短轴分箱，区间左闭右开。cameras.json 给出针孔相机参数。",
    "",
    "标注约定",
    "坐标原点在图像左上外沿，x 朝右，y 朝下，首个像素中心为 (0.5, 0.5)。row、col 从 1 开始，按底板自身的排布计数，不随相机方向改变。",
    "标注轮廓取最外层黑线的外缘，世界半径 " +
      radius.toFixed(7) +
      "H。ellipse_cx_px、ellipse_cy_px 是投影椭圆的几何中心。projected_center_x_px、projected_center_y_px 是物理圆心在像平面上的投影。两者存在透视偏差，做相机标定时应区分。",
    "major_diameter_px 和 minor_diameter_px 是长轴和短轴的全长，单位为像素。major_minor 为长轴除以短轴，minor_major 为其倒数。major_angle_cw_deg 从图像 x 正方向顺时针量至长轴，范围为 [0, 180) 度。xmin、ymin、xmax、ymax 是轴对齐包围框边界。world_x_H 等记录物理圆心的世界坐标。",
    "本组实际长短轴比范围约为 " +
      min +
      "–" +
      max +
      "。几何真值由圆的针孔投影计算，未加入镜头畸变、噪声和运动模糊。图形由有限线段逼近并抗锯齿，像素轮廓与连续模型可有亚像素差异。",
    "",
    "使用建议",
    "适合按实测轴比和短轴像素数比较识别率、拟合误差及圆心定位偏差。仅含一个合成布景，适合作为小型对照实验。若划分训练与测试，请按机位或整组场景划分，避免把同图内圆码和相邻视角随机分散到两个集合。",
  ].join("\n");
  fs.writeFileSync(out + "/README.txt", note + "\n");
  console.log(
    id,
    min,
    max,
    rolling,
    maxErr,
    buckets.map((x) => x.count),
  );
  fs.writeFileSync(
    root + "/histogram.json",
    JSON.stringify({ summary, buckets, min, max }),
  );
}
