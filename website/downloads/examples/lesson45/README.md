# 第 45 讲实验 · 资产筛选中的观察反馈

在仓库根目录运行。需要 Python 3.10 或更新版，仅用标准库。执行证据使用 Python 3.12.10。

~~~bash
python examples/lesson45/agent_loop_lab.py --self-test --output examples/lesson45/example-report.json
~~~

预期打印 `10 checks passed`。省略 `--output` 时，程序把 JSON 打到标准输出。输出路径的父目录须已存在。

夹具只含预置的合成元数据，`triangles` 用非负整数表示三角面数。示例阈值为 1000。每个版本由资产 ID 和修订号共同标识，在一次运行内视为不可变。夹具无顶点和变换，因此没有坐标轴、手性或长度单位。任务配置提供授权资产和预算。项目记忆提供备选顺序，记忆中越出任务授权的提议不会成为可执行动作。

| 情景 | 可检查的结果 |
| --- | --- |
| `primary_pass` | 主候选恰好 1000，3 次决策后 `accepted`。 |
| `fallback_pass` | 主候选 1280，读到 `over_budget` 后改查备选 `r2`。备选 800，5 次决策后 `accepted`。 |
| `no_candidate` | 两个授权候选分别为 1280、1100，5 次决策后 `no_candidate`。 |
| `budget_exhausted` | 决策上限为 2，保留主候选超限证据，状态为 `budget_exhausted`。 |
| `premature_finish` | 模拟模型直接请求 `finish`，缺少通过证据，首步即 `blocked`。 |
| `out_of_scope` | 模拟模型提议检查未授权资产，读取前即 `blocked`。 |

逐条对比 `trace[].action` 与 `trace[].observation`。在 `fallback_pass` 的第二步可看到 `execution: "ok"` 和 `code: "over_budget"` 同时成立。第四步的通过证据对应精确备选修订、预算及规则修订，第五步才允许验收。状态 `accepted` 在本实验中只表示三角面预算筛选通过。

实验用固定 Python 函数模拟模型，所有工具同步、本地、只读。示例假定输入的计数、预算和决策上限已通过配置校验。真实模型推理、网格解析、MCP、持久化、并发、超时恢复和生产验收均需各自的运行环境和验证。重复 JSON 一致性验证固定夹具的可复现性。

- [完整讲义](../../lessons/lesson-45-agent-architecture.md)
- [保留运行报告](example-report.json)
- [执行核验](../../archive/lessons/45/execution-verification.json)
