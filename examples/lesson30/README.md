# 第 30 讲工程实验：人工盲测排程与解盲

使用 Python 3.10 或更新版本的标准库。从仓库根目录运行以下命令。

~~~bash
python examples/lesson30/blinded_review_lab.py --self-test
~~~

输出为 JSON，保留的运行结果见 [example-report.json](example-report.json)。也可用以下命令重新保存报告。输出路径的父目录须已存在。

~~~bash
python examples/lesson30/blinded_review_lab.py --self-test --output examples/lesson30/example-report.json
~~~

实验先用 3 个合成锚点和预设教学门槛筛选五名虚拟评审。四名入组评审各看四项正式比较。候选在每项输入上两次居左、两次居右。公开排程只含匿名试次、评审号、顺序和图块牌号。私有表持有候选所在一侧，并保留匿名 ID 和试次类型。每名评审另有一个与原试次间隔至少两个试次的左右翻转复测。

固定种子 3017 下，16 项正式比较有 7 胜、4 负、3 平、1 不可判断、1 超时。4 项可比较复测中 3 项解盲后和初次投票相同。可用不同整数种子检查排程和左右偏好诊断，主试次的合成偏好频数保持不变。排程哈希用于同运行环境复核。

自检核对两次输出一致、不同种子区别、左右配额、反转映射、分母及异常输入。运行没有真人、游戏引擎、模型、图片或权限系统。票、阈值、人群和牌号都为教学构造，不能用于实际决策或证明安全遮蔽。

课件与来源见 [第 30 讲讲义](../../lessons/lesson-30-blinded-human-evaluation.md) 和 [执行核验](../../archive/lessons/30/execution-verification.json)。
