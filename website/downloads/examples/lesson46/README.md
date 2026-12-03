# 第 46 讲实验 · 三维道具任务的检查点和幂等回执

从仓库根目录运行。需要 Python 3.10+，只用标准库的 `sqlite3` 等模块。请使用可写临时目录，且 `--output` 的父目录需存在。

~~~bash
python examples/lesson46/state_lab.py --self-test --output examples/lesson46/example-report.json
~~~

本次运行使用 Python 3.12.10 和 SQLite 3.49.1，打印 `12 fixture checks passed`。省略 `--output` 会把完整 JSON 写到标准输出。脚本内置三个资产任务和相应的合成摘要，运行中创建并清理临时 SQLite 文件。阶段、标识、版本和摘要均无三维坐标约定。

- `migration` 保存从旧模式 v1 到 v2 的回执。旧输入摘要保持相同，行版本从 0 增至 1。
- `worker_versions_before` 记录两个连接都看到版本 1。首个启动操作写至版本 2，随后 `stale_writer` 返回版本冲突。
- `interrupted_write` 在状态更新后、回执插入前主动抛出异常。新连接重读仍是 `RUNNING`、版本 2，`output_retry` 沿用原操作键并提交为版本 3。
- `wrong_asset_qa` 是与候选摘要错绑的验收请求。正确的 `delivery` 随后提交版本 4。
- `replayed_start` 在任务已交付后查到原先版本 2 的回执。`final_checkpoint` 仍持有版本 4。
- `review_route` 使用另一个任务演示需复核分支。`future_checkpoint` 为无法解释的模式版本 99，行版本保持 0。

实验用非并行的调用顺序复现两个连接持有旧版本的情况，用异常验证事务回滚。它没有执行进程强杀、掉电、网络投递、锁负载模拟或真实几何评估。摘要由夹具标签生成，验收状态来自脚本注入的事件。 [课程讲义](../../lessons/lesson-46-state-management.md) · [实际运行报告](example-report.json)
