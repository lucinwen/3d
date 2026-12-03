# 第 49 讲实验 · 恢复与补偿

Python 3.10+，仅使用标准库。从仓库根目录运行。

~~~bash
python examples/lesson49/recovery_lab.py --self-test --output examples/lesson49/example-report.json
~~~

分别模拟副作用前超时、副作用之后丢应答、回执查询不可用、预算耗尽及永久错误。实验用内存账本在可信查询时区分明确无效与已完成；未知时转人工。重复操作返回同一回执，已知回执的补偿最多记录一次。

无网络、实际等待、持久状态或外部系统更改。退避时长仅写进报告。真实服务的对账一致性和幂等契约必须另行验证。[课程讲义](../../lessons/lesson-49-exception-recovery.md)
