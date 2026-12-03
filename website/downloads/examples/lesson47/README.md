# 第 47 讲工程实验 · 合成任务计划

[课程讲义](../../lessons/lesson-47-task-planning.md)。

使用 Python 3.9 及以上标准库，本次核验为 Python 3.12.10。输入由代码中的固定八节点夹具给定，使用两个 CPU 槽和一个 GPU 槽，费用点和分钟都是合成参数。制品用任务与依赖身份表示，未涉及三维几何、单位转换或坐标系。

在仓库根目录运行：

~~~bash
python examples/lesson47/planner_lab.py --self-test
python examples/lesson47/planner_lab.py --output examples/lesson47/example-report.json
~~~

自检应打印 `8 check groups passed`。第二条命令写入确定性 UTF-8 JSON。查看每个场景的 `status`、`events`、`frontier_blockers` 及费用账本。默认审批场景留在 `NEEDS_HUMAN`，交付节点尚未运行，已付 13 点，最后事件在第 9 分钟。模拟已批准场景的费用上限是 16 点，从第 0 分钟开始到第 10 分钟完成。明确拒绝、预算不足、时限不足及必需任务失败各有独立状态。

可把 `build_report` 中 CPU 槽位改为 1、延长时限后，比较 `last_event_minute` 与 `required_critical_path_minutes`。也可在必需任务之间加入一个循环，观察拓扑校验的报错。报告里的审批状态仅是测试输入，派发器没有对外连接。实验使用固定时长和费用，在单进程里模拟外部动作、依赖成功、资源结算与失败后停止，不调用 DCC、模型、引擎、外部审批、真实发布或并行进程。
