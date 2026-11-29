# Project State — 3D AI Data Academy

Last updated: 2026-11-29 (Asia/Shanghai)

## Current unit and learner state

- Active unit: Course 3, Lesson 24 — Synthetic Data & Data Augmentation.
- Teaching status: taught in the current delivery; individual assessment not verified.
- Lesson 23 Hard Sample Mining was delivered in the preceding chat, but its lesson file is absent from the main branch inspected on 2026-11-29. Treat the topic as taught in chat and the repository archive as pending; do not claim it was published or silently omit it.
- Next planned unit: Lesson 25 — 3D Data Pipeline & Automated QA, when requested.
- No learner quiz answers or practice results have been verified. Do not infer mastery from teaching progress, code executed by an agent, or file presence.

## Repository

- Repository: https://github.com/lucinwen/3d ; default branch: main.
- Lesson 19 content commit: 0346bb3695a727c86b59ebfb02c7f80c28d1c967; verification metadata commit: 64fcf00c2628a4249d9da5046a774366e6f2c9db.
- Lesson 21 recorded content commit: bce314ccc4a11a5da6211613b94f617e09f3d4a1; verification metadata commit: 520f6f3ba37130e2e7a0dc5ca90e8ac9886bcb2c. These identify the prior delivery; Lesson 22 does not claim a new comprehensive verification of Lesson 21.
- Lessons 13 and 17 teaching files remain missing. Original transcripts/images for Lessons 1–18 remain incompletely recovered.
- Course 3 sequence: 17 acquisition/construction, 18 cleaning/deduplication, 19 semantic/part annotation, 20 quality scoring, 21 versioning/lineage, 22 training dataset construction, 23 hard sample mining, 24 synthetic data/augmentation, 25 integrated data pipeline.
- Format/coordinate/units/texture metadata standardization remains a coverage gap to check.

## Lesson 20 artifacts

- lessons/lesson-20-data-quality-scoring.md: complete nine-section lesson.
- examples/lesson20/quality_scoring_lab.py: runnable synthetic Python example, standard library only.
- examples/lesson20/README.md and example-report.json: instructions and retained report; execution provenance is not reverified in this update.
- archive/lessons/20/: retained authored source, request copy, flowchart source and provenance manifests.
- Guardrails: hard gates cannot be offset by soft scores; missing evidence is not zero or full score; raw weighted score is not calibrated probability; task profiles differ; calibration needs independent reference labels; protect long-tail diversity.
- Synthetic examples do not establish real-world quality or learner mastery.

**Verification scope note (retained from Lesson 21; still applies to Lesson 22):** 第 21 讲更新时未复核第 20 讲实验报告的执行来源与聊天逐字一致性，本次第 22 讲也不新增这项证明。沿用文件存在不构成验证；保留第 20 讲原文，不据此宣称补档完成。

## Lesson 21 artifacts and teaching boundaries

- lessons/lesson-21-data-versioning-and-lineage.md: nine-part teaching source on data versioning and lineage.
- examples/lesson21/versioning_lineage_lab.py, README.md and example-report.json: synthetic versioning lab, commands, report and explicit limitations. Actual execution evidence must be read from the report and accompanying instructions.
- archive/lessons/21/: prepared teaching transcript, source/asset manifests, request, citation map and diagram source. The source is authored-current-turn; an independently exported chat transcript is a separate claim.
- Publication verification: use archive/lessons/21/delivery-verification.json when present. Its commit, path and hash comparisons define the verified scope; this state file alone does not prove remote readback success.
- Distinguish logical asset/family identity, byte-level artifact digest, recipe identity, execution identity and dataset release identity.
- Bind point/face labels to the exact geometry representation and ontology. Equal element counts do not establish correspondence after reordering or retopology.
- Freeze data, labels, ontology, quality policy and split membership for a release; preserve dependencies and explicit transformation parameters.
- Trace upstream causes and downstream impact through a versioned dependency graph. Validate a candidate before changing a published pointer; rollback does not itself revoke data or erase downstream model influence.
- A deterministic content record is not a guarantee of identical training results across hardware, software or stochastic execution. State the level of reproducibility actually checked.

