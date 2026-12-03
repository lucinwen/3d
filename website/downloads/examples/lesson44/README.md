# 第 44 讲实验 · MCP 消息与访问决策

用 Python 3.10+ 标准库从仓库根目录运行。

~~~bash
python examples/lesson44/mcp_lab.py --self-test --output examples/lesson44/example-report.json
~~~

脚本内置道具 `crate-v3` 的合成清单，含资产、规则版本，以及分别为 1200、1000 的三角面计数与预算。输入类型为普通 JSON 对象，三角面计数无空间坐标约定。环境支持写入目标路径时，脚本保存 UTF-8 JSON，并打印 `10 fixture checks passed; repeat report matched`。省略 `--output` 将报告打印到终端。

`reviewer_trace` 含服务发现、列表、读取、调用、模板和版本不兼容记录。`viewer_trace` 演示读取可以直接开始，隐藏的工具即使被准确命名仍会被 Server 拒绝。该拒绝使用本地自定义 JSON-RPC 应用错误码 `4403`。三角面超预算返回 `isError: false` 和 `within_budget: false`，因为检查成功并发现了资产问题。`self_test_checks` 中的十项断言针对这些可复现预期。

这是现代 MCP `2026-07-28` 的进程内消息往返教学子集。测试驱动直接给 Server 提供合成授权范围。代码只校验本夹具所用的字段，没有真实认证、HTTP、stdio、模型、DCC、订阅、旧版握手或完整 JSON Schema 验证。源代码记录合成请求的内容，生产审计记录应执行字段脱敏和保留期控制。 [课程讲义](../../lessons/lesson-44-mcp.md) · [实际运行报告](example-report.json)
