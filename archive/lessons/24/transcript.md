# 第二十四讲：Synthetic Data & Data Augmentation
## 合成数据与数据增强：怎样扩充数据多样性，同时保证几何、语义和标签一致性

本讲承接第 20–23 讲：质量门禁、版本血缘、训练集构建和困难样本挖掘。核心问题是：如何在不无限增加真实采集成本的情况下，扩展 3D 训练数据的覆盖，同时不制造错误几何、错误标签或不真实的训练分布？

本讲严格区分：
- **Data Augmentation（数据增强）**：从已有样本出发，通过受控变换生成训练视图或派生样本。
- **Synthetic Data Generation（合成数据生成）**：通过程序化建模、仿真、渲染或生成模型，创建新的资产、场景或观测。
- **Data Annotation（数据标注）**：为输入建立目标标签；合成数据可以自动产生部分标签，但自动产生不等于标签必然正确。

每个变换都必须回答四件事：变了什么、什么必须保持、标签如何同步、如何验证变换仍符合任务。以下示例数值均为教学示例；工程实验使用小型合成点/面数据，不代表真实模型训练成绩。

---

## 一、概念：合成数据与数据增强究竟有什么不同？

### 1.1 Data Augmentation

数据增强是对已有样本应用一组变换，生成新的训练实例或训练时视图。典型例子：

- 点云绕竖直轴旋转；
- 网格做小幅尺度变化；
- 图像改变曝光、颜色或背景；
- 点云随机采样或模拟遮挡；
- 对角色施加受控姿态变化。

它的核心前提是：**变换后的输入和监督目标仍然描述一个符合任务定义的样本。**

增强不一定创造新的现实身份。把一把椅子旋转 90 度，不会让它变成另一把独立椅子；新样本仍应继承原资产家族和数据划分约束。

### 1.2 Synthetic Data Generation

合成数据生成从参数化资产、场景、仿真状态或生成模型出发，创建新的内容或观测。例如：

- 参数化生成不同尺寸的桌椅；
- 在 Blender / Unreal 中组合物体、灯光、相机和背景；
- 渲染 RGB、Depth、Normal、Instance ID、Semantic ID；
- 在物理仿真中生成不同接触、碰撞和运动状态；
- 使用生成模型创建 Mesh、点云或多视图，再经过质量审核。

合成资产可以拥有新的逻辑资产 ID，但如果它由某个源资产修改而来，仍需记录 parent / source lineage，不能仅因文件不同就视为独立真实样本。

### 1.3 两者的关系

| 比较 | 数据增强 | 合成数据生成 |
|---|---|---|
| 起点 | 已有样本 | 参数、规则、场景、仿真或生成模型 |
| 主要目标 | 增强模型对输入变化的鲁棒性 | 扩大内容、场景或观测覆盖 |
| 新资产身份 | 通常继承源家族 | 可创建新身份，但必须记录来源与生成配方 |
| 标签来源 | 从原标签变换或同步 | 可由场景图、几何和渲染器自动生成，再验证 |
| 典型风险 | 标签不再保持、几何被破坏 | 分布不真实、生成偏差、自动标签错误 |
| 主要验证 | 变换不变量与标签一致性 | 资产质量、标签正确性、分布与真实域差异 |

### 1.4 3D 数据的四种层级

1. **几何层**：Mesh、Point Cloud、Voxel、SDF、Gaussian。
2. **外观层**：Material、Texture、Lighting、Color、BRDF 参数。
3. **观测层**：Camera、Viewpoint、Occlusion、Sensor Noise、Depth Range。
4. **语义层**：Object Class、Part Label、Instance ID、Pose、Spatial Relation、Action Label。

只改变其中一层，不代表其他层可以不管。例如改变相机姿态会改变图像、深度和法线图的像素位置；改变几何可能影响部件标签和碰撞关系。

### 1.5 先确定任务不变性

同一个变换，在一个任务里是合法增强，在另一个任务里可能改变标签。

| 任务 | 旋转 90° | 镜像 | 颜色变化 | 点云裁剪 |
|---|---|---|---|---|
| 物体类别分类 | 视任务方向约定而定 | 通常可保持类别 | 通常可保持类别 | 可能改变可识别性 |
| 左/右部件分割 | 标签通常不变 | 必须交换左右语义 | 可能影响材质相关标签 | 被删除点的标签同步删除 |
| 重力方向估计 | 会改变目标方向 | 可能改变方向目标 | 通常不改变 | 可能丢失关键结构 |
| 材质分类 | 通常不变 | 通常不变 | 可能直接改变目标 | 视任务而定 |
| 6D Pose Estimation | 必须同步变换 Pose | 必须处理手性和坐标约定 | 通常不变 | 可能影响可观测性 |

