# 第 38 讲工程实验 · 弹簧骨的步长、碰撞和预算

实验用二维两段链、一个跟随锚点的圆形肩部代理和四秒合成动作，观察碰撞投影的残差及固定步如何在不同渲染节奏下分配工作。独立标量振子展示半隐式欧拉的条件稳定性。位置使用米，时间使用秒，求解在 $XY$ 平面进行，$+Y$ 向上。

## 运行

在仓库根目录运行。需要 Python 3.10 或更新版本，依赖仅为标准库。输入和参数在脚本中固定，输出 JSON 默认发送到标准输出，使用 `--output` 时可写入已存在目录下的指定文件。

```powershell
python -B examples/lesson38/spring_bone_lab.py --self-test
python -B examples/lesson38/spring_bone_lab.py --output examples/lesson38/example-report.json
```

第一个命令输出 `PASS: 9 assertions`。第二个命令写入报告，可在[保留报告](example-report.json)中按配置对比。

| 字段 | 阅读方式 |
| --- | --- |
| `executed_steps`、`max_steps_per_render_frame` | 总求解次数和单渲染帧最大次数，均为计数 |
| `end_input_time_s`、`covered_solver_time_s` | 输入结束时间和实际推进的时间总和。卡顿上限策略可能丢弃部分时间 |
| `dropped_steps`、`reset_count` | 超额完整子步数和参考姿态重建次数。上限场景舍弃 12 步并重建一次 |
| `solver_collision_queries` | 两段链的推离循环查询数，统计测量产生的查询另计 |
| `max_pre_contact_penetration_m`、`max_post_solve_penetration_m` | 长度投影之后、接触前后的最大肩部代理重叠深度，单位 m |
| `penetrating_tip_samples_over_tolerance` | 残差超过 $10^{-6}$ m 的尾端步样本数。分母等于两段乘以该组求解步数 |
| `max_link_length_residual_m`、`max_tip_speed_mps` | 最大链长残差和经位置修正得到的最大尾端速度。重置事件的离散位移不计入速度 |
| `matched_time_comparisons` | 比较两组共有子步时刻的所有对应尾端，报告有效匹配数和最大偏差 |
| `separate_scalar_oscillator` | 两个步长下的无约束、无阻尼一维线性振子，独立于二维投影实验 |

四轮接触的 60 FPS 对照共执行 480 步、3,840 次推离循环查询，最大末态穿透约 0.911 mm。单轮为 960 次、约 9.130 mm。正常 30、60、90 FPS 在 480 个相同时刻得到一致的结果。一次 133.33 ms 卡顿最多触发 16 步，限为四步时输入仍到 4 s，但总求解覆盖为 3.9 s。完整结论和工况限制见[第 38 讲](../../lessons/lesson-38-spring-bone-physics.md)。

练习时在实验副本上逐步改变代理偏移、回正率或测量阈值，保存新的对照报告。依据同时包含峰值和超阈比例的结果，解释两者何时会产生不同排序。实验使用二维点和圆的离散接触；VRM 导入、网格和布料求解、连续碰撞、骨骼旋转写回、实际动画接触和性能时间需用对应的引擎场景测量。
