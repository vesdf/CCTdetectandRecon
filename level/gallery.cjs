const fs = require("fs"),
  { project } = require("./conic.cjs");
const base = fs.readFileSync("../angles/stage/index.html", "utf8");
const style = `<style>
main{padding-top:18px}.links{border-bottom:1px solid #e2e8ee;margin-bottom:22px;display:flex;gap:clamp(12px,2vw,34px);align-items:center}
.links a{font-size:15px;color:#456174;padding:14px 0;border-bottom:3px solid transparent}.links a.sel{color:#123d53;font-weight:660;border-color:#246d83}
header{padding-bottom:18px}header p{font-size:15px}
.compare{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));border-radius:12px;background:#f2f6f9;overflow:hidden;margin:0 0 16px}
.viewratio{display:block;line-height:1.6;padding:18px 10px 12px;font-size:17px;color:#24485a;font-variant-numeric:tabular-nums;text-align:center;border-bottom:3px solid transparent}
.viewratio:first-child{border-bottom-left-radius:12px}.viewratio:last-child{border-bottom-right-radius:12px}
.viewratio svg{width:100%;display:block;max-width:210px;max-height:94px;margin:auto auto 10px}
.viewratio:hover,.viewratio[aria-pressed=true]{color:#114456;background:#e1eff3;border-color:#246d83}
.under{display:flex;align-items:center;justify-content:space-between;gap:12px;margin:10px 0 22px}.under button{font-weight:550;color:#115272;font-size:14px;white-space:nowrap}
.caption{font-size:13px;gap:4px}.actions{gap:9px}
.downloads{display:flex;flex-wrap:wrap;gap:13px;align-items:center;margin-top:4px}
.summary{padding:16px 0;color:#536c78;line-height:1.7}
#smallangle{font-size:14px;color:#294754}#captionline{background:#f9fafb}
@media(max-width:780px){.links{gap:16px;margin-bottom:13px}.links a{font-size:14px;white-space:nowrap}.viewratio{font-size:14px;padding:14px 6px 7px}.viewratio svg{margin-bottom:6px}.caption{font-size:12px}.caption .actions a:last-child{display:none}.caption .actions{gap:6px}#smallangle{display:none}p,header p{font-size:13px}header h1{font-size:24px}.gallery{gap:15px 9px}.under{margin-bottom:16px}main{padding-top:6px}}
</style>`;
let links = (n) =>
  '<div class="links">' +
  [
    ["ratio", "轴比对照"],
    ["level", "定半径环拍"],
    ["orbit", "360° 自由视角"],
  ]
    .map(
      ([uri, name]) =>
        '<a class="' +
        (n === uri ? "sel" : "") +
        '" href="/' +
        uri +
        '/">' +
        name +
        "</a>",
    )
    .join("") +
  "</div>";
function enlarged(i, r) {
  let p = project(require("./ratios/poses.json").views[i], 12),
    svg = fs.readFileSync(
      "./ratios/source/view-" + String(i + 1).padStart(2, "0") + ".svg",
      "utf8",
    );
  let fragment = svg
    .split('<g data-code="25"')[1]
    .split('<g data-code="27"')[0];
  // Uniform magnification preserves the projected shape.
  let w = p.major * 0.552,
    h = w * 0.435;
  return (
    '<button class="viewratio" data-choose="' +
    r +
    '" aria-pressed="false"><svg viewBox="' +
    [p.x / 2 - w / 2, p.y / 2 - h / 2, w, h].join(" ") +
    '"><g data-code="25"' +
    fragment +
    "</svg>" +
    r +
    "∶1</button>"
  );
}
const compare =
  '<div class="compare">' +
  [3, 4, 5, 6, 8].map((r, i) => enlarged(i * 4, r)).join("") +
  '</div><div class="under"><p>上方为 25 号码的等宽放大图，点选轴比可筛选对应机位。</p><button id="all">显示全部 20 张</button></div>';
