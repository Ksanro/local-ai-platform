# CLAUDE.md

Context for AI agents working in this repository. Read this before making changes.

## What this project is

An OpenAI-compatible gateway that injects ranked repository context into prompts before forwarding
them to a self-hosted OpenAI-compatible backend. Clients (Claude Code, Cline, curl) point at the
gateway instead of the backend and get repo-aware responses without changing their own
configuration.

## What actually runs

The live request path is **four pipeline stages**, registered in this order in
`apps/gateway/main.py` `lifespan()`:

1. `ModelResolutionStage` — maps the client `model` string to a backend; stores `resolved_model`
   (typed field) and `context_window` on `PipelineContext`
2. `PlanningStage` — detects intent, selects a ranking profile, stores `context_plan` in metadata
3. `RepositoryContextStage` — ranks symbols from the index, composes a `ContextPackage`, serializes
   a `ProviderRequest`
4. `ProviderStage` — translates `model` to `backend_model` and calls the provider

See `docs/execution-flow.mmd`.

## Documentation authority

When documentation disagrees, use this order:

1. `CLAUDE.md` for agent/contributor operating rules
2. `docs/STATUS.md` for current runtime status
3. `docs/roadmap.md` for current goals
4. `TESTING.md` for measurement protocol
5. older design docs only as dormant/future background

Do not treat a package-specific doc as proof that code is wired into the live
gateway. Runtime truth comes from `apps/gateway/main.py`, session logs, and
focused tests.

## What does NOT run

**Almost nothing, since 2026-12-06.** The July 2026 agent framework (controller, autonomous
loop, workflows, tasks, capabilities, execution, verification, patches, modification, session,
bootstrap, platform, advisors, architecture, benchmark, plus the dormant pipeline stages and
the telemetry/evaluator modules) was never wired into the gateway and was removed in one
commit. **See `docs/RETIRED_CODE.md`** for the commit, what was removed and kept, and how
to read or restore the old code with `git show` / `git checkout`. Do not recreate any of it
without a concrete need: docs or memories that mention those packages describe code that
no longer exists.

What remains outside the request path is small and known:

- `packages.observability.quality_history` and `session_log_history` run only from the
  read-only `GET /debug/runtime-context` endpoint and their scripts.
- `packages.evaluation` and `packages.engineering_memory` run from scripts
  (`scripts/evaluate_quality_harness.py`, `scripts/quality_history.py`,
  `scripts/session_log_history.py`).
- `PipelineContext` still carries the unused `workflow_plan`, `execution_report`,
  `verification_report` and `evaluation_report` fields.

If you are about to create a new directory under `packages/`, stop — that is almost certainly wrong.

## Test baseline

`pytest -q` currently reports **0 failures** on Python 3.13: 2,762 passed, 3 skipped
(2026-12-06, after the dormant-code retirement). The old 43-failure baseline lived entirely
in the removed packages. Python 3.12 has not been re-measured since then.

A change is only clean if the full suite stays at 0 failures. Report the before and after counts.

The local pre-commit hook (`.git/hooks/pre-commit`, machine-local) blocks on any **live-path**
test failure: it runs `scripts/precommit_test_gate.sh`, which executes the live-path test set and
uses pytest's exit code (no count parsing). The full suite is the opt-in check:
`bash scripts/precommit_test_gate.sh --full` (blocks on any failure, and if the run cannot be
interpreted safely).

## Gate commands

```bash
bash scripts/precommit_test_gate.sh          # live-path gate (what the pre-commit hook runs)
bash scripts/precommit_test_gate.sh --full   # opt-in full-suite baseline check
```

From PowerShell on this machine, invoke the gate via Git's bundled bash - a
bare `bash` resolves to the WSL stub, which has no distro installed:

```powershell
& 'C:\Program Files\Git\bin\bash.exe' scripts/precommit_test_gate.sh           # live-path gate
& 'C:\Program Files\Git\bin\bash.exe' scripts/precommit_test_gate.sh --full   # full-suite baseline
```

Other checks:

```
uv run python -m pytest -q              # full suite (0 failures expected, see above)
uv run python -m ruff check <paths you changed>
uv run python -m mypy packages/providers packages/pipeline apps/gateway
```

CI's mypy step uses the same live-path scope.

Use `python -m` — the bare `pytest`/`ruff` shims are blocked by Windows Application Control on the
primary dev machine.

Repo-wide ruff currently reports 30 pre-existing errors (mostly missing trailing newlines and
unsorted imports). Scope ruff to the files you touched.

## Configuration — two systems, easy to confuse

| System | Prefix | Variables |
|---|---|---|
| Pydantic `Settings` (`apps/gateway/core/config.py`) | `APP_` | `log_level`, `default_provider`, `default_model`, `repository_path`, `repository_context_enabled`, `models_config` |
| Raw env in `packages/providers/vllm.py` | none | `VLLM_BASE_URL`, `VLLM_API_KEY`, `REQUEST_TIMEOUT`, `DEFAULT_MODEL` |

`DEFAULT_MODEL` and `APP_DEFAULT_MODEL` are **different variables**. Both usually need setting.

`main.py` calls `load_dotenv(override=True)`, so `.env` **overrides** shell environment variables —
the opposite of the usual convention. You cannot override `.env` from the command line.

`Settings` is `lru_cache`d and `.env` loads at import time, so environment changes require a restart.

## Model routing

`models_config` is a JSON array. `model` is the client-facing name; `backend_model` is what gets sent
upstream. They are deliberately different — clients keep a stable name while the served checkpoint
changes.

```json
[{"model":"qwen38-27b","backend_model":"qwen3.8-flash-next","provider":"openai",
  "base_url":"http://192.168.0.152:18300/v1","context_window":262144}]
```

That is the live identity as of 2026-12-04: the `qwen38-27b` client
alias routes through the `openai` provider to the LAN server at
`192.168.0.152:18300` hosting `qwen3.8-flash-next` (262144 context, text-only
input). It replaced the earlier backend at `100.106.236.88:18300`, which no
longer answers. The alias is kept stable so clients do not
change when the served checkpoint does, so an older document naming SGLang on
port `30000` for this alias records where a measurement was made, not where
requests go now. The remote service on port `30000` belongs to another
workload: never stop it, or anything on that port, while managing the gateway.

Empty `models_config` falls back to single-provider mode, where any model string resolves.

## Error status mapping

`apps/gateway/api/chat.py::_status_for_exception`:

| Condition | Status |
|---|---|
| `UnknownModelError` | 404 + OpenAI-shaped body (`code: model_not_found`) |
| upstream 4xx | passed through unchanged |
| upstream 5xx | 502 |
| `ProviderConnectionError` | 503 |
| `UnknownProviderError`, `PipelineError` | 501 |

Upstream 4xx must not become 502 — that tells clients to retry a permanently invalid request.

## Rules

- Do not create new top-level packages.
- Do not weaken, delete, `xfail` or `skip` tests to make a suite pass. If a test seems wrong, stop
  and say so.
- Run the gate commands and paste real output. Do not report completion without running them.
- If an instruction seems wrong or infeasible, stop and report rather than improvising an
  alternative design.
- Stage-level failures are **returned** as `PipelineStageResult(success=False, exception=...)`, never
  raised. The engine halts on the first failure; `chat.py` maps `response.exception` to a status.
