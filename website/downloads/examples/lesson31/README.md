# 第 31 讲实验 · 评审一致性

Python 3.10+，使用标准库。所有数据由脚本内置合成。请在仓库根目录执行。

~~~bash
python examples/lesson31/agreement_lab.py --self-test
python examples/lesson31/agreement_lab.py --self-test --output examples/lesson31/example-report.json
~~~

JSON 报告包含二元交叉表和边际、加权 Cohen 样例、等票数 Fleiss 样例、完整矩阵上的 ICC 候选估计和家族重采样示例。请比较 cohen_balanced_94_percent 与 cohen_rare_94_percent，再用 icc_systematic_offset 检查不同一致性定义对分值偏移的敏感程度。最后改变家族构成，观察 undefined_resamples 与百分位区间的变化。

连续量表单位是合成的评分点，无几何坐标。家族重采样把同源记录整体抽取，仅在固定两位评审条件下演示采样变异。小夹具的区间与脚本内显示保护阈值仅用于教学。缺失评分插补、交叉随机效应拟合和真实评审结论超出本实验范围。[讲义](../../lessons/lesson-31-rater-agreement.md) · [执行核验](../../archive/lessons/31/execution-verification.json)
