# Project State — 3D AI Data Academy

Last updated: 2026-11-29 (Asia/Shanghai)

## Current unit and learner state

- Active unit: Course 3, Lesson 25 — 3D Data Pipeline & Automated QA.
- Teaching status: taught in this delivery; individual assessment not verified.
- The private reader imports the source-checked web replies for lessons 1–25, including lessons 13, 17, and 23. The Lesson 24 snapshot begins at §2.9. The standalone archive records missing media.
- Lessons 1–25 have additive foundation guides in `lessons/foundations`. Lessons 26–51 have new manuscripts across all 234 chapters. An observable decision opens each lesson, with a worked example before the formal derivation, diagnostic branches, replayable experiments and transfer questions with worked answers. The prior manuscripts remain in Git revision `4a1e932`. The reader handbook covers units, vectors, matrices, rates, pixels and evidence.
- No learner quiz answers or practice results have been verified. Repository presence and maintainer-run code do not imply learner mastery.

## Repository

- Repository: https://github.com/lucinwen/3d ; default branch: main.
- Course 3 sequence: 17 acquisition, 18 cleaning/deduplication, 19 semantic annotation, 20 quality scoring, 21 versioning/lineage, 22 dataset construction, 23 hard sample mining, 24 synthetic data/augmentation, 25 integrated pipeline.
- Lesson 25 artifacts: lessons/lesson-25-3d-data-pipeline-automated-qa.md; examples/lesson25/pipeline_lab.py, README.md and example-report.json; archive/lessons/25/ source, diagram, execution and provenance records.
- Lesson 25 source status is authored-current-turn, not an independently exported historical chat transcript.

## Lesson 25 technical boundaries

- The pipeline is presented as eight stages: ingestion, parsing, canonicalization, validation/cleaning, annotation/enrichment, scoring/routing, dataset assembly/versioning, release/monitoring.
- Execution success, validation success and task suitability are separate states.
- Idempotency keys bind stage, exact input references, config and code version; run IDs remain execution-event identities.
- Retry policy depends on error classification. Deterministic data errors, authorization failures and semantic ambiguity should not be blindly retried.
- Canonicalization must explicitly state coordinate handedness, up/forward axes, units, transforms and attribute conventions. The lab's Y-up mapping is a teaching fixture convention, not a universal format rule.
- QA is layered and task-specific. Open boundaries or multiple components are not automatically defects.
- Publication occurs only after candidate validation; failed candidates must not replace a previously valid release. Distributed concurrency needs transactional or compare-and-set controls beyond the local lab.
- The lab ran with Python 3.13.5 and nine checks passed. It uses three synthetic toy records; it is not an OBJ/FBX/GLB/USD parser, production geometry/UV/material validator, distributed scheduler, durable store or model benchmark.
- Learner quiz/practice status remains not assessed.

## Lesson 23 archive gap

The chat delivered Lesson 23 Hard Sample Mining, but its matching lesson source and examples were absent from the inspected main branch. Recover the complete prior response or user export before archiving; label provenance honestly. Do not invent missing source content or claim publication.

## Next actions

1. If the learner submits Lesson 20–25 answers or code, assess the exact submission and update learner state only from evidence.
2. Continue with the prepared Course 4, Lesson 26 — Benchmark Design, when requested.
3. Recover the opening of Lesson 24 when an original source becomes available.
4. Recover the unresolved historical image placements when their source files become available.
5. Keep each new lesson's complete authored source, code, report, diagram, source manifest, execution evidence and remote readback record together.


## Lesson 25 publication evidence

- Content commit: 32ede3f576990ce9c05239ba7b6d04f0fd677b34.
- Fifteen lesson, experiment, archive, index and handoff files were read back from that commit; exact path/blob SHA/character counts are recorded in archive/lessons/25/delivery-verification.json.
- The synthetic standard-library lab was run locally with Python 3.13.5; nine assertions passed. It is not a production parser or model benchmark.

## Prepared continuation

- Course 4, Lessons 26–33 have authored teaching sources, engineering labs and source/execution records. Consult the [lesson index](../lessons/README.md).
- Course 5, Lessons 34–42 cover character rigging, downstream asset processing, procedural scenes and TA acceptance.
- Course 6, Lessons 43–51 cover tool contracts, MCP, agent architecture, durable state, planning, automated acceptance, recovery, human oversight and the end-to-end capstone.
- Each continuation is a separate knowledge unit. The repository includes these materials for future sequential study. Individual coursework remains unassessed.
- Review experiment scope per lesson. The labs use synthetic fixtures to demonstrate engineering and evaluation protocols.
- The [continuation verification](../archive/verification/lessons-26-51.json) records CLI replays and retained report comparisons. The [chapter verification](../archive/verification/continuation-rewrite.json) records newly authored prose, worked case order and byte-identical manuscript copies. The [reader](../site/README.md) generates its ordered catalog from the roadmap.

## 工作台增量：13 篇补课讲义

独立补课分支从 `codex/learning-workbench` 起步。正文见 `site/supplements/topics/`，静态输出见 `website/supplements/`；依旧保留 51 讲原课序及未评估状态。验收和证据边界见 [补课交接](../site/supplements/README.md)。

## 工作台增量：论文与生产调研

研究区独立于 51 讲和 13 篇工程补课。包括通用读法、四篇深读（五篇原文）、15 项生产问题矩阵和一页调研卡。公式数值为教学例，论文表格数值来自公开原文；没有声称实验室模型或引擎复现。未改变课次或掌握状态。