**不要先选增强库，再问它适合什么任务。应该先定义任务的标签不变性，再选择变换。**

---

## 二、原理：几何变换如何影响点、法线、面和标签？

### 2.1 坐标与变换约定

本讲统一使用：
- 右手坐标系（Right-handed）；
- Z 轴向上（Z-up）；
- 长度单位为米（m）；
- 点使用列向量表示；
- 仿射变换写为 p' = A p + t。

其中 p、p'、t 是三维位置向量，单位 m；A 是 3×3 线性变换矩阵，无量纲。

### 2.2 刚体变换 Rigid Transformation

刚体变换只包含旋转和平移：

\[
p'=Rp+t
\]

其中 R 满足：

\[
R^TR=I,\qquad \det(R)=+1
\]

R 不改变长度和夹角，t 只改变位置。对于纯刚体变换，点间距离保持：

\[
\|p_i'-p_j'\|_2=\|p_i-p_j\|_2
\]

法线只旋转，不加平移：

\[
n'=Rn
\]

如果输入法线已归一化，数值计算后仍建议重新归一化。

绕 Z 轴旋转角度 θ：

\[
R_z(\theta)=
\begin{bmatrix}
\cos\theta&-\sin\theta&0\\
\sin\theta&\cos\theta&0\\
0&0&1
\end{bmatrix}
\]

θ 使用弧度。旋转 90° 时 θ = π/2。

### 2.3 均匀缩放 Uniform Scaling

\[
p'=sRp+t,\quad s>0
\]

所有长度变为原来的 s 倍，面积变为 s² 倍，体积变为 s³ 倍。法线方向仍按 R 旋转并归一化。

如果任务预测真实尺寸、物理重量或尺度相关属性，随机缩放可能直接改变标签，不能当成默认合法增强。

### 2.4 非均匀缩放与法线变换

对于一般线性变换 A，法线不能简单使用 A n。正确的方向变换为：

\[
n'=\operatorname{normalize}(A^{-T}n)
\]

这是因为法线必须保持与变换后的切向量正交。若 A 不可逆，则该公式不成立，变换本身也可能退化几何。

例如沿 X 轴放大、Y 轴压缩，会改变表面法线方向。只变换顶点而不更新法线，会导致光照错误；只变换法线而不检查面朝向，也可能产生渲染问题。

### 2.5 镜像 Reflection：最容易忽略的标签问题

以 X 轴镜像为例：

\[
A=
\begin{bmatrix}
-1&0&0\\
0&1&0\\
0&0&1
\end{bmatrix},
\qquad \det(A)=-1
\]

它改变坐标系手性。对三角面，若要保持正面朝向约定，通常需要反转三角形顶点绕序；法线也需按逆转置变换并重新归一化。

更重要的是语义：
- left_leg → right_leg；
- right_leg → left_leg；
- center / seat / back 等不变标签保持原映射。

如果只镜像几何、不交换左右标签，得到的就是错误监督数据。

镜像还可能影响：
- 左右手骨骼和动作；
- 切线空间 handedness；
- 关节轴、局部坐标系；
- 纹理文字、Logo 和非对称设计；
- 相机外参和位姿标签。

因此镜像不是“免费增强”，而是需要语义重映射的操作。

### 2.6 点云采样、Dropout 与遮挡

点云随机下采样：

\[
P'=\{p_i\mid i\in I\}
\]

I 是保留点的索引集合。点级标签必须同步：

\[
L'=\{L_i\mid i\in I\}
\]

法线、颜色、置信度、实例 ID 等逐点属性也必须使用相同索引。

若把 Mesh 顶点随意删除，原有面索引可能失效。因此，点云 dropout 的输出不应继续伪装成原始完整 Mesh；如果要保留 Mesh 拓扑，需要重新三角化或采用明确的网格裁剪算法，并重新验证拓扑。

模拟遮挡与随机删点也不同：遮挡应尽量符合相机视线、深度和物体遮挡关系。随机删除点可能制造不真实的孔洞分布。

### 2.7 Jitter 与局部形变

点级抖动：

\[
p_i'=p_i+\epsilon_i,\qquad
\epsilon_i\sim\mathcal{N}(0,\sigma^2I)
\]

σ 的单位与坐标一致，例如米。它模拟小幅测量噪声，但可能造成：
- 点穿过部件边界；
- 薄结构断裂；
- 局部自交或表面折叠；
- 法线与曲率估计不稳定。

若标签是点级语义，抖动后标签通常仍附着于原点的语义身份，但当位移跨过真实语义边界时，这个假设不再成立。

局部形变可以通过控制点、局部权重或连续位移场实现。必须限制变形幅度、空间平滑性和局部 Jacobian；对希望保持拓扑的连续变换，理想情况下要求映射在区域内可逆且足够光滑。有限离散网格仍需做自交、面翻转和退化检查。

