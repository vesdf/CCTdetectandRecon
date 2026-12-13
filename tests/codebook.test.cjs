const { test } = require("node:test");
const assert = require("node:assert/strict");
const { keys, minimum } = require("../targets/circular.cjs");
const { render } = require("../level/scene.cjs");
const { project } = require("../level/conic.cjs");
test("10-bit rotational canonicalization and range", () => {
  assert.deepEqual(
    keys,
    Array.from({ length: 25 }, (_, k) => 2 * k + 1),
  );
  for (const id of keys)
    for (let k = 0; k < 10; k++)
      assert.equal(minimum(((id << k) | (id >> (10 - k))) & 1023), id);
});
test("level views include different small boards and projected centers", () => {
  for (const [angle, first] of [
    [-30, 0],
    [-150, 9],
  ]) {
    const { marks, pose } = render(angle, 0, 2.7);
    assert.equal(marks.aruco[0].id, first);
    assert.equal(marks.aruco.length, 9);
    assert.equal(marks.april.length, 25);
    assert.deepEqual(
      marks.cct.map((m) => m.id),
      keys,
    );
    for (const [i, m] of marks.cct.entries()) {
      const e = project(pose, i);
      assert(
        Math.hypot(m.center[0] * 2 - e.px, m.center[1] * 2 - e.py) < 0.002,
      );
      assert(e.major > e.minor && e.minor > 0);
    }
  }
});
