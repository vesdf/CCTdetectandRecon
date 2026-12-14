# CCT 完整归档

下载整个分支并解压后，进入 archive 文件夹执行 `python restore.py`。仅需 Python 3 标准库。脚本会按 manifest.json 合并分卷并校验所有原始文件的 SHA256，保留原始分卷。合并前请预留约 1.2 GB 空间。仅校验分卷可执行 `python restore.py --verify`。也可以用 7-Zip 打开同一文件夹内的 .zip.001。

| 文件 | 内容 |
|---|---|
| runs-results.zip | 全图 30 轮与单码 35 轮的 best.pt、last.pt、参数、日志，以及 Colab 扩充集评测 |
| runs-full.zip | 第一个阶段单独备份 |
| [40 张图实测包](../evaluation40/CCT-40-evaluation.zip) | 解压后运行 python replay.py 可用 NumPy 和 OpenCV 从缓存复算 |
| CCT-Level-20、CCT-Ratio-20 | 原始 40 张测试图，另有相机参数、椭圆表和矢量文件 |
| CCT-Expanded、CCT-ROI-12000 | 合成全图和单码裁块数据集 |
| CCT-Expanded-Colab.ipynb | 训练笔记本 |
| CCT-Boards、CCT-Reconstruction、CCT-Single、CCT-H40 | 贴图、模型、重建与纯 CCT 实验 |
| CCT-main.zip | 原项目代码，版本 af3a9f2a6fd00c200a72ad649d291664da2d5ddf |
| Calibration、CCT-Pose、CCT-Windows 等 | 早期视图、标注、开发样例和同步脚本 |

请用 runs-results.zip 或 [models](../models) 中的正式权重。早期开发包可能含有试跑模型。合成数据上的结果尚未经过实拍验证。
