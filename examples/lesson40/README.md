# 第 40 讲实验 · 可复现的约束生成

Python 3.10+，仅使用标准库。在仓库根目录执行。

~~~bash
python examples/lesson40/pcg_lab.py --self-test --output examples/lesson40/example-report.json
~~~

矩形庭院使用整数厘米坐标。生成器以种子和坐标排序，对 y 落在闭区间 [400,600] cm 的点保留走廊，不放置道具。已选点需满足两两中心距离。排序规则、阈值和配置随报告留档。改变候选遍历顺序或插入重复点时结果不变。

实际运行只覆盖合成平面点阵、整数净距与确定性。报告没有真实 PCG 插件、NavMesh、网格碰撞、引擎流送或多线程稳定性测量。[课程讲义](../../lessons/lesson-40-procedural-content-generation.md)
