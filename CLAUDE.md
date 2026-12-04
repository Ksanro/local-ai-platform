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

These packages have **zero references** from `apps/`. The gateway pipeline registers only
`ModelResolutionStage`, `PlanningStage`, `RepositoryContextStage` and `ProviderStage`, so
nothing here is reachable from a request. The references that do exist inside
`packages/pipeline` sit in four stage modules no app registers (`stages/workflow_stage.py`,
`stages/evaluation_stage.py`, `stages/execution_stage.py`, `stages/verification_stage.py`),
which are dormant in the same sense `workflow_stage.py` is excluded from the mypy gate:

`capabilities`, `tasks`, `workflows`, `advisors`, `autonomous`, `verification`, `patches`,
`modification`, `session`, `bootstrap`, `controller`, `evaluation`, `platform`, `execution`,
`architecture`, `benchmark`

That is roughly 25,800 lines (25,769 exactly), recounted 2026-10-25 with
`Get-ChildItem -Recurse -Include *.py` plus `Measure-Object -Line` over the sixteen
directories named above. **Do not extend them, and do not
assume documentation describing them reflects running behaviour.** See
`docs/engineering-controller-flow.mmd`, which is labelled unwired.

`observability` was removed from that list because it is no longer true of it:
`apps/gateway/api/runtime_context.py` imports `packages.observability.quality_history` and
`packages.observability.session_log_history`, and `create_app()` mounts that router, so
`GET /debug/runtime-context` executes real code in that package. Only those two modules
(362 lines of the package's 2,024) are reachable, they are reachable only from that read-only
debug endpoint and not from the request path, and nothing in `apps/` or any pipeline stage imports
the rest — `packages/bootstrap` and `packages/controller` reference `packages.observability` too,
but both are themselves dormant, so those references wake nothing up. Treat the remainder of
`packages/observability` as unreachable by the same rule.

If you are about to create a new directory under `packages/`, stop — that is almost certainly wrong.

## Test baseline

`pytest -q` currently reports **43 failures** on Python 3.13 (49 on 3.12 — six immutability tests
depend on a CPython fix for `@dataclass(frozen=True, slots=True)`).

**43 failures is the expected baseline, not breakage.** They live in `autonomous` (26),
`observability` (12), `integration/test_engineering_flow` (4), and
`modification/test_engine.py::TestInvalidPatchSet::test_nonexistent_workspace_raises` (1) — all
unreachable code. The `modification` failure is a pre-existing Windows-path issue
(`pytest.raises(FileNotFoundError)` does not raise), independent of the frozen-dataclass/3.12 issue.

A change is only clean if the count does not increase. Report the before and after number.

The local pre-commit hook (`.git/hooks/pre-commit`, machine-local) blocks on any **live-path**
test failure: it runs `scripts/precommit_test_gate.sh`, which executes the live-path test set and
uses pytest's exit code (no count parsing). The full-suite baseline above is the opt-in check:
`bash scripts/precommit_test_gate.sh --full` (blocks only if the count exceeds the baseline, and
if the run cannot be interpreted safely).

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
uv run python -m pytest -q              # full suite (43-failure baseline on 3.13, see above)
uv run python -m ruff check <paths you changed>
uv run python -m mypy packages/providers packages/pipeline apps/gateway
```

The mypy gate excludes the dormant `packages/pipeline/stages/workflow_stage.py`
module via a pyproject override; CI's mypy step uses the same live-path scope.

Use `python -m` — the bare `pytest`/`ruff` shims are blocked by Windows Application Control on the
primary dev machine.

Repo-wide ruff currently reports ~211 pre-existing errors, mostly missing trailing newlines and
unused imports in unreachable packages. Scope ruff to the files you touched.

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