### 2.8 纹理、材质和光照增强

外观增强包括：
- Base Color / Albedo 变化；
- Roughness、Metallic 调整；
- 光照方向、强度和色温；
- 环境贴图；
- 背景与地面；
- 曝光、白平衡和传感器噪声。

必须先确认任务：
- 若预测几何类别，合理外观变化通常可以提高鲁棒性；
- 若预测材质类别，随机替换材质会改变目标；
- 若从 RGB 估计物理材质，过度颜色抖动可能破坏输入与标签关系。

PBR 参数也不是任意 RGB 数字。Base Color、Roughness、Metallic、Normal 等贴图具有不同语义、色彩空间和数值范围，增强要遵循对应材质模型。

### 2.9 相机与多模态监督必须同步

在渲染数据中，常见输出包括：

- RGB；
- Depth；
- Surface Normal；
- Semantic Mask；
- Instance Mask；
- 2D Bounding Box；
- 2D Keypoints；
- Camera Intrinsics / Extrinsics。

改变相机内参或外参后，所有依赖投影的标签都要重新计算或同步变换。不能只旋转 RGB 图，而保留旧 Depth 和旧 Mask。

相机内参可写为：

\[
K=
\begin{bmatrix}
f_x&0&c_x\\
0&f_y&c_y\\
0&0&1
\end{bmatrix}
\]

f_x、f_y、c_x、c_y 的单位是像素。若图像被缩放或裁剪，K 也要按同一图像坐标变换更新。

### 2.10 SDF 与 3D Gaussian 的增强注意事项

**SDF：**有符号距离场的数值表示距离。均匀缩放后，距离值也要按尺度变化；非均匀缩放后，简单对坐标做缩放并不能保证原 SDF 仍是精确欧氏距离场，通常需要重新计算或采用正确的距离变换。

**3D Gaussian Splatting：**若高斯均值为 μ、协方差为 Σ，施加线性变换 A 和平移 t：

\[
\mu'=A\mu+t,\qquad
\Sigma'=A\Sigma A^T
\]

若还包含球谐外观系数、相机和场景坐标约定，必须同步处理其方向变换。只变换 Gaussian 均值而不变换协方差，会改变高斯形状和投影。

---

## 三、数据结构：如何把增强做成可追溯的数据产品？

### 3.1 Augmentation Record

每个派生样本应记录：

- sample_id；
- parent_sample_id；
- asset_family_id / leakage_group_id；
- source_dataset_release；
- transform_name；
- transform_parameters；
- random_seed；
- input / output artifact hashes；
- geometry revision；
- annotation revision；
- coordinate_system / unit；
- label_remapping_version；
- validation_results；
- split inheritance；
- augmentation policy version。

示例：

~~~json
{
  "sample_id": "chair-007/aug-mirror-x-001",
  "parent_sample_id": "chair-007/source",
  "asset_id": "chair-007",
  "asset_family_id": "family-007",
  "leakage_group_id": "family-007",
  "representation": "mesh_with_point_labels",
  "coordinate_system": "right-handed Z-up",
  "unit": "m",
  "transform": {
    "type": "mirror_x",
    "matrix": [
      [-1, 0, 0],
      [0, 1, 0],
      [0, 0, 1]
    ],
    "determinant": -1
  },
  "label_remapping_ref": "left-right-ontology-v2",
  "face_winding_reversed": true,
  "parent_geometry_ref": "<mesh digest>",
  "output_geometry_ref": "<new mesh digest>",
  "parent_annotation_ref": "<label digest>",
  "output_annotation_ref": "<new label digest>",
  "split": "train",
  "augmentation_policy_version": "chair-aug-v1",
  "validation_status": "pending"
}
~~~

这是结构示例，摘要值为占位符。镜像后的派生样本仍继承原资产家族和 split，不能被拆进 test 来假装是独立新物体。

### 3.2 合成数据记录

合成数据还要保存：
- generator_name / version；
- procedural parameters；
- source assets and licenses；
- scene graph；
- random seed；
- renderer / engine version；
- camera parameters；
- lighting / material configuration；
- physics simulation parameters（若有）；
- ground-truth generation method；
- output modalities；
- validation and rejection reasons。

### 3.3 渲染输出的多模态 schema

对一帧合成场景，建议把以下输出作为同一 render event 的关联对象：

