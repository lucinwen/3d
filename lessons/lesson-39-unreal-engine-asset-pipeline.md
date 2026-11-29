# 第 39 讲 · Unreal Engine 资产管线

石拱门在编辑器能打开，打包到目标设备后却有两个投诉：角色过不去，石面还突然变得很亮。先写下两个要证实的事实：碰到了哪个碰撞对象，材质究竟收到了什么数。打开文件这份证据覆盖不了这两个问题。

课程 5 · 游戏生产与技术美术。第 34–38 讲分别处理骨架、蒙皮、动画、形态目标与次级运动。本讲把一个角色和一个静态道具从数字内容制作工具（Digital Content Creation，DCC）送进 Unreal Engine（UE），从导入结果追到目标机上的行为和性能。读完应能写出资产契约，说明启用 Nanite 或 Lumen 的条件，并定位导入后首次失效的阶段。

**版本基线**为 UE 5.8，官方资料核验于 2026-11-29。Epic 已发布 5.8，另有 5.9 Preview。给生产项目写规则时，应固定实际补丁号、导入器、渲染路径、目标设备和项目设置。下文的 5.8 能力边界按对应官方文档说明。 [Epic · UE 5.8 发布](https://www.unrealengine.com/news/unreal-engine-5-8-is-now-available) · [Epic · UE 5.9 Preview 2](https://forums.unrealengine.com/t/preview-2-unreal-engine-5-9-preview/2852840)

把此前角色、表情与衣摆放进同一座教学遗迹，门楼和道具也一起交付。用一件门楼和一个需要近景开口说话的角色贯穿本讲。完成后你应能从原始网格算出一个不会因换手性而翻转的基准，说明同一资源为什么有桌面与移动两条批准路径，并把一次失败定位到导入、构建、实际运行中的某个有证据的边界。

## 1. 概念

### 入门导览 · 先区分源文件、编辑器资源和游戏里的对象

沿着同一个拱门分别追材质读数和通过门洞的记录，先查源文件何时变成引擎资源。

一张门楼的模型就像一份施工图，你交付源文件，导入器按项目约定把它建成引擎可用的网格资源（Asset）。再把该资源摆进关卡，得到给游戏逻辑定位的一件实例。关卡中放十座相同门楼可以共享一份网格，但每座仍有自己的位置、缩放和运行状态。一个文件能打开、编辑器能看到模型、安装包里的角色能穿过门洞，对应三次不同的检查。

先回看[第 3 讲的材质](lesson-03-material-pbr.md)和[第 6 讲的坐标](lesson-06-camera-coordinate-system.md)。每个向量要有坐标系和单位，1 m 等于 100 cm；每个纹理通道还要说明它是显示颜色还是用于计算的数值。**烹制（Cook）**面向目标平台生成可部署的数据；验证时要说清在哪一层看到了证据，尤其是引用到的具体资产版本、平台与实际运行参数。没有 Unreal 的读者可以先借助本讲标准库夹具练习读回，不需要假设已完成引擎实验。

学习起点是画一条「制作文件 → 已导入资源 → 关卡实例 → 目标平台」链。给链上每一段至少一项检查。源文件检查尺寸与依赖，导入检查实际属性，实例检查变换和覆写，目标平台检查功能与成本。看到错误时补一个能区分相邻阶段的观测。

**资产管线（asset pipeline）**把上游可交换数据变成有版本、有依赖、可在目标设备加载的引擎资源。导入器按配置解释文件并构建资源。编辑器里可以检查资源属性、编辑关卡和预演玩法。烹制（Cook）将内容转换为目标平台可用的数据。打包构建（packaged build）提供目标机加载、渲染、物理与性能验证的环境。

例如，艺术家交付一个石拱门和带面部表情的向导。拱门的光照与表面细节依赖几何和材质，角色穿过拱门依赖门洞对应的碰撞形状。向导在编辑器里站立正常，仍需播放动作、驱动表情、切换细节层级，并测试部署后的动画与碰撞引用。

| 术语 | 所属对象与作用 |
| --- | --- |
| 静态网格（Static Mesh） | 存放不依赖骨骼蒙皮的网格。一个门扇实例仍可通过 Actor 或组件变换开合 |
| 骨骼网格（Skeletal Mesh） | 包含骨骼驱动的几何、顶点权重及可选 Morph Target 等 |
| 骨架资产（Skeleton asset） | 管理骨骼层级与动画关联，可在兼容角色之间复用 |
| 物理资产（Physics Asset） | 定义骨骼网格相关的刚体和约束，供碰撞和布娃娃模拟使用。角色移动还可能使用独立的胶囊组件 |
| 材质槽（material slot）、网格区段（section）、材质实例（Material Instance） | 槽是绑定接口，区段使用对应材质，实例沿用父材质的图并覆写参数 |
| 细节层级（Level of Detail，LOD） | 传统网格预备不同详细度的版本，按屏幕占比等条件选择 |
| Nanite 虚拟化几何（virtualized geometry） | 构建分层三角形簇和流送数据，按视图选择可见几何细节 |
| Lumen 全局光照（Global Illumination，GI）与反射 | 处理动态间接光和反射，消耗与几何表示、光追路径、分辨率和场景构成有关 |

骨架与物理资产的职责会落到不同 Unreal 资产上。Cook 测试还要覆盖项目自己的引用与打包规则。 [Epic · Skeletons](https://dev.epicgames.com/documentation/unreal-engine/skeletons-in-unreal-engine?application_version=5.8) · [Epic · Physics Asset Editor](https://dev.epicgames.com/documentation/unreal-engine/physics-asset-editor-in-unreal-engine?application_version=5.8) · [Epic · Packaging](https://dev.epicgames.com/documentation/unreal-engine/packaging-your-project?application_version=5.8)

### 1.1 三个产物对应三道不同的问题

原始交换文件包含渲染网格、材料槽和作者坐标约定。导入到 Unreal Engine 后，项目拥有 Skeletal Mesh、Skeleton、Physics Asset、材质实例等资产及它们的引用。目标 Cook 则选择要转换成目标平台资源的包与依赖，打包和部署用于在目标环境实际检查。导入预览中能显示的纹理可能只在编辑器引用链上。某设备包能启动，也仍要进入关卡触发角色动作和门洞碰撞。每一阶段可读取的证据与故障类型因此不同。

## 2. 原理

### 跟算示例 · 同一个 128 在颜色贴图和参数贴图里是什么意思？

先追容易隔离的石面数值。固定一个像素里的字节 128，源文件没变，只比较两种使用解释。之后再用同样的分段法查尺寸和碰撞。

石拱门的生产合同用 Base Color 图记颜色，用 ORM 图的绿色通道记粗糙度。ORM 在本例指 AO（环境遮蔽）、Roughness（粗糙度）、Metalness（金属度）三个值打包在红绿蓝通道。美术提交一张教学测试图，某个固定像素的 8 位 R、G、B 分别是 $(255,128,0)$。8 位整数取值从 0 到 255，无论用途先归一到 $[0,1]$，此时粗糙度候选 $u=128/255\approx0.50196$。以下只追颜色空间，不涉及有损压缩、采样位置或替代引擎实现。

**手里只有一个字节时，怎么决定？** 把 128 除以 255 后，若它是粗糙度参数，是否还要做 sRGB 解码？同一个 128 如果来自标准 sRGB 的颜色通道，情况一样吗？

<details>
<summary>把同一个 128 交给两种贴图</summary>

归一化后的粗糙度已经是合同要求的参数；颜色通道另需按 sRGB 解码到线性光域。把第二条解释错套给第一条，粗糙度从约 0.502 变成约 0.216。

</details>

| 条件 | 绿色通道读数 | 后果 |
| --- | ---: | --- |
| 作为 ORM 数据图，按线性数值处理 | $u=0.50196$ | 数值符合合同 |
| 作为常规 sRGB 编码颜色，解码到线性 | $((u+0.055)/1.055)^{2.4}\approx0.21586$ | 作为颜色时这一步有意义 |
| 错把 ORM 按该 sRGB 颜色路径解码 | 约 0.21586 | 粗糙度输入比预期少约 $0.28610$，高光可能更尖 |

选 0 或 255 作校验会漏掉这次错误，因为两种映射在端点给同结果。保留中间值，后面可以比对实际送入材质的信号。

$sRGB$ 解码在低段 $u\le0.04045$ 使用 $u/12.92$。$u$ 与输出都无量纲，指数函数作用于归一化值而非整数 128。W3C 的颜色转换示例可用于核对这道数值题，本例不等同于某个引擎材质的完整光照流程。[W3C · sRGB 转换参考](https://www.w3.org/TR/css-color-4/#color-conversion-code)

实操把几何、UV、相机、光源和同一素材固定，仅在同一平台比较两种纹理解释。先在导入后的资源设置核对该纹理的 sRGB 标记，再通过诊断材质把粗糙度信号单独输出或用引擎可用手段捕获材质输入，记录准确的采样区域。最终分别给门洞的碰撞与材质的像素数值两项验收。若编辑器中信号正确、目标只在远处变错，另外检查该 LOD 的区段材质绑定及目标平台纹理路径。颜色和碰撞可能各自正确或各自失效，先有单变因证据再归因。

### 把同一个诊断方法用到几何与交付

刚才记录了源值、导入解释和目标读数。查几何也逐层保存源点、变换和目标点：用一米校准物找尺度，用不对称道具查前向与正反，用关卡中的扫掠查碰撞。下文再增添骨架、材质和 LOD 的依赖，分辨资产属性与关卡实例覆写。

### 2.1 坐标、尺度与基准

UE 编辑器采用左手、Z 向上的坐标系，惯例为 +X 前、+Y 右，默认距离单位为厘米。用列向量把源局部点映射到目标局部坐标时，可写成

$$
\mathbf p_{\mathrm{UE}}=s\mathbf R\mathbf p_{\mathrm{src}}+\mathbf t.
$$

$\mathbf p_{\mathrm{src}}$ 的三个分量以源长度单位计，$s>0$ 以 cm/源单位计，$\mathbf R$ 是无量纲正交矩阵，描述轴的重排、旋转或反射，$\mathbf t$ 和 $\mathbf p_{\mathrm{UE}}$ 以 cm 计。从米到厘米时 $s=100$。若取源右手系 +X 前、+Y 左、+Z 上，目标保持前与上方向，则 $\mathbf R=\mathrm{diag}(1,-1,1)$，将源向左的正方向映射为目标的负 Y。源点 $(1,0.5,0)$ m 在 $\mathbf t=\mathbf 0$ 时映射为 $(100,-50,0)$ cm。这个轴变换是明确指定的例子，各格式和导出预设应分别确认。

若预处理应用了翻转手性的反射，应协调面绕序和切线基的手性，检查正面剔除和法线贴图。骨骼参考姿态、动画和碰撞也要落在同一约定。常见错因是 DCC、FBX 导出器和 UE 导入器都进行了一次相同的换算。把 1 m 校准物、带前向箭头的非对称道具及明确原点一起验收，能分别定位尺度、镜像、前向与枢轴。旧式 FBX 导入器的 `Convert Scene`、`Force Front XAxis`、`Convert Scene Unit` 与 `Import Uniform Scale` 都应记录。 [Epic · Coordinate System and Spaces](https://dev.epicgames.com/documentation/unreal-engine/coordinate-system-and-spaces-in-unreal-engine?application_version=5.8) · [Epic · Units of Measurement](https://dev.epicgames.com/documentation/unreal-engine/units-of-measurement-in-unreal-engine?application_version=5.8) · [Epic · FBX Import Options](https://dev.epicgames.com/documentation/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.8)

### 2.2 材质槽与骨骼依赖

生产惯例可先规定父材质与材质实例参数，再按槽名绑定。物理基础渲染（Physically Based Rendering，PBR）素材中，常规 sRGB 编码的 Base Color 需按其编码转换成工作空间。切线空间法线、粗糙度、金属度和遮蔽为数据，通常线性采样。若团队使用 ORM 打包，本课约定 R 读环境遮蔽（Ambient Occlusion，AO），G 读粗糙度，B 读金属度。其他打包方案按实际导出清单映射。用已知色块、单通道显示和可旋转的标准光源核对贴图。错误开启 sRGB 会改变数值贴图的中间值。发现法线凹凸反向时同时检查切线基、三角化和绿通道约定，再决定修复位置。

FBX 导入能传递基础材质与部分贴图。导入后逐项检查 UE 材质引脚、色彩空间、压缩类型、UV 通道和针对骨骼网格的材质用途。`Face` 与 `Body` 的绑定还受区段、LOD 映射及 Blueprint（蓝图）组件覆写影响。同名文件、相同槽数甚至完全相同的材质集合，都可能出现角色脸身材质互换。 [Epic · FBX Material Pipeline](https://dev.epicgames.com/documentation/unreal-engine/fbx-material-pipeline-in-unreal-engine?application_version=5.8) · [Epic · Texture Asset Editor](https://dev.epicgames.com/documentation/unreal-engine/texture-asset-editor-in-unreal-engine?application_version=5.8) · [Epic · Physically Based Materials](https://dev.epicgames.com/documentation/unreal-engine/physically-based-materials-in-unreal-engine?application_version=5.8)

Skeletal Mesh 在参考姿势中显示几何，Skeleton 管理骨骼层级与动画关联。指向同一个 Skeleton 是依赖检查的一项证据。还要验证骨名、父子关系、参考姿态、动画关节旋转、根运动（root motion）、挂点（socket）、蒙皮和 Morph Target 的实际表现。对现成骨架的候选网格，先在隔离导入位置比较层级和资源差异，再决定复用、修正导出或配置重定向。布娃娃、骨骼部位命中与角色移动胶囊要按使用方分别测试。 [Epic · FBX Skeletal Mesh Pipeline](https://dev.epicgames.com/documentation/unreal-engine/fbx-skeletal-mesh-pipeline-in-unreal-engine?application_version=5.8) · [Epic · Skeletons](https://dev.epicgames.com/documentation/unreal-engine/skeletons-in-unreal-engine?application_version=5.8) · [Epic · Physics Asset Editor](https://dev.epicgames.com/documentation/unreal-engine/physics-asset-editor-in-unreal-engine?application_version=5.8)

### 2.3 传统 LOD、碰撞与渲染路径

传统 LOD 的选择和同一个物体在屏幕上的投影有关。一个针孔模型教学近似为 $h_{\mathrm{px}}\simeq f_yH/Z$，其中 $h_{\mathrm{px}}$ 是投影高度（px），$f_y$ 是竖向焦距（px），$H$ 是近似垂直于视线的物体高度（cm），$Z>0$ 是相机空间深度（cm）。物体相对于深度足够小时，深度翻倍会让投影长度约减半。UE 的 Screen Size 是引擎的切级口径，实践中从网格编辑器观察实际切换，并固定镜头、视口与屏幕比例对比。角色还要观察权重、脸部 Morph、发片、材质区段和必要骨骼在切级时的变化。 [Epic · FBX Skeletal Mesh LODs](https://dev.epicgames.com/documentation/unreal-engine/fbx-skeletal-mesh-pipeline-in-unreal-engine?application_version=5.8) · [Epic · Skeletal Mesh Reduction](https://dev.epicgames.com/documentation/unreal-engine/skeletal-mesh-lods-in-unreal-engine?application_version=5.8)

静态网格的简单碰撞（simple collision）可由盒、球、胶囊或凸包表示，复杂碰撞（complex collision）使用三角网格。角色能否通过门洞取决于代理几何、查询通道、请求简单还是复杂形状，以及运行时的碰撞组件设置。一个覆盖整个门框的凸包会填死凹入门洞，可使用多段凸包拟合立柱和横梁。开启 `Use Complex Collision As Simple` 的静态物体可以阻挡其他模拟物体，但该物体自身不能靠这一设置模拟刚体。FBX 管线支持 `UCX_<RenderMeshName>_00` 等命名，具备自定义碰撞的多渲染网格导入时要留意官方记录的首个网格限制。本课实验每个静态文件只约定一个渲染网格。 [Epic · Simple versus Complex Collision](https://dev.epicgames.com/documentation/unreal-engine/simple-versus-complex-collision-in-unreal-engine?application_version=5.8) · [Epic · FBX Static Mesh Pipeline](https://dev.epicgames.com/documentation/unreal-engine/fbx-static-mesh-pipeline-in-unreal-engine?application_version=5.8)

| 条件 | UE 5.8 的处理方式与检查 |
| --- | --- |
| 高密度不透明静态扫描件，用于支持的桌面或主机渲染路径 | Nanite 构建层级簇并按需流送，可优先进行对照测试。查看 Nanite 三角形、过度绘制（overdraw）和流送压力，最终测目标机 |
| 有骨骼动画的角色 | 5.8 文档列有 Nanite Skeletal Mesh，Nanite 路径选择几何簇并仍使用动画 LOD。必需 Morph Target 的区段保留适用方案，5.8 Nanite 概览明确其不支持 Morph 变形 |
| 半透明表面 | 5.8 Nanite 文档列出的材质混合模式是 `Opaque` 与 `Masked`。需透明混合的玻璃可作为独立传统网格，并检查渲染顺序、反射和碰撞 |
| Nanite 平台与光追回退 | 核对渲染路径、硬件、驱动与 Shader Model。5.8 的默认光追可使用 Nanite 的 Fallback Mesh。运行时的非 Nanite 版本、复杂碰撞所使用的形状及反射回退应逐项确认 |
| Lumen 路径与平台 | Lumen 先做屏幕追踪（Screen Traces），再使用距离场的软件光追或受支持的硬件三角形光追。普通 Mobile Renderer 不支持 Lumen，5.8 文档另列 Android Vulkan 桌面渲染器路径 |
| Lumen 潜在坏例 | 软件光追下查薄壁、合并整房、网格距离场分辨率与缩放，Surface Cache 下查覆盖和黑反射，硬件光追下对照遮挡网格和实际反射轮廓 |

Windows 桌面示例固定 Deferred、DirectX 12、Shader Model 6（SM6）和批准设备，Nanite 还须满足官方所列原子操作等要求。Lumen 可独立使用兼容的传统渲染网格。在 UE 5.8，Lumen Lite 的 Medium GI 可使用辐照度场；Medium Reflections 对光滑表面使用屏幕空间反射（Screen Space Reflections，SSR），并结合来自 Lumen GI 的粗糙镜面贡献。项目应保存实际设置与实测结果。 [Epic · Nanite Overview](https://dev.epicgames.com/documentation/unreal-engine/nanite-virtualized-geometry-in-unreal-engine?application_version=5.8) · [Epic · Working with Nanite Content](https://dev.epicgames.com/documentation/unreal-engine/working-with-naniteenabled-content?application_version=5.8) · [Epic · Hardware Specifications](https://dev.epicgames.com/documentation/unreal-engine/hardware-and-software-specifications-for-unreal-engine?application_version=5.8) · [Epic · Lumen Technical Details](https://dev.epicgames.com/documentation/unreal-engine/lumen-technical-details-in-unreal-engine?application_version=5.8) · [Epic · Lumen Performance Guide](https://dev.epicgames.com/documentation/unreal-engine/lumen-performance-guide-for-unreal-engine?application_version=5.8)

### 2.4 手算一次反射如何改变面朝向

在示例源坐标中取三角形 $A=(0,0,0)$、$B=(1,0,0)$、$C=(0,1,0)$ m，按照右手叉积 $(B-A)\times(C-A)$ 取源有向法线 $+Z$。用 2.1 的换基做轴变换并乘以 100，得到 $A'=(0,0,0)$、$B'=(100,0,0)$、$C'=(0,-100,0)$ cm。在固定同一数值叉积约定下，原索引次序算出的法线为 $-Z$，直接换基的源法线却仍为 $+Z$。负行列式反射改变了三点定向；如果目标边界采用相同数值叉积和有向法线规则，应翻转索引次序，而导入器是否已完成处理要按其实际生效行为核查。三角形只比较面方向不区分法线贴图的切线基底和硬边。生产 probe 同时用不对称标记和带 UV 的几何点，读回顶点、索引、法线方向和紫色诊断材质的正反面显示。

### 2.5 传统 LOD 的切换与成本为何要分别测？

对针孔相机的教学模型，若局部长方体近似正对相机、物体各点的深度变化相对于 $z$ 很小，屏幕像素高度 $h_{px}\approx f_{px}H/z$。$f_{px}$ 是像素焦距，$H$ 是物体高度，$z$ 是相机光轴深度，两者统一用 cm。门楼高 400 cm，$f_{px}=1000$ px，放在 20 m 处约占 200 px，放到 40 m 处约占 100 px。真正 UE 传统 LOD 由资产和目标端的屏幕大小、视图与相关设置求值，不能将此公式当作 UE 阈值实现。可用这一估算设计相机停点，再在真实引擎逐个读取当前 LOD。同时保留材质区段、绘制路径、阴影和渲染负载。三角面减少后，若瓶颈来自大量半透明叶片或 GPU 阴影，帧时间未必按比例改善。

## 3. 数据结构

试着给石门画出源文件、导入资源、关卡实例和目标构建的连线。尺寸证据放在读到网格的那一层，过门证据放在真正发生角色移动的一层，再按第三节给两张记录各自编号。

把预期、观察值与运行证据分成可独立寻址的记录。每运行一次就创建运行 ID。重新导入同一个目标能追到当时的源、配置和引擎构建。

| 记录 | 应保存的字段 | 坐标与类型示例 |
| --- | --- | --- |
| 源资产与依赖 | `asset_id`、DCC/导出器版本、源摘要、许可、纹理/动画引用、导出预设摘要 | 源坐标系、长度单位、对象原点、顶点/索引 schema |
| 导入契约 | 引擎补丁号、导入器/Interchange Stack、参数摘要、包路径、资产类、目标配置列表 | 尺寸为局部 `[X,Y,Z]` 的 cm，前向和向上为有符号轴，声明静态和角色的参考状态 |
| 材质与角色观察 | `slot_to_material`、区段到槽、UV 和贴图角色、Skeleton 路径、参考姿态摘要、Morph 集合、Physics Asset | 槽、纹理和骨骼按稳定名字识别。观察按 LOD 记录，避免用 LOD0 结果代表远景 |
| 几何与物理观察 | `triangle_counts`、`render_path`、`classic_fallback_ref`、碰撞代理列表、源名、通道、响应和模拟标志 | 计数为整数，包围盒为同空间 cm，碰撞外形与渲染外形各保存引用 |
| 运行证据 | `build_id`、平台、设备、渲染接口、画质、地图、资产/实例、用例、日志、截图、trace | `pass`、`fail`、`not_run`、`not_applicable`；保留发生时间、帧区间和定位信息 |

入库可用稳定 ID 加文件摘要定义身份，用 UE 对象路径记录产物引用。导入规则改变时固定旧预设进行同源对照，并明确哪些项目设置作为上游依赖。若键只取文件名，同一文件经不同轴设置导入所产生的资产会被错误地视为相同。实验采用缩小版结构，具体字段见[实验说明](../examples/lesson39/README.md)。

### 3.1 给导入结果和目标运行结果各写一个身份

一个工程清单至少保存源文件摘要、导入产物的包路径和身份、实际生效的导入器及版本、源轴单位、目标轴单位、材质和依赖引用身份。运行条目进一步保存 Cook 目标、构建摘要、运行地图、设备规格、RHI、画质设定和实际加载资产身份。假设 `SM_Arch` 的两个平台包都含此名字，但移动包应改用传统 LOD。验证需要具体的资产或包版本与渲染路径观测。两行相同名字或编辑器中的引用字符串，无法建立相同加载身份。

## 4. 算法

回到石门，先把材质和通行拆成两个单变因测试。固定几何与通道，检查粗糙度位于预期数域。然后恢复材质，固定角色胶囊和门实例，查扫掠命中了哪块代理。每步留一份上层与下层的读回，失败时能确定在哪次交接变化。

1. 冻结资产与目标矩阵。按资产功能确定硬门槛。门洞要能穿，向导要保留近景脸部形态，目标设备要能加载。按版本记录预期的渲染、回退、碰撞与动画路径。
2. DCC 检查源文件、参考姿态、材质和纹理依赖。用已知尺寸和前向的校准物试导，记录从源坐标到引擎坐标的变换，避免多次预缩放。
3. 用指定导入器和预设向候选目录批量导入。传统 FBX 管线官方说明使用 FBX 2020.2。Interchange 的选项随格式和 Pipeline Stack 而变。有多个导入器时，应对照相同文件产出的对象、材质、骨架和日志。
4. 抽取候选引擎对象及原生属性。将预期的槽名、Skeleton、Morph 和张数与观察表一一比对。按需求构建传统 LOD、碰撞与 Nanite 数据，检查替代资产引用及材质和平台冲突。候选重导时比较改动并审查下游引用。
5. 用固定地图和动作做编辑器功能冒烟，再按目标设备构建并运行。对同一输入重复走位与镜头，收集几何、材质、碰撞、动作、加载和计时证据。分别报告静态门禁、Cook 和实机状态。
6. 根据首个失败的阶段归因。只重跑修复影响的资产与依赖，再用之前的镜头、动作和目标机配置复测。通过后保存版本和证据。

~~~mermaid
flowchart LR
  S["DCC 文件与依赖"] --> I["固定导入器和预设"]
  I --> E["候选网格、材质、Skeleton 与碰撞"]
  C["版本化资产契约与目标配置"] --> Q["比较预期与导入观察"]
  E --> Q
  Q -->|通过| V["编辑器冒烟测试"]
  V -->|通过| K["Cook 并打包目标平台"]
  K --> R["目标机加载、动作、碰撞与性能"]
  R -->|通过| P["发布候选及证据"]
  Q -->|属性失败| F["记录首个失败阶段"]
  V -->|功能失败| F
  K -->|构建失败| F
  R -->|设备失败| F
  F --> A["修正源、配方或平台配置"]
  A --> I
~~~

使用哈希字典比对一个资产的槽、贴图和骨骼名，平均成本与被检查条目数相近。全量构建更容易受密集几何简化、纹理压缩、Shader 编译和依赖数量影响。引擎自动简化适合大量规则化道具，关键轮廓、薄结构、脸部或复杂材质区段常需 DCC 定制 LOD。碰撞可比较项目约定的原语组合、自动凸分解和手工凸包，并用玩法轨迹验证。不能通过调低三角面数直接推断绘制或物理耗时。 [Epic · FBX Import Options](https://dev.epicgames.com/documentation/unreal-engine/fbx-import-options-reference-in-unreal-engine?application_version=5.8) · [Epic · Interchange Import Reference](https://dev.epicgames.com/documentation/unreal-engine/interchange-import-reference-in-unreal-engine?application_version=5.8)

### 4.1 把导入前后差异做成单变因对照

先为门楼保留一组故意左右不对称的三维定位点，带已知高度与门洞宽度。创建独立临时导入资产，固定导入路径，只改变一个轴或单位字段，再比较原点、尺寸与方向。换同名材质之前先保存材质槽与实际 Section 使用关系，因为两个槽空壳都可能存在但绑定交换。某移动回退引用有文件路径却在手机包空白，沿目标构建依赖检查是否被包含，并从目标运行日志确认选中资源。若规则缺观察，先补实际读取，不能把默认值当作验证。

## 5. 工程实现

看标准库记录时先把它当成输入输出合同的演练。做目标项目复现时，选同一门的源文件、导入网格、指定关卡实例与实际硬件。每过一层记下资产标识及可独立回读的量。

### 5.1 标准库实验

可运行代码为 [import_contract_lab.py](../examples/lesson39/import_contract_lab.py)。它读取五条[合成观察记录](../examples/lesson39/synthetic-imports.json)，判定字段缺失 `missing` 或观测偏离 `mismatch`，逐项保留规则、字段、期望与观测。传统 LOD、UCX 后缀和目标配置许可是教学项目约定，Nanite Morph 与混合模式门禁来自列出的 UE 5.8 范围。输入是 UTF-8 JSON，无需安装 UE 或第三方库。

```bash
python examples/lesson39/import_contract_lab.py --self-test --output examples/lesson39/example-report.json
```

实际本地运行用 Python 3.12.10。报告有 2 个通过、3 个拦截、17 条发现和 7 项自检。报告生成成功时退出码为 0，门禁决策读取每条资产的 `import_contract`。输入字段结构错误或自检失败时返回 2。5 条资产的运行时状态均为 `not_run`。代码检查元数据，无法读取 FBX 几何、验证真实骨架兼容性、执行目标机用例或测量引擎性能。 [实验报告](../examples/lesson39/example-report.json) · [本地执行记录](../archive/lessons/39/execution-verification.json)

### 5.2 有 UE 5.8 时的复现规程

下面是待实践的引擎规程，应保存所用 5.8 补丁号与设备信息。

1. 在有相应目标 SDK 的 5.8 教学项目建测试地图，准备 1 m 标尺、能通过的门洞与具备参考姿势的角色。另备 DCC 中的骨架、动画与脸部形变，确认导出工具参数。保存项目设置、导出预设、使用的导入器、文件摘要和导入日志。
2. 分开导入静态网格与 Skeletal Mesh。记录 AABB（轴对齐包围盒）、枢轴、朝向、材质槽/UV/压缩、骨骼映射、动画和 Morph。用两套灯光和固定相机复核。曲线驱动 Morph 时要额外记录曲线名与实际生效的目标。对每个传统 LOD 强制预览，再让相机缓慢推拉观察默认切换。
3. 在拱门中做站姿胶囊扫掠，边缘枢轴附近做预期阻挡测试，另做与用例一致的射线、碰撞通道与刚体落地。切换显示简单和复杂碰撞。角色测试原地、根运动、转身、深蹲、眨眼和布娃娃，各记动作、帧与镜头。PIE（Play In Editor，在编辑器中运行）可快速定位关卡问题。
4. 除常规场景外准备一份固定镜头回放，覆盖密集实例、快进到新区域、室内出门、快速转头、角色靠近和远离。分别检查 Nanite 可视化、Lumen Surface Cache、软件 Mesh Distance Fields 或硬件光追回退。为路径差异保留相同镜头、曝光与资产实例。
5. 为每目标实际执行 Cook 和打包，将批准的地图和资源部署到目标机。检查依赖加载、角色表情与动画、碰撞配置、远处 LOD、冷启动和流送。在可采样的性能构建中用 Unreal Insights 回看 Game、Render、RHI（Rendering Hardware Interface）线程与 GPU 的时序。记录整个回放的帧时间、运行版本和画质，必要时另用目标发行配置做功能冒烟。 [Epic · Packaging](https://dev.epicgames.com/documentation/unreal-engine/packaging-your-project?application_version=5.8) · [Epic · Unreal Insights](https://dev.epicgames.com/documentation/unreal-engine/unreal-insights-in-unreal-engine?application_version=5.8)

### 5.3 运行一个独立的基准方向验证

保存为临时 Python 3.10+ 文件后运行，标准库即可。下面只确认 2.4 的解析换基和有向面积。前三点构成与主实验不同的独立坐标夹具。

~~~python
source = ((0, 0, 0), (1, 0, 0), (0, 1, 0))
mapped = tuple((100*x, -100*y, 100*z) for x, y, z in source)
a, b, c = mapped
cross_z = (b[0]-a[0])*(c[1]-a[1]) - (b[1]-a[1])*(c[0]-a[0])
print(mapped)
print("twice signed area, cm²", cross_z, -cross_z)
assert mapped[2] == (0, -100, 0) and cross_z == -10000
~~~

预期第三点为 $(0,-100,0)$ cm，顺序翻转前后有向面积的两倍分别为 $-10000$、$10000$ cm²。若怀疑重复米到厘米转换，可用同一三点在实际文件和导入前后测三角边长，若每段多出第二次百倍比例再回看导入器。保留 `--self-test` 的基准报告后，在临时合成夹具中改一项材质映射或移动回退的观察，再以 `--input` 验证出现的是哪条规则。

## 6. 评价指标

一个指标可以提前提供线索，例如导入比例或面数；是否能走过去仍由目标角色扫掠验证。结果写清看的是源文件、资源、关卡实例还是已打包构建。

每个规则报告分母、适用对象和缺测原因。通过率可以分别定义为已执行用例通过数除以已执行用例数、以及已执行用例数除以必测用例数的覆盖率。分母为零时标 `未定义`。例如目标平台各需 8 个用例，只跑了桌面 8 个且全过，桌面通过率为 $8/8$，整体覆盖为 $8/16$，移动端仍待运行。这里的 8 是教学示例。

| 指标 | 定义、单位与方向 | 依赖与局限 |
| --- | --- | --- |
| 尺寸误差 | 同参考状态中第 $i$ 轴绝对差 $e_i=\lvert\hat d_i-d_i\rvert$（cm），越小越好 | $\hat d_i$ 是观察的局部 AABB 边长，$d_i$ 是契约边长，均为 cm。实验示例允许 $e_i\le\max(0.5\text{ cm},0.01d_i)$。批准的尺寸契约不代表有真实物体的几何真值 |
| 导入与加载成功率 | 通过数／已运行数（%），越高越好 | 按资产型、导入器和设备配置分层。缺依赖、拒收和未执行分类记录 |
| 碰撞用例通过率 | 对预期命中、通过、阻挡或模拟行为匹配的用例计比率（%），越高越好 | 依赖固定形状、初始状态、通道、坐标、步长和路径。要在场景中验证凸包形状，计数只能作为线索 |
| LOD 切换轮廓变化 | 同帧姿态、同相机分别强制相邻两级，用二值轮廓 $A,B$ 算 $1-\lvert A\cap B\rvert/\lvert A\cup B\rvert$，越小越好 | 集合元素是像素，比例无量纲，空并集记为未定义。补充相邻级切换录像及动作、表情和材质核对 |
| 帧时间与内存 | 报中位数、P95、P99 帧时间（ms）和峰值内存（MiB），同画质目标下通常越小越好 | 固定设备/驱动、热状态、分辨率、视角、实例数和超采样设置。分开汇报冷启动、首进和热运行。线程可并行，避免直接相加推断帧时间 |

60 FPS 对应单帧约 $1000/60=16.67$ ms。帧预算的负责人应分配角色模拟、渲染、流送等预算并核对关键路径。试验 Nanite 或 Lumen 开关时，固定构建、设备、镜头等其它条件，并比较画面缺陷。缺少真实几何 Ground Truth 时仍可测内部契约一致性、回归轮廓和可玩性，按证据类型得出结论。

### 6.1 把门洞通行和帧耗时写成可重跑合同

教学门楼声明最终门洞允许标准胶囊半径 34 cm、高 180 cm，并在入口到出口方向扫掠指定轨迹。用在用的碰撞通道、地面坡度和碰撞启用状态回读实测。观察来源缺失时，几何尺寸或合成元数据通过也不能代填通过。性能则在同一目标硬件、包版本、固定机位串、场景负载和分辨率下记录预热后的采样。60 Hz 的理论帧时预算约 16.67 ms；若某合成角色单项动画为 2 ms，这个值无法独立决定整帧是否达标。需要在目标包看总帧及 CPU/GPU 关键路径，进一步解释哪段可优化。

## 7. 实际案例

教学假设是一批用于小型遗迹的生成资产，包含石拱门、可移动箱子、带表情与发片的向导。以下两组证据属于不同阶段。

- **合成日志的实跑观察。** `P01` 的桌面 Nanite、移动替代资产与 LOD 声明通过规则检查，目标机验证待运行。`P04` 的三边只有预期的 1%，材质槽互换，并把要模拟的箱子设为 Complex As Simple。`R06` 保留了 `jaw_open` 字段，但打开 Nanite 会与角色确需的 Morph、透明面罩路径冲突，同时移动配置请求了 Lumen。`R08` 则缺少骨架与物理引用的观察，先回查导出/导入记录。 [实际合成实验报告](../examples/lesson39/example-report.json)
- **引擎验收的预设工况。** 桌面拱门保留扫描细节，移动替代网格保住门洞轮廓和双向通过能力。把拱门碰撞分到门柱和横梁，玩家胶囊测试从左右两侧通过且碰到门柱。将要模拟的箱子用简单代理做落地和堆叠。角色主体走传统骨骼渲染并在近景测试逐个 Morph 和组合，透明面罩可用单独网格。在室内外回放中保存 Lumen 与移动替代光照的截图和 trace。用案例触发失败后，锁定相同文件版本、Cook 配方及目标机重复验证。

例如拱门对空射线能命中内侧，玩家却在门口被挡住。先复现 Pawn 胶囊扫掠，核对碰撞通道和请求形状，检查代理是否封死门洞；记录改动前后的命中 ID、位置、法向和设备录像。若仅打包版不一致，再核对运行中加载的资产路径、回退分支和 Cook 清单。两步分别追到玩法接触与资源构建。

### 7.1 对照路线：静态门楼与近景角色

门楼分桌面和移动方案，运行验证关注相机切换、实际碰撞和回退路径。近景角色优先核对左眨眼和张口、布料次级骨、循环接缝和资产 LOD，之后看它们在正式动画蓝图里是否被正确消费。若只有移动角色的嘴不动，先对比两端实际枚举的 Morph 目标、网格身份和 LOD，再看绑定权重或当下动画曲线。桌面和移动做两个独立判定。目标端测试补齐之前保留相应环境的待测状态。

## 8. 面试追问

1. **静态网格、Skeleton、Skeletal Mesh、Physics Asset 如何分工？** 先按资源说明几何、骨骼与动画管理、蒙皮和物理体/关节，然后用会开合的门与能布娃娃的角色举例。追问角色 capsule 走路正常但打中手臂没有反馈时，查哪个组件与通道？
2. **从右手米制到左手厘米制，怎样验证导入没有重复缩放？** 写出 $s\mathbf R\mathbf p+\mathbf t$，记录哪一阶段应用了变化。比较一米标尺、非对称校准物的前向/绕序、骨架参考姿势及动画路径。追问 Actor Scale 调为 100 能恢复轮廓，为什么仍需检查物理、挂点和距离场？
3. **脸在 LOD1 成了身体材质，如何定位？** 比较槽名与区段绑定、组件覆写、重导历史和 LOD 材质重映射。用材质纯色快照定位错绑，再回到真实贴图验证。追问为什么统计材质槽数量会漏掉该问题？
4. **桌面 Nanite 角色说话嘴不动、Windows 地面反射轮廓也有偏差，怎么切分？** 对嘴先查 UE 5.8 Nanite Morph 支持边界以及同角色传统路径的曲线；对反射检查实际 Lumen 模式，分别观察屏幕追踪、Surface Cache 与光追中所用 Nanite 回退。追问普通 Mobile Renderer 为什么要独立选择光照方案？
5. **如果编辑器通过、目标机有间歇白材质和卡顿，如何提供证据？** 固定目标构建和 Device Profile，保存首次加载和热运行轨迹、资产路径、引用、日志与计时，分别验证材质编译/引用及帧关键路径。追问为什么 60 FPS 的平均值可能掩盖转镜后的掉帧？

6. **编辑器看起来正常，打包缺一张关键贴图，先查哪一步？** 检查目标 Cook 的依赖和包引用，区分导入构建时纹理存在、目标包包含和运行时实际加载。使用相同资产身份检索，附上真实包、路径和加载失败信息。追问用硬引用能否解决一切，需要结合资源加载策略、安装包大小、兼容与循环依赖验证。
7. **同一尺寸的门洞，船桨状角色过不去，怎么解释？** 视觉网格尺寸证明的是轮廓，实际通行会受导航代理、角色碰撞形状、物理响应和局部轨迹影响。用指定胶囊和步骤复现，分开看导航可达与实际扫掠，再核对障碍代理是否占入门洞。

## 9. 小测

### 9.1 客观题

每题 2 分，共 20 分。第 9 题多选，其余为单选。

1. 米制 FBX 中 1.8 m 角色在 UE 参考姿态的相同高度应约为多少？ A｜1.8 cm　B｜18 cm　C｜180 cm。
2. 槽数量和材质集合都没变，脸和身体看起来互换，先比较什么？ A｜槽名到材质与 LOD 区段映射　B｜整体三角面之和　C｜项目的音频包。
3. ORM 贴图按教学合同输出，应该如何导入？ A｜作为 sRGB 颜色纹理　B｜按线性数据采样并逐通道验证　C｜作为切线空间法线贴图。
4. 用一块尽量贴近凹形门框的凸包，胶囊却过不去。哪项修改最针对原因？ A｜提高 Base Color 的分辨率　B｜分开拟合门柱和横梁，再做胶囊扫掠　C｜提高 Nanite 簇数。
5. 需要模拟会翻滚的箱子，哪个方案适用？ A｜采用合理的简单形状和刚体配置　B｜只设 Use Complex As Simple　C｜只绑定 Skeleton。
6. 工作站上的 UE 5.8 角色必须保留 Morph Target，模型主体优先走哪条路线做对照？ A｜Nanite 并忽略表情　B｜传统 Skeletal Mesh 渲染并播放实际 Morph　C｜只改 Physics Asset。
7. 普通 Android Mobile Renderer 上的 Lumen 判断是什么？ A｜打开资产的 Nanite 项即可使用　B｜按无 Lumen 的目标配置准备并实测光照路径　C｜启用 GI 后必定使用桌面路径。
8. 游戏中相机-物体深度加倍，其他条件相同且针孔近似成立，投影高度约怎样变化？ A｜减半　B｜翻倍　C｜保持不变。
9. 哪些信息应该和目标机性能报告一起保存？ A｜Build ID、设备和渲染路径　B｜回放与分辨率　C｜关键路径与帧时间分位数　D｜只留角色近照。
10. 五个合成资产的导入契约校验跑通了。当前能确认哪件事？ A｜任意设备都能加载全部资产　B｜满足真实性验收　C｜合成字段与规则得到了验证报告。

| 题 | 答案 | 解释与补课 |
| --- | --- | --- |
| 1 | C | 米到厘米乘 100。复习 §2.1 的预处理与导入变换 |
| 2 | A | 同一套材质资源可被绑到错误区段。复习 §2.2 |
| 3 | B | 打包的标量通道按约定读取，sRGB 非线性改变中间值。复习 §2.2 |
| 4 | B | 凸包会填满凹入空间。复习 §2.3 的碰撞代理 |
| 5 | A | Complex As Simple 对采用该设置的物体本身有限制。复习 §2.3 |
| 6 | B | 5.8 所列 Nanite 功能边界与该形变需求冲突。复习 §2.3 |
| 7 | B | 普通移动渲染器和 Android Vulkan 桌面路径各有支持条件。复习 §2.3 |
| 8 | A | 固定 $f_y$、$H$ 时，近似投影高度与 $Z$ 成反比。复习 §2.3 |
| 9 | A、B、C | 设备、负载和计时协议构成可复测证据。复习 §5.2 和 §6 |
| 10 | C | 报告的真实运行次数为 0。复习 §5.1 和 §6 的覆盖率 |

### 9.2 开放题与评分

**题 1｜同批重导后，拱门尺寸缩小百倍，角色却正常。** 写出从源到运行时的诊断顺序和复测方式。满分 10，校准物/参考坐标（2），从元数据、导出器和导入预设找尺度差（2），比较静态与骨骼导入栈（2），核对碰撞、贴图/网格或光照派生数据（2），固定版本的重导与目标机回归（2）。补课读 §2.1、§3、§5.2。

**题 2｜在 Windows 高配和普通 Android 移动渲染器发布可说话角色与遗迹。** 写出资产、材质、LOD、碰撞和照明决策。满分 10，按版本和平台定义 Nanite/Lumen 条件（2），脸部 Morph 与半透明处理（2），传统 LOD 和回退引用（2），拱门碰撞和实机玩法用例（2），同镜头比对画质、性能、加载（2）。补课读 §2.3、§5、§7。

**题 3｜编辑器通过，客户端从冷启动进入关卡时门洞不可达，平均 FPS 合格。** 设计能定位问题的验收报告。满分 10，固定目标构建/地图/设备（2），用匹配的胶囊轨迹和碰撞通道复验（2），检查动态引用、回退和 Cook（2），报告覆盖率、帧 P95/P99 和 trace（2），把发现定位到可回放的镜头、日志、版本与责任环节（2）。补课读 §4、§5.2、§6。

本讲学习者小测及引擎实践待提交。第 40 讲在可用资产和批准的目标配置上继续程序化内容生成（Procedural Content Generation，PCG）。

### 9.3 故障诊断自查

尺度和左右异常时先运行三点例，按源厘米比例与轴分别验算。碰撞题出错时，把渲染网格、碰撞几何和通道响应分别列清楚，再补一次体型扫掠路线。LOD、Nanite、Lumen 或打包题出错时，回到本讲 2.3 与 5.2，先写目标平台与实际渲染路径，再测相同地图和两套构建。

### 检查点 · 先定位要在哪一层读回

1. DCC 中拱门开口宽 2.2 m，导入的 UE 静态网格编辑器读回宽 220 cm，关卡人物却过不去。单位换算通过。应该保存怎样的另一个观测？
2. 一张 ORM 测试图四角的绿色只有 0 或 255。把它按 sRGB 解码，为什么检查仍可能通过？改哪类数据更容易暴露错误？

**解 1。** 保存目标角色胶囊体的半径、高度及通道、指定关卡实例的碰撞几何与缩放、穿门实际扫掠的命中位置和对象。简单碰撞可能把整个可见开口封住，其他组件也可能占用通路；220 cm 的渲染网格证据不能替代扫掠结果。

**解 2。** 归一化两极为 0 和 1，sRGB 的这个变换也把两端映到 0 和 1。使用 $128/255$ 等中间值，以实际材质槽与通道读回，记录在固定资产与平台版本的证据里。
