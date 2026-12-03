# 第 43 讲实验 · 3D 工具调用契约

在仓库根目录运行。使用 Python 3.10 或更新版本和标准库，以 Python 3.12.10 执行校验。

~~~bash
python examples/lesson43/tool_contract_lab.py --self-test
python examples/lesson43/tool_contract_lab.py --self-test --output examples/lesson43/example-report.json
~~~

程序在内存中构造两套不同项目的资产记录，模拟只读检查和预览作业排队。fixture 把调用参数当作 JSON 字符串，把类型、权限、项目边界和操作身份放在不同阶段校验。命令默认打印报告，`--output` 用 UTF-8 写入指定路径并打印用例个数。查看[留存报告](example-report.json)。

- `denied-write` 与 `outside-scope` 用相同形状的合法参数演示权限和项目边界。
- `before-commit` 的提交数保持 0，使用同一操作身份的 `retry-commit` 变为 1，`same-operation` 带来相同作业 ID，提交数保持 1。
- `lost-ack` 与 `invalid-write` 分别使提交数变成 2 与 3，返回仍为 `unknown`。两次对账各取回对应作业，提交数都保持不变。
- `absent-ledger` 没有提交证据，结果保留 `unknown`。**练习**可添加一个权限撤销后的对账用例，预期拒绝并保持提交计数。

`--self-test` 检查 21 个用例的状态、代码、调用关联、作业 ID、每步提交数和结果确定性。资产只含三角面计数，预览参数用整数 `resolution_px` 表示方形画面的边长（px）。程序的输入限长单位是解码后 Python 字符串字符数。实验环境没有模型请求、真实网格、凭据、联网、渲染、计时、进程重启或多写者模拟。校验谓词针对本实验固定字段，生产实现应使用选定方言的校验器和持久化业务账本。