~~~json
{
  "render_id": "scene-014-camera-003-frame-0007",
  "scene_ref": "<scene graph digest>",
  "camera_ref": "<camera config digest>",
  "renderer": "Blender",
  "renderer_version": "<pinned version>",
  "outputs": {
    "rgb": "<rgb digest>",
    "depth": "<depth digest>",
    "normal": "<normal digest>",
    "semantic_mask": "<semantic mask digest>",
    "instance_mask": "<instance mask digest>",
    "object_pose": "<pose labels digest>"
  },
  "label_conventions": {
    "depth_unit": "m",
    "normal_space": "camera",
    "mask_encoding": "integer IDs",
    "pose_convention": "documented per task"
  }
}
~~~

Normal 是 camera space 还是 world space、Depth 是沿相机 Z 轴还是沿射线距离，都必须写清楚；不声明这些约定，数值看起来正常也可能无法正确训练。

---

## 四、算法：怎样设计安全的数据增强与合成生成流水线？

### 4.1 总体流程

~~~mermaid
flowchart TD
 A["任务定义与标签不变性"] --> B["选择源数据/程序参数"]
 B --> C["几何/场景变换"]
 C --> D["同步更新标签与坐标"]
 D --> E["生成多模态观测"]
 E --> F["质量与语义验证"]
 F --> G{"全部门禁通过？"}
 G -->|否| H["拒绝/修复/人工复核"]
 G -->|是| I["记录血缘与版本"]
 I --> J["训练集准入"]
 J --> K["新数据版本与评估"]
 H --> I
~~~

### 4.2 变换选择矩阵

| 变换 | 适用表示 | 必须同步 | 主要风险 |
|---|---|---|---|
| Rigid Rotation | Mesh / Point Cloud / Pose | 法线、Pose、相机/坐标 | 重力方向标签改变 |
| Uniform Scale | Mesh / Point Cloud / SDF | 距离、尺度属性、相机尺度 | 物理尺寸标签失真 |
| Non-uniform Scale | Mesh / Point Cloud | 法线逆转置、切线、包围盒 | 面形变与法线错误 |
| Mirror | Mesh / Point Cloud / Skeleton | 左右标签、面绕序、骨骼映射 | 手性和非对称语义 |
| Point Dropout | Point Cloud | 点标签、法线、颜色、实例 ID | 结构信息丢失 |
| Jitter | Point Cloud | 法线/局部几何必要时重算 | 跨语义边界、薄结构破坏 |
| Local Deformation | Mesh / Point Cloud | 相关几何标签、法线、碰撞 | 自交、拓扑失真 |
| Texture / Lighting | Rendered Images | RGB 与材质任务标签协议 | 改变材质目标 |
| Camera Perturbation | Rendered Images | K、Extrinsics、Depth、Mask、Pose | 多模态错位 |
| Procedural Generation | Parametric Assets / Scenes | 所有自动标签和来源参数 | 生成分布偏差 |

### 4.3 参数范围不能凭感觉设定

每种变换都应有：
- 适用任务；
- 参数分布；
- 上下限；
- 组合顺序；
- 是否可逆；
- 标签同步规则；
- 质量验收；
- 拒绝条件。

例如椅子绕 Z 轴随机旋转，对于不关心朝向的分类任务可以较宽；对于预测世界坐标朝向、重力或相机位姿的任务，则必须同步目标或限制旋转。

### 4.4 合成资产生成策略

参数化生成可以先定义结构变量：

- 座面宽度、深度、厚度；
- 椅腿数量、截面、倾角；
- 靠背高度、弧度；
- 部件连接方式；
- 材质与表面粗糙度。

但参数不能独立无约束采样。例如：
- 椅腿长度必须能接触地面；
- 椅面必须与支撑结构连接；
- 部件不能产生不合理穿插；
- 靠背与座面连接必须符合设计约束。

更好的方法是用参数约束、结构模板、规则图或条件生成器，而不是随机生成一堆不成立的部件组合。

### 4.5 Domain Randomization 与 Structured Domain Randomization

Domain Randomization（域随机化）通过改变纹理、光照、背景、相机、物体位置等因素，使模型学习对观测变化更稳健的特征。

但随机范围过大可能让数据脱离真实目标分布。

Structured Domain Randomization 则保留现实约束与参数关联，例如：
- 光源强度与曝光联动；
- 相机高度与可见区域相关；
- 材质反射率与粗糙度符合合理范围；
- 物体尺寸与场景尺度一致。

Tobin 等人的 2017 年工作展示了通过随机化模拟渲染变化训练真实世界视觉定位器的可行性；这不是“随机越多越好”的证明。[R3]

### 4.6 合成数据准入

合成数据不能因为标签自动生成就跳过质量审核。

建议至少检查：
1. 几何是否满足任务约束；
2. 标签是否和当前几何版本绑定；
3. 坐标系、单位和相机约定是否一致；
4. 渲染输出与场景图是否一致；
5. 语义类别和实例 ID 是否完整；
6. 生成资产是否高度重复；
7. 与真实目标分布的差异是否可接受；
8. 来源资产许可与生成模型使用条款是否允许目标用途。

