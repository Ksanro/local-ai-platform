# Retired Code: the July 2026 agent framework

On 2026-12-06 the dormant "build our own coding agent" code was removed in one
commit:

**Retirement commit: `RETIREMENT_COMMIT`.** The last commit that still has
all of it is its parent, **`542efa6`**: everything removed is intact there.

## How to see or restore the old code

```bash
git show 542efa6:packages/controller/controller.py   # read one file as it was
git checkout 542efa6 -- packages/autonomous          # restore one package into the tree
git revert RETIREMENT_COMMIT                          # undo the whole retirement
git log --diff-filter=D --name-only -1 RETIREMENT_COMMIT   # list every removed file
```

## Why it was removed

The project began on 2026-07-11. Between 2026-07-17 and 2026-07-21 a set of
"v1" frameworks was scaffolded for an in-house coding agent: a controller entry
point, an autonomous loop, a DAG workflow, task and execution planner, patch
generation and code modification, self-verification and evaluation. Most of it
was deterministic: no model drove it.

The project then pivoted to the gateway: let existing agents (Cline, Claude
Code, Qwen Code) do the agent work, and make them better with ranked repository
context. None of the framework was ever wired into the live gateway, almost none
of it was touched after July, and it held every one of the 43 failing tests of
the old full-suite baseline. The pieces with lasting value had already been
extracted into live slices and are kept (below).

## What was removed

| Area | Removed |
|---|---|
| Whole packages | `advisors`, `architecture`, `autonomous`, `benchmark`, `bootstrap`, `capabilities`, `controller`, `core`, `execution`, `modification`, `patches`, `platform`, `session`, `tasks`, `telemetry`, `verification`, `workflows` |
| `packages.repository` | `dependencies`, `diagnostics`, `impact` (used only by the packages above) |
| `packages.pipeline.stages` | `workflow_stage`, `execution_stage`, `verification_stage`, `evaluation_stage` (never registered) |
| `packages.evaluation` | `evaluator`, `metrics`, `models`, `registry`, `scoring` (the workflow evaluator) |
| `packages.observability` | `collector`, `events`, `metrics`, `models`, `registry`, `tracing` (the telemetry framework) |
| `packages.context` | `context_merger`, `package` (no consumer, no tests) |
| Tests | the matching test directories and files, plus `tests/integration/test_benchmark.py` and `test_engineering_flow.py` |
| Docs | the 26 docs that described only this code (controller, autonomous engineering, workflows, capabilities, ...), `docs/dormant-code-backlog.md`, and `AGENT_HANDOFF.md` |

About 37,700 package lines, 53,700 test lines and 10,300 doc lines.

## What was kept

Everything reachable from the live gateway or a live script, found by an import
graph from `apps/` and `scripts/`:

- `packages.evaluation.quality_harness_report` and `quality_run`
- `packages.observability.quality_history` and `session_log_history` (read by
  `GET /debug/runtime-context`)
- all of `packages.engineering_memory`
- `packages.pipeline.repository_context` (a compatibility import a live test uses)
- the unused `workflow_plan` / `execution_report` / `verification_report` /
  `evaluation_report` fields on `PipelineContext`, because removing fields from a
  live dataclass is a separate change

Only the `__init__.py` files of `packages.evaluation`, `packages.observability`
and `packages.pipeline.stages` changed: they now export the live slices only.
