# 第 51 讲实验 · 端到端 3D 交付

Python 3.10+，仅使用标准库。在仓库根目录执行。

~~~bash
python examples/lesson51/workbench_lab.py --self-test --output examples/lesson51/example-report.json
~~~

生成一个室内米制平面网格的小型合成记录。首次验收检测出重复三角面。在判断和修复之间序列化检查点，恢复后删除重复且保留正确的面，重新验证并交付。相同检查点重新播放得到同一 release digest。退化三角和另一请求的版本指针冲突都升级人工。

这里的 release 指内存索引和报告。检查点摘要和事件链可定位意外错误，但不提供对恶意改写的认证。未运行生成模型、渲染、DCC、UE、分布式服务或生产发布。保留报告验证合成流程与检查点回放。[课程讲义](../../lessons/lesson-51-end-to-end-3d-agent-harness.md)
## OBJ 终局演练：提交已发生，应答丢了

Python 3.10+，仅使用标准库。从仓库根目录运行，解压实验 ZIP 后也使用同样的相对路径。

~~~bash
python examples/lesson51/durable_bow_lab.py --output bow-report.json
~~~

若要检查全部独立证据，请在同一目录运行下面的命令。使用一个尚不存在的目录名，旧演练记录会继续保留。

~~~text
> python -B examples/lesson51/durable_bow_lab.py --workspace bow-evidence --output bow-report.json
~~~

原件 [bow-offset.obj](bow-offset.obj) 是课程构造的 20 顶点、36 三角面的窄条形弓坯。它是可用常见建模器打开的 OBJ 网格，没有 UV、材质、动画或骨骼。OBJ 内容与参考点分开保存在 [capstone-contract.json](capstone-contract.json)。查看两件 OBJ 时保持相同导入坐标设置。文件本身不声明统一的米制契约，课堂报告按外部约定的右手 XYZ、Z-up 和米复算。

一次演练用三个独立 Python 进程。第一个生成原件和两个候选的 OBJ 与 QA 留档。第二个拒绝错版本审批，通过 SQLite 事务存入新指针与回执，从提交后的边界退出，退出码为 75。第三个重新打开数据库，用同一个操作键找回一次提交，拒绝另一候选的过期更新，另写回读。脚本正常完成时其自身退出码为 0。

| 文件 | 检查什么 |
| --- | --- |
| `raw.obj`、`raw-qa.json` | 源文件摘要和 19 mm 的握点偏移 |
| `repaired.obj`、`repaired-qa.json` | 0.7 mm 偏移，1.3 m 弓尖距离、36 三角面与闭合边检查通过 |
| `contract.json`、`repaired-approval.json` | 审批的目标、制品、QA 和约定摘要 |
| `prior-approval.json`、`stale-approval-result.json` | 使用旧制品的审批记录作为负控，尝试时被拒绝 |
| `release.sqlite3`、`recovered-receipt.json` | 持久化指针与唯一回执，对比操作键和前后世代 |
| `release-readback.json`、`restart-result.json` | 新进程独立回读世代 1、已发布 OBJ 摘要，以及竞争候选的冲突结果 |

第二块命令开头的 `>` 表示终端提示符。命令的输出应与 [capstone-report.json](capstone-report.json) 相同。在一个新的沙盒中手工按阶段调用，试在第三个进程之前修改候选或报告，观察校验在哪一步拦截。练习结束后直接打开 `repaired.obj` 复核几何。浏览检查未代替读回证据。

实验只处理本课 ASCII OBJ 三角位置/索引子集，SQLite 是单机本地事务存储，审批人是脚本模拟，退出注入发生在事务提交以后。它没有检测任意网格的自相交，也没有测试材质、动画、DCC 导入效果、引擎运行、真正的人工签名、分布式节点或断电。栈跨越服务时需分别绑定制品存储、权限和业务权威回执。
