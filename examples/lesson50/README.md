# 第 50 讲实验 · 人工决策绑定

Python 3.10+，仅使用标准库。从仓库根目录运行。

~~~bash
python examples/lesson50/review_gate_lab.py --self-test --output examples/lesson50/example-report.json
~~~

测试记录中的角色、证据、相对时间和发行目标均为合成。匹配资产版本、证据、目标和有效期的独立审批角色才能把候选判为已批准。改目标或资产会使旧决策失效。人工批准不能越过已经确认的硬失败。报告保留每条记录被采信或失效的原因。

程序不做真实身份验证、签名、审批或发布，没有共享权限变更。约定的双签与时间窗只是可复现示范，并非所有风险场景的默认要求。[课程讲义](../../lessons/lesson-50-human-in-the-loop.md)
