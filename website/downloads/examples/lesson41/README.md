# 第 41 讲实验 · 可达性与遮挡

Python 3.10+，仅使用标准库。从仓库根目录运行。

~~~bash
python examples/lesson41/spatial_layout_lab.py --self-test --output examples/lesson41/example-report.json
~~~

使用有向语义区图和固定的 XY 米制平面。基础体型可领取 Cache 的钥匙并走通出口。宽体型无法经过狭窄通道。禁止收钥匙时无法解锁。出口的单向落差使反向路径不可达。遮挡示意用线段和矩形求交，矩形边界算作遮挡。

报告是合成数据结果。程序未运行 Unreal、Recast 或人物控制器。它不判断 NavMesh 重建、实时碰撞、视野体验或实际玩家行为。

[课程讲义](../../lessons/lesson-41-spatial-scene-understanding.md)
