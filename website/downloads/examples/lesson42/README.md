# 第 42 讲实验 · 资产与运行环境验收

Python 3.10+，仅使用标准库。在仓库根目录运行。

~~~bash
python examples/lesson42/acceptance_lab.py --self-test --output examples/lesson42/example-report.json
~~~

测试输入是手工构造的验收证据。结果分开记录所需证据未测量、确认合格、超过硬门限和建议复核的告警。输出还区分资产版本和运行环境是否匹配。硬失败存在时，结论为阻塞，即使另有证据缺口。

接受阈值是练习值。实验没有真实的 Unreal 项目、目标设备和帧采样，也没有执行真实资产检查。保留 JSON 仅验证规则组合与证据绑定。[课程讲义](../../lessons/lesson-42-ta-acceptance.md)
