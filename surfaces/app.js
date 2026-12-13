import * as T from "three";
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js";
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js";
const el = (id) => document.getElementById(id),
  stage = el("stage"),
  modal = el("modal");
const bin = Uint8Array.from(atob(el("data").textContent), (s) =>
  s.charCodeAt(0),
);
const blobURL = (bytes, type) =>
  URL.createObjectURL(new Blob([bytes], { type }));
el("model").href = blobURL(bin, "model/gltf-binary");
const jsLen = new DataView(bin.buffer).getUint32(12, true),
  json = JSON.parse(new TextDecoder().decode(bin.subarray(20, 20 + jsLen)));
for (let [i, im] of json.images.entries()) {
  const v = json.bufferViews[im.bufferView],
    offset = 28 + jsLen + v.byteOffset,
    url = blobURL(bin.subarray(offset, offset + v.byteLength), im.mimeType);
  const b = document.createElement("button"),
    img = document.createElement("img");
  img.src = url;
  img.alt = im.name;
  const titles = ["CCT 底板", "AprilTag 大板", "ArUco 小板 A", "ArUco 小板 B"];
  b.append(img);
  b.insertAdjacentHTML(
    "beforeend",
    "<span><b>" +
      titles[i] +
      "</b><em>" +
      (i < 2 ? "5 × 5" : "3 × 3") +
      "　↗</em></span>",
  );
  b.onclick = () => {
    el("ortho").src = url;
    el("png").href = url;
    el("png").download = im.name + ".png";
    el("tag").textContent =
      titles[i] + "　" + img.naturalWidth + " × " + img.naturalHeight;
    modal.showModal();
  };
  el("tiles").append(b);
}
el("close").onclick = () => modal.close();
modal.onclick = (e) => {
  if (e.target === modal) modal.close();
};
if (location.protocol === "file:") el("bundle").style.display = "none";
const inputs = __CCT_INPUTS__;
async function demo() {
  const renderer = new T.WebGLRenderer({
    antialias: true,
    alpha: true,
    preserveDrawingBuffer: true,
  });
  renderer.setPixelRatio(Math.min(devicePixelRatio || 1, 2));
  stage.prepend(renderer.domElement);
  const scene = new T.Scene(),
    cam = new T.PerspectiveCamera(17, 1, 0.008, 110);
  const ctl = new OrbitControls(cam, renderer.domElement);
  ctl.minDistance = 0.12;
  ctl.maxDistance = 21;
  ctl.maxPolarAngle = Math.PI - 0.03;
  ctl.zoomSpeed = 1.15;
  ctl.rotateSpeed = 0.78;
  const { scene: group } = await new GLTFLoader().parseAsync(bin.buffer, "");
  scene.add(group);
  const light = new T.HemisphereLight(0xfcfeff, 0xe2ebf8, 1.92);
  scene.add(light);
  const sun = new T.DirectionalLight(0xfffbf2, 2.05);
  sun.position.set(-2, 5, 3);
  scene.add(sun);
  let side = new T.DirectionalLight(0xd4e8ff, 1.2);
  side.position.set(3, 2, -4);
  scene.add(side);
  group.traverse((m) => {
    if (!m.isMesh) return;
    const mat = m.material;
    if (mat.map) {
      mat.map.anisotropy = Math.min(
        12,
        renderer.capabilities.getMaxAnisotropy(),
      );
      m.material = new T.MeshBasicMaterial({ map: mat.map, side: T.FrontSide });
    } else {
      mat.metalness *= 0.4;
      mat.side = T.FrontSide;
    }
  });
  const shadow = new T.Group();
  scene.add(shadow);
  function mark(x, y, w, h, r, opacity, id = "base") {
    const b = document.createElement("canvas");
    b.width = 512;
    b.height = 512;
    const c = b.getContext("2d");
    c.fillStyle = "#193754";
    c.filter = "blur(" + r + "px)";
    c.fillRect(96, 96, 320, 320);
    const map = new T.CanvasTexture(b);
    map.colorSpace = T.SRGBColorSpace;
    const m = new T.Mesh(
      new T.PlaneGeometry(w * 1.6, h * 1.6),
      new T.MeshBasicMaterial({
        map,
        transparent: true,
        depthWrite: false,
        opacity,
      }),
    );
    m.position.set(x, -0.0186, -y);
    m.rotation.x = -Math.PI * 0.5;
    m.name = id;
    shadow.add(m);
  }
  mark(0.606, 0.514, 1.21, 1.01, 18, 0.16);
  mark(0.593, 0.503, 1.204, 1.005, 4, 0.1);
  for (let [l, y] of [
    ["A", 0.755],
    ["B", 0.245],
  ]) {
    mark(-0.321, y + 0.01, 0.18, 0.155, 48, 0.17, l);
    mark(-0.33, y, 0.152, 0.137, 9, 0.13, l);
  }
  const buttons = Array.from(document.querySelectorAll("[data-eye]"));
  let preset = "complete";
  const toV = (q) => new T.Vector3(q[0], q[2], -q[1]);
  const points = inputs.planes.flat().map(toV);
  for (let y of [0.245, 0.755])
    for (let x of [-0.41, -0.25])
      for (let j of [-0.07, 0.07]) points.push(toV([x, y + j, -0.018]));
  function draw() {
    renderer.render(scene, cam);
  }
  function fit(az, elv) {
    const a = (az * Math.PI) / 180,
      f = (elv * Math.PI) / 180;
    let axis = new T.Vector3(
      -Math.sin(a) * Math.cos(f),
      Math.sin(f),
      Math.cos(a) * Math.cos(f),
    );
    cam.fov = 15;
    const target = new T.Vector3(0.38, 0.4, -0.5);
    let dist = 6;
    for (let k = 0; k < 6; k++) {
      cam.position.copy(target).addScaledVector(axis, dist);
      cam.lookAt(target);
      cam.updateMatrixWorld();
      cam.updateProjectionMatrix();
      let bounds = new T.Box3().setFromPoints(
        points.map((p) => p.clone().project(cam)),
      );
      const shift = bounds.getCenter(new T.Vector3());
      shift.z = target.clone().project(cam).z;
      const extent = bounds.getSize(new T.Vector3());
      target.copy(shift.unproject(cam));
      dist *= Math.max(extent.x, extent.y) / 1.73;
    }
    ctl.target.copy(target);
    cam.position.copy(target).addScaledVector(axis, dist);
    cam.updateProjectionMatrix();
    ctl.update();
  }
  function size() {
    let w = stage.clientWidth,
      h = stage.clientHeight;
    cam.aspect = w / h;
    cam.updateProjectionMatrix();
    renderer.setSize(w, h);
    draw();
  }
  function toggle() {
    let choice = el("which").value,
      show = el("stands").checked;
    for (let q of group.children) {
      let stand = q.name.startsWith("Stand_"),
        arm = stand
          ? q.name.charAt(6)
          : q.name.startsWith("Face_ArUco")
            ? q.name.slice(-1)
            : null;
      q.visible =
        (!arm || choice === "all" || choice === arm) && (!stand || show);
    }
    shadow.children.forEach(
      (o) =>
        (o.visible =
          o.name === "base" ||
          (show && (choice === "all" || choice === o.name))),
    );
    draw();
  }
  function view(key) {
    preset = key;
    buttons.forEach((b) => b.classList.toggle("active", b.dataset.eye === key));
    if (key === "a" || key === "b") {
      const pose = inputs.views[key === "a" ? 1 : 2];
      el("which").value = key.toUpperCase();
      let r = pose.P[2].slice(0, 3);
      cam.position.copy(toV(pose.C));
      ctl.target.copy(cam.position).addScaledVector(toV(r).normalize(), 1.6);
      cam.fov =
        (360 / Math.PI) * Math.atan(Math.max(1280, 1920 / cam.aspect) / pose.f);
      cam.updateProjectionMatrix();
      ctl.update();
    } else {
      el("which").value = "all";
      if (key === "side") fit(15, 12);
      else fit(36, 58);
    }
    toggle();
  }
  size();
  view("complete");
  ctl.addEventListener("change", draw);
  ctl.addEventListener("start", () => {
    preset = "";
    buttons.forEach((b) => b.classList.remove("active"));
  });
  buttons.forEach((b) => (b.onclick = () => view(b.dataset.eye)));
  el("stands").onchange = toggle;
  el("which").onchange = () => {
    preset = "";
    buttons.forEach((b) => b.classList.remove("active"));
    toggle();
  };
  el("reset").onclick = () => {
    el("stands").checked = true;
    view("complete");
  };
  const zoom = (f) => {
    const d = cam.position.clone().sub(ctl.target).multiplyScalar(f);
    cam.position.copy(ctl.target).add(d);
    ctl.update();
    draw();
    preset = "";
  };
  el("in").onclick = () => zoom(0.8);
  el("out").onclick = () => zoom(1.25);
  window.addEventListener("resize", () => {
    size();
    if (preset) view(preset);
  });
  el("status").hidden = true;
  stage.dataset.ready = "3d";
}
demo().catch((e) => {
  console.warn(e);
  stage.querySelector("canvas")?.remove();
  el("still").src = "@@FALLBACK@@";
  el("still").hidden = false;
  el("status").hidden = true;
  el("scale").style.display = "none";
  document.querySelector(".tools").style.display = "none";
  el("msg").textContent =
    "此设备未能加载交互视图。可查看效果图和四张正面贴图，或下载 GLB。";
  stage.dataset.ready = "still";
});
