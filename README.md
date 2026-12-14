# CCTdetectandRecon

**CCT 标定板检测与多视图三维重建**

从合成图像提取 10 位圆形编码靶标（CCT），校正透视投影造成的中心偏差，按编码跨视角匹配，重建圆心、两块 ArUco 小板以及带正面贴图的 GLB 模型。

![四块板面及其三维位置](docs/boards.png)

## 模型与数据下载

[全图 best.pt](models/full/best.pt) · [单码 best.pt](models/roi/best.pt) · [完整权重与日志](archive/runs-results.zip) · [40 张图评测](evaluation40/CCT-40-evaluation.zip) · [数据目录和合并说明](archive/README.md)

[下载整个归档分支](https://github.com/vesdf/CCTdetectandRecon/archive/refs/heads/cct-archive-20261213.zip)。解压后执行 `python archive/restore.py`，合并大文件并核对 SHA256。推理权重分别位于 models/full 和 models/roi。所有权重均来自本次 Colab T4 训练，完整日志包和早期试跑文件请按归档说明区分。

### Level 和 Ratio 共 40 张合成图

每张 3840 × 2560。全图检测匹配 976/1000 个 CCT，Level 为 500/500，Ratio 为 476/500。下表为像素 RMSE，单码外推 24 个圆心，多码选 9 个位置拟合并留出 16 个。

| 方法 | 圆心 | 固定序号交点 | 单码 H | 多码 H |
|---|---:|---:|---:|---:|
| 全图 | 4.155 | 5.190 | 47.247（40/40） | 2.486（38/40） |
| 全图加单码 | 1.682 | 15.289 | 22.374（40/40） | 0.821（40/40） |
| 图像几何细化 | 0.056 | 0.120 | 3.231（40/40） | 0.017（40/40） |

图像几何细化的圆心和交点只统计中央 25 号码，多码使用额外的局部黑心搜索。H 仅使用 CCT 设计和图像观测。已知 ID 真值框关联与灰度匹配指定 25 号码得到的网络单码外推相同，尚未测试任意码字解码。33 号码存在半圈对称，利用 25 号码辅助消除方向歧义后，两阶段交点 RMSE 降至 2.732 px。详见[测量说明](evaluation40/README.md)。

## 训练与单码实验

- [两阶段 YOLO11-Pose](training/README.md) 提供 2,640 张合成图的生成与校验、12,000 张单码裁块、训练和测试。直接上传 [Colab 笔记本](training/CCT-Expanded-Colab.ipynb) 或在有 CUDA 的环境中进入 training 并运行 `python pipeline.py`。本归档额外包含原图和训练权重。
- [单个 CCT 的单应矩阵实验](single/README.md) 使用中央码的 20 个交点外推其他 24 个圆心。
- [原 40 张图的对照实验](pose40/README.md) 提供标签转换程序与 CPU 短训记录。

Windows 可用 `Sync-CCT.ps1` 同步到当前用户的 `Desktop\CCT`。脚本只克隆到空目录或快进更新同一仓库的干净 main 分支。用 VS Code 打开 `CCT.code-workspace` 即可从项目根目录工作。

## 快速复现

在项目根目录运行。验证环境为 Linux、Python 3.12、Node.js 24、Chromium 和 Blender 4.3。使用 Node.js 22.12 或更新版本。安装 Blender 并将命令加入 PATH，或设置环境变量 `BLENDER` 指向可执行文件。只做检测和三角化可跳过 Blender。

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
npm ci
npx playwright install chromium
python pipeline.py all
python tests/check_results.py
python serve.py
```

Windows PowerShell 用 `.venv\Scripts\Activate.ps1` 激活环境。已有系统 Chromium 时可设置 `CHROMIUM_PATH`，Linux 存在 `/usr/bin/chromium` 时默认使用该程序。Linux 缺少浏览器系统库时可按 Playwright 的说明安装系统依赖。

默认在本机端口 3030 提供下列页面。启动服务前先生成相应结果。

| 入口 | 用途 |
|---|---|
| [轴比对照](http://127.0.0.1:3030/ratio/) | 选择档位，查看同一方向上的不同透视压缩程度 |
| [等高环拍](http://127.0.0.1:3030/level/) | 固定半径，两侧各 10 个视角 |
| [自由环绕](http://127.0.0.1:3030/orbit/) | 旋转场景并保存当前视角的 SVG |
| [检测和三维坐标](http://127.0.0.1:3030/reconstruction/) | 查看圆心、两种中心的偏移和分组误差 |
| [板面复原](http://127.0.0.1:3030/boards/) | 旋转模型，切换小板，下载 GLB 和单板贴图 |
| [双小板视角](http://127.0.0.1:3030/views/) | 另运行 `python pipeline.py extras` 后可用 |

没有浏览器服务时，可直接打开 `recon/viewer.html` 或 `surfaces/viewer.html`。模型查看器需要 WebGL 2，不支持时显示静态预览。脚本不会把输入图片上传到网络。

### 分步执行

| 命令 | 输入及结果 |
|---|---|
| `python pipeline.py generate` | 用 SVG 和 Chromium 生成两个 20 张的 3840 × 2560 数据集、真值、相机参数和图库 |
| `python pipeline.py recon` | 读取生成的两组图，检测、解码、三角化、评估并生成交互报告 |
| `python pipeline.py model` | 从前两步恢复板面纹理并导出 GLB。加 `--render` 用 Cycles 额外渲染一张 PNG |
| `python pipeline.py all` | 按上述顺序运行三个阶段。也支持 `--render` |
| `python pipeline.py extras` | 额外生成独立的 5 × 5 圆码板、带说明的场景和 20 张较高机位的双小板图 |

`output/` 存放数据集 ZIP、重建结果 ZIP、模型 ZIP 和 `CCT-Boards.glb`。大体积输出、缓存和第三方依赖均由脚本产生，源码仓库只附小型示例图。

### 只运行已有数据的检测与重建

先将两个数据集分别解压到不同目录。各目录直接包含 `images/` 和 `cameras.json`，评估还需要 `ellipses.csv`。可在独立目录执行以下命令。顺序是轴比组、等高组。

```bash
python /path/to/repo/recon/run.py /path/to/Ratio /path/to/Level --evaluate
```

去掉 `--evaluate` 可跳过真值对比。检测只读取图像和逐图文件名、相机内参 K。结果写在当前工作目录的 `result/`，缓存存入 `Ratio/` 和 `Level/`。使用不同输入集合时请采用新工作目录。此入口需要同一标定架的完整观测，所有目标须在至少两个不同机位中出现。

## 检测流程

![椭圆几何中心和物理圆心投影对比](docs/centers.png)

1. **相机定位**。检测 5 × 5 AprilTag 36h11，拟合方形边缘并求交点。利用已知竖板布局、内参和 PnP 估计相机位姿。
2. **候选黑芯**。灰度阈值为 123，提取孤立黑芯。利用大板底边和垂直关系求底板单应矩阵，将轮廓映射至底板平面，按尺寸和圆度筛选。
3. **外环拟合**。以标称半径 0.0704H 采集外圈像素，依据暗度和面积雅可比加权拟合二次曲线。圆周 24 个区间中至少 21 个有足够支持，中心与黑芯位置必须一致。
4. **圆心校正**。先在整平坐标中求二次曲线中心，再映射回图像。若 Q 表示图像二次曲线、Hₚ 表示底板到图像的单应矩阵，等价的极点关系为 `p ∝ Q⁻¹ Hₚ⁻ᵀ (0,0,1)ᵀ`。
5. **扇区解码**。以底板上方为起点顺时针读 10 个扇区。每个扇区在半径的 59%–75% 和扇区角宽的 32%–68% 内采样 25 次，灰度中位数低于 128 记为 1。循环移位取最小值，验证合法 ID 和重复 ID。1 到 49 经过该规则去重后是 25 个奇数。
6. **三维重建**。用同 ID 多视图线性三角化初始化，以 soft-L1 损失优化重投影误差。圆心三维坐标自由求解。相机位姿保持固定。两块小板分别用 ArUco 4×4_50 的 0–8、9–17 号角点拟合。
7. **板面恢复**。依据视角和投影分辨率选图，按各板面投影加权融合。Blender 输出带四张内嵌纹理的 GLB。正面由图像恢复，底板外形沿用设计尺寸并以边缘核查，板厚、背面和支架按设计补全。

## 数据与指标

![中央圆码的五个轴比档位](docs/ratios.png)

大板边长为 H，相机和两小板中心高度为 0.5H，俯仰角 0°。每张平视图出现一块小板。轴比组仅将中央 ID 25 的长轴除以短轴控制为 3、4、5、6、8，每档 4 个方向。其他圆码按实际投影逐码标注。等高组半径为 2.70H。相机焦距随构图变化。

| 本次理想合成场景 | 参考结果 |
|---|---:|
| 编码正确且定位误差小于 1 px | 1000 / 1000 |
| 直接使用椭圆中心的二维 RMSE | 1.014 px |
| 校正后物理圆心投影的二维 RMSE | 0.026 px |
| 三维点重投影 RMSE | 0.039 px |
| 三维圆心坐标 RMSE | 7.39 × 10⁻⁶ H |
| 两小板内夹角 | 119.997° |

数字是特定合成场景的复现参考，浏览器版本和抗锯齿会影响结果。未加入镜头畸变、传感器噪声或运动模糊。实拍前需标定并去畸变，复核标称尺寸、板面朝向和扇区相位。轴比、短轴像素数和拍摄距离相互关联。参考数据不能直接外推实拍精度。

### 坐标及输出

- 世界原点为底板前左角，X 朝大板，Y 朝后，Z 向上，单位为 H。内部 PnP 原点位于大板底边中点。导出时平移 (1.18, 0.5, 0)H。GLB 坐标为 (X, Z, −Y)。
- 图像坐标从左上边沿量起，第一像素中心为 (0.5, 0.5)。长短轴均为直径。真值按最外层黑线外缘计算，检测基线是拟合外环的椭圆中心。二维误差以真实物理圆心的投影为基准。
- `recon/result/detections.csv` 给出逐码 ID、10 位码字、校正前后中心与拟合轴比，`group + file` 标识图像。码字按字符串读取以保留前导零。
- `cct_3d.csv`、`scene.json`、`sparse.ply` 包含几何结果。点云中 25 个圆心和 72 个小板角点经三角化得到，另有 100 个已知参考板角点。
- `errors_2d.csv`、`errors_3d.csv`、`bins.csv` 和 `summary.json` 是评估结果。轴比区间左闭右开，RMSE 按欧氏距离平方的均值开根计算。

## 代码与测试

- [圆码检测与解码](recon/circles.py) · [位姿估计](recon/markers.py) · [多视图重建](recon/solve.py) · [误差评估](recon/evaluate.py)
- [场景生成](level/scene.cjs) · [投影真值](level/conic.cjs) · [圆码生成](targets/circular.cjs)
- [图像融合](surfaces/texture.cjs) · [模型导出](surfaces/model.py) · [纹理读码检查](surfaces/verify.py)

```bash
npm test
python -m unittest discover -s tests
# 完成 python pipeline.py all 后运行
python tests/check_results.py
```

测试覆盖循环移位、投影、空白帧、自由三角化和端到端输出。模型测试还会逐字节对照 GLB 里的四张贴图与融合后的 PNG。

启动本地预览服务后，可在另一个终端运行 `node tests/viewers.cjs` 检查交互页面。若已生成双小板数据，运行 `node tests/viewers.cjs --extras` 同时检查第六个页面。
