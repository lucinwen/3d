# 第二十七讲：几何指标

## Chamfer Distance、F-score、Hausdorff Distance、IoU 与 Normal Consistency

课程 4 · 模型评测与 Benchmark

第 26 讲先规定了评测任务、参考数据和报告协议。本讲用同一对预测与参考几何回答五个具体问题，再把误差追溯到坐标、表面、体积和采样。第 28 讲会处理渲染与语义证据。两个方向共同描述模型输出，分别需要自己的输入和解释边界。

读完并练习后，应能从两组定向最近邻距离手算 CD、P/R/F 和 HD，从共享占据域计算 IoU，解释法线符号为何改变结论，并给出一个别人可以重跑的评测协议。

## 一、概念：先确定要比较怎样的几何

| 业务问题 | 可计算量 | 先核对 |
| --- | --- | --- |
| 预测表面平均偏离多少 | Chamfer Distance（CD，倒角距离） | 双向距离、单位、样本权重 |
| 输出有多少落在允许误差内，参考又覆盖了多少 | Precision（精确率）、Recall（召回率）、F-score | 物理容差、方向、分母和阈值边界 |
| 最坏偏差多大 | Hausdorff Distance（HD，豪斯多夫距离） | 离群点、参考噪声、已观察区域 |
| 两个实体重叠多少 | Intersection over Union（IoU，交并比） | 实体内外、公共坐标域和离散化 |
| 相近位置的表面朝向是否一致 | Normal Consistency（NC，法线一致性） | 对应位置、归一化、正负号和有效比率 |

表面指标操作空间位置或局部属性。体积 IoU 操作实体内部或占据状态。单张遮罩、表面体素、裸点样本和实体占据各有自己的含义。UV 完好性、可动画拓扑、授权和资源依赖由第 7、25 讲的验收规则覆盖。

标准扫描也有分辨率、标定误差、遮挡和噪声。已观测的表面参考可以支持该区域的几何评估。仅给定一张条件图时，未观测区域的完整物体误差需要独立几何参考。

## 二、原理：把误差分布分为两个方向

### 2.1 公共坐标、长度与样本

设预测点为 $P=\{p_i\}_{i=1}^{m}$，参考点为 $G=\{g_j\}_{j=1}^{n}$。每个点位于同一右手 XYZ 坐标系，长度用毫米（mm），$m,n$ 是有效样本数，均大于零。点可以直接来自点云，也可以从三角网格表面采样。本讲的样本列表保留每条记录的权重，因此重复位置会参与平均。

$$
\begin{aligned}
d_i &= \min_{1\le j\le n}\|p_i-g_j\|_2,\qquad
a(i)=\operatorname*{argmin}_{1\le j\le n}\|p_i-g_j\|_2,\\
e_j &= \min_{1\le i\le m}\|g_j-p_i\|_2,\qquad
b(j)=\operatorname*{argmin}_{1\le i\le m}\|g_j-p_i\|_2.
\end{aligned}
$$

$d_i$ 是预测到参考的偏差，能发现多余部件、悬浮碎片和表面漂移。$e_j$ 是参考到预测的偏差，能发现覆盖不足。$a(i),b(j)$ 是最近点下标，允许多个点匹配同一个目标。如需法线或部件对应，要规定距离并列和跨部件错配的处理方法。两组距离用 mm。

### 2.2 Chamfer Distance

本讲使用双向均值的平均，保留线性和平方两种。

$$
CD_{L2}=\frac{1}{2}\left(\frac{1}{m}\sum_i d_i+\frac{1}{n}\sum_j e_j\right),\qquad
CD_{L2^2}=\frac{1}{2}\left(\frac{1}{m}\sum_i d_i^2+\frac{1}{n}\sum_j e_j^2\right).
$$