## Lesson 22 artifacts and teaching boundaries

- lessons/lesson-22-training-dataset-construction.md: nine-part teaching source on training dataset construction.
- examples/lesson22/dataset_construction_lab.py, README.md and example-report.json: synthetic construction/splitting lab, commands, full report and explicit limitations. Read the actual report and execution-verification.json before claiming execution results.
- archive/lessons/22/: complete prepared teaching source, exact request, citation map, diagram source, source/asset manifests and execution/publication evidence. Authored-current-turn is not an independently exported historical chat transcript.
- Publication verification: archive/lessons/22/delivery-verification.json, once generated by the integrator, defines the actual verified commit, paths and comparisons. This state file does not pre-approve publication success.
- Define the target population, task, allowed information and generalization claim before choosing ratios. Evaluation of new object families differs from novel-view evaluation within an observed scene.
- Separate rows, assets, known identity/family groups and independent evaluation units. Multiple views, LODs, scans or derivatives do not automatically provide independent samples.
- Respect group constraints before optimizing class proportions; record rare-class infeasibility instead of splitting related samples to satisfy a ratio. Time- and domain-based holdouts answer different questions from random grouped splits.
- Freeze actual memberships before fitting population-level preprocessing, resampling or augmentation. Fit learned preprocessing on training data only; training augmentations inherit their permitted parent lineage.
- Use validation for selection and development. Probability calibration or threshold selection needs an explicitly separated development design, such as a calibration subset or cross-fitting; the held-out test must not become the tuning loop.
- Audit row/group counts, per-class and source support, split intersections, distribution shifts and selection effects. Report micro/macro or deployment-weighted results according to the stated estimand, with grouping-aware uncertainty when appropriate.
- Zero conflicts in known identities does not prove absence of unknown near duplicates or other leakage. Deterministic manifests and synthetic checks establish engineering properties, not real 3D model performance or learner mastery.

## Lesson 24 artifacts and teaching boundaries

- lessons/lesson-24-synthetic-data-and-augmentation.md: nine-section teaching source, equations, schemas, process, metrics, practical case, interview Q&A and quiz.
- examples/lesson24/synthetic_data_augmentation_lab.py, README.md and example-report.json: Python standard-library geometry/label invariant experiment. It is a tiny synthetic fixture, not a production mesh library or model benchmark.
- archive/lessons/24/: current-turn authored source, user request, source/asset manifests, citation map, Mermaid diagram, progress notes and execution evidence. No external/generated image binaries were used.
- Coordinate convention in the lab: right-handed Z-up, metres, column-vector affine transform. Reflection remaps left/right labels and reverses triangle winding. Point dropout discards mesh faces and explicitly changes representation to point cloud.
- Actual local run: Python 3.13.5; seven assertions passed; stdout matched the saved JSON report. This verifies the small fixture only, not real 3D geometry quality, rendering, training or sim-to-real transfer.
- Synthetic generation and augmentation are distinct. Derived samples preserve parent family/split; task label invariance must be specified before selecting transforms. Domain randomization must be constrained by the target distribution.
- Lesson source is authored-current-turn, not an independently exported chat UI transcript. Learner quiz/practice is not assessed.

## Lesson 23 archive gap

- The preceding conversation contains a delivered Lesson 23 Hard Sample Mining teaching response. The main branch inspected on 2026-11-29 has no lessons/lesson-23-hard-sample-mining.md or examples/lesson23 directory.
- Do not claim Lesson 23 was published. Preserve the chat-delivered topic in the roadmap and handoff as taught-in-chat / archive-pending. Reconstruct or export its complete source from the original conversation before creating an archive; label provenance honestly.

## Next actions

1. If the learner submits Lesson 20–24 answers or code, assess the exact submission and update learning state from evidence.
2. If requested, continue to Lesson 25 — 3D Data Pipeline & Automated QA.
3. Backfill Lesson 23 archive from the preceding chat response; do not invent missing source details.
4. Recover missing Lesson 13 and Lesson 17 sources from original messages/exports.
5. Continue original-text and original-image recovery for Lessons 1–18.
6. Keep lesson source, code, report, diagram source, provenance and handoff together for every new lesson.
