# 第 28 讲实验 · 视觉指标与语义证据

从仓库根目录运行。需要 Python 3.10+，仅使用标准库，不下载模型或数据。

```bash
python -B examples/lesson28/visual_semantic_metrics_lab.py --output examples/lesson28/example-report.json
python -B -m unittest discover -s examples/lesson28 -v
```

脚本生成 16×16 灰度椅子示意图，像素样本位于 [0, 1]，原点在左上、x 向右、y 向下。图像是 H 行 W 列的二维数组。全图 PSNR 使用所有像素，ROI 使用参考图中 33 个固定前景像素。SSIM 使用 3×3 均匀加权窗口，只计算完整窗口，按总体矩归一化，L=1。它与 11×11 Gaussian 等协议的结果应分开命名与比较。

核对 [实测 JSON](example-report.json) 中四项图像记录。平坦背景与前景扰动具有相同全图 MSE 和 PSNR，但 SSIM 及 ROI 不同。精确匹配的 PSNR 以 `exact_match` 和 `db: null` 表示数学无穷。缺少参考和空 ROI 分别保存 `missing_reference` 与 `empty_roi`，状态不合并。

余弦示范使用人工构造的向量，不代表 CLIP。语义示范使用预设判答状态，不代表 VLM。没有运行 LPIPS 或任何深度模型。结果仅验证合成演示和状态处理，不能作为生产阈值。请参照[执行核验](../../archive/lessons/28/execution-verification.json)和[课程正文](../../lessons/lesson-28-visual-semantic-metrics.md)。
