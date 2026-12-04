# Agent Handoff Protocol

The reader connects all 51 lessons to a foundation entry, worked example and answered checkpoints. Keep the first 25 guides external to historical replies and maintain byte-identical transcript copies for lessons 26–51. The continuation's nine chapters per lesson were rewritten from the opening through the worked answers. Use a plausible job decision, observable evidence, and feedback that explains mistakes. Work through a small example before deriving the general result, then return to actual lab output and a transfer exercise. The prior manuscripts are available at revision `4a1e932` for technical coverage checks.

## Purpose
Enable another AI agent to continue the academy using repository evidence, not assumptions from prior chat.

## Start-of-task checklist
1. Read AGENTS.md and mandatory onboarding files in order.
2. Read docs/03-project-state.md, the relevant lesson and source manifest.
3. Inspect the live remote branch/tree and recent commits.
4. Read archive/README.md before historical transcript/image recovery.
5. Identify the learner's current request and assessment state.

## Current handoff snapshot

- Date: 2026-11-29 (Asia/Shanghai).
- Repository: lucinwen/3d, default branch main.
- Active unit: Course 3, Lesson 25 — 3D Data Pipeline & Automated QA.
- Lesson 25 is a complete nine-section authored-current-turn teaching source with a small standard-library pipeline lab.
- Learner state: taught, not individually assessed.
- Lesson 23 Hard Sample Mining was delivered in chat but remains archive-pending on GitHub.
- Next teaching unit: Course 4, Lesson 26 — Benchmark Design. Its authored source and lab are available.
- Lessons 26–51 have authored sources, companion labs, answers, and evidence. These files are ready to teach in roadmap order. Learner progress remains at Lesson 25 until subsequent delivery is recorded.
- Format: Concept → Principle → Data Structures → Algorithms → Engineering → Metrics → Case Study → Interview Follow-ups → Quiz.

## Lesson 25 guardrails

1. Distinguish Pipeline, Workflow, DAG and Orchestration.
2. Separate execution success, validation success and task suitability.
3. Idempotency identity must include exact inputs, config and code version; run_id records an execution event.
4. Classify errors before retrying. Deterministic input failures, authorization uncertainty and semantic ambiguity are not solved by blind retries.
5. Canonicalization must declare handedness, axes, units, transforms and attribute conventions. The toy lab's Y-up mapping is not universal.
6. QA rules are task-specific; open boundaries or multiple components are not automatically defects.
7. Preserve stage input/output refs, code/tool/config versions, logs, metrics, status and human decisions.
8. Validate release dependency closure and members before changing the current pointer. Failed candidates must not replace the prior valid release.
9. A local atomic file replacement is not a distributed concurrency protocol. Production multi-writer publication requires transactions or compare-and-set.
10. The Lesson 25 lab is a synthetic toy fixture, not a real format parser, production QA, distributed orchestrator or model benchmark.
11. Retain complete authored source and provenance. Authored-current-turn is not a historical chat export.
12. Learner mastery remains unassessed until learner-submitted quiz/practice evidence is reviewed.

## Lesson 23 archive gap

Lesson 23 Hard Sample Mining was delivered in chat, but no lesson source or examples directory was present on the inspected main branch. Backfill only from the complete original chat response or user export and label provenance accurately.

## Historical archive status

The private reader and the standalone offline archive contain the recovered web replies for lessons 1–25. Lesson 24 starts at §2.9 in the available snapshot. The standalone archive lists unavailable media and differences between the snapshots. The public repository stores its own teaching material and the reader import code.

## Continue

Teach exactly one requested unit. For Course 4, next is Lesson 26 — Benchmark Design. Read the roadmap and relevant source before proceeding. Mark taught after delivery; mark practiced/assessed/mastered only when learner evidence supports it. Read committed files back from GitHub before claiming publication success.

Core paths for the continuation are [the lesson index](../lessons/README.md), per-lesson lab instructions in examples, evidence in [archive](../archive/lessons/), and [the course reader](../site/README.md). To reproduce lesson checks, run python scripts/verify_curriculum.py --rerun from the repository root. For the scope of each reported measurement, inspect that lab’s evidence and limitations.


## Lesson 25 publication evidence

- Lesson content and supporting files were committed at 32ede3f576990ce9c05239ba7b6d04f0fd677b34.
- Readback evidence: archive/lessons/25/delivery-verification.json. Inspect the exact paths and blob SHAs there.
- Lab scope: synthetic toy records only; no production 3D parsing, full geometry QA, distributed orchestration or model training.

## 继续维护工程补课

[专题构建与验收](../site/supplements/README.md) 独立于原课程构建。修改源稿后重建补课页，重跑链接检查，不覆盖历史课文。以 `catalog.json` 管理稳定编号及入口；用 `progress.md` 记录待核验项。不要把教学设例或历史公开归档升级为本次实测。

## 导航层

学习导航独立从原课程大纲和补课清单生成。改路线、检索词或页面前先阅读 [学习导航维护说明](../site/library/README.md)。阅读状态在浏览器本地，不回写课程评估。

## 扩展论文调研

在 `site/papers/` 改 Markdown，依次运行 `node site/supplements/build.mjs`、`node site/supplements/connect.mjs`、`node site/library/build.mjs`、`node site/papers/build.mjs`、`python site/supplements/verify.py` 和 `python site/papers/checks.py`。原文图表只引用与解释，新增资料先核版本和协议。对外仓库只存抽象的生产任务与公开来源，不存个人材料。相关课程位置不变。
