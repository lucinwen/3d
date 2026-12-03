# 第 48 讲实验 · 自动验收与证据

Python 3.10+，仅使用标准库。运行位置为仓库根目录。

~~~bash
python examples/lesson48/verification_lab.py --self-test --output examples/lesson48/example-report.json
~~~

输入为三个标有稳定 ID 的合成点。程序核对源版本、目标坐标单位、顶点 ID，并与独立手算的参考位置逐点比较欧氏距离。候选出现 2 cm 偏移时过不了示范门限，父版本错误时距离规则留为未执行，缺输入要求补证。负例覆盖非有限值。

示例不解析真实资产、不执行实际转换、也不声称 1 mm 适用生产。所测内容只是验收规则、错误分类与证据链。[讲义](../../lessons/lesson-48-automated-acceptance.md)