### 4.7 数据划分规则

合成样本继承父样本身份约束。

如果一个真实资产被生成了 1,000 个不同光照、材质和相机版本，这些版本通常仍属于同一个 family。不能把它们随机分到 train 和 test 来宣称“未见物体泛化”。

程序化生成的新资产可以有新的资产 ID，但若它们共享同一模板、参数实例或基础几何，是否必须分组取决于评估目标。若要评估对未见生成模板的泛化，应按模板或生成规则留出。

---

## 五、工程实现：运行几何与标签一致性实验

### 5.1 实验目标

配套脚本使用 Python 3.10+ 标准库，不依赖 Blender、NumPy、PyTorch 或 GPU。

它构造一个极小的教学椅子：
- 10 个点；
- 6 个三角面；
- 4 种语义标签：seat、left_leg、right_leg、back；
- 右手 Z-up 坐标系；
- 长度单位米。

脚本演示：
1. 绕 Z 轴旋转和平移；
2. 均匀缩放；
3. X 轴镜像与左右标签映射；
4. 点云 dropout 与标签同步；
5. 参数化生成一个不同尺寸的程序化椅子。

### 5.2 运行

在仓库根目录执行：

~~~bash
python examples/lesson24/synthetic_data_augmentation_lab.py --output examples/lesson24/example-report.json
~~~

### 5.3 核心变换代码

以下是脚本中的关键逻辑，完整实现见仓库代码：

~~~python
def mirror_x(data):
    out = {**data}
    out["points"] = [(-p[0], p[1], p[2]) for p in data["points"]]
    out["normals"] = [normalize((-n[0], n[1], n[2])) for n in data["normals"]]
    out["labels"] = [MIRROR_LABEL[x] for x in data["labels"]]
    # Reflection determinant is negative: reverse triangle winding.
    out["faces"] = [tuple(reversed(face)) for face in data["faces"]]
    return out
~~~

为什么不能只做第一行点变换？

因为 X 镜像会改变手性；如果标签仍保留 left_leg / right_leg，监督就与几何相矛盾。三角面绕序也需要处理，否则正反面与法线可能不一致。

### 5.4 本次实际执行结果

执行环境：Python 3.13.5，退出码 0。标准输出与保存的 JSON 报告逐字一致。

| 检查 | 实际结果 |
|---|---|
| 刚体变换保持点间距离 | 通过，最大绝对误差小于 1e-9 m |
| 均匀缩放按比例改变距离 | 通过，最大绝对误差小于 1e-9 m |
| 镜像交换左右部件标签 | 通过 |
| 镜像反转面绕序 | 通过 |
| Dropout 同步保留点、标签、法线 | 通过 |
| Dropout 不冒充原 Mesh 拓扑 | 通过，输出明确转为 point cloud |
| 程序化资产创建独立资产标识 | 通过 |

### 5.5 实验边界

这个实验只验证基本的几何与标签不变量：
- 没有真实 Mesh 解析；
- 没有自相交、流形、碰撞或 UV 检测；
- 没有真实渲染和相机同步；
- 没有训练模型；
- 没有测量 Sim2Real 或泛化提升。

脚本中的 Dropout 明确丢弃原面拓扑，避免把不完整点云误称为合法原始网格。

---

## 六、评价指标：怎样证明合成数据和增强数据有效？

### 6.1 Label Consistency Rate

\[
R_{label}=\frac{N_{valid\ labels}}{N_{checked\ labels}}
\]

必须定义什么叫 valid：标签值域、几何绑定、语义映射、元素数量和人工抽检是否都纳入。仅仅标签数组长度一致，不代表标签语义正确。

### 6.2 Geometry Validity Rate

\[
R_{geom}=\frac{N_{assets\ passing\ geometry\ checks}}{N_{assets\ checked}}
\]

检查项可以包括非法坐标、退化面、非流形、面翻转、自交、组件断裂和任务特定约束。不是所有开放曲面或多组件都属于错误，阈值必须按任务定义。

### 6.3 Augmentation Acceptance Rate

\[
R_{accept}=\frac{N_{accepted\ augmented}}{N_{generated\ augmented}}
\]

接受率过低可能说明增强策略无效或参数范围过激；接受率极高也不自动代表增强有价值，因为生成结果可能几乎没有变化。

### 6.4 Diversity

可以按：
- 几何特征分布；
- 类别/部件组合；
- 视角与遮挡；
- 材质与光照；
- 来源和模板；
- Embedding 覆盖；
- family 独立数量；

进行统计。

不要只用生成文件数量衡量多样性。同一资产的 10,000 个微小颜色变化并不等于 10,000 个独立几何样本。

### 6.5 Synthetic-to-Real Gap

