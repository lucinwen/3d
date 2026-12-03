# 第 29 讲工程实验 · 相机与重建指标

实验以合成的针孔相机、相机中心、保留 track 与稀疏深度为输入。它展示整体尺度和位移能够保持投影，却同时改变轴向深度及相机坐标的长短单位。

## 运行

依赖 Python 3.10+ 标准库。从仓库根目录运行。

~~~bash
python examples/lesson29/reconstruction_metrics_lab.py --self-test
python examples/lesson29/reconstruction_metrics_lab.py --self-test --output examples/lesson29/example-report.json
~~~

第一条命令打印结果并运行自检，第二条保存同一份 JSON。保留的 [运行报告](example-report.json) 用 Python 3.12.10 生成。数据为程序中明确写出的确定性夹具。没有随机数、外部资产或模型下载。

## 输入与约定

- 右手相机系，\(x\) 向右、\(y\) 向下、\(z\) 向前。存储相机到世界的旋转、世界坐标中的相机中心。投影前把点变回相机坐标。
- 使用针孔、无畸变模型。像素量是连续坐标，深度是相机 \(z\)。参考长度单位是米。整体变换后的估计以重建单位表示。
- 三个相机中心拟合统一尺度和平移。第四个中心是独立评测帧。保留观测包含一个人为添加的二维扰动和一个缺失值。
- 跨视图函数接收一个已知共视的合法深度样本。它没有做图像插值、遮挡检测、特征匹配或相机求解。

## 输出

用 `gauge_reprojection` 比较全部十二个像素坐标，比较同一点参考与估计深度。`held_out_observations` 单独记下预定 track、实测 track 和像素误差。`pose` 记录尺度与姿态误差。`depth` 把覆盖率和已测样本的 MAE、RMSE、AbsRel 及阈值比例分开。`view_pair_*` 给出目标深度相对差和往返像素误差。

自检包含不合法投影、退化锚点、缺失深度、已知中心漂移、已知旋转和可手算的跨视图深度偏置。夹具只支持已匹配世界轴的尺度与平移拟合。完整 Sim(3)、真实轨迹统计及生成模型质量均需要独立评测。

## COLMAP 原生文本夹具

同一目录的 `cameras.txt`、`images.txt`、`points3D.txt` 是两视图的合成稀疏文本模型。目标是核对位姿方向和二维观测关联。依赖 Python 3.10+ 标准库，受测子集只包含 `PINHOLE` 和全部位于相机前方的点。从仓库根目录运行：

~~~bash
python examples/lesson29/colmap_text_exercise.py --self-test
~~~

下载实验 ZIP 后，从 `examples/lesson29` 子目录运行 `python colmap_text_exercise.py --self-test`。输入图片名只为文本记录，实验无需实际图片。从输出核对 4 条关联观测、1 条未关联关键点、0 px 基线 RMSE 及约 139.754 px 的注入错误 RMSE。输入夹具的米制尺度为手工设定。[COLMAP 官方格式说明](https://colmap.github.io/format.html)
