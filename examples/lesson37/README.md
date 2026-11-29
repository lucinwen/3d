# 第 37 讲工程实验 · 形态目标重放与兼容性检查

脚本使用 Python 3.10+ 标准库。在仓库根目录执行，默认读取脚本同目录下的 [合成夹具](blendshape-fixture.json)，也可用 `--input` 指定夹具。

```shell
python -B examples/lesson37/blendshape_lab.py
python -B examples/lesson37/blendshape_lab.py --input examples/lesson37/blendshape-fixture.json
python -B examples/lesson37/blendshape_lab.py --self-test
```

- 源位置在右手网格局部空间，+X 为角色左侧、+Y 朝上、+Z 朝前，单位米。接收位置按 `[100*x + 2, -100*z + 3, 100*y + 4]` 换算为厘米。接收增量的转换只有线性部分。
- 夹具中的 `source` 与 `receiver` 分别声明 6 个有序位置、2 个三角形和 3 个稀疏形态。每个稀疏条目为 `[index, [dx, dy, dz]]`，缺失条目为零。目标 `base_revision` 与所属网格修订一致。
- `binding` 记录预期接收端版本、权重满量程和名称映射。源中性数组在所有坐标转成浮点后计算 SHA-256，源三角形数组保留整数顺序。两者均用 UTF-8 等价的紧凑 ASCII JSON 序列化，分隔符为逗号和冒号，各数字保留 Python JSON 表示。该指纹协议服务本例绑定，生产实现需固定数据规范。
- 接收端重新排列了目标槽位，且满量程为 100。左眨眼、右眨眼、开颌在这里对应槽位 2、1、0。脚本先按语义 ID 和接收端名字绑定，再用接收端增量重放。源侧输出换空间后比较所有 6 点。五组测试另外对照独立写入夹具的少量预期坐标。
- 通过时 stdout 为 JSON。基准、索引、映射、数值或探针条件失败时，脚本返回退出码 2，并将原因写到 stderr。实际运行结果已复制到 [example-report.json](example-report.json)。最大重放误差约为 `8.88e-16` 厘米，最宽容差为 `1e-9` 厘米，两者均来自本教学夹具。
- `--self-test` 检查正常夹具、接收槽位、混合权重，并分别注入 10 个负例。左右交换保持名字集合不变，仍在左眼单侧探针中报告错位。位移混入平移及权重满量程被误写也会导致姿势失败。

练习时复制夹具，交换 `binding.target_names` 中两个眼部名字，用 `--input` 运行，然后恢复映射并比较输出。想进一步定位版本问题，可以在不更新指纹的情况下交换 `source.positions` 的头两条记录，再看诊断何时从姿势检查提早到基准检查。

本例仅验证单 LOD 合成位置数据、版本绑定及控制重放。真实 DCC、FBX、glTF、OpenUSD 和 UE 的导出、导入与求值都需在各自工具链验证。对于眼睑穿插、法线和切线、骨骼组合以及资源预算，应保存目标环境的单独验收证据。
