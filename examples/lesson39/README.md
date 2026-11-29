# 第 39 讲工程实验 · UE 资产导入契约检查

这是可运行的 Python 标准库实验。输入是手工编写的五条合成导入元数据，用于模拟版本固定后，项目如何比较预期与导入观察、识别失败阶段并保留证据。Python 3.12.10 本地实跑，无需安装包或 Unreal Engine。

## 运行

从仓库根目录执行：

```bash
python examples/lesson39/import_contract_lab.py --self-test --output examples/lesson39/example-report.json
```

`--input` 可指定同结构的另一份合成 JSON，省略时使用 [synthetic-imports.json](synthetic-imports.json)。省略 `--output` 时报告写到标准输出。正常生成报告返回退出码 0，报告可包含被门禁拦截的资产。输入格式错误或自检失败返回 2。调用方用 `import_contract` 决定内容门禁。

## 输入约定

- 根记录指定 schema、UE 5.8 文档基线、旧式 FBX 配方的版本、尺寸容差、项目 `profiles` 与 `assets`。目标配置表示团队在固定设备组合上的准入决策。`win_desktop_deferred_sm6` 假定硬件和渲染配置已满足项目条件。
- 每资产有唯一 ID、DCC 渲染网格名、正数三轴尺寸 `[X,Y,Z]`（cm）及三元素轴约定 `[handedness,forward,up]`。尺寸与轴来自假设的同一资产局部参考状态，角色使用参考姿势。平面或零厚度资产不进入此尺寸模型。
- 材质按槽名比较期望与观察绑定，贴图按用途比较编码或采样空间。样例中的 `orm` 约定 R = Ambient Occlusion、G = Roughness、B = Metallic。任何自定义通道布局仍需单独的项目验证。
- 静态和骨骼行分别声明碰撞、物理资产和必要 Morph。静态 UCX 使用 One Convex Hull Per UCX 且禁用自动生成碰撞，具备两位数字后缀的多凸包与无后缀单凸包属于这里的命名契约。
- 每目标显式列出 Lumen 请求，关闭 Nanite 的目标可提供批准的回退引用。传统 LOD 清单中的三角面数至少有两级，并严格递减。`approved_fallback_ref` 是声明的引用，仍需在 Cook 和目标机确认引用与实际渲染。

## 预期输出

[实际运行报告](example-report.json)保留输入 SHA-256、容差、每项规则的期望值和观察值、每条资产的状态，以及 7 项自检。两条资产通过导入契约，三条拦截，共 17 条发现。`missing` 表示该字段缺少观察值，`mismatch` 包括已有取值偏离契约。全部资产的运行时状态为 `not_run`。

| 资产 | 导入门禁 | 主要教学观察 |
| --- | --- | --- |
| P01 | pass | 桌面拱门启用 Nanite，移动配置有声明的替代资产和传统 LOD |
| R03 | pass | 非 Nanite 骨骼网格声明了脸部 Morph、骨架、物理和 LOD 依赖 |
| P04 | blocked | 尺寸与轴不符、材质交换、ORM、LOD 和可模拟碰撞均有问题 |
| R06 | blocked | Nanite 混合模式与 Morph 冲突，移动配置还缺回退且请求了 Lumen |
| R08 | blocked | 骨架、Morph 列表与物理资产的观察缺失 |

重放同一个文件得到相同的报告。改变 JSON 字节会改变输入摘要，规则结果仍按 ID 和规则遍历顺序稳定。实验只检查合成元数据，不能确认网格、骨架兼容、贴图内容、凸包形状、碰撞响应、实际加载、渲染路径、画质或性能。目标机的验收步骤见[第 39 讲](../../lessons/lesson-39-unreal-engine-asset-pipeline.md#52-有-ue-58-时的复现规程)。
