> 仓库版仅包含源码和实验记录。先运行 `python prepare.py ../output` 生成 data。下文中的页面和示例权重属于之前的独立下载包，使用仓库版请将权重路径换成重新训练的 best.pt。

# 用 YOLO11-Pose 训练 CCT 圆心与 20 个扇区交点

解压后打开 index.html，可以在 40 个机位、25 枚圆码和 10 条扇区分界线之间切换。图中是几何真值。data 目录含原图和标签，example 目录含两次短训的示例权重、训练日志和测试结果。示例权重仅用于复现实验，不能当作标定精度保证。

## 1. 安装与检查

推荐 Python 3.12 和独立虚拟环境。先按 [PyTorch 安装页](https://pytorch.org/get-started/locally/) 选择与机器匹配的 PyTorch 和 torchvision。以下命令均在解压后的 CCT-Pose 目录内执行。示例实验使用 Linux、Python 3.12、PyTorch 2.8.0+cpu、torchvision 0.23.0+cpu、Ultralytics 8.3.239、OpenCV 4.11 和 NumPy 2.3.5。

```bash
python -m pip install -r requirements.txt
python evaluate.py --verify
python train.py --smoke
```

第一条训练命令使用 CPU、640 像素、1 轮，检查数据加载、反向传播、验证、权重保存与重新加载。首次训练会获取官方 yolo11n-pose.pt，也可以通过 --model 传入已下载文件。--verify 只检验 40 张图的几何标签。用已知的 20 个真值交点外推其余 24 个真值圆心，可查出标号、比例和旋转方向错误。其误差不能当作网络成绩。

## 2. 标注定义

- 只有 1 类 cct。每张图的 TXT 有 25 行，每行 68 个字段，格式为 `0 xc yc w h x0 y0 v0 ... x20 y20 v20`。框是最外侧黑边的轴对齐外接矩形，坐标与宽高除以图像相应维度。data/data.yaml 中使用 `kpt_shape: [21, 3]`。ID 及长短轴比保存在 data/instances.csv，line_index 从 0 开始。训练时不把 ID 当类别。
- K0 通过相机投影物理圆心得到。透视下它和椭圆外接框中心可能有差距。K1–10 在第三层编码环的内边界中线上，K11–20 在外边界中线上，半径为 0.492R 和 0.849R，R 等于大板边长的 0.0704。每条分界线对应 K(1+i) 和 K(11+i)，i 为 0 到 9。从板面正上方向顺时针数，间隔 36°，机位转到对面也保持物理编号。
- 40 张合成图按投影位置标注，所有点在画面内并标为 v=2。可见性不保证缩图后仍有足够像素分辨。实拍中能确定位置的遮挡点可标 1，无法定位的点填 `0 0 0`。本版本训练时 v=1 和 v=2 都会参与坐标损失。实拍可用去畸变图和独立测出的板面 H 批量投影，人工复核，避免用同一个预测模型的结果同时充当测试真值。
- 按方位分组。方位在 −18° 到 −8° 的 8 张用作验证，−153° 到 −143° 的 8 张用作测试，其余 24 张训练。所有裁块继承源图分组。两组原图同属一套干净场景，不能据此推断实拍泛化精度。
- 全图保留场景背景，不读取 AprilTag、ArUco ID 或角点。网络可能利用周围纹理。要验证独立性，应增加遮挡、替换其他板面纹理和仅含单码的盲测场景。

## 3. 建议的 GPU 训练起点

```bash
python train.py --device 0 --imgsz 1536 --batch 4 --epochs 100 --name cct21
python make_rois.py
python train.py --data roi/data.yaml --device 0 --imgsz 256 --batch 16 --epochs 100 --name roi21
python evaluate.py --weights runs/cct21/weights/best.pt --roi-weights runs/roi21/weights/best.pt --device 0 --imgsz 1536 --roi-imgsz 256 --split val --out val.json
```

这些是起始参数，还未用 100 轮验证。显存不足先减小 batch。命名重复时查看终端实际输出的目录。每个模型从官方预训练权重分别微调，自动把原始 17 点头调整为 21 点。优化器 AdamW，初始学习率 0.001，早停耐心值为 25 轮。禁用水平翻转、垂直翻转、Mosaic 和 MixUp，避免镜像改变码字顺序或拼接进一步压缩细小圆码。采用轻微旋转、平移、缩放和亮度扰动。

最小短轴约 24.83 px，3840 宽的整图缩到 640 后只剩约 4.14 px。第一阶段找候选框，第二阶段从原始图像裁单码，在两个轴上分别缩放到 256 × 256，最后逆变换到原图坐标。训练时围绕真值框轻微扰动位置和长宽，验证裁块使用真值框。make_rois.py 生成 600 / 200 / 200 张裁块，只需运行一次。裁块放大仅保留更多原图信息，不能恢复拍摄时已丢失的细节。端到端评估务必对原图使用 evaluate.py，它用第一阶段预测的框做裁剪。若只训练单模型，省略裁块步骤和 --roi-weights。

在验证集上固定阈值和模型后，把 --split val 换成 --split test。训练中可用 YOLO 指标跟踪趋势，选择标定模型时应重点看原图像素误差、有效点比例、相位错误和 24 点外推误差。要在实拍中使用，请另按拍摄批次留出未参与调参的测试集，补充失焦、运动模糊、反光、阴影、印刷偏差、局部遮挡和空背景负样本。

## 4. 复现本次 CPU 短训

```bash
python train.py --device cpu --imgsz 640 --batch 4 --workers 0 --epochs 20 --rect --cache --name demo
python make_rois.py
python train.py --device cpu --data roi/data.yaml --imgsz 128 --batch 16 --workers 0 --epochs 6 --cache --name roi6
```

如果 roi 已存在，跳过 make_rois.py。--rect 使训练使用矩形批次，Ultralytics 在这种模式下禁用打乱。示例使用种子 42、内存缓存和各自验证集选择的 best.pt，不同设备和软件环境可能略有差异。直接评测附带的两份权重可运行下面的命令。

```bash
python evaluate.py --weights example/demo640.pt --imgsz 640 --split test --out direct.json
python evaluate.py --weights example/demo640.pt --roi-weights example/roi128.pt --imgsz 640 --roi-imgsz 128 --split test --out two_stage.json
python predict.py data/images/test/Ratio_view-19.png --weights example/demo640.pt --roi-weights example/roi128.pt --imgsz 640 --roi-imgsz 128 --out prediction.json
```

predict.py 可以把输入路径换成新照片。输出每个候选框、框置信度与 21 组原图 x、y、置信度。第二阶段未找到居中目标时 keypoints_xyc 为空。预测不读取真值，不会自动解码 ID。

## 5. 短训实测

| 方案 | 有姿态的真值框 / 200 | K0 RMSE | 20 交点误差中位数 | 20 交点 RMSE | H 通过 / 8 | 24 点外推 RMSE |
|---|---:|---:|---:|---:|---:|---:|
| 整图 640 · 20 轮 | 197 | 22.80 | 45.40 | 75.12 | 0 | 无有效结果 |
| 同一整图模型 + 单码 128 · 6 轮 | 197 | 4.91 | 9.32 | 66.67 | 2 | 290.12，仅 48 点 |

第一阶段有 412 个候选框，197 个与真值匹配，215 个未匹配。框精确率为 47.8%，召回率为 98.5%。对相同的 197 个实例，单码阶段显著降低了圆心定位误差，但扇区交点仍有较大偏差。验证集真值裁块的 Pose mAP50 为 0.962，不能代表整个流程的测量精度。只有两张图通过 H 筛选，且外推误差很大。当前模型适合研究候选框与粗定位，仍需校验相位并细化几何。

本次单码模型内圈 10 点的 RMSE 为 8.17 px，外圈为 93.93 px。K13 和 K17–K20 的误差尤其明显。建议在新的验证集检查每个点的表现，增加不同朝向、尺度和真实打印件的训练数据，并检查同一分界线的内外两点与圆心是否共线。不要照着这 8 张测试图挑点后再宣称泛化精度。逐点统计见 JSON 的 per_keypoint。


评估使用框置信度 0.25，NMS IoU 0.7，按置信度降序、框 IoU ≥ 0.5 一对一匹配。precision 按第一阶段所有候选框计算。matched 和 recall 统计返回姿态的真值实例数及其比例，关键点误差只对这些实例计算，保留低置信度点并按物理编号逐个比较，未用真值选最佳循环移位。误差是回到 3840 × 2560 原图后的二维欧氏距离，RMSE 单位为像素。看表时同时比较样本覆盖率。第二阶段实验是在查看第一阶段表现后追加，两个实验沿用同一组 8 张图，属于探索性对比。

H 诊断借助真值框匹配指定 ID 25，模拟已知中央码的条件。只将这个实例预测的 20 个扇区交点用于求 H。剔除点置信度低于 0.5 的预测，使用原图 3 px RANSAC 阈值，要求至少 8 个内点、覆盖至少 4 条不同径向分界线，矩阵满秩且外推点不跨越投影地平线。这些是本次保守的筛选参数。一般单应矩阵理论上只需要 4 对处于一般位置的点。若没有图通过筛选，就没有可报告的 24 点 RMSE。即使通过也需独立评分。

单码推理还需校验码字方向。可在原图依据候选 H 采样 10 个扇区中心，按既定方向循环匹配码表，校验起始位后细化轮廓与分界线，重新求交和估计 H。ID 33 的码字 0000100001 旋转 180° 后相同，仅凭该码无法唯一确定板面方向。需要使用其他非对称码、可见邻码或额外方向先验。上述解码和亚像素细化没有计入这次网络成绩。

## 文件与来源

- prepare.py 可选。两组原始压缩包 CCT-Level-20.zip 和 CCT-Ratio-20.zip 均在同一目录时，运行 `python prepare.py /path/to/zips --out rebuilt` 可重新生成标签。压缩包里的 data 已可直接使用。
- example/train20.csv、roi6.csv 和 smoke.csv 是训练日志。example/test.json 与 test_roi.json 给出逐图结果，labels.json 仅用于标签一致性验证。
- 参考 [Ultralytics Pose 格式](https://docs.ultralytics.com/datasets/pose/) 与 [8.3.239 源码](https://github.com/ultralytics/ultralytics/tree/v8.3.239)。示例权重源自 [YOLO11n-Pose](https://github.com/ultralytics/assets/releases/download/v8.3.0/yolo11n-pose.pt)，随附 Ultralytics 的许可文本 LICENSE.ultralytics。仅加载可信来源的权重。
