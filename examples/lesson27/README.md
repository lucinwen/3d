# 第 27 讲 · 几何指标实验

从预对齐的三维点位和单位法线出发，复核两方向 Chamfer、F-score、Hausdorff 与法线一致性，再用一个独立的共享体素网格手算占据 IoU。[课程正文](../../lessons/lesson-27-geometric-metrics.md)

## 运行

依赖 Python 3.10 或更高版本，只使用标准库。在仓库根目录执行：

```powershell
python -B examples/lesson27/geometry_metrics_lab.py
python -B -m unittest discover -s examples/lesson27 -p "test_*.py" -v
```

程序默认将 JSON 输出到终端。可以将同一份结果写入文件：

```powershell
python -B examples/lesson27/geometry_metrics_lab.py --output examples/lesson27/example-report.json
```

## 输入和预期

- 表面夹具使用同一坐标系内 $x=0,\dots,20$ mm 的 21 个样本点，法线显式给出。比较阈值固定 1 mm 且采用严格小于，近邻并列时取较小目标样本索引。
- 远点在 $x=30$ mm。单条远点产生 10 mm 最大 HD，而双向 P95 最大值为 0。同坐标的远点重复为八条记录后，P95 和 CD 都变大。
- 法线翻转后，有向 NC 为 −1，无向 NC 仍为 1。空预测与缺少参考的分数均为 `null`，原因不同。
- 占据夹具使用共同的四格网格，两个集合交集两格、并集四格，IoU 等于 0.5。偏移一侧网格原点会触发校验失败。

`protocol` 给出评测口径。`surface_cases` 保留每例指标、点数和状态。`grid_case` 保留网格、输入格索引及交并计数。[实际报告](example-report.json) · [本次运行证据](../../archive/lessons/27/execution-verification.json)

## 限制

本实验验证数学约定和失败案例。点位和占据格直接写入夹具，未调用真实网格解析、配准、表面抽样或体素化。法线匹配始终在最近点处取值，未引入生产建议的距离门槛。标明不适用或失败的状态，不能把空值纳入平均分。