const shared = base.split("</head>")[0] + style + "</head>";
fs.writeFileSync(
  "common.html",
  shared.replace("标定板 · 20 个相机视角", "标定板 · 水平环绕") +
    "<body><main>" +
    links("orbit"),
);
for (let ratio of [true, false]) {
  let root = ratio ? "ratios" : ".",
    name = ratio ? "Ratio" : "Level",
    route = ratio ? "ratio" : "level";
  const stats = JSON.parse(fs.readFileSync(root + "/histogram.json"));
  const pageName = ratio ? "圆形编码靶标 · 轴比对照" : "标定板 · 等高环绕";
  const desc = ratio
    ? "中央 25 号码设 5 档长短轴比，每档 4 个方向。共 20 张，500 条圆码标注。"
    : "相机高度 0.5H，半径 2.7H，俯仰角 0°。两侧各 10 张，单张仅保留一块小板。";
  let html = base
    .replace("</head>", style + "</head>")
    .replace("<main><header>", "<main>" + links(route) + "<header>")
    .replace("标定板 · 20 个相机视角", pageName)
    .replace("标定板的 20 个相机视角", pageName)
    .replace("无标注 · 3840 × 2560 像素 · 点击图片放大", desc)
    .replaceAll("Calibration-20-PNG", "CCT-" + name + "-20")
    .replaceAll("Calibration-20-SVG", "CCT-" + name + "-vector")
    .replaceAll("Calibration-cameras", "CCT-" + name + "-cameras")
    .replace("下载全部 PNG", "下载数据集 ZIP")
    .replace("下载全部 SVG", "矢量图 SVG")
    .replace(
      "</nav></header>",
      '<a class="btn" href="/download/CCT-' +
        name +
        '-ellipses.csv" download>标注 CSV</a></nav></header>' +
        (ratio
          ? compare
          : '<p class="summary">已避开背面遮挡，图片内没有标注或编号。长短轴比从 ' +
            stats.min +
            " 到 " +
            stats.max +
            "，点击任一图片放大。</p>"),
    )
    .replace(
      "<footer>",
      '<p class="summary">无标注 PNG · 3840 × 2560 像素。每张图有 25 个圆码，标注按最外层黑线的外缘计算。数据集包含每个圆码的实际轴比、短轴像素数、椭圆中心、物理圆心投影、方向角、包围框及逐图相机参数。</p><footer>',
    )
    .replaceAll("/views/", "/" + route + "/")
    .replace("点选轴比", "点选轴比")
    .replace('<div class="bottom">', '<div class="bottom">')
    .replace(
      '<div class="actions"><a id="vector"',
      '<span id="smallangle"></span><div class="actions"><a id="vector"',
    )
    .replace(
      "let current=0",
      "const stats=" +
        JSON.stringify(stats.summary) +
        ";let current=0;let list=stats.map((_,i)=>i)",
    )
    .replace(
      "article.innerHTML=",
      `article.dataset.id=i;const caption=fmt(i)+'　'+${ratio ? "stats[i].center_major_minor+'∶1'" : "stats[i].orbit_deg+'°'"};article.innerHTML=`,
    )
    .replace("<span>'+fmt(i)+'</span>", "<span>'+caption+'</span>")
    .replace(
      "current=(20+i)%20",
      `current=(20+i)%20
 get('smallangle').textContent='实际轴比范围　'+stats[current].min_major_minor.toFixed(2)+' – '+stats[current].max_major_minor.toFixed(2)`,
    )
    .replaceAll("openView(current-1)", "move(-1)")
    .replaceAll("openView(current+1)", "move(1)")
    .replace("openView(current+(dx>0?-1:1))", "move(dx>0?-1:1)")
    .replace(
      "</script>",
      `
 function move(by){openView(list[(list.indexOf(current)+list.length+by)%list.length])}
 function pick(r){
 list=stats.map((_,i)=>i).filter(i=>!r||stats[i].center_major_minor===r)
 document.querySelectorAll('article').forEach(a=>a.hidden=!list.includes(+a.dataset.id))
 document.querySelectorAll('.viewratio').forEach(a=>a.setAttribute('aria-pressed',Number(a.dataset.choose)===r))
 }
 document.querySelectorAll('.viewratio').forEach(a=>a.onclick=()=>pick(a.getAttribute('aria-pressed')==='true'?0:Number(a.dataset.choose)))
 if(get('all'))get('all').onclick=()=>pick(0)
 </script>`,
    );
  fs.writeFileSync(root + "/stage/index.html", html);
}