需要明确对齐的对象：
- RGB 外观分布；
- 几何形状和尺度；
- 相机、噪声和遮挡；
- 类别与实例组成；
- 语义标签定义。

可用分层统计、特征分布距离、域分类器、人工对照和真实测试集评估。FID 等图像特征指标不能单独证明三维几何、标签或任务行为一致。

### 6.6 Downstream Benefit

真正的价值要看下游：
- 真实目标测试集表现；
- 预定义困难切片表现；
- 长尾类别覆盖；
- 生成/导入成功率；
- 生产通过率；
- 人工返工成本；
- 训练与生成成本。

对照至少包括：
- Real-only；
- Synthetic-only；
- Real + Synthetic；
- Real + Random Augmentation；
- Real + Task-aware Augmentation。

固定训练预算和评测协议，必要时多随机种子重复。不要只比较训练损失。

---

## 七、实际案例：混元 3D 生成模型的数据扩充设计

这是面向 3D AI Data 岗位的方案案例，不代表腾讯内部真实数据流程或实验结果。

### 7.1 目标

改善模型在以下条件下的表现：
- 薄结构；
- 多部件连接；
- 少见几何形态；
- 特定材质；
- 复杂视角；
- 不同扫描与渲染条件。

### 7.2 先判断缺的是哪种数据

| 问题 | 优先考虑 |
|---|---|
| 真实资产种类太少 | 新采集或程序化生成独立资产 |
| 视角覆盖不足 | 相机重采样与多视角渲染 |
| 材质变化不足 | 受约束的材质与光照随机化 |
| 观测噪声不足 | 模拟传感器噪声、遮挡和稀疏度 |
| 薄结构缺少 | 有约束的参数化生成与真实样本补充 |
| 标签不可靠 | 修复本体、重标和 QA，而不是继续增强错误标签 |

### 7.3 推荐流水线

1. 从第 23 讲得到经过审核的失败切片。
2. 判断应补真实资产、程序化资产、仿真场景还是增强已有数据。
3. 建立参数空间和约束，不允许无意义随机组合。
4. 生成 Mesh / Point Cloud / Rendered Views。
5. 同步导出几何、法线、深度、Mask、Pose 和部件标签。
6. 执行几何、拓扑、语义和多模态一致性检查。
7. 做近重复、家族和生成模板分组。
8. 创建新的数据版本并分配合法 split。
9. 训练对照模型，使用独立真实评估验证收益。

### 7.4 一个关键产品判断

如果模型生成了很多看起来漂亮的椅子，但椅腿经常悬空、座面与支撑结构断开、标签与 Mesh 错配，那么这批数据并没有真正解决训练问题。

**Synthetic Data 的价值不是“生成得多”，而是“可控地覆盖目标分布，并且监督信息可信”。**

---

## 八、面试追问：从增强操作到完整数据体系

### Q1：Synthetic Data 和 Data Augmentation 有什么区别？

参考回答：增强通常从已有样本出发生成派生视图；合成数据可以从参数、场景或生成模型创建新内容。两者都需要质量检查和血缘记录，但资产身份、标签生成和分布验证的重点不同。

追问：旋转一个 Mesh 算不算新资产？

通常算派生样本，不是新的独立现实资产；是否分组要看评估目标。

### Q2：为什么镜像后要交换 left/right 标签？

参考回答：镜像改变空间手性和左右语义，几何与标签必须使用同一变换语义。还需检查面绕序、法线、骨骼和相机约定。

追问：所有类别都需要改标签吗？

不是。center、seat 等可能保持不变，必须依据本体定义映射。

### Q3：非均匀缩放为什么不能直接变换法线？

参考回答：法线是表面切平面的正交方向，正确变换是线性变换的逆转置，再归一化。直接乘 A 可能破坏与变换后切向量的正交关系。

追问：如果 A 不可逆呢？

变换退化，逆转置不存在；应拒绝该变换或采用有明确定义的重新建模方法。

### Q4：怎样保证点云增强后标签不乱？

参考回答：所有点级属性使用相同索引变换；若有重采样、裁剪或局部形变，需记录点映射或重新计算标签。检查长度一致只是最低要求，还要检查语义边界和类别值域。

追问：随机 Dropout 后原 Mesh 面还能用吗？

不能直接沿用。面索引可能失效；应输出点云表示，或执行经过验证的网格重建。

### Q5：Domain Randomization 是不是越随机越好？

参考回答：不是。随机范围必须覆盖真实目标变化，同时遵守物理、几何和相机约束。过宽会生成不属于目标任务的样本，过窄则覆盖不足。应采用结构化随机化和真实域验证。

追问：怎么判断随机范围？

根据真实数据统计、设备规格、场景约束、专家知识和独立开发集消融确定，不能通过最终 Test 反复调参。