左式单位 mm，右式单位 mm²，均为越小越好。平方版本放大长误差尾部。两方向求和、两方向平均、按全部点数池化是不同口径。部分论文称未平方欧氏距离的版本为 Chamfer-L1，容易和坐标的曼哈顿范数混淆，应核对公式和单位。Occupancy Networks 补充材料采用两方向表面积分的平均，实做需要声明如何估计积分。[论文补充材料 §1.3](https://www.nowozin.net/sebastian/papers/mescheder2019occupancynetworks-suppmat.pdf)

即使空间位置的集合相同，密度和重复记录也会改变非零误差在平均值中的权重。低 CD 仍可能缺一根细杆或有少量碎片。对称化也不保证三角不等式。以共享一条轴上的 $A=\{0\}, B=\{0,1\}, C=\{1\}$ 为例，上式给出 $CD(A,C)=1$，而 $CD(A,B)+CD(B,C)=0.5$。平衡 Chamfer 的研究专门讨论密度敏感度，应用时需单列协议。[Wu 等，NeurIPS 2021](https://proceedings.neurips.cc/paper_files/paper/2021/hash/f3bd5ad57c8389a8a1a541a76be463bf-Abstract.html)

### 2.3 F-score

$$
\begin{aligned}
\mathrm{Precision}(\tau)&=\frac{1}{m}\sum_i \mathbf{1}[d_i<\tau],\\
\mathrm{Recall}(\tau)&=\frac{1}{n}\sum_j \mathbf{1}[e_j<\tau],\\
F(\tau)&=\frac{2\,\mathrm{Precision}(\tau)\,\mathrm{Recall}(\tau)}
{\mathrm{Precision}(\tau)+\mathrm{Recall}(\tau)}.
\end{aligned}
$$

$\mathbf{1}[\cdot]$ 是条件成立记 1 的指示函数，$\tau>0$ 是长度阈值，单位随距离。两个集合有效且 P、R 都为 0 时，本讲约定 F 为 0。三个分数以 $[0,1]$ 比例报告，越大越好。Tanks and Temples 官方教程使用严格小于、报告百分数，其场景采用特定裁剪、对齐和阈值协议。[Tanks and Temples 官方评测教程](https://tanksandtemples.org/tutorial/)

高 P、低 R 常见于只重建容易区域。高 R、低 P 要查多余几何。F 跳过了通过与未通过各自内部的距离差异，$\tau$ 过大时会饱和。看结果要同时看 P、R、F 和距离分布。

### 2.4 Hausdorff Distance 与稳健尾部

$$
h(P,G)=\max_i d_i,\quad h(G,P)=\max_j e_j,\qquad
HD(P,G)=\max\{h(P,G),h(G,P)\}.
$$

有限点集的 HD 捕捉最坏最近邻偏差，单位 mm，越小越好。保留达到最大值的点和对应目标能定位故障。连续曲面上取上确界；对采样点求最大值只覆盖实际取到的样本。SciPy 的 `directed_hausdorff` 返回单方向距离及对应点下标，对称版需两方向再取最大。[SciPy 文档](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.distance.directed_hausdorff.html)

可同时给出 $\max(Q_{.95}(d),Q_{.95}(e))$ 作为稳健尾部。这里 $Q_q$ 是排序后取第 $\lceil qN\rceil$ 位的 nearest-rank 分位数，$N$ 为该方向样本数。把双向距离池化后取 P95 是另一种统计。稳健尾部为 0 时，单个碎片仍可能使最大偏差很大。

### 2.5 体积 IoU

$$
IoU=\frac{\operatorname{Vol}(S_P\cap S_G)}{\operatorname{Vol}(S_P\cup S_G)}.
$$

$S_P,S_G$ 是两个可判点内外的空间实体，$\operatorname{Vol}$ 的量纲为 mm³，比例无量纲。原点、方向、尺寸、分辨率相同的均匀体素每格体积相同，可用占据格交集数除以并集数。占据概率先依固定阈值转成二值。空并集时公式无定义，须显式约定。实体不封闭、自相交或存在未知空间时，先解决内外判定和未知掩码。粗体素可能忽略薄部件，可用多个预先固定的分辨率比较。[Occupancy Networks 论文与补充推导](https://openaccess.thecvf.com/content_CVPR_2019/papers/Mescheder_Occupancy_Networks_Learning_3D_Reconstruction_in_Function_Space_CVPR_2019_paper.pdf)

### 2.6 Normal Consistency

$$
\begin{aligned}
\mathrm{NC}_{\phi}=\frac12\Bigg(
&\frac{1}{m}\sum_i\phi(\widehat{n}_{p_i}\cdot\widehat{n}_{g_{a(i)}})\\
&+\frac{1}{n}\sum_j\phi(\widehat{n}_{g_j}\cdot\widehat{n}_{p_{b(j)}})
\Bigg).
\end{aligned}
$$

$\widehat{n}_{x}$ 是点 $x$ 的单位法线，$\cdot$ 表示点积。内外方向可靠时取 $\phi(z)=z$ 可暴露翻面，范围 $[-1,1]$。若输入只有无方向的切平面法线，取 $\phi(z)=|z|$，范围 $[0,1]$。后一种给方向相反但切平面相同的法线打同样高分。实现也可能返回 $1-\phi(z)$ 损失，最优方向随之颠倒。零法线、尖角、顶点法线与面法线混用、跨薄层对应都会影响结果。建议设距离门槛并记录法线参与比例和空对应处理。法线变换延续第 24 讲的逆转置规则。[PyTorch3D Chamfer 官方源代码](https://github.com/facebookresearch/pytorch3d/blob/main/pytorch3d/loss/chamfer.py)

## 三、数据结构：让报告能复跑

| 对象 | 必备字段 | 解释 |
| --- | --- | --- |
| 样本对 | `pair_id`、`family_id`、`pred_sha256`、`ref_sha256`、`ref_kind`、`valid_region` | 参考类型区分全表面、局部扫描、人工标注或无参考，记录比较区域来源 |
| 坐标契约 | `frame_id`、`handedness`、`up_axis`、`length_unit`、`transform`、`alignment_policy` | 记录 4×4 齐次变换的方向和矩阵约定，附缩放规则与参考值 |
| 表面样本 | `position[N,3]`、`normal[N,3]`、`valid_normal[N]`、`face_id[N]`、`sample_weight[N]` | 记录数值精度。单位法线无量纲，缺法线可单独将 NC 标记为不可评 |
| 采样契约 | `sampler_id`、`sample_count`、`seed`、`sample_region`、`normal_source`、`tie_policy` | 区分按面积采样、网格顶点和原始扫描密度 |
| 占据网格 | `origin_xyz`、`basis_xyz`、`pitch_xyz`、`shape_xyz`、`occupancy_rule`、`unknown_mask` | 整数坐标是格索引，空间解释由几何字段决定 |
| 输出 | `metric_id`、`value`、`unit`、`numerator`、`denominator`、`status`、`reason`、`protocol_version` | 执行失败、参考不可评、模型缺输出分开。缺值写 `null` 并记录原因 |

实际评测另外保存逐点距离、最近邻索引和颜色映射条件。报告截图用固定颜色范围，图例变更需要可追溯到原始数值。

## 四、算法：从网格或点云走到可解释报告

1. **接入预检。** 检查有限坐标、单位、版本及参考可信度。固定世界坐标任务不得通过每件资产自由缩放、平移或 ICP（Iterative Closest Point，迭代最近点）消去位姿误差。若只关心配准后的形状，冻结范围、初值、对齐集合与收敛规则，分开报告配准前后。独立归一化每件资产会抹除真实尺寸差异。
2. **定义比较区域。** 在有效扫描区域计算可比指标，标记遮挡、未知体素、忽略区。部分扫描与全几何应使用独立事先定义的公共有效域。避免看预测结果后再裁剪出有利范围。
3. **取样。** 网格常按三角面面积选择面，再在面内均匀采样。设 $u,v$ 在 $[0,1]$ 独立均匀，三角面顶点为 $A,B,C$，样本点为 $(1-\sqrt u)A+\sqrt u(1-v)B+\sqrt u\,v C$。无平方根的类似构造会使样本分布有偏。扫描原始点密度与均匀面积对应不同估计对象。
4. **两次最近邻。** 实验遍历全部点对，在固定维度下耗时 $O(mn)$，逐点扫描只保存 $O(m+n)$ 匹配结果。生产中可以用 cKDTree 做三维点近邻。求点到连续网格表面则可用 BVH（Bounding Volume Hierarchy，包围体层次）及点到三角形距离。两种定义的成绩不能直接拼接。近似查询需要误差对照，尤其关注阈值和极端尾部。
5. **归约和占据检验。** 两方向分别算均值、分位数和计数。占据评估冻结共同网格或共同随机查询点，明确二值阈值与未知掩码。批量 GPU 实现记录浮点精度、设备和聚合规则。
6. **定位差异。** 将最差点、过阈区和部件颜色图关联样本对。检查离群值时保留过滤前后的结果，明确故障处理和报告统计分别使用哪一版。

阈值可从生产物理容差、独立标定误差或参考网格分辨率确定。跨尺寸物体可用参考包围盒对角线 $D_G=\|g_{\max}-g_{\min}\|_2$ 定义比例阈值 $\tau=\alpha D_G$，其中 $g_{\max},g_{\min}$ 为同一参考有效域的边界向量，$\alpha$ 无量纲。预先处理 $D_G=0$，同时报告物理尺寸值。阈值应在测试前冻结。

## 五、工程实现：运行几何指标实验

[实验说明](../examples/lesson27/README.md) · [可运行 Python](../examples/lesson27/geometry_metrics_lab.py) · [实际输出](../examples/lesson27/example-report.json) · [图示源码](../archive/lessons/27/matching-workflow.mmd)

从仓库根运行。Python 3.10+，仅用标准库。本次使用 Python 3.12.10。第一条将完整 JSON 写到标准输出，第二条复跑八项校验。

```powershell
python -B examples/lesson27/geometry_metrics_lab.py
python -B -m unittest discover -s examples/lesson27 -p "test_*.py" -v
```

```mermaid
flowchart LR
    Input["共享坐标与有效区域"] --> Samples["预测 P 与参考 G"]
    Samples --> Pred["P → G：找多余与漂移"]
    Samples --> Ref["G → P：找缺失"]
    Pred --> Surface["CD、P/R/F、HD、法线"]
    Ref --> Surface
    Input --> Volume["共享占据网格"]
    Volume --> IoU["IoU"]
    Surface --> Report["每资产结果、有效数与故障点"]
    IoU --> Report
```

基准集合 21 个点置于同轴 $x=0,\dots,20$ mm，法线统一朝 $+z$。阈值 1 mm，判定采用严格小于。额外构造缺失尾部、一个远点、八条同一远点记录以及法线整体翻转。下表取自实际运行的合成结果并四舍五入。

| 夹具 | CD（mm） | Precision | Recall | F-score | 最大 HD（mm） | 双向 P95 最大值（mm） | 有向 NC |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 相同 | 0 | 1 | 1 | 1 | 0 | 0 | 1 |
| 缺失 $x=11,\dots,20$ | 1.3095 | 1 | 0.5238 | 0.6875 | 10 | 9 | 1 |
| 一个 30 mm 处的远点 | 0.2273 | 0.9545 | 1 | 0.9767 | 10 | 0 | 1 |
| 八条 30 mm 处的记录 | 1.3793 | 0.7241 | 1 | 0.8400 | 10 | 10 | 1 |
| 全部法线翻转 | 0 | 1 | 1 | 1 | 0 | 0 | −1 |

翻转案例的无向 NC 仍为 1。缺失参考和空预测分别产生 `reference_absent`、`prediction_empty`，其几何分数为 `null`。基准双方占据索引分别为 $\{0,1,2\}$ 和 $\{1,2,3\}$，在共享 $4\times1\times1$ 网格交 2、并 4，IoU 为 0.5。两个占据集合独立于表面案例，用来验证交并集。日志缺失、无法解析和输入为空分别记录。

实验用手工坐标、显式法线、穷举最近邻和现成占据集合。实际模型评测还需要文件解析、扫描置信度、坐标变换、有效域体素化、法线距离门槛及足量独立资产。这里的八项检查只验证教学实现及反例。

## 六、评价指标：设计一组能排障的报表

| 指标 | 优化方向与单位 | 有效前提 | 应同时展示 |
| --- | --- | --- | --- |
| CD 两向均值及双向均值 | 越小越好，mm 或 mm² | 同域、参考有效、采样分布受控 | 距离直方图、单方向值、样本数 |
| P/R/F 曲线 | 越大越好，无量纲 | 阈值单位和边界固定 | 预先冻结的阈值、两向通过计数 |
| HD 最大项及双向 P95 | 越小越好，mm | 抽样与噪声规则可复核 | 最差点 ID、局部图、过滤记录 |
| 体积 IoU | 越大越好，无量纲 | 内外可判定、统一网格和有效域 | 网格原点、体素边长、交并计数 |
| 有向或无向 NC | 越大越好，无量纲 | 法线定义和方向可靠，匹配策略固定 | 法线有效覆盖率、距离门槛 |

比较模型先按每个 `pair_id` 计算，再以资产、场景或相应独立主体为聚合单位。等权宏平均避免特大资产的密集采样直接支配总分。微平均反映样本总体，要明确分母和权重。添加按细长部件、遮挡和参考质量分层的数据。第 32 讲再处理资产级显著性和不确定性。报告带成功率和不可评原因，避免只在模型成功输出的样本上汇总。

无完整参考时，可以报告观察范围内的误差、独立多视角一致性、生产 QA 和人工评价。明显拓扑错误可独立拒收，未知区域只能描述约束一致性或合理性。另一种合理的背面可能是单图生成的有效结果，跨模型用既定协议解释，不从单图声称恢复了真实背面。

## 七、实际案例：角色配件重建的误差归因

这是面试方案案例。假设需要评估由中性姿势多视图生成角色配件的流程，可以取得有记录的转台扫描。头饰、肩甲和手持细杆分别有有效扫描区域。要判断先改善局部重建，还是先修导入和坐标管线。

1. 固定每个样本对应的姿势和尺度，用扫描标定和裁剪空间作为参考，开跑前声明对齐策略。只需配准后形状的用途作为独立实验设置。
2. 按部件计算双向距离，将精确率和召回率分别展示。按任务容差和标定误差预算确定物理阈值。薄杆可能在粗体素网格中消失，可用两个冻结分辨率查明。
3. F 较高但最大 HD 大时，展开最差点，判断是漂浮碎片、混入的扫描背景还是少量表面偏差。平均距离接近但召回有差别时，看参考侧热图和具体缺失部件。
4. 距离近而有向法线骤降时，回看坐标手性、面绕序与法线导入。一起查看有向和无向值，标记部件与资产版本，将故障定位到输入、重建或导出阶段。
5. 将装饰件、易漏细杆和遮挡组单列，保留空输出和不可评资产。视觉可信度、语义和可动画拓扑分别交给相应评测。

案例中实际容差、配件分组和通过阈值需项目评审确认。本讲合成夹具与该场景没有共享测量数据。

## 八、面试追问

| 问题 | 回答结构 | 常见追问 |
| --- | --- | --- |
| CD 与 HD 分别体现什么 | 从同一双向距离出发，CD 平均典型偏差，HD 暴露极端偏差。用单远点举例。 | 分位数稳健后又遮蔽了什么 |
| 为什么 F 的两个方向不能倒过来 | 预测通过阈值是精确率，参考被覆盖是召回率。漏部件会压低参考到预测的命中率。 | 阈值从 1 mm 改为 2 mm 会怎样 |
| 线性 CD 能从平方 CD 开平方得到吗 | 平方平均后开方对应均方根，通常不同于距离平均。用逐点距离在同条件重算。 | 共同缩放三倍，两种 CD 各怎么变 |
| IoU 高为何仍可能漏掉耳环 | 部件体积小，对并集影响弱，粗网格可能漏薄件。加部件召回和分辨率分析。 | 没有闭合网格怎么办 |
| 最近邻很近，为什么 NC 跌了 | 位置和局部朝向是两个信息。查法线符号、绕序、归一化和带门槛的对应。 | 无方向扫描法线用哪个版本 |
| 如何区分传感器缺面和模型缺面 | 冻结独立的公共观测域，分开报观测范围、模型失败和不可比结果。 | 背面补全如何评价 |
| ICP 会不会改变结论 | 会。任务要求世界坐标时保留配准前成绩，形状任务按许可配准并记录变换。 | 为什么不给每个部件独立配准 |
| 怎样判断口径漂移 | 查参考独立性、排除条件、缺失输出、阈值冻结和版本。用小型解析夹具对照。 | 少量失败是否影响总排名 |

## 九、小测

### 9.1 客观题

| 题 | 题目与选项 | 答案及理由 |
| --- | --- | --- |
| 1 | 预测只有最容易重建的一块且完全准确，更可能 A. P 高 R 低，B. R 高 P 低，C. 两者都满分 | A。预测全命中仍有大量参考未覆盖。 |
| 2 | 若 $P=1,R=0.5$，F 为 A. 0.5，B. $2/3$，C. 0.75 | B。调和均值为 $2PR/(P+R)$。 |
| 3 | 共同放大 3 倍，平方 CD 成为 A. 3 倍，B. 9 倍，C. 不变 | B。距离放大后每点再平方。 |
| 4 | 双向最大 HD 中，单一远点 A. 可能主导，B. 一定不影响，C. 只改召回 | A。任一方向的最大偏差均可主导结果。 |
| 5 | 最大值 10 mm 而 P95 为 0。A. 互相矛盾，B. 可以同时成立 | B。远点比例足够低就会被分位数略过。 |
| 6 | 同一网格交集 3 格、并集 5 格，IoU 为 A. $3/5$，B. $2/5$，C. $3/8$ | A。并集已经含交集。 |
| 7 | 对应单位法线全反转，有向、无向各为 A. 1 和 1，B. −1 和 1，C. 0 和 0 | B。点积为 −1，绝对值为 1。 |
| 8 | 比较两份 CD 报告至少需要 A. 同指标名，B. 距离幂、聚合、单位、对齐、采样，C. 同模型名 | B。名称不能确定公式和估计对象。 |
| 9 | 采用 $d<1$ mm 时，$d=1$ mm 的点 A. 通过，B. 不通过 | B。等于边界时排除。 |
| 10 | 仅一张条件图，能否推出不可见背面的真实 CD？A. 能，B. 需要独立几何参考 | B。该图未观测到背面。 |

### 9.2 开放题

1. **手算及归因。** 共同单轴上 $P=\{0,1,4\}$，$G=\{0,1,2\}$，单位 mm。取 $\tau=1$ mm、严格小于。画出邻接后计算指标。参考答案：两方向距离是 $(0,0,2)$、$(0,0,1)$，线性 CD 0.5 mm，P、R、F 均为 $2/3$，HD 2 mm。预测 4 的多出位置和参考 2 未覆盖分别来自不同方向。
2. **设计配件评测。** 对部分遮挡的细长道具设计统一坐标、两种分辨率的 IoU 与多个 F 阈值。参考要点：独立给定公共域、写清网格原点和间距、从产品精度或校准噪声冻结阈值、保留不可比原因和独立场景数。
3. **排障与回归。** 新版 NC 提高、CD 下降，却出现更多持有物穿模。参考要点：核对相同测试姿势及对齐、过滤和采样规则，说明本讲指标的证据范围，另立碰撞或穿透深度指标并保留复现输入及规则。

客观题每题 4 分，三道开放题每题 20 分。开放题按定义与计算、关键证据、适用范围、可复现表达各 5 分。实践题运行实验，先算出阈值改为 2 mm 后缺失尾部的 Recall，再修改阈值测试。另试将一侧共享网格原点平移 1 mm，解释程序为什么拒绝直接对格索引。提交手算、命令、输出与解释。验收以学习者实际提交为准。

答错后的复习：先回到第二节区分距离定义、覆盖方向和归一化尺度，再用第五节实验同时记录两个方向的样本数、距离和汇总结果，解释两方向为什么会不同。

## 参考资料

1. Knapitsch、Park、Zhou、Koltun，Tanks and Temples，SIGGRAPH 2017。双向距离、阈值和精确率/召回率。[官方教程](https://tanksandtemples.org/tutorial/) · [原论文](https://storage.googleapis.com/t2-downloads/paper/tanks-and-temples.pdf)
2. Mescheder 等，Occupancy Networks，CVPR 2019。§4.1 和补充材料 §1.3，体积 IoU、表面 Chamfer 和法线。[论文页面](https://openaccess.thecvf.com/content_CVPR_2019/papers/Mescheder_Occupancy_Networks_Learning_3D_Reconstruction_in_Function_Space_CVPR_2019_paper.pdf) · [补充材料](https://www.nowozin.net/sebastian/papers/mescheder2019occupancynetworks-suppmat.pdf)
3. Wu 等，Balanced Chamfer Distance as a Comprehensive Metric for Point Cloud Completion，NeurIPS 2021。样本密度及其影响。[论文页面](https://proceedings.neurips.cc/paper_files/paper/2021/hash/f3bd5ad57c8389a8a1a541a76be463bf-Abstract.html)
4. SciPy，`directed_hausdorff`，定向欧氏距离和对应点下标。[官方文档](https://docs.scipy.org/doc/scipy/reference/generated/scipy.spatial.distance.directed_hausdorff.html)
5. PyTorch3D，Chamfer loss，方向、归约和 `abs_cosine` 实现。[官方源代码](https://github.com/facebookresearch/pytorch3d/blob/main/pytorch3d/loss/chamfer.py)

本讲为新编教学稿，尚待学习者提交测验和实践证据。下一讲讨论视觉与语义指标。
