# 第 34 讲实验 · 从局部姿态到骨架空间

需要 Python 3.9 或更新版本，只使用标准库。本次留档运行使用 Python 3.12.10。在仓库根目录执行：

~~~bash
python -B examples/lesson34/rigging_lab.py
python -B examples/lesson34/rigging_lab.py --input examples/lesson34/rig-fixture.json
python -B -m unittest examples/lesson34/test_rigging_lab.py
~~~

## 输入与输出

默认读取脚本旁的 [rig-fixture.json](rig-fixture.json)。可拷贝该合成 JSON 用于练习。教学 profile 是单根、右手、+Y 向上、+Z 向前、米、列向量。每个关节分别带父空间局部的静止和绑定变换。pose_local_overrides 以 joint_id 指定当前完整局部变换，缺省沿用静止值。旋转为 XYZW，W 是标量。单位四元数的输入范数容差为 $10^{-6}$，接受后重归一化以限制舍入误差。变换只有旋转和平移。

运行成功以退出码 0 和 JSON 标准输出表示，字段中包括源 JSON 的 SHA-256、父先子后顺序、各状态骨架空间的关节原点和绑定乘积的数值残差。无效输入退出码为 2，错误写入标准错误，报告采用首次失败的检查。合成结果见 [example-report.json](example-report.json)。位移为米，基向量分量误差无量纲，浮点尾数可能因版本不同略异。

| 手关节原点 | 预期位置，米 |
| --- | --- |
| 静止姿态 | (1.9, 1.0, 0.0) |
| 绑定姿态 | (1.0, 1.9, 0.0) |
| 测试姿态 | (1.5, 1.4, 0.0) |

## 练习

1. 将默认样本的 j-forearm 测试姿态旋转改回 `[0, 0, 0, 1]`。先手算腕的位置，再运行验证其回到静止位置。若结果不同，检查改动的字段是否是完整的局部姿态，而非绑定字段。
2. 让 j-upper 的父引用改成 "j-forearm"，保留 j-root。该支链脱离根并且成环，检查退出码 2 和循环诊断。
3. 改变 j-socket 的局部挂点偏移，用手关节姿态推导挂点在骨架空间的变化。比较静止与绑定两个状态。

实验使用自定义 JSON 和派生的逆绑定矩阵，验证刚体层级与同源矩阵自洽。真实交付还需要 DCC/引擎回读、独立绑定数据、关节轴验证和面向角色的人工审核。本实验的范围止于骨架姿态。