### Q6：自动渲染的 Semantic Mask 能直接当 Ground Truth 吗？

参考回答：只能在场景图、对象 ID、材质/几何和渲染器标签通路正确时，作为该合成场景的标签。仍要验证遮挡、透明、抗锯齿边界、实例 ID 和坐标约定。

追问：半透明物体怎么标？

需要先定义标签协议，例如可见表面、物体完整轮廓或材质区域；不同目标对应不同 Mask 语义，不能用一个自动输出替代所有定义。

### Q7：如何证明合成数据真的提高了模型表现？

参考回答：固定真实测试集和训练预算，比较 Real-only、Synthetic-only、Real+Synthetic、Random Augmentation 和 Task-aware Augmentation，报告总体、困难切片、长尾、成本和置信区间。

追问：合成测试集表现提高，够不够？

不够。若目标是现实生产能力，必须使用符合目标分布的真实评估数据。

### Q8：怎样防止增强数据造成数据泄漏？

参考回答：增强样本继承父样本 family 和 split；在划分之前或之后的流程中明确生成时机与用途。测试资产不能产生训练增强；生成模板泛化评估则应按模板/生成规则隔离。

追问：不同 seed 生成的同一模板算不同独立资产吗？

不一定。应依据参数结构、共享基础资产和目标评估能力建立分组规则。

### Q9：合成数据和第 23 讲困难样本挖掘怎样结合？

参考回答：先通过训练/验证失败切片定位欠覆盖因素，再判断应该补真实样本还是合成样本。合成策略应针对这个因素，同时保留随机代表性对照；新样本通过 QA、去重、版本和独立评估。

追问：合成数据能否替代真实长尾数据？

通常不能完全替代。它可以补充覆盖，但真实材质、制造误差、扫描噪声和复杂语义仍需要真实数据验证。

---

## 九、小测：检验几何、语义和标签一致性

### 9.1 十道客观题

每题 4 分，共 40 分。

1. 将一把椅子旋转 90° 后，是否自动成为新的独立资产？
2. X 轴镜像后，left_leg 和 right_leg 是否通常需要交换？
3. 对一般可逆仿射变换，法线是否直接乘 A？
4. Point Cloud Dropout 后，是否必须同步删除对应点的标签、法线和其他逐点属性？
5. 随机删除 Mesh 顶点后，是否可以默认沿用旧面索引？
6. 材质分类任务中，随机替换 Base Color 是否一定保持标签不变？
7. 相机改变后，Depth、Normal、Mask 和 Pose 是否需要同步更新或重新生成？
8. Domain Randomization 是否应该无限扩大参数范围？
9. 合成渲染器自动输出的语义 Mask 是否不需要任何 QA？
10. 同一父资产生成的增强版本，是否应保留父资产家族和 split 约束？

答案：

| 题号 | 答案 | 解释 |
|---|---|---|
| 1 | 否 | 通常是同一资产的派生视图 |
| 2 | 是，通常需要 | 依赖本体的左右语义映射 |
| 3 | 否 | 应使用逆转置并归一化 |
| 4 | 是 | 必须保持逐点属性对齐 |
| 5 | 否 | 索引与拓扑可能失效 |
| 6 | 不一定 | 材质可能就是预测目标 |
| 7 | 是 | 所有依赖投影/坐标的标签要同步 |
| 8 | 否 | 可能脱离真实目标分布 |
| 9 | 否 | 仍需验证渲染与标注通路 |
| 10 | 是 | 防止身份与划分泄漏 |

### 9.2 三道开放题

每题 20 分，共 60 分。

**题一：一个角色 Mesh 做 X 轴镜像增强。请完整列出必须同步更新的内容。**

参考答案：
- 顶点坐标；
- 法线；
- 三角面绕序；
- 左右部件标签；
- 骨骼左右映射；
- 蒙皮权重和关节对应；
- Pose/局部坐标约定；
- Tangent handedness；
- 必要的纹理镜像和文字/Logo 检查；
- 新几何与标注版本及父样本血缘。

评分：几何与法线 5 分；语义与骨骼 6 分；拓扑/材质 4 分；版本与验证 5 分。

**题二：设计一个面向 3D 部件分割的合成数据生成器。**

参考答案应包括：
- 参数化资产结构；
- 合法参数范围与约束；
- 视角、灯光、材质和遮挡配置；
- RGB、Depth、Normal、Instance Mask、Semantic Mask 导出；
- 坐标、单位和标签约定；
- 自动几何与标签验证；
- 去重、模板分组与数据划分；
- 真实域对照和困难切片评估。

评分：生成器结构 5 分；多模态标签 5 分；质量约束 4 分；数据版本/划分 3 分；评估方案 3 分。

