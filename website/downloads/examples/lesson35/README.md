# 第 35 讲实验 · 将权重泄漏与 LBS 扭转收缩分开复现

在仓库根目录运行。需要 Python 3.10+，仅使用标准库。省略 `--output` 可在标准输出读取报告，指定路径会写入 UTF-8 JSON。自检失败时会返回非零退出码且在写报告前终止。

~~~bash
python examples/lesson35/skinning_lab.py --self-test --output examples/lesson35/example-report.json
~~~

输入内置五个合成点与三个关节。坐标是右手系、米制、齐次列向量，网格绑定位置相对世界原点偏移 `(10,2,0)` 米。关节姿势已计算到世界空间，结果输出到固定的绑定网格局部帧。两个处理分支分别对所有有效正权重归一化，以及依据夹具的可信部件表过滤后限制最多 2 项再归一化。

[留存报告](example-report.json)中，肘表面点的原始权重和为 1.3，超过夹具影响数上限，袖片的权重和是 1 但带有对侧手的影响。两分支的绑定姿势误差均为 0 米。对侧关节沿 `+Z` 平移 1 米时，袖片的位移由 `0.2 m` 降到 `0.0 m`。修补后，肘点随前臂绕 `+Z` 转 90° 得到 `(0.5,0.5,0)` 米，前臂末端是 `(1,1,0)` 米。用修补后权重绕 `+X` 扭 120° 时，肘中心到表面样点的距离仍从 `1 m` 变为 `0.5 m`。

复现后可只改变对侧手平移量并以原权重预测袖片位移，再修改扭转角并用 $|\cos(\theta/2)|$ 预测肘部半径比。若修改内置夹具，需要更新对应的自检期望，或省略 `--self-test` 只生成新报告。权重过滤依赖题目给出的正确部件映射。实验只测 LBS 位置求值，范围不包含 glTF 导入、双四元数、真实网格穿插、动画或引擎性能。[讲义](../../lessons/lesson-35-skinning.md)

## Blender 原生蒙皮夹具

直接打开 [elbow-skinning.blend](elbow-skinning.blend)，切换第 1、25、49 帧。对象 `LBS`、`PreserveVolume` 和 `HardSplit` 共享一根两骨链。选中对象可核对 `upper`、`fore` 两个顶点组及 Armature 修改器。启用材质颜色时，蓝色对象使用 Preserve Volume。橙色对象分别使用 LBS 软过渡和硬切权重。在视图中旋转以看清三个错层袖筒。

用 Blender 4.4.3 运行下列命令可在新目录重建场景与 [测量报告](blender-elbow-report.json)。Blender 未加入 PATH 时，把 `blender` 换成可执行文件的完整路径。

~~~text
blender --background --factory-startup --python-exit-code 4 --python examples/lesson35/blender_elbow_lab.py -- elbow-replay
~~~

报告对比两个肘环顶点的宽度和一个点的坐标。这个小夹具可复现等权线性混合的收缩，也展示只测环宽会漏掉硬切处的跨环形变。预览验收只针对这个 Blender 版本和测试姿势。
