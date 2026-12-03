# 第 33 讲实验 · 生产指标和分母

在仓库根目录运行。Python 3.10+，仅使用标准库。

~~~bash
python examples/lesson33/production_metrics_lab.py --self-test --output examples/lesson33/example-report.json
~~~

六个合成任务共享同一毫秒时间基准，截止观测时刻为 160 ms。输入已通过试验的接入资格筛选。报告区分最终通过、限期交付、首尝试通过、尝试级失败和仍在等待的任务。复工时长单位为毫秒，成本用整数分记录。合成时间和成本只验证计算与状态隔离。

预期限期交付比率 2/5，首尝试通过比率 1/6，已有三项交付的最近秩 P95 为 155 ms。检查两个等待状态分别位于截止线前后，空队列的比率值是 null。

本实验不估计真实服务尾延迟，不提供置信区间、队列模型或线上成本基准。无仓库外部数据或工具调用。[讲义](../../lessons/lesson-33-production-metrics.md)