**题三：合成数据训练后，合成验证集提升 10%，真实测试集下降 3%。你如何排查？**

参考答案：
1. 核对训练与测试是否使用同一标签协议和任务定义；
2. 检查合成数据的外观差距与内容差距；
3. 按几何、材质、来源、相机和遮挡切片定位；
4. 检查合成标签是否存在系统偏差；
5. 对比 Real-only、Synthetic-only、混合训练与不同合成比例；
6. 检查合成数据是否压制真实数据分布；
7. 只使用开发数据调整合成策略；
8. 保持最终真实测试集独立，重新建立新的数据版本与评估记录。

评分：问题归因 6 分；消融设计 6 分；标签与分布检查 4 分；测试集保护 4 分。

### 9.3 实践作业

运行本讲脚本，完成：

1. 解释刚体变换为什么保持点间距离。
2. 修改镜像标签映射，故意不交换左右标签，说明语义检查应该如何发现问题。
3. 修改 Dropout 索引，验证点、标签、法线仍然一一对应。
4. 增加一个参数化家具资产，说明它与增强派生样本的身份差别。
5. 为一项真实任务制定增强矩阵：任务、变换、参数范围、同步字段、拒绝条件和验收指标。
6. 设计 Real-only 与 Real+Synthetic 的对照实验。

---

## 术语表

| 英文 | 中文 |
|---|---|
| Synthetic Data | 合成数据 |
| Data Augmentation | 数据增强 |
| Procedural Generation | 程序化生成 |
| Domain Randomization | 域随机化 |
| Sim-to-Real Gap | 仿真到现实差距 |
| Rigid Transformation | 刚体变换 |
| Affine Transformation | 仿射变换 |
| Reflection | 镜像/反射 |
| Normal Transform | 法线变换 |
| Label Invariance | 标签不变性 |
| Point Dropout | 点云随机丢弃 |
| Jitter | 抖动 |
| Local Deformation | 局部形变 |
| Structured Domain Randomization | 结构化域随机化 |
| Data Lineage | 数据血缘 |

## 参考资料

1. Li et al., 2020, [PointAugment: An Auto-Augmentation Framework for Point Cloud Classification, CVPR](https://openaccess.thecvf.com/content_CVPR_2020/html/Li_PointAugment_An_Auto-Augmentation_Framework_for_Point_Cloud_Classification_CVPR_2020_paper.html)。提出 sample-aware 的点云自动增强框架，结合 shape-wise transformation 与 point-wise displacement。
2. Kim et al., 2021, [Point Cloud Augmentation With Weighted Local Transformations, ICCV](https://openaccess.thecvf.com/content/ICCV2021/html/Kim_Point_Cloud_Augmentation_With_Weighted_Local_Transformations_ICCV_2021_paper.html)。PointWOLF 通过多个 anchor 的局部加权变换生成平滑形变。
3. Chen et al., 2020, [PointMixup: Data Augmentation for Point Clouds, ECCV](https://arxiv.org/abs/2008.06374)。针对点云缺少一一对应点的问题，使用最优分配定义插值路径。
4. Tobin et al., 2017, [Domain Randomization for Transferring Deep Neural Networks from Simulation to the Real World](https://arxiv.org/abs/1703.06907)。模拟渲染随机化与 sim-to-real。
5. Schieber et al., 2024, [Indoor Synthetic Data Generation: A Systematic Review](https://doi.org/10.1016/j.cviu.2023.103907)。室内合成数据、域随机化和 sim-to-real 系统综述。
6. DLR, [BlenderProc](https://www.dlr.de/en/rm/research/publications-and-downloads/software/blenderproc)。基于 Blender 的程序化合成数据生成工具，支持颜色、深度、类别和法线等输出。
7. Bi et al., 2026, [Shaping Without Tearing: Controllable Diffeomorphic Deformations for Topology-Preserving 3D Point Cloud Augmentation, AAAI](https://ojs.aaai.org/index.php/AAAI/article/view/39052)。讨论通过可微同胚形变约束拓扑一致性；论文方法的适用性仍需按任务、表示和离散实现验证。

论文中的方法和结果不能直接视为本课程实验结果。尤其 PointAugment、PointWOLF、PointMixup 的任务设定并不等同于所有 Mesh、角色或 3D 生成数据任务。

## 本讲资料与学习状态

本讲教学源、实验脚本、报告、流程图源码、问答和小测应一并保留。来源状态为 authored-current-turn，不声称是独立导出的聊天 UI 原始记录。维护者运行脚本不代表学习者已经完成实践或掌握知识。

下一讲：**第二十五讲 3D Data Pipeline & Automated QA——从数据接入、解析、标准化、检测、标注、版本到发布的端到端自动化数据管线。**
