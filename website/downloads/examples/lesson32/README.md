# 第 32 讲工程实验 · 配对分层与样本量

需要 Python 3.10+，只用标准库。在仓库根目录运行。

~~~bash
python examples/lesson32/statistics_lab.py --self-test
python examples/lesson32/statistics_lab.py --self-test --output examples/lesson32/example-report.json
~~~

输入为脚本中 12 个预设合成族。独立单位是资产族，每族包含基线和候选两个 0–100 整数分数，比较单位是分数点，候选减基线。扶正输入顺序后，重复执行使用同一个随机种子 32。组内按族重抽 4,000 次，固定各层 0.5 的目标占比。符号翻转检验在联合符号不变性假设下枚举全部 4,096 个分配，使用精确有理数比较极端程度。

检查 [结果](example-report.json) 中常规组 +1.5、稀有组 −2.5、样本组合 +0.1667 和目标组合 −0.5。95% 百分位区间为 [−1.125, 0.125]。双侧符号翻转计数为 2,404 / 4,096。71 个完整配对是另一个未加权均值设计的双侧正态近似规划示例。这个数字不直接用于当前分层夹具。

自检验证数值、符号枚举、方向、非法输入和输入排序不变性。此演示没有生产数据、相关场景簇、缺配对、抽样分布漂移或评分者随机效应，不能据此作生产验收。

[课程正文](../../lessons/lesson-32-statistical-analysis.md) · [执行核验](../../archive/lessons/32/execution-verification.json)
