# 第 51 讲实验 · 端到端 3D 交付

Python 3.10+，仅使用标准库。在仓库根目录执行。

~~~bash
python examples/lesson51/workbench_lab.py --self-test --output examples/lesson51/example-report.json
~~~

生成一个室内米制平面网格的小型合成记录。首次验收检测出重复三角面。在判断和修复之间序列化检查点，恢复后删除重复且保留正确的面，重新验证并交付。相同检查点重新播放得到同一 release digest。退化三角和另一请求的版本指针冲突都升级人工。

这里的 release 指内存索引和报告。检查点摘要和事件链可定位意外错误，但不提供对恶意改写的认证。未运行生成模型、渲染、DCC、UE、分布式服务或生产发布。保留报告验证合成流程与检查点回放。[课程讲义](../../lessons/lesson-51-end-to-end-3d-agent-harness.md)
