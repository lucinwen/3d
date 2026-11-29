# 3D AI Data Learning System

面向腾讯混元 3D / AI Data 技术面试与长期能力建设的系统课程。

本仓库包含六门课程、51 个知识单元的总规划，统一教学规范，逐讲教学文档、工程练习与面试验收，以及供其他 AI 协作者接续维护的项目状态和交接记录。

51 讲均设有入门导览、逐步算例和带解答的检查点。第 26–51 讲的九章均已重新编写。每讲从一项具体工作和一个待判断的问题出发，先观察和跟算，再定义术语、推出公式、运行实验，并用迁移题检验能否独立解决变式。课程站另有一份数学与工程基础手册，方便按需复习。

最近完成授课的是 **课程 3 · 第 25 讲 3D Data Pipeline & Automated QA**。第 26–51 讲的讲义、实验、答案及来源证据已准备，可从第 26 讲按顺序学习。测验与实践验收待学习者提交。独立的网页原文阅读版提供第 1–25 讲可取得的原回复，第 24 讲的网页快照从 2.9 节开始。

## AI 3D 生成与评测知识地图

[![AI 3D 生成与评测岗位知识地图。上半部分展示从输入条件到 3D 资产的生成流程和三种模型路线。下半部分展示评测基准、质量检查、生产验收和回归测试，并对应六门课程。](site/src/visual/ai-3d-evaluation-knowledge-map.png)](site/src/visual/ai-3d-evaluation-knowledge-map.png)

- **生成主线（第 8–16 讲）** 从文本或图像条件出发，理解如何生成或重建三维表示，以及怎样把结果加工成可交付资产。[从第 8 讲开始](lessons/lesson-08-text-to-3d.md)
- **评测主线（第 26–33 讲）** 从任务和测试集出发，按协议检验几何、外观、条件符合性和生产可用性，用失败样本指导改进与复测。[从第 26 讲开始](lessons/lesson-26-benchmark-design.md)

四类支撑能力对应图形学与资产、数据工程、游戏生产、Agent 工程四门课。[查看完整课程大纲](docs/00-curriculum-roadmap.md)

图中三种生成路线的实例来自 [DreamFusion](https://dreamfusion3d.github.io/)、[InstantMesh](https://arxiv.org/abs/2404.07191) 和 [混元 3D 2.0](https://arxiv.org/abs/2501.12202)。

## 导航

- [AGENTS.md](AGENTS.md)
- [六课程总规划](docs/00-curriculum-roadmap.md)
- [教学与验收规范](docs/01-teaching-standard.md)
- [课程教学索引](lessons/README.md)
- [课程阅读页构建与核验](site/README.md)
- [第 26–51 讲复跑核验](archive/verification/lessons-26-51.json)
- [第 26–51 讲逐章与归档核验](archive/verification/continuation-rewrite.json)
- [第二十讲](lessons/lesson-20-data-quality-scoring.md)
- [第二十讲工程实验](examples/lesson20/README.md)
- [第二十一讲：数据版本与血缘](lessons/lesson-21-data-versioning-and-lineage.md)
- [第二十一讲工程实验](examples/lesson21/README.md)
- [第二十二讲：训练数据集构建](lessons/lesson-22-training-dataset-construction.md)
- [第二十二讲工程实验](examples/lesson22/README.md)
- [第二十四讲：合成数据与数据增强](lessons/lesson-24-synthetic-data-and-augmentation.md)
- [第二十五讲：3D Data Pipeline & Automated QA](lessons/lesson-25-3d-data-pipeline-automated-qa.md)
- [第二十五讲工程实验](examples/lesson25/README.md)
- [第二十四讲工程实验](examples/lesson24/README.md)
- [项目状态](docs/03-project-state.md)
- [Agent 交接协议](docs/04-agent-handoff.md)
- [历史原文与图片归档规范](archive/README.md)

每讲统一采用：概念 → 原理 → 数据结构 → 算法 → 工程实现 → 评价指标 → 实际案例 → 面试追问 → 小测。课程按知识单元逐讲学习，不跳课、不合并。继续授课不自动改变掌握状态。

第 1–25 讲的网页原文、历史图片和缺失清单随独立对话归档及私有阅读版提供。此仓库的讲义和实验属于课程工程资料。

第 21 讲保留新编完整教学源、代码、实验报告、图示源和来源清单。发布核验范围以 [第 21 讲回读记录](archive/lessons/21/delivery-verification.json) 为准；新编源文件不等于独立核验的聊天导出。关于第 20 讲实验报告和逐字归档的待核验范围，见[项目状态](docs/03-project-state.md)。

第 22 讲围绕任务与目标分布、训练/验证/测试角色、分组和分层划分、时间与域外评估、训练集内拟合与增强、分布审计和泄漏检查展开。完整教学源、问答与小测、图示源及合成实验分别保留；实际执行和远程发布的核验范围以[第 22 讲来源清单](archive/lessons/22/source-manifest.json)及[回读记录](archive/lessons/22/delivery-verification.json)为准。文件存在、自动检查通过或维护者运行实验，都不代表学习者已掌握，也不保证没有未知数据泄漏。

第 23 讲 Hard Sample Mining 的网页原回复在私有阅读版中可读，旧版快照末尾的三个建议追问也随原文下载保留。

第 24 讲区分数据增强与合成数据生成，覆盖几何/语义/多模态标签同步、Sim-to-Real、质量验收和合成数据评估。实验仅验证小型合成点/面数据的变换不变量，不代表真实模型训练或生产泛化结果。详见 [第 24 讲来源清单](archive/lessons/24/source-manifest.json) 与执行报告。
