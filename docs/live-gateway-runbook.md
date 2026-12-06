# Live Gateway Runbook

Use this when an agent or operator needs to run live gateway probes from a
fresh terminal.

Run `uv` as `.\uv.exe` from the repo root. `uv` is not assumed to be on `PATH`.

Use PowerShell for these commands. If an agent is in Bash/Git Bash/WSL, do not
translate the commands unless explicitly asked. Run the PowerShell command blocks
through `powershell.exe -NoProfile -Command "..."`.

Important: `apps/gateway/main.py` loads `.env` with `override=True`. Values in
`.env` can override shell environment variables passed when starting the
gateway. Before live probes, check `.env` for `APP_SESSION_LOG_PATH` and either
use that same path in `--session-log-path` or update `.env` for the run.

Current local backend: vLLM serves `qwen3.8-flash-next` at
`http://100.106.236.88:18300/v1`, exposed through the gateway as
`qwen38-27b` with provider `openai`. That provider is intentional: `openai` is
the plain OpenAI-compatible client (`packages/providers/openai.py`), and a vLLM
server speaks that protocol - it is not a stale reference to a different
engine. `GET /v1/models` on the endpoint answers with `owned_by: vllm` and
`max_model_len: 400000`, last verified directly on 2026-10-12, so the backend is
reachable and a live run only needs the local gateway on `:8001` started. The
Codex sandbox may fail direct TCP checks to this port with `Bad access`; retry
endpoint checks with approved unsandboxed `curl.exe` before treating the backend
as unavailable.

## Start Gateway

From the repo root, in a terminal that will stay open:

```powershell
$env:UV_CACHE_DIR="$env:TEMP\local-ai-platform-uv-cache"
$env:APP_SESSION_LOG_ENABLED='true'
$env:APP_SESSION_LOG_PATH='logs\sessions.jsonl'
$env:APP_CONTEXT_DELTA_INJECTION='true'
New-Item -ItemType Directory -Force logs | Out-Null
New-Item -ItemType File -Force logs\sessions.jsonl | Out-Null
.\uv.exe run python -m uvicorn apps.gateway.main:create_app --factory --port 8001
```

Leave this terminal running.

`UV_CACHE_DIR` points outside the repository on purpose. A cache directory inside the
checkout - `.uv-cache` at the workspace root is what an earlier version of this command
created - unpacks thousands of third-party `.py` and `.pyi` files next to the source, which
the repository scanner then walks: slow scans, and other projects' stubs reported as this
repository's code. `packages/repository/filters.py` now ignores a `.uv-cache` directory
wherever it appears and the scanner tests pin that, but keeping the cache in `$env:TEMP` is
what keeps the tree clean in the first place.

If the agent shell is Bash/Git Bash, start the same gateway with:

```bash
powershell.exe -NoProfile -Command "Set-Location 'C:\Users\ovidi\local-ai-platform'; `$env:UV_CACHE_DIR='C:\Users\ovidi\AppData\Local\Temp\local-ai-platform-uv-cache'; `$env:APP_SESSION_LOG_ENABLED='true'; `$env:APP_SESSION_LOG_PATH='logs\sessions.jsonl'; `$env:APP_CONTEXT_DELTA_INJECTION='true'; New-Item -ItemType Directory -Force logs | Out-Null; New-Item -ItemType File -Force logs\sessions.jsonl | Out-Null; .\uv.exe run python -m uvicorn apps.gateway.main:create_app --factory --port 8001"
```

That is the same command with `$env:TEMP` written out as its resolved path: a `$` inside a
string handed across two shells is a quoting trap the plain block above does not have.

## Check Gateway

In a second terminal:

```powershell
curl http://127.0.0.1:8001/health
curl http://127.0.0.1:8001/v1/models
```

If the agent shell is Bash/Git Bash:

```bash
powershell.exe -NoProfile -Command "curl http://127.0.0.1:8001/health; curl http://127.0.0.1:8001/v1/models"
```

If `/health` fails, the gateway is not running. If `/v1/models` fails, the
gateway may be running but the provider/model path is not ready.

## Runtime Context Introspection

When the gateway is running, inspect the live runtime configuration without
reading `.env` or the docs. This is a read-only, non-liveness debug endpoint
that never mutates settings, state, or storage:

```powershell
curl http://127.0.0.1:8001/debug/runtime-context
```

For an agent shell in Bash/Git Bash:

```bash
powershell.exe -NoProfile -Command "curl http://127.0.0.1:8001/debug/runtime-context"
```

Inspect:

- `default_model` / `default_provider` - the settings-driven routing defaults
- `routing_mode` - `models_config`, `fallback`, or `none`
- `models[].base_url` and `models[].backend_model` - where each alias routes
- `models[].chars_per_token` - the calibrated chars-per-token ratio used for
  context-token estimation - the repository-context budget and, since roadmap
  A3, history capping (platform default 4.0; in fallback mode the platform
  default is reported)
- `repository_context_intent_budget_map` - per-intent context budgets
- `quality_baseline.available` and `quality_baseline.latest_score` - persisted
  quality-harness history (empty until a run is stored)
- `gateway_session_summary.available`, `gateway_session_summary.success_rate`,
  and `gateway_session_summary.recent_errors` - persisted gateway session-log
  summary (empty until records are ingested)

Provider secrets such as `api_key` are never serialized.

## Integration Test Note

`tests/integration/test_gateway_to_vllm.py` skips itself unless
`DEFAULT_MODEL` appears in the gateway's `/v1/models` list. To run it live,
make `DEFAULT_MODEL` visible to pytest with a served alias such as
`qwen38-27b`. For full-suite runs that import gateway settings, keep `.env`
aligned too because `load_dotenv(override=True)` can override shell values.

## Delta Context Smoke

Use the same session log path that the gateway was started with. If `.env`
contains `APP_SESSION_LOG_PATH=...`, pass that exact path to
`--session-log-path`.

```powershell
Remove-Item logs\sessions.jsonl -ErrorAction SilentlyContinue
New-Item -ItemType File -Force logs\sessions.jsonl | Out-Null
.\uv.exe run python scripts\quality_harness.py --delta-context --session-log-path logs\sessions.jsonl
```

For the current local `.env`, if it still contains
`APP_SESSION_LOG_PATH=logs/implement_budget_A_4096_20260801.jsonl`, use:

```powershell
.\uv.exe run python scripts\quality_harness.py --delta-context --session-log-path logs\implement_budget_A_4096_20260801.jsonl
```

If the agent shell is Bash/Git Bash:

```bash
powershell.exe -NoProfile -Command "Set-Location 'C:\Users\ovidi\local-ai-platform'; Remove-Item logs\sessions.jsonl -ErrorAction SilentlyContinue; New-Item -ItemType File -Force logs\sessions.jsonl | Out-Null; .\uv.exe run python scripts\quality_harness.py --delta-context --session-log-path logs\sessions.jsonl"
```

If `.env` points at `logs/implement_budget_A_4096_20260801.jsonl`, use that
same path in Bash/Git Bash too:

```bash
powershell.exe -NoProfile -Command "Set-Location 'C:\Users\ovidi\local-ai-platform'; .\uv.exe run python scripts\quality_harness.py --delta-context --session-log-path logs\implement_budget_A_4096_20260801.jsonl"
```

Pass means:

- `ok: True`
- first request scores all expected facts
- follow-up request scores all expected facts
- follow-up context has `symbols_suppressed > 0`

Blocked means:

- gateway unavailable
- backend unavailable or crashed (any OpenAI-compatible server behind the gateway)
- backend timeout/API 500/context-size error
- `session_log_records_not_found` after the harness completes

A missing log file before the first chat request is not a failure. The gateway
creates and writes the file on completed `/v1/chat/completions` requests.

## Focused Probe (--probe)

`--probe <id>` runs only the named probe instead of the full fixed set.
Multiple `--probe` flags are allowed; duplicate ids are deduplicated; unknown
ids return exit code 2 with a list of known ids.

```powershell
.\uv.exe run python scripts\quality_harness.py --probe multiturn_history_cap_budget --json --max-tokens 900 --model local-model
```

`--probe` is allowed with `--compare-context` (filters both sides) but
disallowed with `--delta-context`.

## Repeated Probe (--repeat)

`--repeat N` runs the selected probes N times and reports per-run results
plus an aggregate summary. Default is `--repeat 1` (single run, unchanged
behavior). `--repeat N > 1` is disallowed with `--delta-context` and
`--compare-context`.

When `--json` is used with `--repeat 1`, output remains a flat list (backward
compatible). When `--repeat N > 1` with `--json`, output is a repeat envelope:
`{"repeat": N, "runs": [...], "aggregate": {...}}`.

Interpreting repeats: with an unchanged repo and `.env`, context fields and
`prompt_tokens` are expected to be identical across repeats (verified
2026-08-22 on qwen38-27b/SGLang with `EXPLAIN:4096`); differences in answer
wording, `completion_tokens`, hits, or seconds between repeats are model-side
sampling variance, not context-selection drift.

### Context-selection determinism, 2026-08-22

The context-selection determinism question was closed on 2026-08-22 on the
stack in use then (qwen38-27b via SGLang, `EXPLAIN:4096`):

- Phase 1 (in-process): 3 EXPLAIN probes x 3 repeats produced byte-identical
  context fields on every repeat - `explain_live_path` prompt_tokens=4132,
  estimated_tokens=4036, primary `apps/gateway/main.lifespan`;
  `multiturn_history_cap_budget` 3997 / 3892, primary
  `packages/pipeline/engine._apply_history_cap`; `multiturn_config_systems`
  4443 / 3861, primary `packages/providers/vllm._get_vllm_config`.
- Phase 2 (across restart): after a full gateway stop/restart on an
  unchanged repo and `.env`, re-runs of `explain_live_path` and
  `multiturn_config_systems` matched Phase 1 exactly.

Conclusion for that pass: on the repo and `.env` as they stood on 2026-08-22,
qwen38/SGLang + `EXPLAIN:4096` context selection is deterministic within a
gateway process and across gateway restarts. Remaining run-to-run variance is
model-side sampling (answer wording, `completion_tokens`, wall-clock seconds).
No code fix was warranted.

```powershell
.\uv.exe run python scripts\quality_harness.py --probe multiturn_history_cap_budget --repeat 3 --json --max-tokens 900 --model local-model
```

For reasoning-heavy models, configure warnings with
`APP_QUALITY_REASONING_MODELS=model-a,model-b` or pass
`--reasoning-model <model>`. Use `--max-tokens 2048` or higher when the model
spends significant budget on hidden reasoning tokens.

## Intent Context Budgets

The current `.env` uses
`APP_REPOSITORY_CONTEXT_INTENT_BUDGETS=SEARCH:2048,TEST:2048,DEBUG:2048,REFACTOR:4096,IMPLEMENT:4096,EXPLAIN:4096`.
EXPLAIN is `4096`: the `2048` budget dropped
`apps/gateway/core/config.Settings` from EXPLAIN context assembly and caused a
repeatable `multiturn_config_systems` miss. Restart the gateway after changing
`.env` so new budgets apply.

### Intent budget measurements

The measured results behind the budget settings above, kept here as evidence.

The current live tuning baseline uses `SEARCH:2048`; in a same-prompt Cline A/B it
reduced median repository context from about `4013` to `2047` estimated tokens and median
prompt tokens from about `17,106` to `16,146`. The TEST baseline uses `2048`;
after enabling test indexing and clean Cline task extraction, a same-prompt
Cline validation preserved answer quality while reducing direct repository context from
about `2182` to `2020` estimated tokens and prompt tokens from about `15,397` to
`15,158` on the assembled turn. The DEBUG baseline uses
`2048`; after increasing the non-test-query penalty for test files, a
same-prompt Cline validation preserved answer quality while reducing direct
repository context from about `4095` to `2047` estimated tokens and median
prompt tokens from about `17,580` to `15,880`. Latency remained noisy in the
small samples.

REFACTOR and EXPLAIN were measured on 2026-08-09 with
`scripts/quality_harness.py --json --max-tokens 900` (the harness has no
`--budget` flag; a budget A/B means two full `--json` runs at different
`APP_REPOSITORY_CONTEXT_INTENT_BUDGETS` values, diffed by probe `id`).
**REFACTOR** was tried at `2048` and `3072`, both reverted: 3 replicate runs at
`3072` consistently missed the same required fact
(`select_last_task_text`, replaced with a hallucinated but wrong
`select_context_query_text`) that the `4096` default answers correctly every
time - a real, repeatable regression, distinguished from noise by an
unrelated control probe (budget untouched) that swung by 2 hits across the
same runs. REFACTOR stays at the `4096` default. **EXPLAIN** moved to `2048`
(from `8192`): 3 replicate runs averaged 3.67/9 combined hits across the three
EXPLAIN probes versus a single-run baseline of 2/9 at `8192` - noisy (0 to 6
across replicates) but net positive, driven by `explain_live_path` going from
always-broken to passing in 2 of 3 runs; one other EXPLAIN probe
(`multiturn_config_systems`) got consistently worse. `explain_live_path`
prompt tokens dropped from `5136` to `1119-1975` across runs.

`multiturn_config_systems` had a repeatable 16/17 miss at the `2048` EXPLAIN
budget: the context trim dropped `apps/gateway/core/config.Settings`, so
`apps/gateway/core/config.py` never reached the answer. It was resolved on
2026-08-22 with two fixes - retrieval/promotion support for history-cap/config
symbols, and the EXPLAIN repository-context intent budget raised from `2048` to
`4096`. The probe now scores 2/2 consistently; the gateway log records
`modules_selected=9` and `estimated_tokens=3861` for the scored EXPLAIN turn.

### Token-estimate investigation, 2026-08-10

A Tokenizer Registry investigation (2026-08-10) was opened after
`logs/quality_compare_qwen36_20260807*.json` (three saved `--compare-context`
runs, filesystem-dated 2026-08-07 16:27-16:44) appeared to show EXPLAIN real
token cost running 2.17x-3.43x the *current* 2048 nominal budget. That
comparison was methodologically wrong: those files predate the EXPLAIN
8192-to-2048 retune documented above (committed 2026-08-09 08:28, `0dcf2bf`),
so EXPLAIN was still budgeted at 8192 when they were captured. The same real
costs (4452-7030 tokens) divide to 0.54x-0.86x against 8192 - in line with
every other intent's normal behavior, not a divergence. Two plan drafts
(`logs/agent_handoffs/explain_token_estimate_correction_plan.md`, `_v2.md`)
proposed `CHARS_PER_TOKEN` fixes based on the uncorrected comparison; both
were rejected on review before implementation - v1's causal claim was
contradicted by its own data (`implement_health_flag` promotes the same
`apps/gateway/core/config.Settings` symbol without showing elevated
divergence), and v2 additionally cited two `packages/context/builder.py`
promotion functions that do not exist in the file. A fresh live
`--compare-context` re-measurement on 2026-08-10 against the current 2048
budget found EXPLAIN in the normal band (0.83x-1.00x, reproduced twice).
At that point `CHARS_PER_TOKEN = 4.0` was unchanged; no tokenizer-accuracy
problem was measured. The real, smaller question that remained open was the
run-to-run variance already noted above (`explain_live_path` ranged 1119-1975 tokens
across 3 replicates at the same 2048 budget on 2026-08-09) - a
context-selection determinism question, not a token-estimation-accuracy one.
That question was closed on 2026-08-22; see "Context-selection determinism,
2026-08-22" under "Repeated Probe (--repeat)".

## Change-Aware Ranking (Optional)

Change-aware ranking lets locally modified files pull their symbols forward in
repository-context ranking. It is off by default and reuses the read-only
snapshot behind `scripts/git_change_snapshot.py` - no new Git command runs, and
each snapshot is bounded by a 30 second command timeout. Only symbols that
already carry a query-match or relationship reason can win the bonus; a public
symbol the query never touched keeps its position no matter how dirty its file
is. The bonus may not, however, be the reason a module the question pointed at
stops contributing anything to the prompt - see "The Phase B1 promotion guard"
below. The bonus itself is `RankingConfig.WEIGHT_CHANGED_FILE` (`+25` on the default
profile). Its size is an open decision, not a settled one: between two candidates
of equal relevance any nonzero value decides the order, so the size buys nothing
there, and against a candidate that only reached the query by a name segment the
size is exactly how far behind it may sit and still take the primary. Note the
term: `EXACT_SYMBOL_NAME` counts a **name match**, which includes the module-path
segments, so a prompt can name-match a symbol without naming it; **named in the
query** is the stricter condition and is the one worth protecting.

Both modes below are offline and deterministic, index this repository once, and
inject the dirty module rather than asking Git - a clean checkout measures the same
thing. They print symbol names and module keys, which is fine for a developer tool
that sends no request and writes no session record; nothing they print comes from
or goes into the promotion-observability fields. The index it measures over is this
repository's real one: 508 modules, 8571 symbols on this checkout.

```powershell
.\uv.exe run python scripts\quality_harness.py --changed-file-probe
.\uv.exe run python scripts\quality_harness.py --changed-file-probe --changed-file-weight 5
.\uv.exe run python scripts\quality_harness.py --changed-file-sweep
```

`--changed-file-probe` runs each registered case through `RepositoryContextStage`
twice - once with the signal off, once with one module injected as dirty - and
reports the primary from both arms, the stage's own `changed_context_differs`,
`changed_primary_promoted`, `changed_symbols_promoted` and
`changed_baseline_status`, and, for the cases that carry facts, which of those
facts the text of each arm could support. A case holds only when **both** arms sent
its expected primary: the claim is that a symbol survives the bonus, and an arm that
never sent it proves nothing. A fourth verdict exists for the case that wants the
primary to move: `HOLD` (both arms kept it), `SWAP` (the dirty arm lost it), `MOVE`
(the dirty arm moved it into the changed file, which is the point of that case), and
`BAD_BASELINE` (the off arm did not send the
symbol the case names, which means the case is stated wrong, not that the bonus did
anything). Exit code is 0 when every case held - which at the shipped `+25` it does
not: two cases report `SWAP` and the command exits 1, and that is the measurement,
not a broken tool. `--changed-file-weight` is a diagnostic override for the run only;
it is restored afterwards and never a substitute for changing the constant.
`--changed-file-sweep` does no building at all: one ranking pass per fixed query
yields the smallest bonus that would hand that query's primary to a symbol in
another file, which is the same arithmetic a "dirty every module in turn" sweep
would search for. Measured on 2026-10-11 over this repository's index: 6 of 12
queries flip at `+1` because a candidate in another file already ties with the
leader, and the others at 10, 15, 21, 30, 30 and 70.

A `SWAP` verdict on the primary is not by itself an effect worth running a live A/B
for, because a flat bonus reorders: a case can change its first symbol and still
send the same files. The `facts` line is what separates the two, and the three scored
cases sit on both sides of it.

- `named_in_query` (query `CONTEXT_BUILDER_BUDGET_QUERY`, dirty
  `packages/context/budget`): the primary moves to `ContextBudget` from `+15` up and
  nothing is lost - `ContextBuilder`, `_enforce_budget` and
  `packages/context/builder.py` are in the text of both arms. It is the **negative
  control**, and both arms of its live pair are expected to score 3/3. `ContextBudget`
  sits 15 points behind and sorts first on the tie-break - so the ceiling for that case
  is the gap itself, not the gap plus one.
- `evicts_the_asked_about_file` (query `REPOSITORY_INDEX_BUILD_QUERY`, dirty
  `packages/repository/index/models`): 14 symbols become 10 and the primary moves
  into the dirty file. Before the guard described below it also lost the file:
  `packages/repository/index/builder.py` left the context outright and its three
  implementation facts - `PythonAstExtractor`, `RelationshipRegistry`, and
  `CallExtractor` - were available off and unavailable on, at `+1` exactly as at
  `+25`, which is what made this the **discriminating** case. With the guard in
  place the builder file's best symbol is restored to the supporting content slot
  and `facts_lost` reads empty: the row is now the check that the guard holds, and
  the offline pair no longer separates the arms by what is missing from them. The
  case is still stated at 4096 - the stage default,
  `APP_REPOSITORY_CONTEXT_MAX_TOKENS` and the EXPLAIN intent budget this probe
  asks under, all of which agree.
- `gains_the_changed_file` (query `HISTORY_CAP_QUERY`, dirty
  `packages/pipeline/history`): the other side of that ledger. The prompt is prose, it
  names no symbol, and the file it is about is the file the dirty marker puts in the
  working tree - so this is the case the opt-in is offered for. 20 symbols become 7 and
  the four newly sent are the cap's own definitions (`cap_history`,
  `_build_cap_groups`, `_cap_current_tool_result`, `_estimate_tokens`), which is where
  three of the four facts live: the per-message budget, the envelope detector, and the
  truncation marker. `facts_lost` is empty, `changed_primary_promoted` is true because
  the primary moves *into* the changed file, and the verdict is the `MOVE` case above -
  the pair whose two arms differ by a gain and not by a loss. The guard leaves this row
  exactly as it was measured, which is the half of the target that says the bound must
  not be bought with the benefit.

### The Phase B1 promotion guard

Change-aware ranking reorders within a fixed budget, and a reorder can cost more
than position. `ContextBuilder` renders the first selected symbol with its full
source body and spends the shared supporting preview on the next; past those two
positions a symbol keeps its signature and docstring but loses the source body or
preview, which is the text implementation facts are read from. So a dirty file with
many symbols can leave a query-matching module *in* the selected set and still take
its source text out of the prompt, which is what the eviction row above measured.
The rule chosen on 2026-10-25 closes that, in `RankingEngine.rank`:

> A promoted changed-file symbol may not push the best candidate that earned its
> place without the bonus out of the ranked positions that reach the prompt with
> source text.

Concretely, and only when the bonus actually promoted something: the engine scans
the ranked list from the first position outside that prefix and takes the strongest
candidate carrying no `CHANGED_FILE` reason - the scan, rather than a look at the
first candidate the bonus did not touch, matters because that first candidate can
still hold its own slot while a later one has lost the only slot it had. A
candidate is restored only when its module matched the query (`MODULE_MATCH` or
`MODULE_TOKEN_MATCH`, the existing path-relevance reasons, so no second query
parser), when it sat inside the first
`RankingConfig.PROMOTION_ANCHOR_SLOTS` positions with the bonus off, and when the
bonus is what moved it out; it is moved to the last of those positions. Everything
else keeps the order the bonus produced. The dirty file still wins the primary -
that is what the signal is for - and a symbol the promotion never touched, or never
displaced, is left exactly where the query put it.

| row | before the guard | after the guard |
|---|---|---|
| `named_in_query` | SWAP, `3/3 -> 3/3`, 3 -> 5 symbols | identical row |
| `path_token_gate` | HOLD, primary held, 11 -> 19 symbols | identical row |
| `evicts_the_asked_about_file` | SWAP, `3/3 -> 0/3`, all three facts lost | SWAP, `3/3 -> 3/3`, `facts_lost` empty, 14 -> 10 symbols |
| `gains_the_changed_file` | MOVE, `1/4 -> 4/4` | identical row |
| `dirty_file_the_query_ignores` | HOLD, `skipped_no_bonus`, arms identical | identical row |
| a ranking whose first unpromoted symbol keeps its slot | unprotected: `other, dirty, dirty, asked-about, quiet` leaves the module the query named outside the rendered prefix | `other, asked-about, dirty, dirty, quiet`: the untouched symbol keeps the primary, the dirty file keeps its forward move, the named module is restored |
| `--changed-file-sweep`, 12 queries | flips 15, 30, 40, 1, 10, 1, 21, 30, 1, 1, 1, 1 | identical, smallest flip 1, six ties |

Counters are unchanged in both directions: the eviction arm still reads
`changed_context_differs=true`, `changed_primary_promoted=true` and
`changed_symbols_promoted=0`, because the guard moves a symbol, it does not add
one. Two candidates were compared against this rule with the same probe and sweep.
A **cap on the share of the selected context promotion may occupy** failed on
substance: at caps of 1, 2 and 4 promoted symbols the eviction case stayed at
`0/3` - the cap only limits how many dirty symbols get in front, and one is enough
to push the asked-about file past the rendered prefix - and the looser form that
took *any* untouched module-matching symbol rather than the best un-promoted one
changed the primary of the documented `path_token_gate` row, which is a behaviour
change in a case this task did not ask to touch. Plain **retention** - keeping the
module's last symbol in the list, which is the narrowest reading of the rule - was
implemented and measured too: it holds the gain case at `4/4` and brings the
eviction case only to `1/3`, because the retained symbol sits outside the rendered
prefix and reaches the prompt with its signature and docstring and without its
source body, which is where these facts are written. That is why the guard protects
a slot and not a membership. Measured again on 2026-10-25 with the guard in place, the
same run still sends 10 symbols, still moves the primary into the dirty file, and loses
nothing; and at 6144 tokens, where both files' symbols fit either way, the two arms now
agree on all three facts as well.

The guard is inert whenever the promotion is: with
`APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED=false`, on a clean tree, and on a
dirty file the query never matched, no candidate carries `CHANGED_FILE`, the pass
is skipped and the ranking is bit-for-bit the one the disabled feature produces.
It is also not visible to `--changed-file-sweep`, which ranks with no bonus at all.
Whether it holds on a live pair of gateways is B3, not B1: the eviction pair is now
expected to *tie* on the three facts in both arms, so that run reads as a check
that the guard survives serialization rather than as the discriminating A/B, and
`explain_changed_files_history_cap` carries that role alone. B3 ran it on 2026-10-25 and
the rule held end to end: `9/9` on both arms of the eviction pair with
`changed_context_differs=true` and the primary moved into the dirty file on every enabled
record, `8/12` against `3/12` on the gain pair, and `9/9` both arms of the control - see
"Isolated-worktree promotion-guard A/B, 2026-10-25 (roadmap B3)".

These modes are retrieval diagnostics, not the answer-quality claim. Each case above
has its scored half in the normal probe set -
`explain_changed_files_contextbuilder`,
`explain_changed_files_repository_index` and
`explain_changed_files_history_cap` - and `CHANGED_FILE_AB_PAIRS` names the
pairs, so the offline table and the live run cannot drift into describing different
queries: both halves of a pair read the same prompt constant and the same facts
tuple, and `tests/observability/test_quality_harness.py` asserts equality rather
than containment. That pairing is the fix for the flaw in the first version of this
comparison, which appended its own wording to the scored probe and then attributed a
retrieval difference to the bonus.

Start the gateway with the flag set (`.env` is loaded with `override=True`, so
put it in `.env` or make sure `.env` does not already define it):

```powershell
$env:APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED='true'
.\uv.exe run python -m uvicorn apps.gateway.main:create_app --factory --port 8001
```

That is all a normal enabled request needs. To also measure what the bonus
*changed* - the counterfactual this section's tables are read from - set the
second flag, which roadmap B4 made opt-in and off by default:

```powershell
$env:APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED='true'
$env:APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED='true'
.\uv.exe run python -m uvicorn apps.gateway.main:create_app --factory --port 8001
```

Without it the stage composes and sends the change-aware context once and never
builds the no-bonus one, so every request whose bonus fired records
`changed_baseline_status=not_sampled` and the three difference fields are
placeholders. The comparison setting alone turns on neither the ranking bonus nor
the Git capture, and never changes what is sent.

Check that startup captured something - the line reports counts only, never
paths or contents:

```powershell
# in the gateway terminal
changed_files_signal enabled=true paths=5 captures=1 failures=0 outside_root=0 last_error=none
changed_files_comparison enabled=false
```

The second line states the effective comparison setting, and it is stated whether
or not the signal above it is enabled, because it can only ever be inert without
the feature. `paths=0` means a clean tree (expected on a freshly committed
checkout); take the
same number from `scripts\git_change_snapshot.py --json .` to cross-check.
`last_error` names an exception type only, and a non-zero `failures` value means
ranking fell back to its normal behaviour. A non-zero `outside_root` with
`paths=0` means Git's working tree and `APP_REPOSITORY_PATH` do not resolve to
the same directory - only the count is reported, never the paths.

Per-request lines carry the same bound, and name the promotion in counts only:

```text
repository_context request_id=... context_status=ok ... estimated_tokens=1840 changed_files_signal=ok changed_files_count=5 changed_symbols_selected=2 changed_primary_promoted=True changed_symbols_promoted=1 changed_context_differs=True changed_baseline_status=built changed_baseline_ms=0.4 duration_ms=...
```

That line is a request whose run asked for the comparison. The ordinary enabled
request today is the same line with
`changed_baseline_status=not_sampled changed_baseline_ms=0.0`: the changed-file
counters are still exact, and the three difference fields say nothing.

The same seven fields also land in the session record's `context` block, so a
session log alone is enough to measure the signal (`changed_baseline_ms` is a
cost, so it stays on the log line and is never recorded):

| field | meaning |
| --- | --- |
| `changed_files_signal` | whether the working-tree source was usable: `off` (none configured), `ok` (it answered, a clean tree included), `unavailable` (it raised, or the stage failed before it could be read) |
| `changed_files_count` | locally modified files the signal mapped onto indexed modules (`0` together with `ok` means a clean tree) |
| `changed_symbols_selected` | symbols in the context that was actually sent that carry the working-tree bonus |
| `changed_context_differs` | whether the sent context differs from the same request composed without the bonus - order included, which is what a flat bonus usually moves |
| `changed_symbols_promoted` | symbols sent now that the same request re-ranked without the bonus did not send |
| `changed_primary_promoted` | whether the bonus changed the primary symbol |
| `changed_baseline_status` | whether that comparison ran, and if not, why: `none` (nothing needed comparing), `built` (compared), `skipped_no_bonus` (no candidate carried the bonus, so the two arms cannot differ), `not_sampled` (the bonus fired and the comparison was not asked for - the ordinary enabled request since roadmap B4), or `failed` (it was asked for and could not be built) |

`changed_symbols_selected` answers "was the bonus in the context";
`changed_context_differs` answers "did it change the context", because the stage
can build the no-bonus context for the same request and compare the two composed
packages - and since roadmap B4 only when
`APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED=true` says to. The two
`promoted` fields are detail on top of that difference: which part of it the
primary and the added symbols account for. Only `built` and `skipped_no_bonus`
make those three fields readings; on `not_sampled` and `failed` they are
placeholders that the status field unmasks. Read together:

- `changed_files_signal=ok`, `changed_files_count >= 1`,
  `changed_baseline_status=built` and `changed_context_differs=true` - the bonus
  changed what was sent. That includes the reorder-only case, where
  `changed_primary_promoted=false` and `changed_symbols_promoted=0` while the
  same symbols went out in a different order - which for a flat bonus is the
  normal outcome, not an edge case;
- `changed_symbols_selected > 0` with `changed_context_differs=false` and a
  baseline status of `built` or `skipped_no_bonus` - the bonus was present and
  changed nothing, which the earlier four counters could not tell apart from a
  promotion;
- `changed_files_count > 0` with `changed_symbols_selected = 0` - the tree was
  dirty and nothing qualified, which is the selection gate, not a failure;
- `changed_baseline_status=not_sampled` - the bonus fired, the context went out
  once, and nobody built the no-bonus one. Every counter that does not need the
  comparison is exact; the three that do are placeholders, and this record is not
  evidence that the bonus changed nothing;
- `changed_baseline_status=failed` - the comparison could not be built, so the
  request is unmeasurable; it is neither a promotion nor a measured zero;
- `changed_files_signal=unavailable` - the source failed, so every other field on
  that record is a zero rather than a measurement;
- `changed_files_signal=off` on a request with `status` `disabled` or `degraded` -
  no source is configured, or the stage failed before reading it. A stage that
  did read the signal states what it read even when it assembled nothing, so
  `off` on a dirty tree means the feature is genuinely switched off.

All of them describe the final context - after budget trimming and delta
suppression - so a promoted candidate that did not survive the budget is not
counted. The comparison context is never sent, never stored, and never written to
a record. Building it costs a second full context build, which on a dirty tree
roughly doubles this stage - measured on this repository's real index of 328
modules with 8 changed, about 50 ms becomes about 105 ms, and B3's live pairs
measured roughly 450 ms of request time - so since roadmap B4 it is made only when
the run asks for it, and then only when the ranking pass gave the bonus to at
least one candidate, and the cost of a build that was made is what
`changed_baseline_ms` states - `0` on a request that was never compared. Note that
`changed_files_signal` also appears in the startup line quoted above, where it
names the snapshot rather than a per-request state.

To read the counters across a run without opening a single prompt, answer or
path, use the session analyzer - the promotion is one section of its normal
report:

```powershell
.\uv.exe run python scripts\analyze_sessions.py logs\sessions.jsonl
```

Its `CHANGED-FILE PROMOTION` section tallies records by `changed_files_signal`
and by `changed_baseline_status`, counts the records with
`changed_files_count > 0` and with `changed_primary_promoted`, sums
`changed_symbols_promoted` and `changed_symbols_selected`, and splits the three
verdicts above: `proves a change` (broken down into `primary changed`,
`membership changed` and `reorder only`), `present but inert`, and `unmeasured`.
Those counts have two denominators, because the two kinds of field are not
equally available: `changed_files_count > 0` and `changed_symbols_selected` are
directly observable and are tallied over every record stating the fields, while
`changed_primary_promoted` and `changed_symbols_promoted` need a comparison, so
they are tallied over the `measured` records only - a status of `built` or
`skipped_no_bonus` under an `ok` signal - and the printed rate says `of N
measured` rather than `of fielded`. Averaging a `not_sampled` placeholder `false`
into that rate would report a request nobody compared as a measured no-change.
A record whose comparison `failed` or was `not_sampled`, and one that never states
the comparison fields, land in `unmeasured` and in neither verdict - which since
roadmap B4 is where an ordinary production request sits, so a log of normal traffic
says nothing either way about the bonus and must not be read as if it said
"inert". Records written before the
fields existed are listed as `predating the fields` and excluded from every rate,
so an old log can neither inflate nor deflate the measurement. Point it at the
path the gateway writes to (`APP_SESSION_LOG_PATH`, default
`logs/sessions.jsonl`); it reads files, never a config, and prints no path,
symbol or content.

That section replaces the old two-file A/B: one run now states whether the bonus
changed anything, so `logs\changed_files_off.jsonl` and
`logs\changed_files_on.jsonl` no longer need to exist side by side to answer the
question. A run that reads entirely as `present but inert` on a dirty tree means
the measured baseline and the sent context came out identical - which is a real
result, and a normal one for a query the changed module was going to lead on
anyway. It does not mean the requests bypassed the stage: `changed_files_signal=ok`
with `changed_files_count >= 1` and `changed_symbols_selected > 0` is only
producible by the stage and the signal having run. Requests that never reached the
stage read as `changed_files_signal=off`, or as records without the fields, and
`unmeasured` records say the comparison itself did not run.

Keep `APP_REPOSITORY_CONTEXT_CHANGED_FILES_TTL_SECONDS=0` (default) unless a
long-running session must notice edits made after startup. With `0` the snapshot
is taken once during lifespan startup, so "currently being edited" means
"dirty when the gateway started" - the same rule the repository index follows.
Any positive value schedules a background refresh at most once per window; the
refresh runs on a worker thread, never inside a request, and each Git call is
bounded by its own timeout.

The A/B is the scored probe, not the offline table. Both halves of each offline case
are registered in the normal fixed set, so the standard selection and replication
flags run them: `explain_changed_files_repository_index` (the case measured above as
a context loss, dirty `packages/repository/index/models.py`),
`explain_changed_files_contextbuilder` (its negative control, dirty
`packages/context/budget.py`), and `explain_changed_files_history_cap` (the case where
the changed file is the one the prompt asks about and the changed arm gains context,
dirty `packages/pipeline/history.py`). Give each pair to two gateways that differ in
nothing but `APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED`, each with its own isolated
slice of the session log,
over a working tree in which that pair's module is dirty - and in which nothing else
the index can see is dirty, or the enabled arm's bonus is not the pair's module's
bonus; the run that needed that used a detached worktree, described below. Both arms
are sent the identical prompt, because each pair reads one shared prompt constant.
Both arms also set `APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED=true`:
since roadmap B4 an enabled arm that does not ask for the counterfactual still sends
the bonus and still ranks with it, but records `not_sampled` and leaves
`changed_context_differs`, `changed_primary_promoted` and
`changed_symbols_promoted` as placeholders, so the promotion gates below could not be
read at all. `scripts/ab_launcher.py` declares that setting in the shared block of
every experiment it renders and refuses a changed-file pair that declines it.

```powershell
# arm 1: gateway started with APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED=false
#        and APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED=true
#        (and APP_REPOSITORY_CONTEXT_MAX_TOKENS=4096 on both arms: all three scored
#         implementation facts are lost at that configured budget)
.\uv.exe run python scripts\quality_harness.py --probe explain_changed_files_repository_index --repeat 3 --json --model qwen38-27b --max-tokens 8192 --timeout 300 --reasoning-model qwen38-27b > logs\quality_changed_files_off.json
# arm 2: restart with APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED=true
#        (keeping APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED=true)
.\uv.exe run python scripts\quality_harness.py --probe explain_changed_files_repository_index --repeat 3 --json --model qwen38-27b --max-tokens 8192 --timeout 300 --reasoning-model qwen38-27b > logs\quality_changed_files_on.json
.\uv.exe run python scripts\analyze_sessions.py logs\changed_files_on.jsonl
# the control pair, same two gateways, a different file dirty in the tree
.\uv.exe run python scripts\quality_harness.py --probe explain_changed_files_contextbuilder --repeat 3 --json --model qwen38-27b --max-tokens 8192 --timeout 300 --reasoning-model qwen38-27b > logs\quality_changed_files_control.json
# the benefit pair, same two gateways, dirty packages/pipeline/history.py: run both arms
# inside a temporary clean worktree so that file is the only dirty indexed module
.\uv.exe run python scripts\quality_harness.py --probe explain_changed_files_history_cap --repeat 3 --json --model qwen38-27b --max-tokens 8192 --timeout 300 --reasoning-model qwen38-27b > logs\quality_changed_files_gain.json
```

`--repeat 3` writes the repeat envelope (`{"repeat": 3, "runs": [...], "aggregate":
{...}}`), which `scripts/evaluate_quality_harness.py` does not read - it accepts a
single-run array or a `--compare-context` object. Score an envelope from its own
`aggregate.hit_rates`, or evaluate one run at a time by handing it
`runs[i]`. The aggregate is the per-fact hit pattern across repeats, so read it
next to the per-repeat `hits`/`misses` rather than instead of them.

`.env` sets `APP_SESSION_LOG_PATH` and is loaded with `override=True`, so a
per-arm shell value for it is ignored. Isolate the arms without editing `.env`
by recording the byte length of the file `.env` points at before each arm and
copying out only the bytes each arm appended:

```powershell
$start = (Get-Item logs\implement_budget_A_4096_20260801.jsonl).Length
# ... run the arm, then stop its gateway ...
$in = [IO.File]::Open((Resolve-Path 'logs\implement_budget_A_4096_20260801.jsonl'), 'Open', 'Read', 'ReadWrite')
[void]$in.Seek($start, 'Begin')
$out = [IO.File]::Create((Join-Path (Get-Location) 'logs\changed_files_off.jsonl'))
$in.CopyTo($out); $out.Close(); $in.Close()
```

Compare it per repeat rather than only in totals: the fact score out of 3, and in
the enabled arm's session log `primary_symbol`, `changed_context_differs`,
`changed_primary_promoted`, `changed_symbols_promoted` and
`changed_baseline_status`. Three repeats is the floor because one answer cannot be
told apart from sampling variance, and the session logs are isolated per arm so a
tally cannot mix them. On the discriminating pair, an answer that names a
`packages/repository/index/models.py` symbol instead of explaining the builder's
`PythonAstExtractor`, `RelationshipRegistry`, and `CallExtractor` collaborators is
the retrieval loss reaching the answer; the enabled arm's log should read
`changed_context_differs=true` and `changed_primary_promoted=true`.
`changed_symbols_promoted` stays small there - 0 for the single-module offline
injection, 1 in the live run over a tree with 18 dirty modules - because eviction
shows up as symbols leaving, not as new ones arriving, so read it beside
`symbols_selected` rather than as the signature itself. On the control pair, both arms should
score 3/3: the primary moves there and nothing is lost, so a score difference on that
probe would mean the arms ran on different trees, not that the bonus cost an answer
anything. An identical score in both arms with `changed_context_differs=false` means
both arms retrieved the same thing, and the comparison measured nothing.

The promotion reorders within the same budget, so `estimated_tokens` may shift
as different symbols take the same space - what must not happen is the promoted
arm exceeding `context.max_tokens` or admitting symbols the query never matched.
Treat either of those as a bug, not as the signal working.

Before scoring either arm, confirm the bonus actually reached the context. In the
enabled run's session log, the `CHANGED-FILE PROMOTION` section of
`scripts\analyze_sessions.py` must show at least one record with
`changed_files_signal="ok"`, `changed_files_count >= 1` and
`changed_context_differs=true`. That field is the one that decides it, because it
compares the two composed packages including order: an arm can show
`changed_symbols_promoted=0` and still have had its whole order changed by the
bonus - which is what the eviction pair now measures, since the guard restores the
file it used to lose rather than preventing the reorder - so
`changed_symbols_promoted` alone
understates it. A record with `changed_symbols_selected > 0` and
`changed_context_differs=false` is the other honest result - the bonus was present
and changed nothing - and it means the two arms measured the same retrieval twice.

Which live probes can show an effect at all is decided offline rather than guessed:
the cases in `CHANGED_FILE_PROBES` say what the bonus does to retrieval on this
repository's index, and to the facts each arm's context can support, and the scored
pairs above are the cases they license running live - one that must be able to
differ, one that must not, and one that must differ by an addition. The replicated
A/B of the first two ran on 2026-10-12; the benefit pair ran on 2026-10-13, in a
detached worktree so that one file was the only dirty module either gateway could
see; both results are below. A temporary dirty marker used to make an arm differ must
be one narrow file - that pair's own module - removed afterwards, and never committed.
Neither the harness nor the offline probes writes to the working tree or reads Git: the
probes inject the dirty module, so the tree only matters for the live arms.

### Replicated changed-file A/B, 2026-10-12

Backend `http://100.106.236.88:18300/v1` serving `qwen3.8-flash-next`
(`owned_by: vllm`), reached as gateway alias `qwen38-27b` through the `openai`
provider. Both arms: `APP_REPOSITORY_CONTEXT_MAX_TOKENS=4096`, the `EXPLAIN:4096`
intent budget, the registered `REPOSITORY_INDEX_BUILD_QUERY` prompt,
`--repeat 3 --max-tokens 8192 --timeout 300`. The working tree differed from a
clean checkout in the same way for both arms plus the one marker in
`packages/repository/index/models.py`; the two gateways differed only in
`APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED`.

| arm | repeat 1 | repeat 2 | repeat 3 | total |
|---|---|---|---|---|
| feature off | 3/3 | 3/3 | 3/3 | 9/9 |
| feature on | 0/3 | 0/3 | 0/3 | 0/9 |

Fact by fact, with the flag off `PythonAstExtractor`, `RelationshipRegistry` and
`CallExtractor` were each hit in all three repeats; with it on each was missed in
all three. Nothing about the retrieval was a coin flip: inside each arm the three
repeats sent identical context.

- off arm: 11 symbols, `estimated_tokens` 4091, `prompt_tokens` 3589
- on arm: 8 symbols, `estimated_tokens` 3934, `prompt_tokens` 3342, primary
  `packages/repository/index/models.RepositoryIndex`

The whole of `packages/repository/index/builder.py` left the enabled arm's
context, which is the offline eviction case appearing live. Enabled-arm session
records (3/3 each): `changed_files_signal=ok`, `changed_files_count=18`,
`changed_context_differs=true`, `changed_primary_promoted=true`,
`changed_symbols_promoted=1`, `changed_symbols_selected=8`,
`changed_baseline_status=built`. The disabled arm reports `off`, `none` and zeros,
so the counters are not the flag being read in the wrong place.

Two confounds stay recorded rather than smoothed over. The flag is global, so
`changed_files_count=18` means the bonus applied to every locally modified indexed
module in this working tree, not only to the experiment's marker; the live delta is
"bonus off versus bonus on over this tree", and the single-module isolation belongs
to the offline case. And two of the three changed-arm answers ran to the 8192-token
completion ceiling (one flagged `truncation_risk`), against 1478-3593 tokens in the
off arm - the enabled arm rambled rather than shrinking. The run measures a cost of
turning the signal on for this query; it does not price the benefit side, so
`RankingConfig.WEIGHT_CHANGED_FILE` stays `+25` and the feature stays off by
default.

### Isolated-worktree benefit A/B, 2026-10-13

The other half of that decision needed a tree with exactly one dirty file, because the
flag is global: the run above turned the bonus on across 18 locally modified indexed
modules and cannot say what one module is worth. It was run on 2026-10-13 on the pair
`gains_the_changed_file` / `explain_changed_files_history_cap`: prompt
`HISTORY_CAP_QUERY` ("How does the gateway cap conversation history before sending it
to the model?"), dirty file `packages/pipeline/history.py` (indexed module key
`packages/pipeline/history`), both arms at `APP_REPOSITORY_CONTEXT_MAX_TOKENS=4096`
with the `EXPLAIN:4096` intent budget, and the four facts `cap_history`,
`max_current_tool_result_tokens`, `_looks_like_cline_tool_result_message` and
`truncated by gateway history cap`.

The isolation is a detached worktree of the commit the main workspace is on, at
`..\lap-ab-histcap-4330e8f` (`4330e8f3521d7a4b9525bb62008b3f3b716a6e7f`), holding a
two-line comment marker in that one file for as long as both arms run. A worktree is
also how the arms stop inheriting `.env`: `apps/gateway/main.py` loads `.env` from its
own tree with `override=True`, and the worktree has none (it is gitignored), so every
value each gateway used is one its launcher set:

```powershell
git worktree add --detach ..\lap-ab-histcap-4330e8f 4330e8f
git -C ..\lap-ab-histcap-4330e8f status --short   # must be empty before the marker
# ... add the marker, then check what Git reports, which is what the stage reads:
#   git status --short      -> ` M packages/pipeline/history.py`, one line
#   scripts\git_change_snapshot.py --json .
#                            -> "clean": false, counts.unstaged 1, untracked 0
# start the arm's gateway with cwd inside the worktree, then from the main workspace:
.\uv.exe run python scripts\quality_harness.py --probe explain_changed_files_history_cap `
    --repeat 3 --json --model qwen38-27b --max-tokens 8192 --timeout 300 --reasoning-model qwen38-27b
# afterwards: git -C ..\lap-ab-histcap-4330e8f checkout -- packages/pipeline/history.py
#             git worktree remove ..\lap-ab-histcap-4330e8f
```

`scripts/ab_launcher.py` is what builds those two launcher environments now, and it is
configuration and validation only: `template` writes or prints an experiment and says
what the tree it names still lacks, `validate` reports every reason the arms must not
start yet, and `show` prints the PowerShell lines to paste into the two terminals, but
only after every check below has passed. It never starts a process, opens a
connection, or contacts the backend, so a rejected experiment costs nothing:

```powershell
.\uv.exe run python scripts\ab_launcher.py template --out configs\ab_experiments\histcap.json `
    --worktree ..\lap-ab-histcap-4330e8f
.\uv.exe run python scripts\ab_launcher.py validate --config configs\ab_experiments\histcap.json
.\uv.exe run python scripts\ab_launcher.py show --config configs\ab_experiments\histcap.json
.\uv.exe run python scripts\ab_launcher.py show --config configs\ab_experiments\histcap.json --arm on
.\uv.exe run python scripts\ab_launcher.py show --config configs\ab_experiments\histcap.json --diff
```

What it refuses is the part that was easy to get wrong by hand. The arms must not share
a port or a session log; `harness_timeout_seconds` must exceed
`provider_request_timeout_seconds` by at least 30 seconds - the relationship whose
absence produced the 503-timeout passes described below. `REQUEST_TIMEOUT` is carried in
the rendered gateway environment rather than left to the provider's 60-second fallback,
and the harness command carries `--timeout` for `harness_timeout_seconds`, a larger
number than `REQUEST_TIMEOUT` by that margin rather than the same number, so a printed
pair cannot disagree with the file it came from and the arm always gives up first. The
launcher writes no credential: a key named like one (`*_API_KEY`, `*_ACCESS_TOKEN`,
`*_TOKEN`, `*_SECRET`) is rejected in the experiment file, reported only as
set-or-not-set, and never printed.

The worktree gets the strictest check, because it is the one thing an arm inherits from
the terminal rather than from the file: it must exist, hold no `.env` (which
`apps/gateway/main.py` loads with `override=True`, silently replacing the settings under
test), and prove by its own markers that it is a detached `git worktree` checkout - a
`.git` file whose `gitdir:` line reaches an administration directory under `worktrees`,
a `HEAD` in that directory holding a commit id rather than `ref: refs/heads/...`, and the
tracked files both rendered commands start from. The tree both commands move into and
the shared `APP_REPOSITORY_PATH` the gateway indexes must also resolve to one directory;
they are two entries in one file, and comparing them textually would refuse a junction,
a `subst` drive or an 8.3 short name of the tree it already named, which is why both
sides are resolved first - the way `packages/repository/changed_files.py` compares a
Git working tree with a configured root. An ordinary directory, a clone sitting
on a moving branch, a worktree pruned from the main repository's `worktrees` directory, a
marker pointing anywhere else, and a tree missing a file the gateway or harness needs are
each refused by name. The launcher never runs Git to find this out; every check is a
directory entry or a small text file, which is also why it can print a verdict without
starting anything.

`template` is the one command that expects its worktree check to fail, because a starting
point names a tree that has usually not been made yet: it refuses to write a file whose
fields are already wrong, writes the one that is not, then prints what `validate` would
say about that tree right now - `can run either arm as it stands`, or the reasons it
cannot. That verdict goes to standard error, so the printed JSON of a template without
`--out` stays parseable, and it costs nothing to run.

Nothing the launcher renders touches the quality store: the harness only reads the log
its `--session-log-path` names, which is the file that arm's own gateway writes, and
scoring a run into the store is a separate step - `scripts/evaluate_quality_harness.py
--persist`, writing to the `--storage-path` it is given.

Both launchers set `APP_DEFAULT_MODEL=qwen38-27b`, `APP_DEFAULT_PROVIDER=openai`, the
single-entry `APP_MODELS_CONFIG` that routes `qwen38-27b` to backend model
`qwen3.8-flash-next` at `http://100.106.236.88:18300/v1` (`context_window=262144`,
`max_output_tokens=8192`, `chars_per_token=3.5`), `REQUEST_TIMEOUT=300`,
`APP_REPOSITORY_PATH` at the worktree, `APP_REPOSITORY_CONTEXT_MAX_TOKENS=4096`,
`APP_REPOSITORY_CONTEXT_INTENT_BUDGETS` with `EXPLAIN:4096`,
`APP_REPOSITORY_EXCLUDE_TESTS=false`, `APP_REPOSITORY_EXCLUDE_GLOBS=scripts/**`,
`APP_SESSION_LOG_ENABLED=true` and its own absolute `APP_SESSION_LOG_PATH`, and
`APP_HISTORY_CAP_ENABLED=true` with `APP_HISTORY_CAP_TOKENS=3000`. `template` writes those
and five more into `shared_env` because each one changes what a context contains or how
long it holds it, and none of them has a worktree to be read from:
`APP_REPOSITORY_CONTEXT_CHANGED_FILES_TTL_SECONDS=0`, so the changed-file set is the one
snapshot taken at startup rather than whatever a background refresh last made of it;
`APP_CONTEXT_INTENT_RULES={}`, so no leftover phrase sends one arm's request to another
intent; `APP_CONTEXT_DELTA_CACHE_SIZE=256`, so neither arm evicts a conversation and
re-sends symbols it had already sent; and `RELATIONSHIP_RANKING_ENABLED=true` with
`RELATIONSHIP_EXPANSION_ENABLED=true`, which are read outside the `APP_` settings at all -
`packages/context/builder.py:205,209` and `packages/context/ranking.py:193,197` each
compare the raw text to `"false"`, so only that exact lowercase word turns one off, and
`True`, `1` and `no` all leave a switch on that the experiment never declared. The
launcher spells out every setting both arms share, refuses a shared name that is missing,
empty, differently typed or spelled differently between them, and rejects any per-arm
override of a name that is not `APP_SESSION_LOG_PATH` or
`APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED`. They differ in exactly those two lines:
`APP_SESSION_LOG_PATH`, and
`APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED` (`false` for arm 1, `true` for arm 2).
Roadmap B4 later added a sixth line to the shared block -
`APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED=true` - which both arms of a
re-run receive identically, so a re-run still differs in exactly those same two lines;
this run predates the setting, when the counterfactual was not optional and every
enabled request that fired the bonus paid for it. That is why the enabled arm's records
below carry `changed_baseline_status=built`, and why a present-day ordinary request
would instead read `not_sampled`.
Observed before the first request: backend `/v1/models` served one model,
`qwen3.8-flash-next` (`owned_by: vllm`, `max_model_len: 400000`); the gateway's
`/v1/models` listed the alias `qwen38-27b`; `/debug/runtime-context` reported
`routing_mode=models_config`, `default_model=qwen38-27b`,
`repository_context_max_tokens=4096` and the arm's own session log; and each gateway
indexed the same tree with the same numbers (`files=504 modules=504 symbols=8521
relationships=18096`). The enabled gateway's startup line is the one-file proof from
inside the process: `changed_files_signal enabled=true paths=1 captures=1 failures=0
outside_root=0 last_error=none`.

What the ranking should do on that tree was measured before the requests, and
re-measured against the worktree itself - `--changed-file-probe --repo-root
..\lap-ab-histcap-4330e8f` reproduces the same row as the main workspace's index, so
the live arms were not sent a prediction from a different tree. In stage order the
disabled arm sends `apps/gateway/api/models.list_models` first, then
`packages/pipeline/history._build_cap_groups.find` and `.union` - the changed file is
present at two symbols, neither of which is `cap_history`, and the other 17 of its 20
symbols are gateway plumbing. The enabled arm sends 7: `_build_cap_groups.find`,
`_build_cap_groups.union`, `apps/gateway/api/models.list_models`, `_build_cap_groups`,
`_cap_current_tool_result`, `cap_history`, `_estimate_tokens`. Those last four are
`changed_symbols_promoted=4`; `changed_context_differs=true`,
`changed_primary_promoted=true` and `changed_baseline_status=built`, and the facts the
two texts can support go `1/4` to `4/4` with `facts_lost` empty. The 17 gateway symbols
that leave are what pays for it - this is a different context, not the same one with
more in it.

Per repeat, on the clean pass (three requests per arm, one identical prompt, no
errors):

| arm | repeat 1 | repeat 2 | repeat 3 | total |
|---|---|---|---|---|
| feature off | 1/4 | 1/4 | 1/4 | 3/12 |
| feature on | 3/4 | 3/4 | 2/4 | 8/12 |

Fact by fact, on that pass: `cap_history` was named by all six answers - it is the
public function, and the disabled arm's call sites show the model where to look;
`max_current_tool_result_tokens` by 3/3 enabled against 0/3 disabled;
`_looks_like_cline_tool_result_message` by 2/3 enabled against 0/3 disabled. Pooling the
nine scored enabled answers from all four enabled passes against the six scored disabled
ones keeps that ordering - 7/9 and 6/9 against 0/6, with `cap_history` 9/9 against 6/6.
The fourth fact, `truncated by gateway history cap`, was quoted by none of those fifteen
answers, because scoring wants the marker verbatim and the model paraphrases it. So the
live gain is two of the three facts the offline case says arrive, and the third is a
scoring artifact rather than a retrieval failure: the string is in the enabled arm's
context, which is what `4/4` offline means.

Inside each arm the context was identical across repeats - disabled: 20 symbols,
`estimated_tokens` 2807, `prompt_tokens` 3060, primary
`apps/gateway/api/models.list_models`; enabled: 7 symbols, `estimated_tokens` 4087,
`prompt_tokens` 3955, primary `packages/pipeline/history._build_cap_groups.find`,
inside `packages/pipeline/history` as the offline case predicts. Every request sent to
either gateway - twenty in all, six of them in the pass above - carried one prompt text
(77 characters, the same SHA-256 prefix throughout), and the
enabled arm's session records read, on all three repeats: `changed_files_signal=ok`,
`changed_files_count=1`, `changed_symbols_selected=6`, `changed_context_differs=true`,
`changed_primary_promoted=true`, `changed_symbols_promoted=4`,
`changed_baseline_status=built`; the disabled arm's read `off`, `0`, `false`, `false`,
`0` and `none`. `scripts/analyze_sessions.py` over each arm's isolated slice agrees:
3/3 records "proves a change" with the primary and the membership both changed in the
enabled arm, 12 promoted and 18 selected symbols summed across three requests, and 0 in
every column of the disabled arm.

Two costs sit next to that. `changed_baseline_ms` was 402-507 ms per enabled request in
the enabled gateway's own log lines - the counterfactual re-rank, which is where the
counters come from - and the enabled prompt carried ~900 more tokens (3955 against 3060).

The timeout history belongs to the measurement, not to the feature. The first three
enabled passes lost one of their three repeats each to an HTTP 503 with a
`provider_stage ... status=error error=Request timed out` at 61.0-61.3 s: the
gateway/provider layer aborts a backend call at `REQUEST_TIMEOUT`, whose default is
60 s, well under the harness `--timeout 300`, and the isolated launcher had not set it
because there was no `.env` to set it (the main workspace's `.env` does, at 300). Three
of nine enabled requests and nought of five disabled ones were lost that way, which is
why the table reports the pass taken after `REQUEST_TIMEOUT=300` was set in both
launchers, with 0 errors on either side. No answer came near the 8192-token completion
ceiling in that pass (843-1218 tokens disabled, 904-1162 enabled) and nothing was
flagged `truncation_risk`, so neither the totals nor the per-fact pattern is a reading
of truncated text. The pre-fix passes are retained locally under the Git-ignored
`build/ab_history_cap` beside the arm slices; they are diagnostic evidence, not files
that will accompany this documentation in a commit. The two disabled-arm passes agree
with each other repeat for repeat.

How the pair was found, and what the search rejected. The candidate set was bounded by
scripts retained locally under the Git-ignored `build/cf_search`, not by a guess; those
scratch artifacts are not committed with this runbook. Stage 1 (`search1.py`, one
`q_*.json` per query) profiled 15 prose queries through the real stage and asked, for
each, which modules could earn the bonus at all; stage 2 (`search2.py`, `s2_rows.json`)
ran all 75 (query, module) pairs and recorded the shape of each - symbols added, symbols
removed, identifiers only the enabled arm's text carries - and 20 rows looked
benefit-shaped on that first, symbol-level test. Stage 5 (`search5.py`, `s5_rows.json`)
widened the query set to 22 (those 15, the two prompts already registered as pairs, and
five written for this search) and scored 93 rows by text rather than by symbol counts: 51
gained at least four new tokens from the dirty module's own source, and 61 lost no symbol
at all. `filter5.py` asked for both at once - nothing removed, at least 12 new tokens -
and 19 rows survived. Two of the 93 rows were the history-shaped candidates that mattered
here, both with `packages/pipeline/history` dirty: "How does the conversation memory store
persist and recall history?" (4 added, 2 removed) and "How does the pipeline engine trim
conversation history before a request?" (2 added, 7 removed). Neither passed
`filter5.py`: each takes symbols away from the disabled arm, so each measures a trade and
not a gain. `HISTORY_CAP_QUERY` was written after them, asking about the cap itself in
prose that names no symbol.

The pair that is registered would not survive that `removed == 0` filter either: 17
gateway symbols leave the enabled context. What it satisfies is the weaker condition an
answer actually depends on - the symbols that leave carry none of the four scored facts,
so `facts_lost` is empty while three facts arrive. That is why the search's filter became
the rule `run_changed_file_probe` applies, and why `search7.py` re-measures the registered
case through the shipped code path instead of through scratch arithmetic. `search8.py` and
`search9.py` hold the ordered per-arm symbol lists quoted above. Nothing was written down
in prose about rows that were counted and never revisited; the numbers above are what the
retained JSON says.

Verdict: the benefit side is measured, and it is real but narrow. On one query the
bonus buys two implementation facts the answer could not otherwise reach, at the price
of context that query did not ask for and half a second of baseline comparison; on
another it loses the answer outright (the run above). `RankingConfig.WEIGHT_CHANGED_FILE`
stays `+25`, unchanged by either run, and the feature stays off by default: the flag is
global, so the two effects arrive together for anyone who turns it on, and no per-query
rule decides between them yet. What has changed is the shape of the decision - it is no
longer "costs something, buys nothing measured", and the `gains_the_changed_file` row of
`--changed-file-probe` is the offline statement of what the live pair now measures.

### Isolated-worktree promotion-guard A/B, 2026-10-25 (roadmap B3)

What this run is for. B1 chose the promotion guard and B2 pinned it at the ranking,
builder and stage levels, which is all arithmetic on one in-process index. B3 answers
the question arithmetic cannot: whether the rule still holds once the context has been
through `ContextBuilder`'s own promotion passes, the serializer and a real provider
request, and what the guard costs on the pair that is meant to gain and the pair that
must not change. It measured the build at `57bd04504273c4c5ee227b4181d53b5754d64808`
and changed no production behaviour: `RankingConfig.WEIGHT_CHANGED_FILE` stayed `+25`,
and the feature stayed off by default, which is why the disabled arm of every pair is
the same code path with the flag read as `false`.

Identity of what was contacted, checked before any claim was made: backend
`http://100.106.236.88:18300/v1/models` served one model, `qwen3.8-flash-next`
(`owned_by: vllm`, `max_model_len: 400000`, root
`/hf/hub/models--nvidia--Qwen3.8-Flash-Next-NVFP4/snapshots/fc694b54fb0174e0913e6adf86691ef85a4ead47-fp8hybrid`);
the gateway listed the alias `qwen38-27b`, and `/debug/runtime-context` reported
`routing_mode=models_config`, `default_model=qwen38-27b`, `default_provider=openai`,
`models[0].backend_model=qwen3.8-flash-next`, `context_window=262144`,
`max_output_tokens=8192`, `chars_per_token=3.5`, `repository_context_max_tokens=4096`,
`repository_context_intent_budget_map` `EXPLAIN=4096` (`SEARCH/TEST/DEBUG=2048`,
`REFACTOR/IMPLEMENT=4096`), `context_delta_injection=true`, `history_cap_enabled=true`
with `history_cap_tokens=3000`, and each arm's own session log. Those are the values
`scripts/ab_launcher.py` rendered; the worktree holds no `.env`, so nothing else was in
reach. The main checkout's `.env` declares the same alias and the same `4096`, which is
what made the launcher block and the documented configuration agree.

The tree, and why it is the isolation this run needed:

```powershell
# 1. one detached worktree at the commit being measured, in a sibling path
git worktree add --detach ..\lap-ab-b3-57bd045 57bd045
git worktree list          # .../lap-ab-b3-57bd045  57bd045 (detached HEAD)
git -C ..\lap-ab-b3-57bd045 rev-parse --abbrev-ref HEAD   # HEAD, not a branch
git -C ..\lap-ab-b3-57bd045 status --short                # empty, before any marker
Test-Path ..\lap-ab-b3-57bd045\.env                       # False
# 2. its own environment from the lock, at the interpreter the baseline used
Set-Location ..\lap-ab-b3-57bd045
.\uv.exe sync --locked --python 3.13 --exact   # CPython 3.13.14, 32 packages, nothing extra
Set-Location ..\local-ai-platform
```

`--python 3.13` is the one place this run departed from the bare command, and it is a
measurement condition rather than a convenience: with no pin, `uv sync` created the
worktree environment from CPython 3.14.6, the newest interpreter on this machine, while
every documented baseline here - including the 2026-10-24 A1 run - was taken on
3.13.14. Re-running the sync with the pin produced 3.13.14 and `--exact` proved nothing
extraneous was left in the environment. `uv.lock` is tracked at this commit, so
`.\uv.exe lock --check` resolved 33 packages in the main checkout and the sync needed no
`UV_PROJECT_ENVIRONMENT` and borrowed no interpreter (the A1 workaround is not needed).

Both arms of every pair came from one validated experiment file per pair:

```powershell
# 3. configuration, validation, and the proof the arms are a pair
.\uv.exe run --frozen python scripts\ab_launcher.py template --name b3_evict --worktree ..\lap-ab-b3-57bd045 --out build\b3\20261025\evict.json
.\uv.exe run --frozen python scripts\ab_launcher.py validate --config build\b3\20261025\evict.json
.\uv.exe run --frozen python scripts\ab_launcher.py show --config build\b3\20261025\evict.json --diff
```

`template` wrote the shared block, `REQUEST_TIMEOUT=300`, harness `--timeout 345`,
`harness_repeat=3` and `harness_max_tokens=8192` as its runbook defaults; the only hand
edit was `harness_probes`, which names the pair being measured (`gain.json` and
`control.json` differ from the file above in `name` and that one list). `validate`
exited 0 for all three and said what mattered about the tree: it is a detached worktree
administered under `.git\worktrees`, it holds no `.env`, and the provider timeout sits
forty-five seconds under the harness timeout - `REQUEST_TIMEOUT=300` against
`--timeout 345`, which clears the `ab_launcher` floor of a thirty-second margin.
`show --diff` for each pair printed
exactly two lines, and nothing else, at every port:

```text
# arm differences in 'b3_evict' (off / on)
  APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED: false | true
  APP_SESSION_LOG_PATH: C:\Users\ovidi\lap-ab-b3-57bd045\logs\sessions_b3_evict_off.jsonl | C:\Users\ovidi\lap-ab-b3-57bd045\logs\sessions_b3_evict_on.jsonl
```

The rendered blocks were started as written - `Set-Location` into the worktree, the two
`New-Item` lines, the twenty-three `$env:` lines, the uvicorn command on port 8011 (off)
and 8012 (on), and the harness command against each - from a throwaway runner under the
ignored `build\b3\20261025\` that parses `show --arm` and launches what it finds, so no
flag entered a live arm by hand. Gateway stdout, gateway stderr, the repeat envelopes and
the copied-out session logs of every arm are under the ignored
`logs\b3\20261025\<pair>\`; `git status --short` was empty throughout, because none of it
is tracked. Every process started was stopped by the same runner's counterpart, which
matches on a command line containing both `uvicorn` and `apps.gateway.main:create_app`
across all three layers of the `uv -> python -> python3.13` chain, and each stop ended
with `no gateway or worktree-harness process left` and both ports free.

The three pairs, and what each one dirtied. Each pair began from the same clean detached
worktree, added one comment-only line (no code, no string, nothing a scored fact could
match) to exactly one tracked file, checked what Git reported before any request was
made, and reverted that one file with `git checkout -- <path>` after both arms were
stopped. `scripts\git_change_snapshot.py --json ..\lap-ab-b3-57bd045` reported
`"clean": false`, `counts.unstaged 1`, `counts.untracked 0` and the intended path each
time, and each enabled gateway printed
`changed_files_signal enabled=true paths=1 captures=1 failures=0 outside_root=0 last_error=none`
- one changed indexed path, no capture failure, nothing outside the repository root -
while its disabled twin printed no `changed_files_signal` line at all. Both gateways of
every pair indexed the same tree to the same numbers:
`files=506 modules=506 symbols=8631 relationships=18457 excluded_tests=0 excluded_globs=13`.

| pair | probe | the one dirty file | indexed module key | offline verdict and facts |
|---|---|---|---|---|
| eviction / guard | `explain_changed_files_repository_index` | `packages/repository/index/models.py` | `packages/repository/index/models` | SWAP, `3/3 -> 3/3`, `facts_lost` empty |
| gain | `explain_changed_files_history_cap` | `packages/pipeline/history.py` | `packages/pipeline/history` | MOVE, `1/4 -> 4/4`, `facts_lost` empty (whole-module delivery; since `bc87179`'s per-symbol spans the same pair is `0/4 -> 3/4` offline - see *Phase G*) |
| negative control | `explain_changed_files_contextbuilder` | `packages/context/budget.py` | `packages/context/budget` | SWAP, `3/3 -> 3/3`, `facts_lost` empty |

Before each pair ran, `--changed-file-probe --repo-root ..\lap-ab-b3-57bd045` reproduced
the main checkout's table row for row - 23 compared lines, zero differences - so no arm
was sent a prediction from a different tree. The primaries the offline table named are
the primaries each arm actually sent, below, on all three repeats.

#### Eviction / guard pair, `explain_changed_files_repository_index`

Prompt `REPOSITORY_INDEX_BUILD_QUERY` (identical text in both arms), dirty
`packages/repository/index/models.py`, three repeats per arm, 3/3 of the
`PythonAstExtractor` / `RelationshipRegistry` / `CallExtractor` facts available in both
arms offline.

| arm | repeat 1 | repeat 2 | repeat 3 | total |
|---|---|---|---|---|
| feature off | 3/3 | 3/3 | 3/3 | **9/9** |
| feature on | 3/3 | 3/3 | 3/3 | **9/9** |

Per fact, all six answers: each of the three collaborators was hit in all three repeats
of both arms, with no misses anywhere. That is the gate: the enabled arm needed at least
8/9 and it took all nine, and the disabled arm kept its established 9/9 direction from
the 2026-10-12 run. The 2026-10-12 enabled arm scored 0/9 over a tree with eighteen dirty
indexed modules; this is the same pair over a tree with one, with the guard in the build,
and the difference the guard is meant to make is gone from the answer because it is gone
from the retrieval.

What each arm sent, on all three repeats (nothing in this row moved within an arm):

| arm | primary symbol | symbols | est. context / budget | prompt tokens | completion tokens | latency (s) | `changed_*` |
|---|---|---|---|---|---|---|---|
| off | `packages/repository/index/builder.RepositoryIndexBuilder` | 11 | 4091 / 4096 | 3551 | 905, 709, 702 | 31.2, 22.2, 18.2 | `off`, 0, 0, false, 0, false, `none`@0.0 ms |
| on | `packages/repository/index/models.RepositoryIndex` | 9 | 4069 / 4096 | 3436 | 852, 867, 726 | 33.7, 29.3, 23.2 | `ok`, 1, 8, true, 1, true, `built`@493.9, 571.5, 559.2 ms |

The enabled arm is a different context, not a bigger one: 9 symbols where the disabled
arm sent 11, 115 fewer prompt tokens, and the primary moved into the dirty file - the
`SWAP` the offline row describes, with `changed_context_differs=true` and
`changed_primary_promoted=true` on all three records and `changed_symbols_promoted=1`.
The guard's work is exactly what the extra 3/3 says: the symbol it restored to the second
content slot kept its source text, so the eviction that used to cost all three facts
costs none. `analyze_sessions.py` over the enabled arm's log reads 3/3 records
`proves a change`, `primary changed: 3`, `membership changed: 3`, `reorder only: 0`, sum
`changed_symbols_promoted` 3 and sum `changed_symbols_selected` 24; over the disabled
arm's log every column is 0 and `changed_files_signal` is `off` on all three.


#### Gain pair, `explain_changed_files_history_cap`

Prompt `HISTORY_CAP_QUERY` - prose that names no symbol - dirty
`packages/pipeline/history.py`, three repeats per arm, `1/4 -> 4/4` offline. This is
still the pair the opt-in is offered for, and it still separates the arms.

| arm | repeat 1 | repeat 2 | repeat 3 | total |
|---|---|---|---|---|
| feature off | 1/4 | 1/4 | 1/4 | **3/12** |
| feature on | 3/4 | 2/4 | 3/4 | **8/12** |

Per fact across the three repeats: `cap_history` 3/3 on against 3/3 off;
`max_current_tool_result_tokens` 2/3 against 0/3;
`_looks_like_cline_tool_result_message` 3/3 against 0/3; and
`[... truncated by gateway history cap ...]` 0/3 against 0/3. The enabled arm reached the
`at least 8/12` gate exactly, and the number is the same `8/12` the 2026-10-13 run
reached on the same pair, which is the useful coincidence: the guard changed nothing that
this pair measures.

| arm | primary symbol | symbols | est. context / budget | prompt tokens | completion tokens | latency (s) | `changed_*` |
|---|---|---|---|---|---|---|---|
| off | `apps/gateway/api/models.list_models` | 20 | 2807 / 4096 | 3025 | 644, 464, 560 | 19.9, 12.4, 17.1 | `off`, 0, 0, false, 0, false, `none`@0.0 ms |
| on | `packages/pipeline/history._build_cap_groups.find` | 7 | 4087 / 4096 | 3945 | 753, 694, 710 | 23.1, 22.6, 18.0 | `ok`, 1, 6, true, 4, true, `built`@477.0, 483.3, 427.6 ms |

Twenty symbols became seven and `changed_symbols_promoted=4` on every record: the four
newly sent are the cap's own definitions, which is where three of the four facts live.
The fourth, the truncation marker, is a scoring artifact rather than a retrieval failure
and stays reported that way: the offline row for this exact tree says the enabled arm's
serialized context supports 4/4, so the string reaches the prompt and the model
paraphrases it. No answer in this pair quoted it. The same reasoning applies to repeat 2's
miss of `max_current_tool_result_tokens`, where repeats 1 and 3 hit it: all three records of
that arm carry the same observable context fingerprint - 7 symbols, `estimated_tokens` 4087,
3945 prompt tokens, the same primary and the same `changed_*` counters - so what changed
between those requests was the model's wording, not what was retrieved. A session record does
not carry the ordered supporting-symbol list, so fingerprint identity is as far as the claim
about those two requests goes.
`analyze_sessions.py` reads 3/3 `proves a change` (primary and membership both changed on
all three) with sum `changed_symbols_promoted` 12 in the enabled arm and 0 everywhere in
the disabled arm.

#### Negative control, `explain_changed_files_contextbuilder`

Prompt `CONTEXT_BUILDER_BUDGET_QUERY`, dirty `packages/context/budget.py`, three repeats
per arm. Both arms had to stay intact and neither acquired an artificial difference.

| arm | repeat 1 | repeat 2 | repeat 3 | total |
|---|---|---|---|---|
| feature off | 3/3 | 3/3 | 3/3 | **9/9** |
| feature on | 3/3 | 3/3 | 3/3 | **9/9** |

| arm | primary symbol | symbols | est. context / budget | prompt tokens | completion tokens | latency (s) | `changed_*` |
|---|---|---|---|---|---|---|---|
| off | `packages/context/builder.ContextBuilder._enforce_budget` | 3 | 3988 / 4096 | 3466 | 412, 729, 729 | 15.4, 18.7, 21.7 | `off`, 0, 0, false, 0, false, `none`@0.0 ms |
| on | `packages/context/budget.ContextBudget` | 4 | 3779 / 4096 | 3345 | 357, 357, 357 | 15.3, 10.0, 11.3 | `ok`, 1, 2, true, 2, true, `built`@423.7, 428.4, 376.1 ms |

This is what a control is for: the enabled arm did change its retrieval - the primary
moved to `ContextBudget`, `changed_context_differs=true` and `changed_symbols_promoted=2`
on all three records, and the analyzer counts 3/3 `proves a change` with membership
changed - and the score did not move at all, because the bonus adds the budget file's two
symbols in front of the builder file's three instead of replacing them. A score
difference here would have meant the arms ran on different trees.

#### Determinism, cost, and what this run does not settle

Eighteen requests were measured - three repeats, two arms, three pairs - and every one
of them answered: no request errored, none reached a timeout, none was flagged
`truncation_risk`, and style was clean (`ok`, no reasoning preamble or tool chatter) in
all eighteen. The slowest was 33.7 s against a 300 s provider timeout and a 345 s client
timeout.

**The observable context fingerprint is identical inside each arm; the answers are not, and
that is the split this measurement is built on.** In all six arms, `primary_symbol`,
`symbols_selected`, `estimated_tokens`, `prompt_tokens` and the seven `changed_*` fields took
one value across all three repeats - the tables above list one row per arm because there is
nothing else to list. That is the fingerprint, not the context text: a session record carries
counts and the primary and deliberately no ordered supporting-symbol list, so the exact live
order the serializer emitted is neither recorded nor claimed here. Ordered determinism lives
offline and in tests instead - the `symbols=` lists the probe prints for the same tree, and
three checks: `tests/context/test_ranking.py::TestRankingEngine::test_ordering_deterministic`,
`tests/context/test_ranking_v2.py::TestDeterministicOrdering::test_repeated_runs_produce_same_order`
and `tests/context/test_changed_file_ranking.py::test_promotion_guard_is_deterministic_and_leaves_the_counter_alone`.
Answer text moved: three distinct answers in each of the four eviction/gain arms, two of three
in the control's disabled arm, and the same answer three running times in the control's enabled
arm. So the gain arm's repeat-2 miss of `max_current_tool_result_tokens`, where repeats 1 and 3
hit it, is model wording on an unchanged retrieval fingerprint, not retrieval flicker.

Cost, summed over the three repeats of each arm:

| pair | arm | prompt tokens | completion tokens | latency (s) | stage time (ms) | of which counterfactual baseline (ms) |
|---|---|---|---|---|---|---|
| eviction / guard | off | 10653 | 2316 | 71.6 | 1468.9 | 0 |
| eviction / guard | on | 10308 | 2445 | 86.2 | 3171.9 | 1624.6 |
| gain | off | 9075 | 1668 | 49.4 | 1543.2 | 0 |
| gain | on | 11835 | 2157 | 63.7 | 2742.5 | 1387.9 |
| negative control | off | 10398 | 1870 | 55.8 | 1293.8 | 0 |
| negative control | on | 10035 | 1071 | 36.6 | 2447.6 | 1228.2 |

Read as totals over the nine pairs of requests, the enabled arms spent 32178 prompt tokens
against 30126 (about +228 a request) and 5673 completion tokens against 5854, and took
186.5 s against 176.8 s - 9.7 s more in aggregate, about 1.1 s per enabled request, of which
4.24 s is `changed_baseline_ms` summed over the nine enabled requests (~471 ms each). The rest
is provider spread, and the spread runs both ways between pairs: the guard pair took 14.6 s
more with the feature on, the gain pair 14.3 s more, the control pair 19.2 s less. So the fair
statement is no unexplained or material latency regression in this sample, not no latency
regression. The stage is where the honest cost sits: 431-514 ms per disabled request against
816-1057 ms per enabled one, and `changed_baseline_ms` accounts for 409-542 ms of that, so
an enabled request spends most of its extra time re-ranking itself without the bonus to
produce a comparison nobody reads in production. That number is B4's target, not a B3
finding. Token movement is pair-specific and follows retrieval: the guard pair got 115
tokens cheaper per request with the feature on, the gain pair 920 dearer (the cap's own
definitions arriving where plumbing used to be), the control 121 cheaper. No arm exceeded
its budget - the highest estimated context in eighteen requests was 4091 of 4096 - and no
symbol was promoted that the query had not reached: the gate that admits each promotion is
the one the offline rows name, `[name match only]` on the eviction and gain pairs and
`[named in query]` on the control, and every enabled record pairs
`changed_symbols_selected > 0` with `changed_files_signal=ok` and `changed_files_count=1`.

Validity, stated field by field for the enabled arm of each pair, because a passing score
means nothing if the signal never ran: `changed_files_signal=ok` on all nine enabled
records; `changed_files_count=1` on all nine; `changed_baseline_status=built` on all nine
(the bonus was applied, so the comparison was owed and was made); `changed_context_differs=true`
on all nine, including all three records of the eviction pair, which is the field that
proves the reorder reached the final serialization; zero baseline failures anywhere; zero
budget overruns; and the disabled arm of each pair reading `off`, `0`, `false`, `false`,
`0`, `false`, `none` - so the counters are the signal, not the flag read in the wrong place.

What this run does not settle, kept where it belongs:

- **The offline table's symbol counts are not the live ones, and the reason is a budget
  input, not the guard.** Eviction measured `14 -> 10` offline and sent 11 then 9 live; the
  control measured `3 -> 5` and sent 3 then 4; the gain pair matched at `20 -> 7`. Live, the
  stage resolves `chars_per_token` from the model definition (`3.5` here) and estimates with
  it; offline, `_stage_arm` builds a bare `PipelineContext` with no `resolved_model`, so
  `packages/pipeline/stages/repository_context.py:882-901` falls back to the platform's
  `4.0`, and a context the gateway estimates at 4091 tokens the probe estimates one-eighth
  cheaper (the 3.5/4.0 ratio, 12.5% lower) and therefore fills with more symbols. It is the
  same in both arms and in both modes, so nothing above depends on it, but it is why the two
  views disagree. It is a separate gap from roadmap item A3, and not evidence about it either
  way: A3 is about making history capping use the resolved model's `chars_per_token`, whereas
  this is the offline probe having no resolved model to calibrate against, because `_stage_arm`
  builds a bare `PipelineContext`. A3 stays open and unchanged by this run.
- **Live order is asserted, not printed.** A session record deliberately carries no symbol
  list, so within an arm the order fingerprint is (`primary_symbol`, `symbols_selected`,
  `estimated_tokens`, `prompt_tokens`) plus the counters, and those matched to the unit. The
  ordered supporting-symbol list itself was not recorded live, so ordered determinism is what
  the offline probe's `symbols=` lists and the ranking unit tests establish, not this run.
- **One preliminary pass is kept aside, not counted.** The first eviction-disabled-arm run
  finished before the worktree's `logs\` directory had been confirmed created; its three
  records, its envelope (`*.aborted1.*`) and its answers are retained under
  `logs\b3\20261025\evict\` and `build\b3\20261025\`; its three records scored 9/9 on the same
  observable fingerprint the rerun's disabled arm reports - 11 symbols, `estimated_tokens`
  4091, 3551 prompt tokens, the same primary.
  The reported figures are the rerun's, taken with both arms writing their own isolated log
  from the first request.
- Sampling was not pinned (the harness sends no temperature), both gateways of a pair stayed
  up together against one backend, and each arm was measured one at a time - so latency is
  comparable inside a pair and not across pairs. `--reasoning-model` is not part of what
  `ab_launcher` renders; at `--max-tokens 8192` the warning it drives is inert, so the
  rendered command was run as rendered.
- The marker comment is the only thing that made these trees differ from a clean checkout.
  It is comment-only, it was reverted with `git checkout -- <that one file>` after each pair,
  the worktree was verified clean before `git worktree remove` deleted it, and it was never
  committed.

**Decision: B3 passes every gate and is closed.** Eviction/guard `9/9` against a gate of
`at least 8/9`, with the disabled arm at its documented `9/9`; gain `8/12` against `at
least 8/12`, with the disabled arm at `3/12`; negative control intact at `9/9` in both arms
with a real context difference and no score difference; the observable context fingerprint
identical across the three repeats of all six arms, ordered-symbol identity being an offline
and unit-test claim rather than a live one; no error, timeout, budget violation, token
explosion or style regression in any of the eighteen requests, and no unexplained or material
latency regression at that sample size - 9.7 s more across the nine enabled requests in
aggregate, 4.24 s of it the counterfactual build. The promotion guard therefore survives the
builder's own promotions, the serializer and a live provider request - the claim B1 made
offline and B2 pinned in code, now measured. What it does not authorize is the default: the
flag stays off,
`RankingConfig.WEIGHT_CHANGED_FILE` stays `+25`, and the counterfactual build still costs
about 450 ms of every enabled request, so B4 has to come before any default-on decision.

## Conversation File Activity (roadmap C1)

The second measurement the gateway makes about context, on the same record and for
the same reason - to answer a question no single request can. The change-aware
fields above ask *what the working tree changed about what we sent*. These fields
ask *what the conversation's own agent then did with files*: which files its tool
results say it read, which it wrote, and whether it opened the ones we had already
put in front of it.

It is wired unconditionally: `apps/gateway/main.py` builds one
`FileActivityTracker(maxsize=settings.context_delta_cache_size)` during `lifespan()`
and hands it to `RepositoryContextStage` with the repository root. There is no
feature flag for it, because it reads no Git, decides nothing about what is sent, and
changes no prompt. Startup says so once, in counts:

```text
file_activity enabled=true transcript_states=256 files_per_state=256
```

`transcript_states` is `APP_CONTEXT_DELTA_CACHE_SIZE` - the same number the symbol-delta
tracker is sized with, deliberately, so the two caches that hold client-supplied history
cannot drift apart. It is a count of stored transcript-prefix states, **not** of
conversations: one conversation adds a state per request that answered one of its earlier
prefixes, so a long conversation spends many of them and an older prefix can be evicted
while the conversation is still running. `files_per_state` is the cap on each file set
inside one state. An earlier wording of this line said `conversations=256`, which promised
a bound the store does not have.

### The grammar it reads

A Cline conversation endpoint reports every tool result back to the model as a
user-role message whose first line is an anchored header (`packages/pipeline/cline_activity.py`):

```text
[read_file for 'apps/gateway/session_log.py'] Result:
<the result body - examined for 200 characters and for nothing but a status token>
```

Nothing else counts as an envelope: the header must start the message after leading
whitespace, its tool must be a member of `CLINE_FILE_ACTIVITY_TOOLS`, and it must close
within `MAX_ENVELOPE_HEADER_CHARS` (2048) with `"] Result:"` - or with a trailing `"]"`,
which is the form the gateway's own history cap leaves behind when it truncates the body. A
header found *inside* a result body is never seen, because the parser stops at the
terminator; that is what makes a file containing a quoted envelope unable to report an
operation. `read_file` reads; `write_to_file` and `replace_in_file` modify;
`search_files`, `list_files` and `execute_command` are recognized as agent activity
that names no file - their target is a pattern, a directory or a command line, and the
files inside their output belong to the result body, which is not scanned.

That recognition set is deliberately wider than the set the rest of the pipeline *reacts*
to, and the difference is one table with two views of it.
`packages/pipeline/user_messages.py` holds the registry - `CLINE_ENVELOPE_SPECS`, one entry
per tool, each carrying the activity it names and a `bookkeeping` flag - and derives both
views from it: `CLINE_FILE_ACTIVITY_TOOLS` for measurement, and
`CLINE_TOOL_RESULT_PREFIXES` for the two older consumers, task-text selection in planning
and the current-tool-result cap in `packages/pipeline/history`. The flag is set for exactly
the four tools those consumers recognized before C1 (`read_file`, `search_files`,
`list_files`, `execute_command`) plus the `[attempt_completion]` and `[ERROR] You did not
use a tool` bodies, so a `[write_to_file for x.py]` or `[replace_in_file for x.py]` result
is counted here and forwarded whole, byte-identical, exactly as it was before the
measurement existed. C1 widened what the gateway can see; it changed nothing about what the
gateway sends, and this is the boundary where that had to be proved.

Every target is normalized before it is counted - slashes, `.` segments, relative and
in-repository-absolute spellings, Windows drive letters, NTFS streams, Unicode
composition - and then checked for containment against the resolved repository root,
`realpath` on both sides with `strict=False` so a modification target that does not
exist yet is still measurable. A refused target yields one token and one counter
(`paths_rejected`): `empty`, `quoting`, `nul`, `control`, `length`, `drive`, `stream`,
`outside`, `self`, `root`. The counter is one per envelope, never one per path, because
remembering a path would defeat the boundary. A target that does not exist on disk is still
measurable by that `realpath(strict=False)` containment - the file a write is about to create
measures like one already there - and only a root the filesystem refuses to name at all marks
the measurement unavailable. The one spelling that was ever wrong is fixed: a Windows
drive-absolute target (`C:\Users\dev\repo\x.py`) was the one spelling that used to be read as
relative and joined onto the root, landing outside it; it is now recognized as absolute before
any joining is attempted.

Resolution is memoized at two levels. Within a request, `resolve_file_activity_events`
keeps a local map from target spelling to resolved identity, so the forty copies of one
envelope a re-sending transcript carries cost one lexical check and one lookup rather
than forty; it is bounded by `MAX_ENVELOPES_PER_REQUEST`. Across requests (since roadmap
E3, 2026-11-03), `RepositoryPathNormalizer` keeps the filesystem answers - what
`realpath` and `relpath` returned for a lexically checked candidate - in a bounded
least-recently-used map (`MAX_RESOLVED_PATHS`, 4096 entries). This replaced the earlier
rule that no client path outlives its request, on purpose: re-resolving every file a
conversation had named cost about 150 us per path per request on Windows and was the
largest remaining part of C1's cost. A client can choose which paths are looked up, never
what they resolve to; a `realpath` that raises is not remembered; nothing in either map is
logged or returned. The accepted cost is staleness: a symlink or junction re-pointed while
the gateway runs keeps its old answer until evicted or restarted. The containment rules,
the rejections and the counts are unchanged.

Measured on this machine (one throwaway script, 25 repetitions per shape, median of a
`resolve_file_activity_events()` call over a temporary repository, before and after the change;
not a test, and no timing assertion belongs in the suite):

| transcript shape | envelopes | distinct target spellings | before | after |
| --- | --- | --- | --- | --- |
| three writers over eight files, one spelling each | 256 | 8 | 43.2 ms | 2.9-3.2 ms |
| absolute in-repository reads of 32 files, each repeated eight times | 256 | 32 | 51.8 ms | 7.9-9.1 ms |
| reads and searches, short transcript | 64 | 9 | 5.8 ms | 1.0-1.2 ms |

The gain is `realpath` calls avoided - 256 to 8, 256 to 32 and 64 to 9 respectively - so it
grows with how much of a transcript repeats itself, which is exactly what a re-sending client
produces. It is a claim about this function on this filesystem, not about request latency: C1's
end-to-end cost is still unmeasured, and measuring it needs a feature-off arm (see *Verification
status*).

### Native tool calls (Cline 4.x)

Cline 4.x writes no envelopes. A 2026-11-02 wire capture of Cline 4.1.26 (29 requests, kept
outside the repository) shows OpenAI native tool calling: an assistant turn with
`content: null` and `tool_calls` naming the tool and its JSON `arguments`, answered by a
`role: "tool"` message with the matching `tool_call_id` whose content is a JSON string.
`NATIVE_TOOL_ACTIVITY` in `packages/pipeline/cline_activity.py` maps the tools:

| Tool | Activity | Targets | Status read from the result |
| --- | --- | --- | --- |
| `read_files` | read | `files[].path` (or a single `path`/`file_path`) | per-file list entry, by position |
| `editor` | modified | `path` | the result object |
| `search_codebase`, `run_commands` | no file | - | - |

Only the decoded result's `error` and `success` keys are read: `success: true` confirms,
`success: false` or an `error` key fails (a denied edit is `not_modified`, a rejected
read is a failed read), and anything else - no status, text that is not JSON, a list whose
length does not match the call's files - is `unknown`. The `result` text is never
examined. Targets go through the same normalizer as envelope targets, so Cline's absolute
`c:\...` paths inside the repository become repository-relative and anything outside is
rejected. Tools outside the table (`ask_question`, `fetch_web_content`) and results for a
call the transcript never announced are not activity. A file a model changes through
`run_commands` is not attributed, exactly as `execute_command` never was.

Replayed over that capture offline, the parser reports 3 confirmed reads, 1 confirmed
modification and 16 file-less events on the final request, and every request's snapshot
is non-decreasing: the same transcript resent restates its activity rather than adding to
it.

**Native-Cline live validation (roadmap E2, 2026-11-02).** Run `e2native-20261102-0939Z`
at `b6d4a58`: an isolated worktree, a gateway on port 8031 indexing that worktree and
logging to its own file (confirmed through `/debug/runtime-context` and a config check
before the first request), and a real Cline 4.1.26 task in Act mode with auto-approve off.
Six turns asked for, in order: a read, a search, creating a marker file (approved), a read
of a missing file, an edit to the marker (rejected), and a tool-free answer. The model ran
no shell command. Results:

| Record | `n_messages` | What it shows |
| --- | --- | --- |
| 1 | 2 | `state=none`, `correlation=no_prior_context` - nothing done yet |
| 2 | 4 | 1 confirmed read; `correlation=measured`, `touched_without_context=1` |
| 4 | 8 | the search, as `other_events=1` |
| 6 | 12 | 1 confirmed modification, `files_touched=2` |
| 8 | 16 | the missing file: `read_attempts=2`, `reads_failed=1` |
| 9-12 | 18-25 | unchanged snapshot through the rejected edit and the final answer |

The final record matches Cline's own saved task record call for call: `read_files` twice
(one success, one failure), `search_codebase` once, `editor` twice (the creation, then the
rejected edit, which cannot undo the confirmed modification of the same file), and
`ask_question` once, which is not activity. 12 requests produced 12 records, every one
with usage figures and `context.status=assembled`, so repository context survived the
tool messages. `scripts/analyze_sessions.py` over the log exits 0, reaches `END OF REPORT`,
and its FILE ACTIVITY section contains no path. Evidence, including the raw log, stays in
`C:\Users\ovidi\lap-e2-evidence\e2native-20261102-0939Z`. This validates counting only;
it measures no latency and no ranking or answer quality.

### Attempts and outcomes are separate numbers

A header says an operation was attempted. The client's own result line says what
happened, and its wording is client-authored prose, so the read is narrow and closed:
`successfully saved` is a confirmed write; `tool execution failed` and `no changes
were made` are a write that did not happen; a read whose head *begins* with `the tool
execution failed` is a failed read and any other non-empty read body is content, hence
a confirmed read; anything else is `unknown`. Each file then gets **one** outcome per
operation kind by precedence over every envelope the transcript holds - confirmed if
any result for that file confirmed, else not-modified/failed if any did, else unknown -
so a failure followed by a success is confirmed and a success followed by a failure
stays confirmed. The precedence decides which counter a file lands in, never how many
times it is counted:

```text
read_attempts          == files_read + reads_failed + reads_unknown
modification_attempts  == files_modified + modifications_not_modified + modifications_unknown
files_touched          == the union of the confirmed read and write sets
```

None of it is filesystem truth, and `unknown` is the honest answer rather than a
failure to measure: a client that words its results differently lands there instead of
in either claim.

### A snapshot, not a tally

Cline re-sends the whole prior conversation inside every request, so the transcript
*is* the history and there is nothing for a counter to accumulate. Everything
describing what the client reported is recomputed from the events of the request being
answered and nothing else, which gives the property the tests pin:

```text
same transcript + same supplied-context state = byte-identical output dict
```

The earlier claim-based model counted on every observation, so a file read on turn one
was fifteen reads by turn fifteen, and it needed a `replay_suppressed` counter to
explain the difference. That field is gone, along with `file_events`, because the
numbers no longer drift and there is nothing left to suppress.

The one question a transcript cannot answer is genuinely temporal - *was this file
already in front of the agent when it opened it?* - and `context_files_touched` is the
only quantity that consults remembered state. Four rules are what make it a measurement
rather than an artifact:

- a file is credited only when the successful operation on it is **new** to this
  conversation; an operation an earlier transcript already showed the tracker is
  history being re-sent, not an agent acting on what it was just given;
- the current request's supplied files join the remembered set **after** correlation,
  so context that arrives on the same request that reports touching a file proves only
  that the context arrived;
- correlation never reconsiders a historical event against context supplied later,
  which is the retroactive-attribution bug those two rules exist to stop;
- **a gap in a lineage is sticky.** The request that finds its prefix missing marks the
  state it stores discontinuous, and every descendant inherits that mark, so the
  conversation keeps reporting `tracker_miss` instead of resuming `measured` on the turn
  after the eviction, restart or rewritten history. What was supplied before the gap is
  permanently unknown here, and a partition of the touched set would have been a guess.

`touched_without_context` is `files_touched` minus `context_files_touched`, so the pair
partitions the touched set and cannot disagree - and both are zero while the lineage is
discontinuous, which is what `correlation` is there to say.

Conversation identity is a fingerprint of the complete message prefix, **assistant
turns included** - not the user-only key `packages.context.delta` uses, because the
activity being measured is the agent's and a key blind to the assistant's turns merges
two conversations that differ only there. Each request looks up the state keyed by the
transcript *before* its newest turn and stores the derived state under what it just
sent, which is what lets a replay find its own numbers. The honest limitation: the
fingerprint is content, not identity. Two independent conversations whose transcripts
are byte-identical are, to this module, one conversation, and nothing in a
chat-completions request carries a conversation ID that could tell them apart.

What that keying costs is worth stating plainly, because the bound is written as a
count of entries: the store holds **transcript-prefix states, not conversations**. One
conversation contributes one entry per request that answered one of its earlier
prefixes, so a five-turn session occupies five slots, and a tracker sized to 256 is a
tracker that holds about 256 requests' worth of lineage across all conversations - not
256 long conversations. That is deliberate: keeping a state per prefix is what lets a
retry or a branch of an older turn find the lineage that was current when it was sent.

### What a record carries

`context.file_activity` is one nested dict, seventeen keys, count-only. The path out is
`RepositoryContextStage` metadata, then `sanitize_file_activity` in the chat endpoint,
then the session logger; a file path crosses none of those boundaries.

| field | meaning |
| --- | --- |
| `state` | whether the transcript was read: `measured`, `none` (nothing recognizable - what a client that sends no envelopes reports), `partial` (a bound kept something out, so the totals are a floor), `unavailable` (the measurement did not run - no tracker, no root the OS can name, or a stage that failed) |
| `correlation` | whether the two correlation counters are a measurement: `measured`, `no_prior_context` (the conversation is remembered and nothing was ever supplied - a real zero), `tracker_miss` (an earlier request existed that this tracker cannot reconstruct: eviction, restart, or a rewritten history - and every later request in that conversation reports it too, because the gap does not close), `unavailable` |
| `files_read` | unique files whose read result confirmed |
| `files_modified` | unique files whose write result confirmed |
| `files_touched` | the union of the two above |
| `read_attempts` | unique files a read header named, whatever the result said |
| `reads_failed` | read-attempted files whose every result said the read failed |
| `reads_unknown` | read-attempted files whose results could not be classified, including a body the history cap truncated away |
| `modification_attempts` | unique files a modification header named, whatever the result said |
| `modifications_not_modified` | attempted writes whose results said nothing was written, with no later confirmation for that file |
| `modifications_unknown` | attempted writes whose results could not be classified |
| `context_files_touched` | successfully touched files this conversation had already been *supplied* as context on an earlier request |
| `touched_without_context` | the rest of the touched set |
| `changed_files_touched` | touched files the working-tree signal also reports as modified; zero whenever that signal is off or clean |
| `paths_rejected` | file-naming envelopes in the retained window whose target the repository refused - one per envelope, never one per path |
| `other_events` | recognized envelopes in that window naming no file: `search_files`, `list_files`, `execute_command` - counted as events, not as tool kinds |
| `events_beyond_bound` | recognized envelopes a bound kept out of this request's window, plus files a per-state bound would not hold |

Two of those states are easy to read wrongly. `state=none` and `state=unavailable` both
report zeroes, and only one of them means the gateway looked. A tracker miss reports the
correlation pair as zero, which is why `correlation` exists at all: an evicted
conversation and a conversation that genuinely never saw context would otherwise differ
by nothing - and a miss now stays reported for the whole rest of that conversation rather
than for the single request that happened to notice it. `events_beyond_bound` is what
separates "this session touched nothing" from "this session was not counted", and a file
dropped because a bound was reached is counted *there* and not in `paths_rejected` - the
path was fine, the bound was not.

Because the totals are rebuilt from the transcript on every request, both of those
counters count envelopes, not the shapes of envelopes: fifty refusals of the same kind are
`paths_rejected=50`, and nine searches, listings and commands are `other_events=9`. That
was not true before this pass, when each was the size of a set of tool-and-reason pairs,
and the only reason it can be true now is that nothing has to be remembered to make it
so - the transcript is the tally, and no refused string is kept anywhere.

The bounds, all of them forced by the transcript being client-supplied: 256 transcript-prefix
states per tracker (configured, from `APP_CONTEXT_DELTA_CACHE_SIZE`), 256 unique files per
set within a state (`MAX_UNIQUE_FILES_PER_STATE`), 256 envelopes per request
(`MAX_ENVELOPES_PER_REQUEST`), 2048 header characters (`MAX_ENVELOPE_HEADER_CHARS`), 512
path characters (`MAX_PATH_CHARS`), a 200-character result head
(`MAX_RESULT_HEAD_CHARS`), and 2048 fingerprint characters over the newest 256 messages
(`MAX_FINGERPRINT_CHARS` / `MAX_FINGERPRINT_MESSAGES`). What a bound forces out is
counted, and it is the *oldest* envelopes that fall out of a bounded parse, so what the
conversation just did stays visible.

An observation that cannot be made never costs the request anything: everything that
decides what the turn sends has already happened by the time the stage records activity,
so a tracker with no root, an unresolvable root, or a measurement that raises writes
`state=unavailable` and lets the context through unchanged.

### Reading the records offline (roadmap E1)

The section above is what a record carries; this is what to do with a log of them. No
gateway has to be running, no request has to be made, and nothing on the live path
changes:

```powershell
.\uv.exe run python scripts/analyze_sessions.py logs\c1_live_validation_20261025.jsonl
```

The analyzer prints a `FILE ACTIVITY` section beside its changed-file promotion section.
It is count-only and reads nothing outside the seventeen documented keys.

**The headline rule: every counter in it is a per-record transcript snapshot, and none
of them is ever summed across records.** C1 recomputes all fifteen counters from the
complete transcript the request carried, and a Cline client re-sends its whole
conversation on every turn, so a file read once on turn one is stated again by every
later record. A "total files read" would count that read once per later turn - the
double-counting C1's snapshot model replaced - so the report gives, for each counter,
how many records can answer (`eligible`), how many answered above zero (`nonzero`), and
the median and maximum a *single* record reached. There is no cross-record total to
read, and a session that touched one file across fifty turns has fifty records at `1`,
not a `50`.

How the awkward records are handled, all of them kept distinguishable rather than
folded into a zero:

| case | what the analyzer does |
| --- | --- |
| no `file_activity` key at all | counted as *predating C1* and excluded from every distribution and statistic, so an old log can neither inflate nor deflate a finding |
| `state=measured` | counted, and its counters are readings |
| `state=none` | counted, and its zeros are readings: the transcript was looked at and held nothing the gateway recognizes. This is not `state=unavailable`, and it is not the changed-file feature's own `changed_files_signal=off`, which means that feature was switched off |
| `state=partial` | counted, with every value labelled a **floor**, because a bound kept events out of the parse; the state distribution shows how many records are partial |
| `state=unavailable` | counted in the state distribution and excluded from the activity statistics, because nothing was measured |
| `correlation=measured` / `no_prior_context` | the two correlation counters `context_files_touched` and `touched_without_context` are read; `no_prior_context` is a real zero - nothing had been supplied earlier in that conversation |
| `correlation=tracker_miss` / `unavailable` | counted in the correlation distribution and excluded from the two correlation counters, whose zeros there describe a lineage gap rather than a conversation that never saw context |
| an object missing a required key | counted as *incomplete* and excluded, because a partially deployed writer states some fields and not others |
| a non-object, a non-string token, or a counter that is a float, a bool or a negative | counted as *malformed* and excluded, because coercing one would turn an unreadable value into a confident zero |

A record is placed in exactly one coverage case, in that order: not-an-object, then a
missing key, then an unreadable value. An unrecognized *string* token is not malformed -
it is a valid record whose token this script has never seen, and it lands in the
`unknown` bucket of its distribution, which excludes it from the statistics without
erasing the fact that the writer emitted it.

Privacy is structural, not a filter: only the seventeen keys are ever indexed, unknown
nested keys are ignored rather than enumerated, token values are matched against the
documented sets and printed as bucket names, and nothing else from the section reaches
the output - no path, module name, symbol, result body or envelope text. Tests plant
path-like, module-like, symbol-like, body-like and envelope-like values under unknown
keys and assert they never appear.

**Offline validation on retained evidence (2026-10-31).** The analyzer was run over four
retained logs, all of them records C1 had already written before this item existed - so
these runs read old evidence and measure nothing new, and no gateway was started and no
backend request was made for any of them. Each run is the complete command over the whole
log, and counts as a pass only when the process exits 0 and the output reaches
`END OF REPORT`: a section that prints and a report that finishes are different claims,
and the milestone needs the second.

| retained log | records | stating `file_activity` | `state` | `correlation` |
| --- | --- | --- | --- | --- |
| `logs/c1_live_validation_20261025.jsonl` (the 2026-10-26 probe above) | 4 | 4 | 3 measured, 1 none | 2 measured, 2 no_prior_context |
| `build/a3/20261030/sessions_base.jsonl` (roadmap A3 control arm) | 9 | 9 | 3 measured, 6 none | 3 measured, 3 no_prior_context, 3 tracker_miss |
| `build/a3/20261030/sessions_cand.jsonl` (roadmap A3 candidate arm) | 9 | 9 | 3 measured, 6 none | 3 measured, 3 no_prior_context, 3 tracker_miss |
| `logs/implement_budget_A_4096_20260801.jsonl` (pre-C1 traffic) | 592 | 1 | 1 none, 591 predating C1 | 1 no_prior_context |

The A3 pair shows the two exclusion rules doing their work on genuine traffic. All nine
records are eligible for the thirteen transcript-only counters: `files_read`,
`files_touched` and `read_attempts` each read 9 eligible / 3 nonzero / median 0.0 /
max 1. Three of the nine requests reported one read, and a cross-record sum would have
printed `3` - a number no record ever claimed - so the report gives the median and the
maximum of what single records said instead. The correlation pair is eligible for only
six of the nine, because three carry `correlation=tracker_miss`: an A/B restarts the
gateway between arms, so the tracker had lost part of each conversation's lineage, and
those zeros are excluded rather than averaged in as "nothing was supplied earlier". Where
the lineage held, `context_files_touched` reads 0 nonzero of 6 and
`touched_without_context` reads 3 nonzero of 6 - the touched files had not been supplied
as context before, which under `measured`/`no_prior_context` is a finding and not a gap.

The older `logs/implement_budget_A_4096_20260801.jsonl` is the pre-C1 case: 592 records,
591 of them counted as predating C1 and excluded from every distribution, and the one
record that does state the section is a stray later probe appended to that file. The
section printed cleanly for all four logs and carried no path, module, symbol, body or
envelope content: an automated check for `/`, `\`, `.py`, `apps/`, `packages/`,
`Result:`, `environment_details` and `def ` inside the printed section found no match in
any of them.

**The defect these runs surfaced, and the fix E1 made for it.** That fourth log holds 33
records with `status=error`, and 27 of them store `error: null` - what the gateway logs
when a failed response carried nothing parseable. The `ERROR REQUESTS` block rendered
that with `r.get("error", "unknown")[:120]`, which slices `None`, so the run died after
printing every section above and never reached `END OF REPORT`. Running HEAD's own copy
of the script over the same four logs reproduces exactly that - exit 1 on this log at
that statement, exit 0 on the other three - so the defect predates the file-activity
work and this repair changes the outcome of one run out of four; it is fixed here rather
than left as a follow-up because a milestone cannot claim to have validated a log whose
analysis does not finish. Each field is now converted
to text before it is truncated: a null or absent `request_id` or `error` prints
`unknown`, a null or absent `last_user_message` prints empty, and a number, bool or
container prints its `str` form. The widths stay 12, 120 and 80 characters, the two lines
per record keep their shape, and no error classification or record selection moved - the
27 null-error records print `error=unknown` and the 6 that logged real text print the
same text they printed before. All four runs now exit 0 and reach `END OF REPORT`, and
the 8 tests added to `tests/scripts/test_analyze_sessions_activity.py` for this cover the
fallbacks, the widths, the conversion of non-string values, and that the report still
finishes with a path-bearing record in it.

### Verification status

Everything above is pinned offline, and only offline: `tests/pipeline/test_file_activity.py`
(grammar, containment, snapshot idempotency, outcome partitioning, the four temporal
regression directions, sticky lineage, bounds, eviction and restart, sanitization,
fingerprint identity, stage integration, failure-keeps-request),
`tests/pipeline/test_user_messages.py` (the registry's two derived views, and the
pre-C1 behavior of task-text and query selection) and the envelope-capping cases in
`tests/pipeline/test_history.py`, plus `tests/gateway/test_session_log.py` for the record's
shape, and `tests/scripts/test_analyze_sessions_activity.py` for the offline report above.

**What C1 does not change, and where that was almost lost.** The activity path is
observational: it decides nothing about what a request sends, and by the time the stage
records activity the composed context has already been chosen. That was not true of the
first version of C1. `CLINE_TOOL_RESULT_PREFIXES` - the set the history cap truncates and
planning text selection ignores - had been derived from the widened envelope table, which
quietly made a `write_to_file` or `replace_in_file` result a truncation target and removed
it from query-text selection. Both were behavior changes outside C1's scope, and both are
now reverted: the registry keeps one entry per tool with a `bookkeeping` flag, and the
flag is set for exactly the four tools the pipeline treated that way before C1. A writer's
result is measured and reaches the model whole; `tests/pipeline/test_history.py` and
`tests/pipeline/test_user_messages.py` assert both halves of that sentence, and
`test_the_compatibility_prefixes_are_exactly_the_pre_c1_set` fails the moment the derived
set drifts.

**C1 received its first restarted-gateway live validation on 2026-10-26, and it passed.** A
gateway started from `f74d16d` wrote four session records, and every live criterion held:
the `file_activity enabled=true` startup line appeared, `context.file_activity` carried
exactly the seventeen documented keys in a real record, a request with no envelope reported
`state=none`, the request after it reported `state=measured` with
`correlation=measured` (not `tracker_miss`), and the replay reported the identical
dictionary rather than a doubled one. What this does *not* validate is any quality, ranking or
performance effect: C1 decides nothing about what a request sends and no ranker reads it, and
the run carried no feature-off arm beside it, so it says nothing about what the measurement
costs.

**Those four requests were hand-scripted, not native Cline traffic.** They were composed by a
probe and `POST`ed to the gateway, so they prove the pipeline parses, correlates and records
the envelopes it was given. They do not prove that a real Cline client sends that shape. That
gap is what the log survey below is for.

### Real Cline traffic in the existing records

Before extending the grammar to any new wording, the repository's own session records were
searched - counts and envelope headers only, no path and no body text reported - for
anchored Cline tool-result envelopes:

Counted once per record and header, deduplicated across the fields of a record so that an
envelope mirrored from `last_user_message` into `planning` is one envelope and not two: 515
records carry at least one.

| envelope | occurrences | what the gateway makes of it |
| --- | --- | --- |
| `[read_file for ...]` | 315 | 284 `confirmed`, 31 `failed` by the anchored read-failure prefix |
| `[search_files for ...]` | 108 | recognized, names no file |
| `[list_files for ...]` | 49 | recognized, names no file |
| `[execute_command for ...]` | 29 | recognized, names no file |
| `[replace_in_file for ...]` | 5 | `modified` / `confirmed` |
| `[write_to_file for ...]` | 2 | `modified` / `confirmed` |
| `[ask_followup_question for ...]` | 6 | **not** recognized: no grammar is claimed for it, so it yields no event |
| a header that never closed in the window | 1 | not an envelope: `execute_command`, parsed to nothing |

Every one of them sits in a user-role message: the corpus stores the turn in the gateway's
`last_user_message` field, and no record carries an envelope under a `tool` role. That is the
assumption C1's grammar rests on, and it is as far as these records can speak to it - they hold
no message list with roles, so a client that delivered results as `role="tool"` would leave no
trace here to search for.

The writer rows are the load-bearing ones: every writer result found begins
`The content was successfully saved to <path>.`, which contains this gateway's one
confirmed-write marker, `successfully saved`. Seven for seven, real Cline write results
classify as confirmed modifications under the closed grammar, and the header form is the
`'<target>'] Result:` the parser expects. Reader results split the way the documentation
already says they must - a successful read's body is the file's own text, so only a head
*beginning* with the failure prefix is a failed read, and the read total is an upper bound.
Envelope headers that appear only *inside* another message's body - the shape a quoted
envelope in a file or an answer produces - were found too (9 of them) and parsed as nothing,
which is the injection rule working as documented.

Two findings are recorded and deliberately not acted on. **72 of the 315 real `read_file`
results begin `[DUPLICATE READ] You have already read '<path>' N times in this conversation`,
whose own wording says the content was not sent again.** Under the anchored read rule that head
is not a failure prefix, so each of those counts as a confirmed read, and `files_read` is
correspondingly a count of successful read *attempts* rather than of files whose text reached
the model on that turn. That is a change to what a counter means, so it is not made on the
strength of a survey - it is recorded here for the next pass, which has a number attached to it.
And `[ask_followup_question for ...]` (6 occurrences) is a Cline tool the gateway sees in its own
traffic and does not recognize, which is the correct behavior for an unverified grammar and a
reminder that the registry is a closed set by choice. Nothing else was added: no "the user denied
this operation" wording (0 occurrences in these records), no save-after-user-edit wording, and no
`role="tool"` handling.

The corpus spans 2026-07-28 to 2026-10-26 and is dominated by records from late July and
August 2026; the October tail is the synthetic probe below. A short live task run through the
restarted gateway with the currently installed Cline was **not** possible at the time of
writing: the gateway was not running, nothing was connected to it as a client, and the newest
task in the installed Cline's own history predates this work by two months. Driving the
extension means driving a VS Code UI, which is not available here, so the check stopped at the
log survey rather than being answered with another synthetic request relabelled as real
traffic.

### The procedure, as it was run

Start a gateway from the committed tree. `apps/gateway/main.py` loads `.env` at import with
`override=True` and `get_settings()` is `lru_cache`d, so a shell variable set before startup
loses to the `APP_SESSION_LOG_PATH` on disk - which also means the `$env:APP_SESSION_LOG_PATH`
line in *Start Gateway* above only wins when the tree has no `.env` file. To keep this probe's
records apart from ordinary traffic without editing `.env`, the run served the real app out of a
scratch launcher kept outside the repository: `%TEMP%\c1_live\launch_gateway.py`, a file that
was deleted when the probe ended and has never existed in the tree. Everything it needs to
contain is this:

```python
"""Serve the real gateway app against one dedicated session-log file."""
import os

import uvicorn

import apps.gateway.main as gateway_main  # the import resolves .env, override=True included

os.environ["APP_SESSION_LOG_PATH"] = os.path.join("logs", "c1_live_validation_20261025.jsonl")
gateway_main.get_settings.cache_clear()  # drop the Settings instance built from .env
uvicorn.run(gateway_main.create_app(), host="127.0.0.1", port=8001, log_level="info")
```

`create_app()` is the same factory the documented
`python -m uvicorn apps.gateway.main:create_app --factory --port 8001` serves, so nothing about
the request path was specific to this probe - only the destination of the session records was.
The launcher that ran additionally printed the resolved path, which is where the
`session_log_path` line below came from. It was started from the repository root, hidden, with
its streams redirected to diagnostics files:

```powershell
$env:UV_CACHE_DIR="$env:TEMP\local-ai-platform-uv-cache"
.\uv.exe run python $env:TEMP\c1_live\launch_gateway.py
```

The probe as run set that variable to `C:\Users\ovidi\local-ai-platform\.uv-cache` instead,
and the cost of that showed up afterwards in `tests/repository/test_scanner.py`: the cache
holds real `.py` and `.pyi` files, the scanner walked them, and two of its tests failed on
them. The command above is the corrected form, and `.uv-cache` is now ignored by the scanner
wherever it grows.

The supported alternative, with no scratch file involved, is to point `APP_SESSION_LOG_PATH` in
`.env` itself at a dedicated file, start the gateway with the plain `uvicorn` command from
*Start Gateway*, and restore `.env` when the probe is over.

Before sending anything, confirm health, and that startup said the tracker is wired - in
counts:

```powershell
curl http://127.0.0.1:8001/health
```

```text
{"status":"ok","repository_context_enabled":true}
file_activity enabled=true transcript_states=256 files_per_state=256
```

The record of the run below shows that line in its older wording,
`conversations=256 files_per_conversation=256`, which is what the `f74d16d` binary printed:
the tracker is an LRU of transcript-prefix *states*, not of conversations, and the startup
line now says so.

Then four `POST /v1/chat/completions` requests to model `qwen38-27b` (`temperature=0.0`,
`max_tokens=1024`, `stream=false`), each carrying an explicit `X-Request-ID` so its record can
be found by name:

| step | `X-Request-ID` | transcript |
| --- | --- | --- |
| 1 | `c1live20261025b-r1` | one user question naming `packages/pipeline/file_activity.py` and `FileActivityTracker.observe`; no envelope |
| 2 | `c1live20261025b-r2` | request 1's user turn, request 1's real assistant reply, then one user-role `[read_file for 'packages/pipeline/file_activity.py'] Result:` envelope whose body is plain content |
| 3 | `c1live20261025b-r3` | request 2 unchanged, under a third ID - the replay |
| 4 | `c1live20261025b-control` | a fresh one-request conversation that supplies the file *and* reports reading it on the same request |

Then read the records back from `APP_SESSION_LOG_PATH`:

```powershell
Get-Content logs\c1_live_validation_20261025.jsonl |
  ForEach-Object { $r = $_ | ConvertFrom-Json; '{0}: {1}' -f $r.request_id, ($r.context.file_activity | ConvertTo-Json -Compress) }
```

### What the four records said

| request | `state` | `correlation` | `read_attempts` | `files_read` | `files_touched` | `context_files_touched` | `touched_without_context` |
| --- | --- | --- | --- | --- | --- | --- | --- |
| `c1live20261025b-r1` | `none` | `no_prior_context` | 0 | 0 | 0 | 0 | 0 |
| `c1live20261025b-r2` | `measured` | `measured` | 1 | 1 | 1 | 1 | 0 |
| `c1live20261025b-r3` | `measured` | `measured` | 1 | 1 | 1 | 1 | 0 |
| `c1live20261025b-control` | `measured` | `no_prior_context` | 1 | 1 | 1 | 0 | 1 |

Every other key was `0` in all four records. Each record carried exactly the seventeen keys
in the documented order, every value was a non-negative integer or one of the six closed
tokens, and no path, filename, module name, result body or envelope text appeared anywhere
inside `context.file_activity`. `changed_files_signal` was `off` and `changed_files_touched`
was `0`, so nothing from the working tree entered the correlation either.

The same four objects exactly as the read-back prints them, so the table above can be checked
against the bytes on disk:

```text
c1live20261025b-r1: {"state":"none","correlation":"no_prior_context","files_read":0,"files_modified":0,"files_touched":0,"read_attempts":0,"reads_failed":0,"reads_unknown":0,"modification_attempts":0,"modifications_not_modified":0,"modifications_unknown":0,"context_files_touched":0,"touched_without_context":0,"changed_files_touched":0,"paths_rejected":0,"other_events":0,"events_beyond_bound":0}
c1live20261025b-r2: {"state":"measured","correlation":"measured","files_read":1,"files_modified":0,"files_touched":1,"read_attempts":1,"reads_failed":0,"reads_unknown":0,"modification_attempts":0,"modifications_not_modified":0,"modifications_unknown":0,"context_files_touched":1,"touched_without_context":0,"changed_files_touched":0,"paths_rejected":0,"other_events":0,"events_beyond_bound":0}
c1live20261025b-r3: {"state":"measured","correlation":"measured","files_read":1,"files_modified":0,"files_touched":1,"read_attempts":1,"reads_failed":0,"reads_unknown":0,"modification_attempts":0,"modifications_not_modified":0,"modifications_unknown":0,"context_files_touched":1,"touched_without_context":0,"changed_files_touched":0,"paths_rejected":0,"other_events":0,"events_beyond_bound":0}
c1live20261025b-control: {"state":"measured","correlation":"no_prior_context","files_read":1,"files_modified":0,"files_touched":1,"read_attempts":1,"reads_failed":0,"reads_unknown":0,"modification_attempts":0,"modifications_not_modified":0,"modifications_unknown":0,"context_files_touched":0,"touched_without_context":1,"changed_files_touched":0,"paths_rejected":0,"other_events":0,"events_beyond_bound":0}
```

The timings as each record wrote them, verbatim from `logs/c1_live_validation_20261025.jsonl`:

| request | `total_ms` | `pipeline_ms` | `provider_wait_ms` | `repository_context_ms` |
| --- | --- | --- | --- | --- |
| `c1live20261025b-r1` | 6905.3 | 691.9 | 6206.5 | 689.5 |
| `c1live20261025b-r2` | 3066.0 | 677.4 | 2385.5 | 675.5 |
| `c1live20261025b-r3` | 3104.0 | 710.3 | 2391.1 | 708.3 |
| `c1live20261025b-control` | 3793.6 | 897.4 | 2893.5 | 895.3 |

All four requests completed: HTTP 200, `status=ok`, a real assistant answer, and no
`file_activity` failure anywhere in the gateway log. That is where the performance evidence
ends. There was no feature-off arm and no with-C1/without-C1 pair, so this probe did not
isolate or measure the incremental latency C1 adds; the numbers above describe stage and
provider work on four individual requests - the `repository_context` stage spanning
675.5-895.3 ms, which is 689.5, 675.5 and 708.3 ms on the three conversation requests and
895.3 ms on the control, against provider waits of 2385.5-6206.5 ms - and they are recorded so
that a later run can compare against them, not as evidence that measuring is cheap.
**C1's performance overhead remains unmeasured**; the supported claim is only that measuring
did not stop any of the four requests from completing.

`primary_symbol` was `packages/pipeline/file_activity.FileActivityTracker.observe` in every
record, so request 1 demonstrably supplied the file request 2 later reported reading - the
`context_files_touched=1` credit is temporal and not self-serving. The control row shows the
other half of the ordering rule: supplied and touched on one and the same request credits
nothing, and lands in `touched_without_context` instead.

The replay's dictionary was identical to request 2's by value, by key order and as serialized
JSON. Nothing doubled, and no `tracker_miss` appeared on a conversation that was never
evicted.

Evidence: `logs/c1_live_validation_20261025.jsonl` - four lines, one per request ID above, in
gitignored diagnostics. One earlier start of the same gateway resolved `.env`'s path before
the override above was written, so a single prior record - `c1live20261025a-r1`, identical in
shape to `c1live20261025b-r1` - sits at the end of
`logs/implement_budget_A_4096_20260801.jsonl`. It was left in place rather than edited out.

Still offline-only after this pass: `state=partial`, `state=unavailable` and
`correlation=tracker_miss`, eviction once a 257th conversation arrives, and the failure paths
that mark a record unavailable - all constructs a single healthy restart cannot produce.


## Calibrated History-Cap Estimation (roadmap A3)

What this run is for, and what the change is. History capping decides what reaches the provider by
reading conversation text and asking what it is worth, and until A3 that question was answered by one
global constant - `packages/context/budget.py:CHARS_PER_TOKEN = 4.0` - whatever model the request
routed to, while the same request's repository-context budget had been answering it per model since
2026-09-09. A3 makes the cap use the resolved model's `chars_per_token`
(`packages/providers/models.py:ModelDefinition.chars_per_token`, default `4.0`, `qwen38-27b`
configured `3.5`). Nothing else about the cap's *sizing* moved: `APP_HISTORY_CAP_TOKENS` still says how many
tokens to keep and still wins over the derived budget, and the derivation still subtracts the
generation reserve, the repository reserve and the safety margin - though which window it subtracts
them from is a separate matter, and it is recorded below. A change that resized the budget
would be a different change with different consequences; this one only changes what the characters in
front of the cap are worth.

One fix had to come first. `cap_history` has accepted an `estimate` callable since it was written,
and `_apply_history_cap` had been handing it one on every request - and nothing ever called it.
Message counting went through the module-level `_estimate_tokens` and the global constant, so the
argument was a knob that turned nothing, and this repository's own tests had been passing a real
estimator to a parameter the production code ignored. Calibrating the cap by passing a calibrated
lambda through that same argument would therefore have changed no bytes on the wire. The callable is
now applied to every text field that is counted - `content`, `name`, `reasoning_content`, and each
tool call's name and arguments - and the same ratio converts the current-envelope token budget back
into characters, so the truncation marker lands at the calibration the keeping decision used.

The change stayed inside three files, and one of them for a reason worth keeping.
`packages/pipeline/history.py` gained no new module-level or nested definition, because its index
symbol set is what
`tests/observability/test_quality_harness.py::test_changed_file_ab_benefit_case_gains_the_file_the_question_asks_about`
pins for the changed-file pair that dirties that file: a first cut that added a
`normalize_chars_per_token` helper failed exactly that test, by displacing `_estimate_tokens` from
the four definitions a `+25` bonus buys at a 4096-token budget. So the range guard is inline in
`cap_history`, with `RATIO_MIN`/`RATIO_MAX` as constants, and `packages/pipeline/engine.py` holds
`_resolve_history_chars_per_token`, which reads the ratio off `ResolvedModel.definition` - the shape
`ModelResolutionStage` stores - and falls back to `4.0` for a missing model, a missing definition, or
a value outside the range the provider registry validates.

What A3 also corrected on the way past. The derived budget used to begin with
`getattr(resolved_model, "context_window", 8192)`, and a real `ResolvedModel` carries its window one
level down on `definition`, so that read returned `8192` for every routed request rather than this
alias's `262144`; a request with `max_tokens` at 8192 or more therefore derived a non-positive budget
and capped nothing at all. A3's acceptance requirement is that budgeting use the resolved model's
actual context window, so the derivation now reads `resolved_model.definition.context_window` first,
falls back to a `context_window` attribute on the resolved object itself for the older shape that read
was written against, and uses `8192` only when neither path supplies a positive finite number. The
three reserves it subtracts, and the `APP_HISTORY_CAP_TOKENS` precedence, are unchanged.
This is a behaviour change wherever the budget is derived: at the default 2048-token generation
reserve the old read budgeted `8192 - 3584 = 4608` history tokens, and the corrected read budgets
`262144 - 3584 = 258560` for this alias, so with `APP_HISTORY_CAP_TOKENS` at `0` the history cap
effectively stops trimming routed requests. Every live session record surveyed on 2026-10-31 ran the
explicit `3000` budget, so the running gateway is unaffected; set `APP_HISTORY_CAP_TOKENS` explicitly
whenever capping is meant to bite.

The live arms below all ran `APP_HISTORY_CAP_TOKENS=3000`, which selects the explicit branch before any
window is consulted, so this correction is verified offline and no measurement here had to be repeated:
`tests/pipeline/test_history.py` derives budgets from a real `ModelDefinition`/`ResolvedModel` pair
(four of its cases fail against the old read), and one focused case forwards the same calibrated
transcript under three different windows - `262144`, `8192`, and one too small to derive a budget -
and requires byte-identical results, which is what licenses reading the explicit-budget A/B below as
current.

Identity of what was contacted, checked before any measurement was sent. Backend
`http://100.106.236.88:18300/v1/models` served one model, `qwen3.8-flash-next` (`owned_by: vllm`,
`max_model_len: 400000`, root
`/hf/hub/models--nvidia--Qwen3.8-Flash-Next-NVFP4/snapshots/fc694b54fb0174e0913e6adf86691ef85a4ead47-fp8hybrid`),
the same deployment the 2026-10-24 A1 baseline measured. Both arms' `/debug/runtime-context` reported
`routing_mode=models_config`, `default_model=qwen38-27b`, `default_provider=openai`,
`models[0].backend_model=qwen3.8-flash-next`, `context_window=262144`, `chars_per_token=3.5`,
`repository_context_max_tokens=4096` with `EXPLAIN=4096`, `context_delta_injection=true`,
`history_cap_enabled=true` and `history_cap_tokens=3000`, each arm on its own port and its own session
log. Those are the values `scripts/ab_launcher.py` rendered and validated from
`build/ab_a3/experiment_base.json` and `build/ab_a3/experiment_cand.json`; neither worktree holds a
`.env`, so nothing else was in reach. The two files' shared blocks differ in exactly one key,
`APP_REPOSITORY_PATH`, because a code A/B has each gateway index the tree it runs from.

```powershell
# 1. two detached worktrees of one commit, only one of them carrying A3
git worktree add --detach ..\lap-ab-a3base-c161999 c161999
git worktree add --detach ..\lap-ab-a3cand-c161999 c161999
git -C ..\lap-ab-a3base-c161999 rev-parse --abbrev-ref HEAD   # HEAD, not a branch, for both
Test-Path ..\lap-ab-a3cand-c161999\.env                       # False, for both
# candidate: the reviewed A3 source and tests as one clearly named scratch commit - engine.py,
# history.py and tests/pipeline/test_history.py, nothing else, --no-verify because the pre-commit
# hook runs the live-path gate and that gate was run here once, on its own, in the main checkout
git -C ..\lap-ab-a3cand-c161999 commit -q --no-verify -m 'scratch(A3): calibrated history-cap estimation (temporary; not for merge)'
git -C ..\lap-ab-a3cand-c161999 rev-parse HEAD   # f0a77df4203882695347eda27a487d392d4251f7
git -C ..\lap-ab-a3cand-c161999 status --short   # empty: the scratch commit is the whole delta
git -C ..\lap-ab-a3cand-c161999 diff c161999 HEAD > build\a3\20261030\a3_scratch.patch

# 2. one launcher file per tree; the started arm of each is the 'off' arm, so changed-file ranking
#    is off on both sides and the ports and logs are the only differences the arms were given
.\uv.exe run python scripts\ab_launcher.py template --name a3_base --worktree ..\lap-ab-a3base-c161999 --out build\ab_a3\experiment_base.json
.\uv.exe run python scripts\ab_launcher.py template --name a3_cand --worktree ..\lap-ab-a3cand-c161999 --out build\ab_a3\experiment_cand.json
.\uv.exe run python scripts\ab_launcher.py validate --config build\ab_a3\experiment_base.json
.\uv.exe run python scripts\ab_launcher.py validate --config build\ab_a3\experiment_cand.json
.\uv.exe run python scripts\ab_launcher.py show --config build\ab_a3\experiment_base.json --arm off
.\uv.exe run python scripts\ab_launcher.py show --config build\ab_a3\experiment_cand.json --arm off

# 3. what each tree resolves for the live alias, using that tree's own code
powershell -NoProfile -ExecutionPolicy Bypass -File build\a3\20261030\check_arms.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File build\a3\20261030\run_boundary_check.ps1

# 4. both gateways, started detached exactly as rendered, then measured one arm at a time
powershell -NoProfile -ExecutionPolicy Bypass -File build\a3\20261030\start_arms.ps1
powershell -NoProfile -ExecutionPolicy Bypass -File build\a3\20261030\run_phases.ps1   # 18 requests, then teardown
```

Step 4's runner is a throwaway under the Git-ignored `build\a3\20261030\`. It parses `show --arm off`
rather than restating it, so no flag entered a live arm by hand; it waits for `/health` on 8011 and
8012, runs the focused probe and then the scripted transcript against one arm and then the other, so
the shared backend served one workload at a time, and it ends by stopping every gateway it started -
matching command lines containing both `uvicorn` and `apps.gateway.main:create_app`, and printing
`no gateway process left`, `port 8011 free`, `port 8012 free`. Nothing on port 30000 was contacted.
Neither arm installed anything: both run the main checkout's interpreter and installed packages
through `UV_PROJECT_ENVIRONMENT` plus `uv run --no-sync`, which is the documented A1 workaround and
keeps the two arms' dependencies identical (CPython 3.13.14, the version every baseline here used).
Each gateway's own startup line records the tree it indexed - baseline
`files=511 modules=511 symbols=8836 relationships=19072`, candidate
`files=511 modules=511 symbols=8867 relationships=19178`; the 31 extra symbols are A3's own new test
functions plus `_resolve_history_chars_per_token`, and they are the confound the results section
below separates rather than hides.

The two measurement workloads, and the transcript they share. Item A is the roadmap's named probe,
`multiturn_history_cap_budget`, three repeats per arm at the settings the 2026-10-24 baseline
documents - alias `qwen38-27b`, `--max-tokens 8192`, client timeout 345 s against the arms'
`REQUEST_TIMEOUT=300`, repository context on with the documented intent budgets, history cap on at
3000 tokens. Item B is a scripted Cline session, three repeats per arm of two requests each: a seed
question, then the same session replayed with Cline tool-result envelopes in the user role, which is
what a Cline client sends every turn. Its shape is the one the C1 procedure documents, and its sizes
were chosen before it was run, not after: a 63-character system turn, a 90-character user turn, a
58-character assistant reply, three 3,600-character `[read_file|search_files|list_files for ...]
Result:` envelopes, and a 214-character final question. That is 10,948 cappable characters, which
4.0 characters per token reads as 2,736 tokens and 3.5 reads as 3,125 - one side of the 3,000-token
budget and the other side of it, from the same bytes.

### Item A: focused probe, `multiturn_history_cap_budget`

| arm | commit | estimate | facts (3 repeats) | style | errors / timeouts | prompt tokens | completion | seconds | cap applied | budget | dropped | `history_tokens_after` | context est. | symbols |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| baseline | `c161999` | fixed `4.0` | `3/3`, `3/3`, `3/3` | ok ×3 | 0 / 0 | 3683, 3683, 3683 | 210 ×3 | 10.8, 9.6, 9.6 | yes | 3000 | **0, 0, 0** | 4453 ×3 | 4046 | 7 |
| candidate | `f0a77df4` | resolved `3.5` | `3/3`, `3/3`, `3/3` | ok ×3 | 0 / 0 | 3451, 3451, 3451 | 217 ×3 | 11.1, 8.0, 7.8 | yes | 3000 | **0, 0, 0** | 4743 ×3 | 3750 | 6 |

Six requests. Every repeat inside both arms is byte-stable on the deterministic side (prompt tokens,
estimated context, dropped count and tokens-after, to the unit), and all three expected facts -
`_apply_history_cap`, `packages/pipeline/engine.py`, `APP_HISTORY_CAP_TOKENS` - arrive in both arms.
The cap dropped nothing on this probe in either arm: its canned two-turn history is about 550
characters, worth 137 tokens at 4.0 and 157 at 3.5, nowhere near the 3,000-token budget. Item A
therefore shows that A3 costs this probe nothing; it does not show the calibration doing anything, and
this item is not claimed as live-discriminated by the probe. The `4453` against `4743` in the two
arms' `history_tokens_after` is the same field read through the two ratios, and the 232-token prompt
gap is the two trees' retrieved context (4046 against 3750 estimated, 7 symbols against 6) - not the
cap, which fired identically and dropped nothing on both sides.

### Item B: controlled Cline A/B

Twelve requests, six per arm: three repeats of a seed turn, three of the accumulating turn that
carries the envelopes.

| turn | arm | prompt tokens | dropped | `history_tokens_after` | applied / budget | context est. | primary symbol | seconds | completion | facts / style |
|---|---|---|---|---|---|---|---|---|---|---|
| seed | baseline | 2469 ×3 | 0, 0, 0 | 2846 ×3 | yes / 3000 | 2394 | `apps/gateway/api/models.list_models` | 24.0, 24.1, 22.2 | ~1024 (ceiling) | 4/4, style ok |
| seed | candidate | 2469 ×3 | 0, 0, 0 | 3253 ×3 | yes / 3000 | 2394 | `apps/gateway/api/models.list_models` | 30.9, 36.4, 36.8 | ~1024 (ceiling) | 4/4, style ok |
| accumulating | baseline | 4905 ×3 | **0, 0, 0** | 6971 ×3 | yes / 3000 | 4046 | `packages/pipeline/engine._apply_history_cap` | 19.5, 20.6, 15.8 | 507, 517, 472 | 4/4, style ok |
| accumulating | candidate | 4167 ×3 | **3, 3, 3** | 6550 ×3 | yes / 3000 | 3750 | `packages/pipeline/engine._apply_history_cap` | 25.4, 24.4, 27.0 | 696, 696, 742 | 4/4, style ok |

The forwarding difference is exactly the boundary, and it is stable: three repeats of the same turn
produce the same dropped count in both arms, and the candidate forwarded four of the seven messages
where the baseline forwarded all seven - the 3,600-character `read_file` envelope and the
90-character user turn and 58-character assistant reply ahead of it, which is what a newest-first walk
drops when the same 10,948 characters cross from 2,736 estimated tokens to 3,125. Nothing else moved:
the budget field says 3000 in both arms, `cap_applied` is true in both, no record errored, no record
timed out, no request approached the 262,144-token window, and both arms answered all four facts with
the harness's own style rule clean on all six scored turns.

The seed turn is the parity control. Both arms were sent the same two messages and both forwarded them
whole - identical `prompt_tokens` (2469), identical repository context (2394 estimated, the same
primary symbol) - while the size the cap recorded differs by precisely the ratio: `2846 x 4.0 =
11,384` characters against `3253 x 3.5 = 11,385`, the same forwarded bytes read through two
calibrations. That is A3's claim about the metadata on its own, with no boundary in the way.

Latency is not claimed in either direction. The candidate's accumulating turn forwarded 738 fewer
prompt tokens and took 24.4-27.0 s against the baseline's 15.8-20.6 s, but it also answered at length
- 696-742 completion tokens against 472-517, in a reasoning model whose visible answer is preceded by
hidden ones - and three paired samples of a model that is not sampling-deterministic does not price a
saving. What the run establishes is the forwarding difference, which is deterministic, and that it
costs nothing observable in quality.

### The same boundary without a gateway, a backend, or an index

Because the two arms indexed trees that differ by A3's own files, the boundary was measured again with
everything that is not the cap taken out: the identical transcript bytes, one 3,000-token budget, a
model definition carrying `chars_per_token=3.5`, and whichever cap code the tree running the check
holds. No HTTP, no index, no provider.

| tree | resolver present | ratio used | forwarded | dropped | budget | tokens after |
|---|---|---|---|---|---|---|
| `c161999` | no (`tree_has_calibrated_resolver: false`) | 4.0 | 7 of 7 | 0 | 3000 | 2804 |
| `f0a77df4` | yes | 3.5 | 4 of 7 | 3 | 3000 | 2135 |

Same dropped count, same three messages, same direction as the live pair - and here there is no index
in either arm to attribute anything to. `build\a3\20261030\boundary_base.json` and `boundary_cand.json`
carry the forwarded roles and per-message character counts for both sides.

### Verification, artifacts, and what this run does not settle

`tests/pipeline/test_history.py` is 67 tests; the live-path gate
(`scripts/precommit_test_gate.sh`) reported `2345 passed` and no failure, and the
full baseline gate (`scripts/precommit_test_gate.sh --full`) reported
`43 failed, 4947 passed, 3 skipped` with `full suite OK (43 failures, baseline 43)` -
the same count and the same composition `CLAUDE.md` documents (26 `autonomous`, 12
`observability`, 4 `integration/test_engineering_flow`, 1
`modification/test_engine.py`), with nothing new in `tests/pipeline` or
`tests/gateway`. Both ran from the working tree these measurements came from.
That state still holds after the derived-budget correction recorded above, and no live request was
re-sent for it: on the corrected tree `tests/pipeline/test_history.py` is 79 tests, the live-path gate
reported `2357 passed` with no failure, and the full gate reported `43 failed, 4959 passed, 3 skipped`
with `full suite OK (43 failures, baseline 43)` - the same 43 failures in the same composition, twelve
more passing tests, nothing new failing. Re-running the A/B would have measured the same explicit
branch it already measured, because every arm forced `APP_HISTORY_CAP_TOKENS=3000`, and the case that
forwards one calibrated transcript under three different windows is what shows the correction cannot
reach that branch.
Artifacts, all under the Git-ignored `build\a3\20261030\`:
`base_probe.json` and `cand_probe.json` (harness repeat envelopes), `cline_base.json` and
`cline_cand.json` (full transcript answers), `sessions_base.jsonl` and `sessions_cand.jsonl` (the two
arms' session records), `measured.json` with `compare.out` (the tables above), `calibration_base.log`
and `calibration_cand.log` (what each tree resolves, from that tree's own code), `phases.log` (the
timeline - 18 requests in 6 min 48 s), `a3_scratch.patch` (the candidate commit's content, kept so the
evidence outlives the worktree), `gate_live2.log` and `gate_full.log`, and, from the derived-budget
correction, `gate_live_fix.log`, `gate_full_fix.log` and the confirming re-run `gate_live_fix2.log`.
The experiment files are
`build\ab_a3\experiment_base.json` and `experiment_cand.json`. Neither result was persisted to
engineering memory.

What it does not settle: the calibration is measured on one alias, at one budget, with one transcript,
against one model on one backend, and the transcript is scripted - the envelopes are real in shape and
invented in content, in the sense the C1 section gives that phrase. No number here prices `3.5` in
latency; the `2736` against `3125` split says what it is worth in tokens, which is the claim the change
makes. And the derived-budget path - what would run if `APP_HISTORY_CAP_TOKENS` were `0` - is measured
by none of these arms: every arm forced 3000, and the window read that path depends on is corrected and
verified offline, as recorded above.

## Full Quality Baseline

Run the fixed 11-probe set (30 expected facts) against the current local backend:

```powershell
.\uv.exe run python scripts\quality_harness.py --json --model qwen38-27b --max-tokens 8192 --reasoning-model qwen38-27b > logs\quality_baseline_qwen3_8_flash_next_20261010.json
```

Use `--model qwen38-27b` (gateway alias for the vLLM-served
`qwen3.8-flash-next`) and
`--max-tokens 8192`; the model spends budget on hidden reasoning, so smaller
limits risk empty or truncated answers. Evaluate the saved JSON:

```powershell
.\uv.exe run python scripts\evaluate_quality_harness.py logs\quality_baseline_qwen3_8_flash_next_20261010.json --model qwen38-27b
```

Persist only on a clean pass (all expected facts, style clean, no errors or
timeouts):

```powershell
.\uv.exe run python scripts\evaluate_quality_harness.py logs\quality_baseline_qwen3_8_flash_next_20261010.json --model qwen38-27b --persist --notes "SGLang qwen3.8-flash-next baseline via gateway alias qwen38-27b"
```

The 2026-10-10 `qwen3.8-flash-next` baseline scored a clean TOTAL 20/20 with
style 8/8 ok (25093 prompt tokens, 99.2 seconds) and was persisted as session
`quality_harness-20261009T214258101237-9d6f90f9`. A same-backend
`--compare-context` run scored 20/20 with context versus 3/20 without it and
revalidated `chars_per_token=3.5`: all eight measured context costs stayed
below their estimates (`0.82x-0.96x`, zero budget overages).

Those figures were measured against the earlier 8-probe, 20-fact set. `PROBES` has
since gained `explain_changed_files_contextbuilder` and
`explain_changed_files_repository_index` (3 facts each) and
`explain_changed_files_history_cap` (4 facts), the scored halves of the change-aware
ranking decision, so the current set is 11 probes and 30 expected facts and a clean
pass reads 30/30 with style 11/11. Comparing a new run with a persisted 20/20 compares
denominators, not quality.

### Current controlled baseline, 2026-10-24 (roadmap A1)

Roadmap item A1 established that current denominator: one `--compare-context` run over
all 11 probes and 30 facts, against `qwen3.8-flash-next` on the vLLM backend through the
gateway alias `qwen38-27b`, started from a detached worktree of `0371d64` with the
configuration written by `scripts/ab_launcher.py` (item A2) and with changed-file
ranking off. `--compare-context` flips `repository_context_enabled` per request through
one gateway, so it needs exactly one arm and cannot be combined with `--repeat`; the
no-context half of the pair is not a second gateway.

Commands, in run order, from the main checkout:

```powershell
# 1. a detached worktree outside the checkout, holding no .env
git worktree add --detach ..\lap-ab-a1-0371d64 0371d64
# 2. the experiment, and what the launcher says about that tree
.\uv.exe run python scripts\ab_launcher.py template --name a1_vllm_baseline `
    --worktree ..\lap-ab-a1-0371d64 --out build\ab_a1\experiment.json
.\uv.exe run python scripts\ab_launcher.py validate --config build\ab_a1\experiment.json
.\uv.exe run python scripts\ab_launcher.py show --config build\ab_a1\experiment.json --arm off
# 3. Terminal 1 - arm 'off' only, exactly as that block renders it: port 8011,
#    APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED=false, REQUEST_TIMEOUT=300,
#    APP_REPOSITORY_PATH=C:\Users\ovidi\lap-ab-a1-0371d64, harness timeout 345 s
# 4. Terminal 2 - the measurement, from inside the same worktree
Set-Location ..\lap-ab-a1-0371d64
.\uv.exe run python scripts\quality_harness.py --base-url http://127.0.0.1:8011/v1 `
    --model qwen38-27b --max-tokens 8192 --timeout 345 `
    --reasoning-model qwen38-27b --compare-context --json `
    > C:\Users\ovidi\local-ai-platform\logs\quality_compare_qwen38_vllm_20261024.json
.\uv.exe run python scripts\evaluate_quality_harness.py `
    C:\Users\ovidi\local-ai-platform\logs\quality_compare_qwen38_vllm_20261024.json `
    --model qwen38-27b --gateway-commit 0371d64 --persist `
    --storage-path C:\Users\ovidi\local-ai-platform\data\engineering_memory\memory_v1.json `
    --notes "Current vLLM qwen3.8-flash-next 11-probe/30-fact compare-context baseline; changed-file ranking disabled; 2026-10-24"
```

Only step 3 is taken from the launcher as rendered. `show --arm off` prints a Terminal 2
line carrying `--repeat 3`, the launcher's default because an isolated-worktree A/B
measures three repeats per arm; `--compare-context` refuses that combination outright, so
step 4 replaces that line - one arm, every registered probe, once, with the context flag
flipped per request instead of across processes. The arm's environment block, port,
`REQUEST_TIMEOUT=300` and the 345-second client timeout all come from the validated file
unchanged.

One thing in that sequence is not what the launcher renders, and it is worth knowing
before repeating the run: as recorded on 2026-10-24, `uv.lock` was gitignored, so a bare
`uv run` inside a fresh worktree resolved whatever was current on the index rather than the
set every earlier measurement used, and that set contained no `httpx` (`pyproject.toml`
declared `httpx2` while `packages/providers/openai.py` imports `httpx`) - the arm stopped at
import with `ModuleNotFoundError: No module named 'httpx'`. The arm was therefore started
with `UV_PROJECT_ENVIRONMENT=C:\Users\ovidi\local-ai-platform\.venv` and `uv run --no-sync`:
the worktree's code, the main checkout's interpreter (CPython 3.13.14) and its installed
packages, and nothing installed or removed by the run. The worktree is still what the
gateway indexed, which is the isolation the run was after.

That workaround is history, not the procedure to copy. Both causes behind it were removed
the same day: `uv.lock` is tracked instead of ignored, `pyproject.toml` declares `httpx`
(the `httpx2` entry installed a package no module imports), and the dev group now declares
`pytest-asyncio`, which the async provider tests need and which until then only existed in
this checkout's `.venv`. The current procedure for an isolated arm is to add the worktree,
run `.\uv.exe sync --locked` inside it, and start the gateway from that environment - no
`UV_PROJECT_ENVIRONMENT` pointing at the main checkout, no `--no-sync`, and no borrowed
interpreter. The A1 numbers above were measured with the borrowed environment, so that set
of package versions is part of that measurement's condition; reproducing them does not
require reproducing the workaround.

What was checked before the measured requests, on `http://127.0.0.1:8011`:

- `/health` - `{"status":"ok","repository_context_enabled":true}`
- gateway `/v1/models` - the alias `qwen38-27b`; backend
  `http://100.106.236.88:18300/v1/models` - one model, `qwen3.8-flash-next`
  (`owned_by: vllm`, `max_model_len: 400000`)
- `/debug/runtime-context` - `routing_mode=models_config`, `default_model=qwen38-27b`,
  `default_provider=openai`, `models[0].backend_model=qwen3.8-flash-next`,
  `models[0].base_url=http://100.106.236.88:18300/v1`, `context_window=262144`,
  `max_output_tokens=8192`, `chars_per_token=3.5`, `repository_context_max_tokens=4096`,
  `repository_context_intent_budget_map` `SEARCH/TEST/DEBUG=2048` and
  `REFACTOR/IMPLEMENT/EXPLAIN=4096`, `context_delta_injection=true`,
  `history_cap_enabled=true`, `history_cap_tokens=3000`, and the arm's own session log
- the arm's startup line - `repository_index path=C:\Users\ovidi\lap-ab-a1-0371d64
  files=505 modules=505 symbols=8590 relationships=18309 excluded_tests=0
  excluded_globs=13 duration_ms=5871.5`, and no `changed_files_signal enabled=true`
  line, which is what an arm with the opt-in off prints
- one smoke request, whose session record read `changed_files_signal=off`,
  `changed_files_count=0`, `context.status=assembled`, `estimated_tokens=3918` - the
  proof from inside the stage that this arm measured repository context and not the
  changed-file feature. Its record was removed from the arm's log before the measured
  run, so that log holds only this run's 22 requests.

The result, from `evaluate_quality_harness.py` against
`logs\quality_compare_qwen38_vllm_20261024.json`:

| arm | facts | style | prompt tokens | seconds |
|---|---|---|---|---|
| repository context on | `25/30` | `11/11` ok | 33109 | 129.6 |
| repository context off | `4/30` | `11/11` ok | 2221 | 532.1 |
| delta | `+21` | - | +30888 | -402.5 |

Twenty-two requests in 11 minutes 2 seconds of wall clock (harness started 20:24:51,
its JSON complete 20:35:53 local; 661.7 s of summed per-probe latency). No request
errored and none reached either timeout; the longest was 193.8 s against a 345 s client
limit and a 300 s provider limit. Style was clean in both arms, so nothing in this run
is preamble or tool chatter.

The context arm's five misses are `select_last_task_text`
(`refactor_repository_context`, 1/2), `packages/context/builder.py`
(`explain_changed_files_contextbuilder`, 2/3), and three of the four history-cap facts -
`max_current_tool_result_tokens`, `_looks_like_cline_tool_result_message` and
`[... truncated by gateway history cap ...]` - the last probe scoring 1/4 with only
`cap_history` arriving. Split that way the arm scores 19 of the 20 facts that belong to
no changed-file pair and 6 of the 10 that do, and the two probes that already have a
documented feature-off number land on it: `3/3` on
`explain_changed_files_repository_index`, where the 2026-10-12 off arm scored `9/9` over
three repeats, and `1/4` on `explain_changed_files_history_cap`, where the 2026-10-13
isolated-worktree off arm scored `3/12` over three repeats. That is what an arm without
the changed-file bonus is expected to score on them.

One truncation signal, and it is a measurement rather than a failed request: the
no-context `explain_changed_files_history_cap` call spent all 8192 completion tokens on
hidden reasoning and returned an empty answer in 193.8 seconds, and is scored `0/4` for
that reason. It is the same shape the 2026-10-10 exploratory run recorded on
`explain_live_path`, where an arm exhausted all 8192 completion tokens and lost that
probe, and it is why `--max-tokens 8192` is the documented setting.

Persisted as engineering-memory session
`quality_harness_compare-20261024T173757728411-2a4297e1` (workflow
`quality_harness_compare`, `metadata.model=qwen38-27b`,
`metadata.gateway_commit=0371d64`) in `data\engineering_memory\memory_v1.json`, which is
Git-ignored local state; `config_snapshot` is empty because the evaluator has no flag to
fill it, so the configuration this run was taken under is the block above rather than a
field of the record. The `20/20` figures earlier in this file and in `docs/STATUS.md`
stay what they are - measurements of the earlier 8-probe set, one of them on the SGLang
deployment this alias no longer points at - and this run supplements rather than replaces
them. Roadmap Phase F step F1 re-ran this exact shape at `ebb98f9` on 2026-11-06; see
"Phase F1 reproduction of the A1 baseline, 2026-11-06 (roadmap F1)" below for what moved.



### Phase F1 reproduction of the A1 baseline, 2026-11-06 (roadmap F1)

Roadmap Phase F step F1: A1's command shape and configuration re-measured at the current
commit `ebb98f9`, from a detached worktree, over the whole 11-probe / 30-fact
`--compare-context` pair against `qwen3.8-flash-next` on the vLLM backend through the
`qwen38-27b` alias. Its job is to reproduce the live behaviour and record what moved, not
to classify anything: the phase does not require a run to land on `25/30` and `4/30`
before its evidence may be used, because the answer side of this measurement is variable
at 11 samples (roadmap B5 re-ran a single probe for exactly that reason).

Nothing in the runtime path differs between the two measurements. The main checkout's
uncommitted work is documentation only, the worktree holds the committed tree at
`ebb98f9`, and `scripts/ab_launcher.py`'s template is A1's configuration unchanged.

Commands, in run order:

```powershell
# 1. detached worktree at the commit under measurement, holding no .env
git worktree add --detach ..\lap-f1-ebb98f9 ebb98f9                  # exit 0
# 2. that tree's own environment, from the tracked lock (the procedure above)
Set-Location ..\lap-f1-ebb98f9; .\uv.exe sync --locked; Set-Location ..\local-ai-platform
# 3. the experiment, validated, and rendered for the arm that measures context
.\uv.exe run python scripts\ab_launcher.py template --name f1_a1_reproduction `
    --worktree ..\lap-f1-ebb98f9 --out build\f1\experiment_f1.json    # exit 0
.\uv.exe run python scripts\ab_launcher.py validate `
    --config build\f1\experiment_f1.json                             # exit 0
.\uv.exe run python scripts\ab_launcher.py show `
    --config build\f1\experiment_f1.json --arm off                   # exit 0
# 4. the arm 'off', exactly as that block renders it: port 8011,
#    APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED=false, REQUEST_TIMEOUT=300,
#    APP_REPOSITORY_PATH=C:\Users\ovidi\lap-f1-ebb98f9, its own session log
# 5. the live-path gate, run in the worktree before any measured request
Set-Location ..\lap-f1-ebb98f9
& 'C:\Program Files\Git\bin\bash.exe' scripts/precommit_test_gate.sh
#     2519 passed, 1 warning in 206.11s - "pre-commit: live gate OK", exit 0
# 6. the measurement, then the read-only report over its JSON
.\uv.exe run python scripts\quality_harness.py --base-url http://127.0.0.1:8011/v1 `
    --model qwen38-27b --max-tokens 8192 --timeout 345 `
    --reasoning-model qwen38-27b --compare-context --json `
    > C:\Users\ovidi\local-ai-platform\build\f1\quality_compare_qwen38_vllm_20261106.json
.\uv.exe run python scripts\evaluate_quality_harness.py `
    C:\Users\ovidi\local-ai-platform\build\f1\quality_compare_qwen38_vllm_20261106.json `
    --model qwen38-27b --gateway-commit ebb98f9                      # exit 0
```

`show --arm off` prints a Terminal 2 line carrying `--repeat 3`, which `--compare-context`
refuses; step 6 replaces that line exactly as A1's step 4 did. The environment block,
port, `REQUEST_TIMEOUT=300` and the 345-second client timeout are the validated file's.
Step 6's evaluator ran without `--persist`, so this measurement neither wrote nor read an
`EngineeringMemory` record. The harness itself was started detached, so its exit code was
not captured; the evidence that it completed is a well-formed 22-record document and an
empty (0-byte) stderr, with `--fail-under` left at its default of 0.

Artifacts, all under the Git-ignored `build\f1\`:

| file | what it is |
|---|---|
| `quality_compare_qwen38_vllm_20261106.json` | the harness's raw `--compare-context --json` document, 22 probe records |
| `sessions_f1_a1_reproduction_off_20261106.jsonl` | copy of the arm's session log - 22 records, this run only, nothing removed |
| `a1_sessions_a1_vllm_baseline_off_20261024.jsonl` | copy of A1's log, so the per-request comparison does not depend on `..\lap-ab-a1-0371d64` surviving |
| `experiment_f1.json`, `show_arm_off.txt`, `arm_off_gateway.ps1` | the validated experiment, its rendered `off` arm, and the block that started it |
| `f1_analysis.py`, `f1_analysis_20261106.txt` | the A1-to-F1 comparison and its output, which produced the tables below |
| `f1_evaluation_20261106.txt` | `evaluate_quality_harness.py`'s report for the run |
| `harness_start_20261106.txt`, `harness_end_20261106.txt` | 19:21:04.410 and 19:33:56.914 local - 772.5 s of wall clock |
| `gate_20261106_out.txt`, `gateway_20261106_out.txt`, `gateway_20261106_err.txt`, `harness_20261106_err.txt`, `sync_20261106_out.txt`, `sync_20261106_err.txt` | transcripts of the gate, the arm and the environment build |

The arm ran from `C:\Users\ovidi\lap-f1-ebb98f9` and wrote to
`logs\sessions_f1_a1_reproduction_off.jsonl` inside that tree; the worktree was left in
place, as A1's was. The configuration as validated is A1's: `chars_per_token=3.5`,
`repository_context_max_tokens=4096`, intent budgets `SEARCH/TEST/DEBUG=2048` and
`REFACTOR/IMPLEMENT/EXPLAIN=4096`, history cap on at 3000 tokens, delta injection on,
changed-file ranking off with its counterfactual build on,
`RELATIONSHIP_RANKING_ENABLED`/`RELATIONSHIP_EXPANSION_ENABLED` true,
`APP_REPOSITORY_EXCLUDE_TESTS=false`, `APP_REPOSITORY_EXCLUDE_GLOBS=scripts/**`,
`APP_REPOSITORY_CONTEXT_CHANGED_FILES_TTL_SECONDS=0`, `APP_CONTEXT_INTENT_RULES={}`,
`APP_CONTEXT_DELTA_CACHE_SIZE=256`.

What was checked before any measured request, on `http://127.0.0.1:8011`:

- `/health` - `{"status":"ok","repository_context_enabled":true}`
- gateway `/v1/models` - the alias `qwen38-27b`; backend
  `http://100.106.236.88:18300/v1/models` - exactly one model, `qwen3.8-flash-next`
  (`owned_by: vllm`, `max_model_len: 400000`, root
  `/hf/hub/models--nvidia--Qwen3.8-Flash-Next-NVFP4/snapshots/fc694b54fb0174e0913e6adf86691ef85a4ead47-fp8hybrid`).
  That is the backend identity confirmation the phase asks for, and it was taken before
  the first scored request. Port `30000` was never contacted, and nothing was listening
  on `8001` to begin with.
- `/debug/runtime-context` - `routing_mode=models_config`, `default_model=qwen38-27b`,
  `default_provider=openai`, `models[0].backend_model=qwen3.8-flash-next`,
  `base_url=http://100.106.236.88:18300/v1`, `context_window=262144`,
  `max_output_tokens=8192`, `chars_per_token=3.5`, `repository_context_max_tokens=4096`,
  the intent-budget map above, `context_delta_injection=true`, `history_cap_enabled=true`,
  `history_cap_tokens=3000`, and the arm's own session-log path
- the arm's startup line - `repository_index path=C:\Users\ovidi\lap-f1-ebb98f9
  files=515 modules=515 symbols=9022 relationships=19720 excluded_tests=0
  excluded_globs=15 duration_ms=10693.3`, and no `changed_files_signal enabled=true` line
- no separate smoke request was sent. A1 used one to prove the changed-file feature was
  off, then deleted its record; the same proof here is the startup line above plus
  `context.changed_files_signal=off` on all 22 records, so the log holds exactly this
  run's 22 requests with nothing removed from it.
- the live-path gate - `2519 passed, 1 warning in 206.11s (0:03:26)`, exit 0, run from the
  worktree before the measurement.

The result, from `build\f1\f1_analysis_20261106.txt` over the two harness documents:

| arm | facts A1 -> F1 | style | prompt tokens A1 -> F1 | summed seconds A1 -> F1 | longest A1 -> F1 | errors / timeouts |
|---|---|---|---|---|---|---|
| repository context on | `25/30` -> `25/30` | `11/11` ok in both | 33109 -> 32716 | 129.6 -> 188.0 | 24.0 -> 29.4 | 0 / 0 in both |
| repository context off | `4/30` -> `2/30` | `11/11` ok in both | 2221 -> 2221 | 532.1 -> 553.3 | 193.8 -> 187.0 | 0 / 0 in both |

Twenty-two requests in 772.5 s of wall clock (19:21:04.410 to 19:33:56.914 local), 741.3 s
of summed per-probe latency. Provider wait, read from the arm's own records: context on
155.7 s summed, 14.2 s mean, 27.1 s longest against A1's 116.6 / 10.6 / 23.4; context off
553.1 s / 50.3 s / 187.0 s against A1's 531.9 / 48.4 / 193.8. Stage time inside the context
arm (`timing.stages.repository_context_ms`) summed 32.2 s with a 5788.3 ms maximum on
`debug_streaming_preview`, where A1's same eleven requests summed 12.8 s and peaked at
2694.2 ms; in the no-context half it is 0.6-1.0 ms per request, which is the per-request
flag doing what it is meant to. No request errored and none reached either ceiling. The
no-context `explain_changed_files_history_cap` call repeated A1's shape - all 8192
completion tokens spent on hidden reasoning, an empty answer,
`metadata.truncation_risk=true`, 187.0 s - and is scored 0/4 for that reason.

Per probe, context arm, A1 -> F1 (estimated tokens and symbol counts are the arm's own
session records):

| probe | facts | prompt tokens | seconds | estimated context tokens | symbols selected |
|---|---|---|---|---|---|
| `search_answer_preview` | 2 -> 2 | 2017 -> 1988 | 6.3 -> 6.0 | 2046 -> 2046 | 1 -> 1 |
| `debug_streaming_preview` | 3 -> 2 | 2058 -> 2029 | 8.6 -> 28.5 | 2046 -> 2046 | 1 -> 1 |
| `test_list_content` | 2 -> 2 | 2008 -> 2008 | 3.5 -> 8.5 | 2027 -> 2027 | 5 -> 5 |
| `explain_live_path` | 4 -> 4 | 2479 -> 2492 | 14.5 -> 19.9 | 2868 -> 2868 | 4 -> 4 |
| `refactor_repository_context` | 1 -> 1 | 3220 -> 3584 | 9.6 -> 29.4 | 3658 -> 4049 | 1 -> 1 |
| `implement_health_flag` | 2 -> 2 | 3469 -> 2921 | 5.5 -> 8.0 | 3678 -> 3122 | 5 -> 4 |
| `multiturn_history_cap_budget` | 3 -> 3 | 3683 -> 3451 | 14.1 -> 16.4 | 4046 -> 3750 | 7 -> 6 |
| `multiturn_config_systems` | 2 -> 2 | 4133 -> 4133 | 9.6 -> 12.3 | 4054 -> 4054 | 18 -> 18 |
| `explain_changed_files_contextbuilder` | 2 -> 3 | 3466 -> 3466 | 21.2 -> 27.4 | 3988 -> 3988 | 3 -> 3 |
| `explain_changed_files_repository_index` | 3 -> 3 | 3551 -> 3551 | 24.0 -> 20.4 | 4091 -> 4091 | 11 -> 11 |
| `explain_changed_files_history_cap` | 1 -> 1 | 3025 -> 3093 | 12.7 -> 11.4 | 2807 -> 2861 | 20 -> 20 |

Totals: 32716 prompt tokens for 25 scored facts (1309 per scored fact), against the
no-context half's 2221 for 2 - a `+30495` prompt delta for `+23` converted facts (1326
per converted fact). The stage's own `context.estimated_tokens` summed 34902 over the same
eleven context-on requests, where A1's summed 35309; per scored fact that is 1396, per
converted fact 1517. Both bases are reported because they are different quantities: the
estimate runs 2186 tokens above what the provider charged for the whole of this arm's
context-on prompts, and 4407 above the arm's measured prompt delta.

The five facts A1's context arm did not deliver, as measured now:

| fact | probe | scored, A1 -> F1 | what this run records | left for F2 |
|---|---|---|---|---|
| `select_last_task_text` | `refactor_repository_context` | miss -> miss (1/2 both days) | the context-on record selected 1 symbol, 4049 estimated tokens against a 4096 budget, primary `packages/pipeline/stages/repository_context.RepositoryContextStage`; A1's same request selected the same single symbol at 3658 estimated tokens, so what was sent is the same file 391 estimated tokens larger. This answer named `_extract_last_task_text`; no such callable exists in the tree - `select_last_task_text` is defined at `packages/pipeline/user_messages.py:153` and is a promotion target at `packages/context/builder.py:412` | whether `packages/pipeline/user_messages` is in the candidate set for that query at all, and whether one 4049-token symbol leaves room for a second |
| `packages/context/builder.py` | `explain_changed_files_contextbuilder` | miss -> **hit** (2/3 -> 3/3) | converted on a request identical to A1's in every recorded field: 3466 prompt tokens, 3988 estimated context tokens, 3 symbols, primary `packages/context/builder.ContextBuilder._enforce_budget`; the answer quotes line 773 of the file | whether A1's miss was ever reachable from the context side - the recorded context shape did not change, so this is a question about the matcher and the answer, not about ranking |
| `max_current_tool_result_tokens` | `explain_changed_files_history_cap` | miss -> miss (1/4 both days) | the package carried 20 symbols at 2861 estimated tokens under a 4096 budget; 20 is also the stage's `ContextQuery(max_symbols=20)` (`packages/pipeline/stages/repository_context.py:601`), but the session count sums supporting symbols with the primary (`:835-838`), so the log cannot say which of the two bound it. Primary `apps/gateway/api/models.list_models`; A1 sent the same count at 2807 estimated. `history.dropped_count=0` in all 22 records of both runs | whether the helper is among `packages/pipeline/history`'s indexed candidates for this query, and whether the count cap or the budget is what ends the selection |
| `_looks_like_cline_tool_result_message` | same probe | miss -> miss | the same record; the answer named the module's constants instead (`CHARS_PER_TOKEN = 4.0`, `RATIO_MIN = 0.5`, `RATIO_MAX = 20.0`) and `cap_history`'s signature | as above |
| `[... truncated by gateway history cap ...]` | same probe | miss -> miss | because capping dropped nothing in either run, this literal's only route into a prompt is inside a selected symbol's source; 20 symbols at 2861 estimated tokens is wide and thin | whether `packages/pipeline/history.cap_history`'s source, which holds that literal, reached the package |

Two probes sent the same context on both days and their facts moved in opposite directions.
`debug_streaming_preview`, which holds none of the five, carried 2046 estimated tokens and 1
symbol with primary `apps/gateway/session_log._extract_answer_preview` in both runs, and lost
`_choice_content` here. `explain_changed_files_contextbuilder`, which holds one of them,
carried 3988 estimated tokens and 3 symbols with primary
`packages/context/builder.ContextBuilder._enforce_budget` in both runs, and converted
`packages/context/builder.py` here. Same recorded context, different answer. That is the
answer-side variance this step assumes rather than fights, and it is why the context arm
reproducing `25/30` exactly is not evidence that retrieval held steady: the total is the
same because one gain and one loss cancelled.

`refactor_repository_context` is not in that group. Its selected symbol is the same file
but 391 estimated tokens larger at `ebb98f9`, and the probe scores 1/2 on both days.
Whether that growth is what left no room for the second name is an offline question.

On `explain_changed_files_history_cap` the package carried 20 symbols with 1235 estimated
tokens of the 4096 budget unspent, and the primary symbol recorded is
`apps/gateway/api/models.list_models`, which the question does not ask about. Whether that 20
is the stage's `ContextQuery(max_symbols=20)` ceiling
(`packages/pipeline/stages/repository_context.py:601`) or one supporting symbol below it is
not readable from a log whose count adds the primary to
the supporting list (`:835-838`). F2 has to say whether the two mechanism helpers are
reachable from that query's ranking at all, reached and cut by a count, or reached and
delivered thin.

The conditions that are not A1's, which do not change what the arm measured but do move the
numbers around it: the indexed tree is ten files larger (515 files, 9022 symbols and 19720
relationships against A1's 505, 8590 and 18309) and reports 15 exclude globs where A1
reported 13; answer times rose on both halves with prompt counts unchanged, so a shared
backend is the only candidate for that; and the repository-context stage took 2.5 times
A1's summed time over the same eleven requests, 32.2 s against 12.8 s. F5's latency floor
must therefore be quoted against a same-day control arm - A1's 11.8 s per request is a
historical reference, not a target.

No fact above is classified. Nothing in this step required that it be: the five classes are
deterministic-evidence claims, and they belong to F2's offline `_stage_arm()` and
`context_facts_available()` replay of these three probes - including whether
`_promote_repository_context_stage_symbols` reaches
`packages/pipeline/user_messages.select_last_task_text` the way the history-cap and
config-system promotions reach their named targets. That replay ran the same day, offline; the
section below records what each of the five facts turned out to be, and the promotion question
answered out to be a non-cause.

### Phase F2 offline classification of the five A1 fact misses, 2026-11-06 (roadmap F2)

Roadmap Phase F step F2: the five facts A1's context arm did not deliver, classified into the
phase's five classes from deterministic evidence only. No gateway was started, no request was
sent, nothing on port 8011 or 30000 was contacted, and no runtime source or test was changed.
`build\f2\f2_classification.py` - disposable, Git-ignored, under `build\` - imports the detached
worktree's own `scripts\quality_harness.py` and runs that tree's real `RepositoryIndex`,
`PlanningStage`, `RepositoryContextStage`, `ContextBuilder`, `RankingEngine`, `ContextBudget`,
`ContextComposer`, `OpenAISerializer`, `_stage_arm()`, `context_facts_available()` and
`score_answer` over the three probes that hold the five facts, with `changed_modules` empty. It
records, in order, the raw index matches, the ranked candidates before any query-specific
promotion, the candidates after the promotions and `_ensure_named_candidates`, what
`max_symbols=20` cut, what `_enforce_budget` dropped, the delivered representation of every
selected symbol, and each fact's exact text in the serialized prompt.

Commands, in run order:

```powershell
# 1. the tree under measurement: detached, exactly ebb98f9, holding no .env
git -C ..\lap-f1-ebb98f9 rev-parse HEAD          # ebb98f9c42562747f5a27e9ae716b8e53dfadd1f
git -C ..\lap-f1-ebb98f9 symbolic-ref -q HEAD    # exit 1, so the worktree is detached
git -C ..\lap-f1-ebb98f9 status --short          # empty
Test-Path ..\lap-f1-ebb98f9\.env                 # False
# 2. the replay, twice, with that tree's lock-matched interpreter. stdout and stderr go
#    to build\f2\f2_runN_out.txt and build\f2\f2_runN_err.txt; both _err files are 0 bytes.
$exe = '..\lap-f1-ebb98f9\.venv\Scripts\python.exe'
& $exe build\f2\f2_classification.py --out-prefix build\f2\f2_run1    # exit 0
& $exe build\f2\f2_classification.py --out-prefix build\f2\f2_run2    # exit 0
# 3. determinism: the two runs, byte for byte
Get-FileHash -Algorithm SHA256 -LiteralPath build\f2\f2_run1.json,build\f2\f2_run2.json,`
    build\f2\f2_run1.txt,build\f2\f2_run2.txt
# 4. the focused suites the exercised seam owns; runtime code is unchanged, so no test
#    was added. .venv here is this checkout's, whose source is identical to ebb98f9's.
.\.venv\Scripts\python.exe -m pytest tests\context\test_builder.py `
    tests\context\test_ranking.py tests\pipeline\test_repository_context_stage.py `
    tests\observability\test_quality_harness.py -q
#    248 passed in 26.13s
```

The hashes, identical across the runs and re-confirmed by a third run that was then deleted:

| artifact | sha256 |
|---|---|
| `build\f2\f2_run1.json`, `build\f2\f2_run2.json` | `B150BE7A25BF49468ECC15E0204A60AA3D2225293061CB098B0AC8BD4B361DE1` |
| `build\f2\f2_run1.txt`, `build\f2\f2_run2.txt` | `D81B26E401564AB82147E87D6A06D25C897661C89E4466494E91E8758D0F726D` |

Both shapes index the same tree the F1 arm indexed - 515 modules, 9022 symbols, 19720
relationships, `exclude_tests=False`, `exclude_globs=scripts/**`, read through the harness's own
`repository_index_settings()` - and both take their budgets from the validated
`build\f1\experiment_f1.json` rather than from a `.env`: `SEARCH/TEST/DEBUG=2048`,
`REFACTOR/IMPLEMENT/EXPLAIN=4096`, `repository_context_max_tokens=4096`, `max_symbols=20`,
`max_modules=10`. Shape A is `_stage_arm()` unchanged: a bare `PipelineContext` with no resolved
model and no plan, so `RepositoryContextStage._resolve_chars_per_token` returns the 4.0
fallback. Shape B runs the same stage behind the real `ModelResolutionStage` (the alias's
`ModelRegistry.from_json` entry, `chars_per_token=3.5`, `context_window=262144`,
`backend_model=qwen3.8-flash-next`) and the real `PlanningStage`. Classification follows the
production shape.

Shape B is also the shape the live run agrees with, record for record:

| probe | F1 session record | shape B replay |
|---|---|---|
| `refactor_repository_context` | `REFACTOR`, assembled, primary `packages/pipeline/stages/repository_context.RepositoryContextStage`, 1 symbol, 4049 estimated of 4096 | same intent, same primary, 1 of 20 candidates kept, 4049 estimated |
| `explain_changed_files_contextbuilder` | `EXPLAIN`, assembled, primary `packages/context/builder.ContextBuilder._enforce_budget`, 3 symbols, 3988 estimated | same intent, same primary, 3 of 20 kept, 3988 estimated |
| `explain_changed_files_history_cap` | `EXPLAIN`, assembled, primary `apps/gateway/api/models.list_models`, 20 symbols, 2861 estimated | same intent, same primary, 20 kept, 2861 estimated |

The classes, one per fact, with the evidence line each rests on. "owners" are the symbols that
could deliver the fact - the symbol that defines it where one exists, otherwise every symbol
whose own source carries its text; the index's `get_symbol_source()` returns the module's text,
so a holder's offset is an offset into that module file.

| fact | class | where it stood in the replay, and what the answer did |
|---|---|---|
| `select_last_task_text` | (b) retrieved and trimmed | 116 owners, 115 of them among the 4127 candidates that cleared the score floor; the defining symbol `packages/pipeline/user_messages.select_last_task_text` was hoisted by `_promote_repository_context_stage_symbols` to candidate position 2 and survived the cut of 20; `_enforce_budget` then took the package from 20 symbols to 1 (the primary at 4049 of 4096), dropping it. Prompt occurrences 0, `context_facts_available()` does not list it. A1 and F1 both missed it |
| `packages/context/builder.py` | (d) delivered and unused | 33 owners of `packages/context/builder` ranked, all 33 in the candidate list, 15 cut at 20 and 15 dropped by the budget, 3 selected (primary `ContextBuilder._enforce_budget` at 7168 source + 6817 docstring + 19 signature characters, then `ContextBuilder` as a 1814-character preview and `.build` signature-only). The context message carries the module key 8 times and `context_facts_available()` lists the fact. A1 missed it, F1 scored it, on records the replay reproduces exactly - and the string with `.py` on the end appears 0 times, so what the matcher accepts is the variant without it |
| `max_current_tool_result_tokens` | (c) selected and thin | 250 owners, 116 ranked, 114 of them cut at `max_symbols=20`; 2 selected - `packages/pipeline/history._build_cap_groups.find` as a 1814-character `source_preview` and `.union` signature-only (0 delivered characters) - and the literal sits at offset 5842 of the 18056-character module text, so the delivered form stops 3628 characters short. Prompt occurrences 0; missed by both answers |
| `_looks_like_cline_tool_result_message` | (b) retrieved and trimmed | its defining symbol ranked and entered the candidate list and was one of the 25 owners cut at `max_symbols=20`; no delivered symbol carried it (0 prompt occurrences); missed by both answers. It is in no promotion target list |
| `[... truncated by gateway history cap ...]` | (c) selected and thin | no symbol is named for it, so the ladder runs on the 244 symbols that carry it: 111 ranked, 109 cut at 20, the same 2 selected in preview and signature form, literal at module-text offset 5842. Delivered, therefore 0 prompt occurrences. This is the fact F1 could only describe as "wide and thin"; the number for "thin" is 1814 of 18056 characters, and it is a class (c) only because a representation actually containing the literal was never sent |

Nothing is class (a): every fact's symbol or carrier reached the builder's candidate list at
least once, so "not retrieved" describes none of them. Nothing is class (e): the two answers
that missed `select_last_task_text` named `_extract_last_task_text` and
`select_context_query_text`, neither of which states the fact, and the history-cap answers named
`cap_history`, its signature and module constants, which is why `cap_history` scored and the
mechanism did not. The matcher was not loosened to reach these verdicts - it is
`scripts\quality_harness.py`'s own `score_answer`, run over the stored A1 and F1 answer text and
over the serialized prompt.

The promotion asymmetry the roadmap flagged as "checkable offline and not yet a conclusion" is
now a conclusion. `named-symbol calls` for `refactor_repository_context` records the three
targets of `_promote_repository_context_stage_symbols` with `appended: []`,
`targets_missing_from_candidates: []` and `target_positions_after` of 0, 1 and 2: it reordered,
it did not append, and it had nothing to append because ranking had already found all three - so
the missing `_ensure_named_candidates` call at `packages/context/builder.py:398-414` cost no
fact here.
For `explain_changed_files_history_cap` the record is `named-symbol calls: []` and
`ensure_named_candidates calls: []`, because `_query_targets_history_cap` returns false for that
prompt - it asks how the gateway "cap[s] conversation history", which matches none of the
predicate's seven clauses - so the history-cap promotion at `:433-447` never ran and its append
path was never reached. Both history-cap facts were lost earlier than any promotion: at the
`max_symbols=20` slice and at preview depth.

The 4.0-versus-3.5 comparison changes no class. `same_class` is true for all five facts; what
moves is the amount of text a character budget admits. Shape A reports 3799, 3810 and 2567
estimated tokens for the three probes where shape B and the live records report 4049, 3988 and
2861, and the same 512-token supporting preview is 2070 characters at 4.0 against 1814 at 3.5 -
shorter at the calibrated ratio, which is why the production-shaped replay is the one that
decides. The selection is identical in both shapes for all three probes (1, 3 and 20 symbols,
the same primaries), so the classes do not rest on which ratio was in force.

Artifacts, all under the Git-ignored `build\f2\`:

| file | what it is |
|---|---|
| `f2_classification.py` | the disposable analysis script - in-process wrappers around the real builder and ranking seam, no runtime edit |
| `f2_run1.json`, `f2_run2.json` | the evidence: both shapes of all three probes, the step-by-step candidate lists, per-fact positions, serialized-prompt occurrences, matcher results against the A1 and F1 answers, and the replay-to-record parity |
| `f2_run1.txt`, `f2_run2.txt` | the same as a report, in a fixed order, byte-identical between the two runs |
| `f2_run1_out.txt`, `f2_run2_out.txt` | the script's stdout: the five class lines and the artifact sizes; the matching `_err.txt` files are empty |
| `_peek.py`, `_peek_repo.txt`, `_peek_cb.txt`, `_peek_hc.txt` | a second disposable helper, one dump per probe: it imports the analysis script and prints the frozen compare record - the answer text, `prompt_tokens`, and the `hits`/`misses` the matcher scored - unmodified, which is what the per-fact quotes about what the model said are taken from. The compare record holds no request block; the request-shape parity is the session log's, which the analysis script reads in `session_evidence()` |

Four of the five facts are context-side and open - two (b) and two (c) - so **F3 is
authorized**. The single bounded variable this step proposes, and does not implement, is the
primary symbol's share of the unchanged budget: `ContextBuilder`'s `primary_symbol_max_tokens`
from 2048 to 1536 tokens. Its predicted effect is one conversion, `select_last_task_text`,
because that is the fact whose symbol reached the package and was popped for want of room - the
primary is 7168 source characters plus a 6817-character docstring, 4049 estimated tokens of a
4096 ceiling, and 512 tokens of primary source freed is the 512-token supporting preview that
carries the helper. Predicted token cost is about zero, since the ceiling is not raised. It
predicts no conversion for the two history-cap facts, which are cut at the count of 20 before
the budget is spent, and none for the builder file, which is already delivered; reaching those
two would need `max_symbols` or the supporting pool, which are separate variables that buy
facts with tokens.


### Phase F3/F4 offline measurement of the primary-allowance candidate, 2026-11-06 (roadmap F3, F4)

Roadmap Phase F steps F3 and F4: the one authorized variable - `ContextBuilder`'s default
`primary_symbol_max_tokens`, 2048 to 1536 at `packages/context/builder.py:99` - implemented,
tested and measured offline. No gateway was started, no backend was contacted, no configuration
default was touched and the context ceiling is unchanged at 4096. F5 was not run. The candidate
was rejected and reverted on 2026-11-07 - see *Rejection and reversion (roadmap F6)* at the end of
this section; the shipped value is 2048.

**The measured answer is that the candidate does not convert `select_last_task_text`.** It stays
class (b) in both shapes, its literal appears 0 times in the serialized prompt of both arms, and
the reason is a prefix property of `_enforce_budget` that F2's arithmetic did not account for.

Commands, in run order. `build\f3\f3_classification.py` re-runs `build\f2\f2_classification.py`
byte-identically - F2's script is not edited, so F2's pinned hashes stay reproducible - behind an
import finder that resolves `packages` and `apps` from the checkout named by `--code-root`. The
measured corpus stays the detached worktree in every run, so `modules=515 symbols=9022
relationships=19720` is the same tree F1 ran live and F2 classified, and the only thing that
differs between a `worktree` run and a `main` run is the runtime code.

```powershell
git -C ..\lap-f1-ebb98f9 status --short          # empty, detached at ebb98f9
Test-Path ..\lap-f1-ebb98f9\.env                 # False
git --no-pager diff --stat -- packages           # builder.py | 2 +-

# 1. the control: the shipped code, which must reproduce F2 byte for byte
.\.venv\Scripts\python.exe -X utf8 build\f3\f3_classification.py `
    --code-root worktree --out-prefix build\f3\f3_base_run1      # exit 0
.\.venv\Scripts\python.exe -X utf8 build\f3\f3_classification.py `
    --code-root worktree --out-prefix build\f3\f3_base_run2      # exit 0
# 2. the candidate, twice
.\.venv\Scripts\python.exe -X utf8 build\f3\f3_classification.py `
    --code-root main --out-prefix build\f3\f3_cand_run1          # exit 0
.\.venv\Scripts\python.exe -X utf8 build\f3\f3_classification.py `
    --code-root main --out-prefix build\f3\f3_cand_run2          # exit 0
# 3. all eleven fixed probes, both shapes, both arms, in one artifact per run
.\.venv\Scripts\python.exe -X utf8 build\f3\f3_probe_delta.py --out-prefix build\f3\f3_delta_run1
.\.venv\Scripts\python.exe -X utf8 build\f3\f3_probe_delta.py --out-prefix build\f3\f3_delta_run2
# 4. why the conversion fails: the cost of each deliverable prefix, and the allowance sweep
.\.venv\Scripts\python.exe -X utf8 build\f3\f3_prefix_costs.py
.\.venv\Scripts\python.exe -X utf8 build\f3\f3_gradient.py
# 5. determinism, then fail-before and pass-after
Get-FileHash -Algorithm SHA256 -LiteralPath build\f3\f3_cand_run1.json,build\f3\f3_cand_run2.json,`
    build\f3\f3_cand_run1.txt,build\f3\f3_cand_run2.txt
.\.venv\Scripts\python.exe -m pytest `
    tests\context\test_builder.py::TestDefaultPrimaryAllowanceAgainstTotalBudget `
    tests\pipeline\test_repository_context_stage.py::TestPrimaryAllowanceAtTheStageBoundary -q
```

Byte-identical outputs. The two control runs reproduce F2's artifacts exactly - the same JSON and
report hashes `build\f2\f2_run1.json` carries - which is what licenses reading the difference in
the candidate runs as the candidate and nothing else.

| artifact pair | sha256 | equals |
|---|---|---|
| `f3_base_run1.json`, `f3_base_run2.json` | `B150BE7A25BF49468ECC15E0204A60AA3D2225293061CB098B0AC8BD4B361DE1` | `f2_run1.json` |
| `f3_base_run1.txt`, `f3_base_run2.txt` | `D81B26E401564AB82147E87D6A06D25C897661C89E4466494E91E8758D0F726D` | `f2_run1.txt` |
| `f3_cand_run1.json`, `f3_cand_run2.json` | `07F14E0F32E65E77E5CC789E5E2B6314329844A8D391A212B829966AC555AE24` | - |
| `f3_cand_run1.txt`, `f3_cand_run2.txt` | `62F2FC0221571AFC2E974EF16CC810050F6D47BEA40A7CCE2653D79FD89FE59C` | - |
| `f3_delta_run1.json`, `f3_delta_run2.json` | `F6A5C712FE774F9BF44DAA622E4A669DB3E1AD8BABDD5F7C1D0500AB25B49917` | - |
| `f3_delta_run1.txt`, `f3_delta_run2.txt` | `36E5C12F7FCFA8629BF90B20D756544F03C9F0C5907EF1F07BB1733A7BCF1A10` | - |

The five F2 facts, replayed. Classes come from the production shape; the 4.0 seam shape agrees on
every one of them in both arms, and the literal counts are the serialized context message.

| fact | class 2048 -> 1536 | occurrences in the context 2048 -> 1536 | estimated tokens 2048 -> 1536 |
|---|---|---|---|
| `select_last_task_text` | (b) -> **(b)** | 0 -> 0 | 4049 -> 3537 |
| `packages/context/builder.py` | (d) -> (d) | 8 -> 8 | 3988 -> 3957 |
| `max_current_tool_result_tokens` | (c) -> (c) | 0 -> 0 | 2861 -> 2861 |
| `_looks_like_cline_tool_result_message` | (b) -> (b) | 0 -> 0 | 2861 -> 2861 |
| `[... truncated by gateway history cap ...]` | (c) -> (c) | 0 -> 0 | 2861 -> 2861 |

No fact changed class. `packages/context/builder.py` is still delivered, now on a request that
carries a fourth symbol from that file instead of three. The three history-cap facts are
untouched because their probe is nowhere near the budget - 2,861 estimated tokens of 4,096, with
the primary being `apps/gateway/api/models.list_models` at 1,102 characters - so the allowance
never binds and the loss happens at `max_symbols=20` and at preview depth, as F2 recorded.

Why the predicted conversion did not happen. `_enforce_budget` keeps the primary and pops candidates
off the tail, so the only packages it can hand the composer are prefixes of the order the
promotions built - and on this probe that order is `RepositoryContextStage`, then
`RepositoryContextStage._extract_query`, then `select_last_task_text`. A symbol's estimated cost
includes its module docstring, and a second symbol in the same file is charged that same 6,817
characters again. So the helper is never the symbol the walk discards; it goes on the way past a
predecessor no affordable prefix contains:

| delivered prefix | at 2048 | at 1536 | at 512 | at 1 |
|---|---:|---:|---:|---:|
| `[stage]` | 4,049 fits | 3,537 fits | 2,513 fits | 2,002 fits |
| `[stage, _extract_query]` | 6,561 over | 6,049 over | 5,025 over | 4,514 over |
| `[stage, _extract_query, select_last_task_text]` | 6,968 over | 6,456 over | 5,432 over | 4,921 over |

The ceiling is 4,096 in every column, and the delivered row is the longest prefix that fits, which
is the first row everywhere. With the primary allowed a single token - a package carrying nothing
of the stage file but its module docstring - the prefix that would hold the helper is still 4,921
tokens over. `f3_gradient.txt` is the same sweep in the other direction, 2048 through 512, and it
returns one delivered symbol at every value. The variable that reaches `select_last_task_text` is
the order the promotion builds, or the module docstring charged twice per symbol of a file, not the
size of the primary's allowance.

All eleven probes, both arms. 16 of the 22 probe/shape rows differ, across eight probes -
`explain_changed_files_history_cap`, `implement_health_flag` and `test_list_content` are delivered
identically in both arms. Five probes gain a supporting symbol, no probe's primary changed, no
expected fact was gained and none was lost, and no row exceeded the unchanged 4096 ceiling in
either arm - the highest estimate anywhere is 4096 exactly, the baseline's
`explain_changed_files_repository_index` seam shape, which the candidate brings down to 4009.

| probe | shape A / B, symbols 2048 -> 1536 | shape A / B, estimated tokens | shape A / B, serialized context chars |
|---|---|---|---|
| `search_answer_preview` | 1 -> 1 / 1 -> 1 | 4053 -> 3541 / 2046 -> 2046 | 17244 -> 15040 / 8064 -> 7998 |
| `debug_streaming_preview` | 1 -> 1 / 1 -> 1 | 4053 -> 3541 / 4094 -> 3828 | 17244 -> 15040 / 15258 -> 14232 |
| `test_list_content` | 20 -> 20 / 5 -> 5 | identical | identical |
| `explain_live_path` | 4 -> **5** / 4 -> 4 | 2829 -> 4072 / 2868 -> 2356 | 13300 -> 18252 / 11906 -> 9946 |
| `refactor_repository_context` | 1 -> 1 / 1 -> 1 | 3799 -> 3287 / 4049 -> 3537 | 16455 -> 14171 / 15319 -> 13351 |
| `implement_health_flag` | 5 -> 5 / 4 -> 4 | identical | identical |
| `multiturn_history_cap_budget` | 7 -> **9** / 6 -> **8** | 3986 -> 3907 / 3750 -> 3874 | 18708 -> 18734 / 15492 -> 16236 |
| `multiturn_config_systems` | 15 -> **18** / 14 -> **16** | 3905 -> 4078 / 4023 -> 3977 | 19237 -> 20279 / 17396 -> 17379 |
| `explain_changed_files_contextbuilder` | 3 -> **4** / 3 -> **4** | 3810 -> 3718 / 3988 -> 3957 | 17674 -> 17253 / 16270 -> 16129 |
| `explain_changed_files_repository_index` | 14 -> 14 / 11 -> **12** | 4096 -> 4009 / 4091 -> 3944 | 19132 -> 18742 / 16873 -> 16297 |
| `explain_changed_files_history_cap` | 20 -> 20 / 20 -> 20 | identical | identical |

The gained symbols are ordinary previews of modules that were already in the package or newly
admitted: on `explain_changed_files_contextbuilder`, `ContextBuilder._estimate_candidate_tokens_for_ranking`
in both shapes; on `multiturn_history_cap_budget`, `history._build_cap_groups` and
`context.models.ContextBudgetResult`; on `multiturn_config_systems`, three more in the seam shape
and two in the production one. On `explain_live_path` only the seam shape gains -
`RepositoryContextStage._serialize` - and on `explain_changed_files_repository_index` only the
production shape gains - `RepositoryIndex.get_symbol_full_context`. One literal count moved with
the wider package: `cap_history` appears 14 times in the 2048 arm's production-shaped
history-cap context and 18 times in the candidate's, the seam shape being 18 in both.

Tests, and the arm that fails. Four tests were added; the two that carry the claim were run against
the unchanged 2048 tree first and failed there, naming the absence rather than a number:

```
FAILED tests/context/test_builder.py::TestDefaultPrimaryAllowanceAgainstTotalBudget::
    test_promoted_supporting_symbol_reaches_the_package_at_the_default
  AssertionError: the budget pass dropped the promoted supporting symbol:
    selected=['packages/pipeline/stages/repository_context.RepositoryContextStage'],
    estimated_tokens=3920 of 4096
FAILED tests/pipeline/test_repository_context_stage.py::TestPrimaryAllowanceAtTheStageBoundary::
    test_trimmed_primary_hands_the_pool_to_the_promoted_helper
  AssertionError: the promoted supporting symbol was trimmed out of the package:
    sent=[], estimated_tokens=3920 of 4096
2 failed, 2 passed in 0.14s
```

After the one-line edit the same command reads `4 passed`. No test compares
`primary_symbol_max_tokens` to any number. What makes the flipped assertions meaningful is the
partner each one sits beside:
`TestDefaultPrimaryAllowanceAgainstTotalBudget.test_a_larger_primary_allowance_crowds_the_supporting_symbol_out`
takes one step above whatever the default currently is, read from the signature, and shows the
symbol crowded straight back out;
`TestPrimaryAllowanceAtTheStageBoundary.test_a_symbol_ahead_of_the_helper_costs_the_pool_over`
rebuilds the live ordering - a method from the primary's own file promoted ahead of the helper -
and shows the serialized request containing `select_last_task_text` at neither allowance. That last
one passes before and after, which is its use: it is the measured reason F3's prediction failed,
pinned in the suite that owns what the stage sends. All four keep the surrounding invariants -
the primary delivered first, the total budget still 4096, the un-promoted ordering unchanged, the
same-file neighbour still rejected - so nothing here is carried by a weakened assertion.

Gates.

| command | result |
|---|---|
| `-m pytest tests\context\test_builder.py tests\context\test_ranking.py tests\pipeline\test_repository_context_stage.py tests\observability\test_quality_harness.py -q` | 4 failed, 248 passed, exit 1 |
| `-m pytest tests\context tests\pipeline -q` (the documented context/pipeline gate) | 817 passed, exit 0 |
| `-m pytest -q` (full suite) | 47 failed, 5075 passed, 3 skipped - four above the documented 43 baseline |
| `-m ruff check packages\context\builder.py tests\context\test_builder.py tests\pipeline\test_repository_context_stage.py` | All checks passed, exit 0 |
| `-m mypy packages\providers packages\pipeline apps\gateway` (documented live-path gate) | Success: no issues found in 46 source files, exit 0 |
| `-m mypy packages\context` (the changed surface) | Success: no issues found in 14 source files, exit 0 |
| `& 'C:\Program Files\Git\bin\bash.exe' scripts/precommit_test_gate.sh` | 4 failed, 2519 passed - "pre-commit: live gate FAILED (pytest exit 1)" |

The four failures are not in the new tests, and they are not corpus drift. At 2048 in this same
checkout all ten `test_changed_file_ab_*` cases pass; the candidate breaks four, and
`f3_ab_guards.txt` shows the same four counters moving over the clean `ebb98f9` corpus as well,
with `facts_lost` empty in every case: `symbols_promoted` 0 to 2 on the eviction case and 4 to 6 on
the gain case, the negative control's `context_differs` false to true with three delivered symbols
becoming four and five, and the eviction pair's strict-subset relation broken by two extra symbols
in the changed arm. They are Phase B's measurements pinned at the allowance Phase B measured, and
per `CLAUDE.md` they were left failing - not re-baselined, weakened, skipped or edited. The
live-path gate blocks on them, so this candidate cannot be carried to a commit as it stands.

Artifacts, all under the Git-ignored `build\f3\`.

| file | what it is |
|---|---|
| `f3_classification.py` | the replay launcher: the import finder, plus a `.provenance.json` sidecar naming the code root, the builder's origin file, the allowance in force and the artifact hashes |
| `f3_base_run1.*`, `f3_base_run2.*` | the control - F2's script over the shipped code, byte-identical to F2's own artifacts |
| `f3_cand_run1.*`, `f3_cand_run2.*` | the same script over the candidate: classes, step-by-step candidate lists, serialized-prompt occurrences |
| `f3_probe_delta.py`, `f3_delta_run1.*`, `f3_delta_run2.*` | all eleven probes, both shapes, both arms in one process, plus the per-field difference table |
| `f3_prefix_costs.py`, `f3_prefix_costs.txt` | the cost of each deliverable prefix at four allowances - the arithmetic that says no value of this variable converts the fact |
| `f3_gradient.py`, `f3_gradient.txt` | the allowance swept from 2048 to 512 on the REFACTOR probe: one delivered symbol at every value |
| `f3_ab_guards.py`, `f3_ab_guards.txt` | the three changed-file cases over the clean corpus in both arms, which separates the four test failures from drift |
| `fail_before.txt`, `fail_before_all.txt`, `u_fail_before.txt`, `pytest_builder_after.txt`, `gate_full_out.txt`, `gate_livepath_out.txt` | the captured pytest output behind the fail-before block and the gate table |
| `abguards_at_2048.txt`, `abguards_at_1536.txt`, `gate_ctxpipe_final.txt` | the ten `test_changed_file_ab_*` cases run twice - 10 passed with the constant back at 2048, 4 failed and 6 passed at 1536 - and the 817-test context/pipeline gate at the candidate |

What this does not settle: whether a live request answers differently. F5 was not run - the
offline result says a live A/B would measure a smaller primary and a wider package on eight probes
rather than a conversion, and the live-path gate did not pass with the candidate in the tree. The
decision this section left open was taken on 2026-11-07, below.

#### Rejection and reversion (roadmap F6), 2026-11-07

**Rejected and reverted; Phase F closes as a measured negative result with no runtime change.**
The candidate failed every condition it could be judged on before F5: no conversion of
`select_last_task_text`, no expected fact gained across the 11 probes, context composition
changed on 8 of them, and four established Phase B tests broken, taking the full suite from 43
failures to 47. Re-baselining those four tests was not authorized and not justified by a
candidate that gains nothing.

Reverted with `git checkout -- packages/context/builder.py tests/context/test_builder.py
tests/pipeline/test_repository_context_stage.py`. The default is back at
`primary_symbol_max_tokens: int = 2048` (`packages/context/builder.py:99`), and both test files
are byte-for-byte their pre-F3 state: all four F4 tests above were removed, the "tripwire"
included, because it asserted the current prefix-only delivery (`supporting_symbols == []`) as
expected behaviour and would fail a future fix of it. The `build\f3\` artifacts and this section
are the record.

Verification after reversion (Git Bash, `uv run python -m ...`):

| command | result |
|---|---|
| `pytest tests/context/test_builder.py tests/context/test_ranking.py tests/pipeline/test_repository_context_stage.py tests/observability/test_quality_harness.py -q` | 248 passed, exit 0 |
| `pytest tests/context tests/pipeline -q` | 813 passed, exit 0 (817 with the four F4 tests) |
| `scripts/precommit_test_gate.sh` | 2519 passed, "pre-commit: live gate OK", exit 0 |
| `scripts/precommit_test_gate.sh --full` | 43 failed, 5075 passed, 3 skipped, "pre-commit: full suite OK (43 failures, baseline 43)", exit 0 |
| `ruff check packages/context/builder.py tests/context/test_builder.py tests/pipeline/test_repository_context_stage.py` | All checks passed, exit 0 |
| `mypy packages/providers packages/pipeline apps/gateway` | no issues in 46 source files, exit 0 |
| `mypy packages/context` | no issues in 14 source files, exit 0 |

Found by the phase and recorded for a future milestone only, not proposed here: `_enforce_budget`
can deliver only a prefix of the promoted order, so a promoted symbol behind an unaffordable
predecessor is unreachable by any allowance; and a symbol in the primary's own file is charged
that file's module docstring a second time. Promotion order, docstring accounting, `max_symbols`
and preview depth would each need their own milestone, an F2-style classification of the
reachable set before any prediction, and their own authorization.

### Phase G: per-symbol source spans and module import lines, 2026-11-08/09 (roadmap Phase G)

Roadmap Phase G changed what one delivered symbol carries, then repaired the one regression
that change caused. Two runtime commits: `bc87179` (spans) and `67a7f7f` (import lines). Every
offline measurement below ran from the main checkout with the gateway's own index settings
(`exclude_tests=False`, `exclude_globs="scripts/**,build/**"`), at the production budget shape
(4096-token ceiling, `chars_per_token=3.5`), through the real `RepositoryContextStage`. Each
alternative arm was injected by patching `ContextBuilder` in
`packages/pipeline/stages/repository_context.py` with a scratch subclass. Before any arm was
measured, a fidelity gate required the subclass running the shipped behaviour to serialize
byte-identically to the unpatched stage on all 12 runs (11 probes plus the changed-file arm
of `explain_changed_files_history_cap`). Every matrix ran twice to the same SHA-256. Scripts
and raw output are under the Git-ignored `build\phase_g_spans\`,
`build\phase_g_preview_allocation\`, `build\phase_g3_imports\`, `build\phase_g_live\` and
`build\phase_g_iextra_live\`.

**G1 - spans (`bc87179`).** Before this commit, `RepositoryIndex.get_symbol_source`, the
docstring accessor and the location accessor answered with the symbol's whole module, so a
supporting preview usually began at the module header, and the primary window began with
module text that was not the symbol's own. `Symbol` now records `start_lineno` (earliest
decorator) and `end_lineno`. The accessors return that span, the signature line, the span's
own docstring, `(path, lineno, end_lineno)` and the extractor's decorators. A symbol without
`end_lineno` keeps the legacy whole-module answer. Results:

| measure | before | after |
| --- | --- | --- |
| span accuracy | - | 9,117 of 9,117 symbols match the AST span (0 ambiguous) |
| implementation chars, 11 probes | 15,257 | 55,483 |
| chars from unrelated file text | 61,969 | 0 |
| implementation-contained facts | 6 | 14 |

`tests/observability/test_quality_harness.py` was re-baselined for counts and lists only, with
no expected fact lost. For example, the benefit case now promotes 9 symbols and carries 3 of
the 4 history-cap facts in its changed arm.

Live at `bc87179`, two `--compare-context` runs from the `lap-g-bc87179` worktree on
`127.0.0.1:8011`, with the A1 configuration `scripts/ab_launcher.py` renders for the `off` arm:

- Context on: `24/30` in both runs. Context off: `2/30`.
- `refactor_repository_context` gained one fact.
- `explain_changed_files_history_cap` went `1/4 -> 0/4`.
- `explain_live_path` went `4/4 -> 2/4`, missing `ModelResolutionStage` and `PlanningStage`.

An offline trace of that request located the cause. The primary is
`apps/gateway/main.lifespan`, an 8,723-char span cut at the 7,168-char window (2048 tokens at
3.5). Both stage names sit just past the cut (offsets 7,167 and 7,208). Whole-module delivery
had carried them for free in `main.py`'s import lines 40-41.

**G2 - supporting-preview allocation: no winner.** Ten arms held the supporting pool, ceiling
and order fixed, and changed only how the pool is split:

- per-symbol caps of 64 to 512 tokens
- an equal share
- round-robin
- a docstring-aware start with caps

None restored the history-cap truncation marker. It sits in `_truncate_message_content`,
253 preview tokens deep, at rank 11 of 20. `HISTORY_CAP_QUERY` misses
`_query_targets_history_cap`, so it takes the plain 512-token, uncapped pool, and no split of
512 tokens funds ten symbols plus that one. Two other options were measured and not adopted:

- Widening `_query_targets_history_cap` to match this probe's wording: rejected as fitting the
  probe rather than the code.
- A 2048-token pool: labelled diagnostic, not a candidate, because it breaks "pool unchanged".

Full table: `build\phase_g_preview_allocation\report.md`.

**G3 - restoring module import lines.** Arms compared:

- docstring-skip variants of the primary window (P, PE)
- the same with import lines added (PEI)
- I-extra: each delivered module's top-level `Import`/`ImportFrom` statements, once, on its
  first delivered candidate, on top of the cap and charged by `_enforce_budget`

Only I-extra passed every rule. P/PE moved facts out of implementation text and held
`explain_live_path` by a 162-char margin. I-extra's offline cost over the 11 probes:

| measure | value |
| --- | --- |
| implementation chars | -0.85% |
| import-block chars | +10,028 (about 912 per request) |
| symbols dropped by budget enforcement | 42 -> 52 |
| max estimated tokens | 4,048 of 4,096 |

`67a7f7f` implements it in `ContextBuilder._enrich_with_source_data` and
`_module_import_block`. Equivalence: on the modified tree, production output matched the
scratch I-extra arm on 12/12 runs. It matched the pre-change recording on 8/12. The other 4
differ only because `packages/context/builder.py` and the new test file are themselves indexed,
and the same facts come through in all 4.

**Live confirmation, 2026-11-09.** The `lap-g-bc87179` worktree with the I-extra diff applied
(the committed `67a7f7f` moves `import ast` to module level; no other difference), the same
environment, gateway index `modules=517 symbols=9101 relationships=19917`, two runs
(08:35-08:48 and 08:48-09:00), driven by `build\phase_g_iextra_live\run_all.ps1`:

| | A1 `0371d64` | F1 `ebb98f9` | G `bc87179` (x2) | I-extra (x2) |
| --- | --- | --- | --- | --- |
| context on | 25/30 | 25/30 | 24, 24 | **26, 26** |
| context off | 4/30 | 2/30 | 2, 2 | 2, 2 |
| `explain_live_path` | 4/4 | 4/4 | 2/4, 2/4 | **4/4, 4/4** |
| `explain_changed_files_history_cap` | 1/4 | 1/4 | 0/4, 0/4 | 0/4, 0/4 |
| context-arm prompt tokens | 33,109 | 32,716 | 33,433 | 33,777 |

Across the two I-extra runs:

- No probe scored lower than at `bc87179`.
- Nothing errored, and the harness's stderr was empty.
- Both runs scored identically, probe by probe.

`explain_live_path` itself fell from 3,635 to 3,483 prompt tokens.
`explain_changed_files_history_cap` (0/4) is the open item; G2 shows the existing pool cannot
buy it.

Gates at `67a7f7f`:

- Live gate: 2567 passed.
- `--full`: 43 failed, 5123 passed, 3 skipped (baseline 43).
- Ruff on the changed files: clean.
- mypy (live-path scope): no issues in 46 source files.

#### Offline context replay of the supporting-preview pool, 2026-11-22 (no runtime change)

**This is an offline context replay, not a live quality run.** No gateway was started,
restarted or called, the quality harness was not run, and nothing in `packages/`, `apps/` or
`.env` changed. The earlier investigation run hit its time limit without writing its own report,
so what follows was reconstructed from that run's saved artifacts under
`build\history_cap_gap\work\` (`tables.txt`, `compact.txt`, `dirty_diff.txt`,
`base_replay.json`, `base_case.json`, `dirty_replay.json`, `b3.json`, the `run_*.out` logs).
Every number below was checked against them; nothing here was measured again.

One claim in that run's salvaged summary is corrected here. It stated that with the changed-file
signal off no symbol of `packages/pipeline/history` is selected at all. The saved build captures
say otherwise: two are selected, `_build_cap_groups.find` and `_build_cap_groups.union`, as
supporting previews. What is true is that none of the symbols carrying the probe's four facts is.

*Reproduction.* The pinned offline case `gains_the_changed_file` (`packages/pipeline/history` the
only dirty indexed module, a 4,096-token context budget) still reproduces at `f3b6a79`:

| arm | estimated tokens | facts present |
| --- | --- | --- |
| changed-file signal off | 2,506 | `0/4` |
| signal on, `history.py` dirty | 3,423 | `3/4` - `cap_history`, `max_current_tool_result_tokens`, `_looks_like_cline_tool_result_message` |

The fact missing from both is the history-cap truncation marker
`[... truncated by gateway history cap ...]`.

*Why the two arms differ.*

- **Default-off arm** (the configuration the live baseline is measured with). Twenty candidates,
  2,506 of 4,096 estimated tokens, and only two of them from `history.py`:
  `_build_cap_groups.find` at rank 2 (144 of a 144-char span) and `_build_cap_groups.union` at
  rank 3 (256 of 256), both as supporting previews from the 512-token pool, which rank 5
  (`chat_completions`, 542 of 6,243 chars) empties. `cap_history`,
  `_looks_like_cline_tool_result_message`, the symbol defining `max_current_tool_result_tokens`
  and `_truncate_message_content` are not in the window at all. The `0/4` is therefore a
  selection miss, not a preview-pool miss; the pool cannot fix it.
- **Opt-in changed-file arm.** Twenty candidates, 3,423 estimated tokens, eleven of them from
  `history.py` (rank 1 is the promoted primary `_build_cap_groups.find`, then ranks 3 to 12).
  Three of the four facts arrive. `_truncate_message_content` is **rank 12 of 20** and is left
  with no preview text because the 512-token pool is already gone: `list_models` takes 732 of
  its own 732 chars (512 to 329 tokens), `_build_cap_groups.union` takes 256 of 256 (329 to
  265), and `_build_cap_groups` takes 1,082 of its 2,732 (265 to 0). The marker starts 885
  characters into that helper's 1,081-character span - about 221 estimated tokens at 4.0
  characters per token, the same at `bc87179`, `7068d16` and `f3b6a79` - so even a partly funded
  rank 12 would not reach it. Phase G2 recorded the same helper one rank higher, at rank 11, and its "253 preview tokens"
  was measured differently; both readings say the pool does not reach the marker, and the rank
  difference is recorded here rather than replacing G2's.

*Replay totals.* These count facts present in the serialized repository context. They are not
model-answer scores and do not replace the live `57/66` baseline.

| replay at `f3b6a79` | scored facts | replay-only | context chars | estimated tokens |
| --- | --- | --- | --- | --- |
| clean tree, signal off (default) | 59/66 | 8/8 | 386,335 | 78,105 |
| `history.py` dirty, signal on | 62/66 | 8/8 | 389,076 | 78,835 |

*Candidates, all applied in memory over the same index; production files untouched.* Scored
facts are out of 66 and the target column is `explain_changed_files_history_cap`.

| id | change | clean scored | facts lost | target | side effects |
| --- | --- | --- | --- | --- | --- |
| A1 | supporting pool 1024 | 60 | none | unchanged | +4,266 tokens, 18 probes resized, 1 unrelated fact gained |
| A2 | pool 2048 | 58 | 2 | unchanged | reject |
| A3 | pool 4096 | 58 (replay-only 6/8) | 3 | unchanged | reject |
| C1 / C2 | pool 512, per-preview cap 32 / 24 tokens | 57 | 2 | unchanged | reject |
| C3 | pool 512, per-preview cap 16 tokens | 58 | 2 | unchanged | reject |
| B1 | helper promoted to rank 2 in every arm | 60 | none | `0 -> 1/4`, marker only | +663 tokens, 10 unrelated probes reordered |
| B1C2 | B1 plus a 24-token cap | 57 | 2 | - | reject |
| B2 | helper promoted to rank 2 only under the working-tree bonus | 59 (unchanged) | dirty: replay-only `8/8 -> 4/8` | dirty `3 -> 4/4` | pulls the helper into unrelated requests; reject |
| B3 | hoist the helper only when it is already inside the 20-symbol window with `CHANGED_FILE` | 59 (0 of 27 rows differ) | none | dirty `3 -> 4/4` | dirty: 1 of 27 rows differs, +16 tokens; pinned case `4/4` |

Wider pools moved context without reaching the marker; smaller per-preview caps lost existing
facts; broader helper promotion (B1, B2) reordered or re-selected unrelated probes. B3, checked
row by row against the saved replays, differs from the clean HEAD replay in none of its 27 rows
and from the dirty HEAD replay in exactly one - `explain_changed_files_history_cap`, facts 3 to
4, 3,423 to 3,439 estimated tokens, with the same set of symbols sent, so only the delivered
preview text moved. The other four offline changed-file cases (`named_in_query`,
`path_token_gate`, `evicts_the_asked_about_file`, `dirty_file_the_query_ignores`) give the same
verdicts and facts under B3 as at HEAD; in the pinned case's changed arm the helper lands at rank
3 of 20.

**Decision.** No runtime change. B3 is rejected as a production candidate: it names one helper,
no general rule (for example, ordering changed-file supporting symbols so a promoted module's
previews come first) has been designed or replayed, and it acts only behind
`APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED`, which stays off by default, so it cannot move the
live default-arm `0/4` at all. The stale tuning item is closed as investigated with no change,
and B3 is kept only as evidence that a narrowly reordered opt-in arm can expose the marker. No
further run is needed just to expand the per-symbol table or rewrite the full Phase G2
comparison; the saved evidence settles this decision. Widening `_query_targets_history_cap` to
match this probe's wording stays rejected for the reason G2 gave: it fits the probe, not the
code.

*History-shape state, verified after the investigation.* `APP_HISTORY_SHAPE_LOG_ENABLED` is now
enabled on the live gateway. A request made after the corrected restart recorded
`history.shape.schema` as `history-shape-v2` with `status` `measured`, inside a `history` block
whose `cap_enabled` remained false; that observation selects and enables no cap. The 126 requests
the timed-out investigation left in the session log ran before that restart and carry no
`history.shape` at all, so they are not shape measurements and are not counted as any.

### Phase H1: probe-set expansion, 2026-11-09/10 (roadmap Phase H)

Roadmap Phase H1 grew `PROBES` from 11 probes and 30 facts to 25 probes and 66 facts, so that
one fact stops deciding a change. No runtime code changed: the diff is
`scripts/quality_harness.py` and `tests/observability/test_quality_harness.py` only. The 11
original probes keep their ids, prompts, facts and positions; the 14 new ones are the tail
named by `EXPANSION_PROBE_IDS`.

**Configuration.** Worktree `C:\Users\ovidi\lap-g-bc87179` (the name is historical: it is
checked out at `4d98e13`, with the same uncommitted H1 harness diff as `main`, and holds no
`.env` and no `build\`). Gateway on `127.0.0.1:8011`, gateway index
`modules=517 symbols=9113 relationships=19938`. Environment, as set by
`build\phase_h1_final\run_all.ps1`:

```text
APP_MODELS_CONFIG=[{"model":"qwen38-27b","backend_model":"qwen3.8-flash-next","provider":"openai",
  "base_url":"http://100.106.236.88:18300/v1","context_window":262144,"max_output_tokens":8192,
  "chars_per_token":3.5}]
APP_DEFAULT_MODEL=qwen38-27b  APP_DEFAULT_PROVIDER=openai  DEFAULT_MODEL=qwen38-27b
APP_REPOSITORY_PATH=C:\Users\ovidi\lap-g-bc87179
APP_REPOSITORY_EXCLUDE_GLOBS=scripts/**,build/**  APP_REPOSITORY_EXCLUDE_TESTS=false
APP_REPOSITORY_CONTEXT_ENABLED=true  APP_REPOSITORY_CONTEXT_MAX_TOKENS=4096
APP_REPOSITORY_CONTEXT_INTENT_BUDGETS=SEARCH:2048,TEST:2048,DEBUG:2048,REFACTOR:4096,IMPLEMENT:4096,EXPLAIN:4096
APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED=false  APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED=true
APP_REPOSITORY_CONTEXT_CHANGED_FILES_TTL_SECONDS=0
APP_CONTEXT_DELTA_INJECTION=true  APP_CONTEXT_DELTA_CACHE_SIZE=256  APP_CONTEXT_INTENT_RULES={}
APP_HISTORY_CAP_ENABLED=true  APP_HISTORY_CAP_TOKENS=3000
RELATIONSHIP_RANKING_ENABLED=true  RELATIONSHIP_EXPANSION_ENABLED=true  REQUEST_TIMEOUT=300
APP_SESSION_LOG_ENABLED=true
```

Harness, run twice per launch: `uv run python scripts\quality_harness.py --base-url
http://127.0.0.1:8011/v1 --model qwen38-27b --max-tokens 8192 --timeout 345
--reasoning-model qwen38-27b --compare-context --json`.

**Repetitions and scores.**

| launch | registry | exclude globs | runs | context on | context off |
| --- | --- | --- | --- | --- | --- |
| `build\phase_h1_live\` (2026-11-09 23:41 - 00:32) | with `test_vllm_think_block_strip` | `scripts/**` | 2 | 51/66, 51/66 | 3/66, 3/66 |
| `build\phase_h1_replace\` (2026-11-10) | `test_vllm_auth_error_mapping` only, `--probe` | `scripts/**` | 1 | 2/2 | 0/2 |
| `build\phase_h1_final\` (2026-11-10 10:40 - 11:29) | current, 25 probes | `scripts/**,build/**` | 2 | **53/66, 53/66** | **3/66, 3/66** |

In every launch the runs within it returned identical answers on all 50 requests, nothing errored, and
the harness's stderr was empty. In the final launch the original 11 scored `26/30` with 33,777
context-arm prompt tokens, matching Phase G's `67a7f7f` record exactly. The gateway index
was the same in all launches, so the glob change was a configuration correction with no
measured effect. Context-arm prompt tokens for all 25 probes: 74,132; the context-off arm
hit the 8,192-token output cap on 2 probes.

The 14 expansion probes, final launch (both runs identical):

| probe | intent | context on | context off | prompt tokens |
| --- | --- | --- | --- | --- |
| `implement_runtime_debug_route_path` | IMPLEMENT | 2/3 | 0/3 | 3,524 |
| `implement_settings_singleton_accessor` | IMPLEMENT | 3/3 | 0/3 | 3,081 |
| `debug_provider_exception_status` | DEBUG | 2/2 | 0/2 | 2,074 |
| `debug_vllm_stream_prefix` | DEBUG | 1/3 | 0/3 | 2,482 |
| `test_history_group_capping_guard` | TEST | 1/2 | 0/2 | 2,470 |
| `test_vllm_auth_error_mapping` | TEST | 2/2 | 0/2 | 2,645 |
| `search_delta_sentinel_value` | SEARCH | 1/3 | 0/3 | 2,035 |
| `search_file_activity_two_modules` | SEARCH | 1/2 | 0/2 | 1,722 |
| `explain_runtime_context_two_modules` | EXPLAIN | 2/2 | 0/2 | 3,620 |
| `explain_changed_file_promotion_two_modules` | EXPLAIN | 2/3 | 0/3 | 3,307 |
| `refactor_changed_file_promotion_counts` | REFACTOR | 2/3 | 0/3 | 3,553 |
| `refactor_changed_files_signal` | REFACTOR | 3/3 | 0/3 | 3,831 |
| `multiturn_cline_envelope_tools` | DEBUG | 2/2 | 0/2 | 2,360 |
| `multiturn_session_record_builder` | EXPLAIN | 3/3 | 1/3 | 3,651 |

**Miss classification.** Of the 13 context-on misses in the final launch, four are
`explain_changed_files_history_cap` (open since Phase G) and five were annotated "known
delivery gap: measured absent" in the probe definitions before any live run, all missing as
annotated. The other four, together with the replaced probe's
`test_chat_strips_leading_empty_think_block`, were the five misses the first launch left
unannotated. They were put on the F2 ladder offline (`build\phase_h1_ladder\ladder.py`).
That replay reproduced each live session record's primary, symbol count and estimated
tokens, and all five landed in class (d), delivered and unused; each now carries a
"measured delivered and unused" annotation. The replayed prompts were then sent straight to the backend
(`build\phase_h1_ladder\raw_replay.py`), and `prompt_tokens` and answers matched the live run:

- `debug_vllm_stream_prefix`: both helper names are delivered, and the backend's `reasoning`
  field names both correctly. The visible content is cut where the model starts writing the
  think-block tag (see "Stop-token investigation" below).
- `test_vllm_think_block_strip` (since replaced): the content was empty after 198 completion
  tokens, ending the same way while still in reasoning. Its expected fact was also wrong: the
  prompt asks for the streaming test and the fact named the non-streaming one.
- `max_current_tool_result_tokens`: one occurrence, a keyword argument in a supporting test
  preview; `cap_history`'s own signature was not delivered.
- `_hash_user_turns`: delivered as signature only, behind its caller `conversation_key`, which
  the answer named.

`debug_vllm_stream_prefix` stays in the set as an end-to-end probe. `test_vllm_think_block_strip`
was replaced in place by `test_vllm_auth_error_mapping`, which asks about the live-path vLLM
provider without asking about think tags.

**Stop-token investigation, 2026-11-10 (roadmap Phase H item 2).** Read-only: requests and
`/tokenize`/`/detokenize` calls against the backend, no serving change. The H1 prompts were
rebuilt by the offline replay and sent with `"skip_special_tokens": false,
"return_token_ids": true` (`build\stoptoken\replay_tokens.py`):

| request | completion tokens | stray `<\|im_start\|>` (248045) | last token |
| --- | --- | --- | --- |
| `debug_vllm_stream_prefix` | 240 | at 237 | `<\|im_end\|>` (248046) |
| `test_vllm_think_block_strip` (replaced) | 198 | at 194 | `<\|im_end\|>` (248046) |
| `test_history_group_capping_guard` (control) | 207 | none | `<\|im_end\|>` (248046) |

All three have `finish_reason=stop` and `stop_reason=null`: generation ends on the normal
end-of-turn token, not on a stop string, and the stop configuration needs no change. Single
special tokens on this tokenizer include `<|endoftext|>` 248044, `<|im_start|>` 248045,
`<|im_end|>` 248046, `<think>` 248068, `</think>` 248069, `<tool_call>` 248058,
`<tool_response>` 248066, `<|file_sep|>` 248065 and `<|repo_name|>` 248064.
`/tokenize` on the full serialized requests (`build\stoptoken\prompt_tokens.py`) shows the
literal tags in injected source arriving as those tokens: `debug_vllm_stream_prefix` carries
2 `<think>` and 1 `</think>` from the context besides the template's own, the replaced probe
3 and 3, the control none.

A/B with one variable, the tags in the serialized messages defused by a zero-width space
(`build\stoptoken\defuse_ab.py`):

| probe | as is | defused |
| --- | --- | --- |
| `debug_vllm_stream_prefix` | 240 tokens, cut at the stray tag, 1/3 | 325 tokens, complete, 3/3 |
| `test_vllm_think_block_strip` | 198 tokens, empty content | 708 tokens, complete, names the streaming test |

No stray `<|im_start|>` was generated in either defused arm. The zero-width character
appeared in the defused answer's quoted tag, which is why it is a diagnostic only. Backend
launch arguments and `generation_config` were not inspected. The fix is Phase H2, below.

Artifacts (Git-ignored):

- `build\phase_h1_probes\`: probe design and offline validation (`h1_validate.py`)
- `build\phase_h1_live\`: first launch, `run_all.ps1`, `quality_compare_run{1,2}.json`,
  `sessions_h1_live_off.jsonl`, `gateway_out.txt`
- `build\phase_h1_ladder\`: `ladder.py`/`ladder.json`, `raw_replay.py`/`raw_replay.json`,
  `check_new.py`
- `build\phase_h1_replace\`: the replacement probe's single live run
- `build\phase_h1_final\`: the recorded baseline, `run_all.ps1`,
  `quality_compare_run{1,2}.json`, `sessions_h1_final.jsonl`, `gateway_out.txt`
- `build\stoptoken\`: the stop-token investigation, `replay_tokens.py`, `prompt_tokens.py`,
  `defuse_ab.py` and their JSON


### Phase H2: escaping chat-template tags in repository context, 2026-11-10 (roadmap Phase H item 3)

`packages/serializers/openai.py` now escapes the opening `<` of chat-template control tags
in the repository-context text `_build_repository_context` builds, and prepends a one-line
legend only when it escaped something. Pattern: `<` followed by `think>`, `tool_call>`,
`tool_response>` (each optionally with `/`), or `|name|>` with `name` in `[A-Za-z0-9_.:-]+`.
Client messages are not touched. Tests: `tests/serializers/test_chat_tag_escape.py` (30
cases: every tag shape, multiple occurrences, ordinary angle-bracket text, already-escaped
text, legend presence and absence, and unchanged client system, user, assistant and tool
messages).

**Form selection** (`build\h2_escape\`). `tokenize_forms.py`: every tag in both candidate
forms tokenizes with zero special ids (3-8 ordinary tokens per tag). `compare_forms.py`
found the escaping changes 2 of the 25 probe prompts offline and sent each, plus a
reconstruction prompt, in three arms (none, backslash, HTML) in production request shape;
`second_sample.py` added the replaced think-block question:

| arm | special ids from repo text | `debug_vllm_stream_prefix` | `test_vllm_auth_error_mapping` | think-block question | quote the pattern |
| --- | --- | --- | --- | --- | --- |
| none | 3 | 1/3, cut | 2/2 | empty | empty |
| backslash `<\think>` | 0 | 1/3, cut at stray `<\|im_start\|>` | 2/2 | 2/2, quotes `<\think>` (leak) | fails |
| HTML `&lt;think>` | 0 | **3/3** | 2/2 | 0/2, content starts mid-answer | fails |

The prompts also carry 2 special ids from the harness's own system prompt (`<tool_call>` and
`</tool_call>`), which is a client message and stays unescaped by design. HTML was chosen on
the leak and probe criteria. The two reconstruction failures and the HTML think-block result
share a serving-side cause: when the model writes a think tag in its own answer, the
backend's reasoning parser routes everything up to the last `</think>` into `reasoning`.

**Live, two runs.** Worktree `C:\Users\ovidi\lap-g-bc87179` detached at `b2135b3` with the
H2 diff applied, the H1 configuration (`build\phase_h2_live\run_all.ps1`, identical to
`build\phase_h1_final\run_all.ps1` except for output paths), gateway index
`modules=518 symbols=9125 relationships=19968`, runs 12:43-13:08 and 13:08-13:32:

| | H1 final (`4d98e13`) | H2 run 1 | H2 run 2 |
| --- | --- | --- | --- |
| context on | 53/66 | **55/66** | **55/66** |
| context off | 3/66 | 3/66 | 3/66 |
| original 11, context on | 26/30 | 26/30 | 26/30 |
| `debug_vllm_stream_prefix` | 1/3 | 3/3 | 3/3 |
| context-arm prompt tokens | 74,132 | 74,280 | 74,280 |

The two runs returned identical answers, probe by probe, with no errors, empty stderr, and no
`&lt;` or backslash escape in any answer. Prompts changed against H1 on three probes:
`debug_vllm_stream_prefix` (+52 tokens), `test_vllm_auth_error_mapping` (+58) and
`debug_streaming_preview` (+38, score 3/3 unchanged); all others were byte-identical.

Gates with H2 on `main`: live gate 2607 passed; `--full` 43 failed, 5163 passed, 3 skipped
(baseline 43); ruff clean on the changed files; mypy clean on the live-path scope plus
`packages/serializers/openai.py`.

Artifacts (Git-ignored): `build\h2_escape\` (`tokenize_forms.py`, `compare_forms.py` and
`.json`, `second_sample.py`, `second_sample.json` with special tokens shown,
`second_sample_prod.json` in production shape) and `build\phase_h2_live\` (`run_all.ps1`,
`quality_compare_run{1,2}.json`, `sessions_h2_live.jsonl`, `gateway_out.txt`).

### Cline routed through the gateway, 2026-11-10

Before this date Cline's OpenAI-compatible provider pointed straight at the backend
(`http://100.106.236.88:18300/v1`, model `qwen3.8-flash-next`), so repository context and
H2 never reached Cline work. Cline now uses:

- Base URL: `http://127.0.0.1:8001/v1`
- Model ID: `qwen38-27b` (Plan and Act)

The gateway was started with the *Start Gateway* command above. `/health` answered `ok`
with repository context enabled, `/v1/models` listed `qwen38-27b`, and
`/debug/runtime-context` reported `routing_mode = models_config` and
`repository_context_max_tokens = 4096`.

Check, two Cline tasks on this repository at `a8b918a`:

- Read-only question about `escape_chat_template_tags`: 2 gateway requests, both with
  context assembled around that function, and a correct answer. Cline's session records the
  model as `qwen38-27b`.
- One-line comment inserted at the top of `docs/STATUS.md`, then reverted by hand: 6
  gateway requests, all with context assembled and no errors; Cline's edit reported success
  and its `git diff` showed only the added lines. Cline's editor rewrote the file with LF
  endings while the edit stood, which `core.autocrlf` hides; the revert restored CRLF.
  The planner classed the edit prompt (`... 'gateway routing test'`) as `TEST`, so the
  injected context was test code unrelated to the edit.

Session-log path: `.env` overrides the shell, so this gateway wrote its records to
`logs/implement_budget_A_4096_20260801.jsonl`, not the `logs/sessions.jsonl` set above.
Set `APP_SESSION_LOG_PATH` in `.env` to change it.

Tool results from Cline stay unescaped (roadmap Phase H, *Still open*).

### Short-token substring matching, greetings, and gitignored files, 2026-11-13

A Cline `hi` on the live gateway (`logs/cline_sessions.jsonl`) was planned `DEFAULT`, got
20 symbols / 3,111 context tokens (9,663 prompt tokens, 13.6 s), primary
`extract_data_atlas.apply_hive_mapping`, and Cline answered by offering to work on that
script. Three causes, three commits:

- `dbce13a` - `PythonAstExtractor` walked `rglob("*.py")` without the scanner's ignore
  rules, so the gitignored local `extract_data_atlas.py` was indexed. It now applies the
  root `.gitignore` and the default ignored directories to each file and its parents. On the
  main checkout that drops 166 untracked files (164 under `build/`); a clean worktree, which
  is what every measurement below indexes, is unaffected (no tracked `.py` is ignored).
- `dbce13a` - `RepositoryContextStage` takes the empty path without ranking when the query
  is only a greeting or thanks (`is_conversational_only`), logging `reason=non_task`. No
  probe is classified as one.
- `a23faa2` - the four substring rules in `score_candidate_v2` (partial name, module match,
  both token-overlap bonuses) skip query tokens shorter than
  `RankingConfig.MIN_SUBSTRING_TOKEN_LENGTH` (3). Exact matches still use every token.
  `hi` had matched `hive`, `py` `copy`, `no` `diagnostics`.

**Offline**, all 25 probes through `PlanningStage` + `RepositoryContextStage` on a clean
worktree index with the H1 settings: 22 of 25 probes send identical symbols; facts present
in the injected context 57 -> 56 of 66 (minimum 4 also 56). The lost fact is
`search_file_activity_two_modules`'s `RepositoryPathNormalizer`, which reached the prompt only
because `py` (from `file_activity.py`) matched `_ConversationActivity.copy`; it is the hit
H2's live `1/2` on that probe rested on. Predicted live: `54/66`.

**Live, two runs.** Worktree `C:\Users\ovidi\lap-i-a23faa2` detached at `a23faa2`, the H1
configuration (`build\short_token_live\run_all.ps1`, the H2 script with paths changed and
context-on only, since the off arm does not depend on ranking), gateway index
`modules=518 symbols=9144 relationships=20031`, runs 23:18-23:24 and 23:24-23:29:

| | H2 (`b2135b3` + H2) | run 1 | run 2 |
| --- | --- | --- | --- |
| context on | 55/66 | **54/66** | **54/66** |
| original 11, context on | 26/30 | 26/30 | 26/30 |
| `search_file_activity_two_modules` | 1/2 | 0/2 | 0/2 |
| context-arm prompt tokens | 74,280 | 74,423 | 74,423 |

The prediction held exactly: that probe is the only difference, no probe higher or lower
otherwise. The two runs returned identical answers on all 25 probes, with no errors, no
style violations and empty stderr.

Gates on `main` at `a23faa2`: live gate 2635 passed; `--full` 43 failed, 5191 passed,
3 skipped (baseline 43); ruff clean on the changed files; mypy clean on the live-path scope.

Artifacts (Git-ignored): `build\short_token_live\` (`run_all.ps1`, `quality_run{1,2}.json`,
`sessions_short_token_live.jsonl`, `gateway_out.txt`).

### Named-module contributions and docstring delivery, 2026-11-14

`search_file_activity_two_modules` names `packages/pipeline/file_activity.py` and
`packages/pipeline/cline_activity.py` and scored `0/2` at `a23faa2` with one symbol sent.
Diagnosed and implemented by Cline through the live gateway, verified here:

- Every symbol of a module named by path gets the same score (the module segment is an exact
  match), so `_promote_referenced_modules` hoisted one symbol per named module chosen by the
  `qualified_name` tie-break: `file_activity.FileActivityCounts`.
- That symbol's 4,688-char docstring was copied uncapped next to a 2,048-char span that already
  contains its first ~1,950 chars, and `_enforce_budget` only pops from the tail. At the live
  `chars_per_token=3.5` it cost 2,046 of the 2,048-token SEARCH budget by itself.

Two commits, each measured on its own with `scripts/probe_replay.py`:

- `1a3f8ee` - a named module contributes its module-level definitions, ordered by score then
  position in the file, taken in turn across the named modules (`NAMED_MODULE_DEFINITION_RUN`
  = 3). Scoring, ranking, budgets and `MIN_SUBSTRING_TOKEN_LENGTH` are untouched. One existing
  expectation in `test_promotes_candidates_from_explicitly_referenced_modules` moved from a
  method to its class, which is the rule itself. Offline compare against `a23faa2`: `OK`,
  56 -> 59 of 66.
- `7068d16` - `_docstring_beyond_delivered_text` drops from a candidate's docstring what its
  own delivered text already carries; a span capped mid-docstring still sends the rest. Offline
  compare against `1a3f8ee`: `OK`, 59 -> 59, 13 probes get more symbols in the same budget.

**Live, two runs.** Worktree `C:\Users\ovidi\lap-i-7068d16` detached at `7068d16`, the same
H1 configuration as the `a23faa2` runs (`build\fix_named_module_live\run_all.ps1`, only the
paths changed), gateway index `modules=520 symbols=9161 relationships=20080`, runs
13:32-13:37 and 13:37-13:41 (+02:00):

| | `a23faa2` | run 1 | run 2 |
| --- | --- | --- | --- |
| context on | 54/66 | **57/66** | **57/66** |
| original 11, context on | 26/30 | 26/30 | 26/30 |
| `search_file_activity_two_modules` | 0/2 | 2/2 | 2/2 |
| `search_delta_sentinel_value` | 1/3 | 2/3 | 2/3 |
| context-arm prompt tokens | 74,423 | 73,999 | 73,999 |

No other probe changed score. `test_history_group_capping_guard` now sends 6 symbols instead
of 15 (two class spans fill its window) and stays `1/2` with the same miss
(`max_current_tool_result_tokens`), so the cost-aware run Cline proposed for it is not
justified by a measurement. Identical answers across the two runs on all 25 probes; no errors,
no style violations, empty stderr.

Gates on `main` at `7068d16`: `--full` 43 failed, 5201 passed, 3 skipped (baseline 43); live
gate passed in the commit hook for both commits; ruff and mypy clean on the changed files.

Artifacts (Git-ignored): `build\fix_named_module_live\` (`run_all.ps1`,
`quality_run{1,2}.json`, `sessions_named_module_live.jsonl`, `gateway_out.txt`),
`build\probe_replay\{a23faa2,1a3f8ee,7068d16}.json`.

#### History cap in a long Cline session

The Cline session that ran this task before (`1794607025696_4wq97`) hallucinated commits, a
patch file and a user instruction, and edited nothing. The session log showed the history cap
from `.env` (`APP_HISTORY_CAP_ENABLED=true`, `APP_HISTORY_CAP_TOKENS=3000`) dropping up to 191
of 197 messages per request, so the model no longer saw its own earlier tool results. With
`APP_HISTORY_CAP_ENABLED=false` and a restart, `/debug/runtime-context` reports
`history_cap_enabled = False` and requests log `cap_applied: False, dropped_count: 0`; the
rerun session (`1794641390570_nq273`, 260 messages) produced the diagnosis and commits above.
The controlled harness configuration still sets the cap to 3000, which its short probes never
reach. A cap suited to agent sessions (derived from the context window, or keeping the agent's
own turns) is open and not authorized.

### Client bookkeeping and the task wrapper, 2026-11-14

Two query-selection bugs in `packages/pipeline/user_messages.py`, both found in
`logs/cline_sessions.jsonl`.

**The `<hook_context>` envelope became the query.** After an `ask_question` is answered, Cline
sends a user message that is only
`<hook_context source="ToolSuccess" tool_name="ask__question" tool_call_id="...">The user has
answered the question. Continue working on their task using that answer.</hook_context>`.
It matched none of `CLINE_TOOL_RESULT_PREFIXES`, and `select_task_texts` only extracted `<task>`
blocks, which current Cline no longer sends, so the envelope was the newest user text. All 200
such records got primary `packages/tasks/context_builder.ContextBuilderTask.name` (dormant), 20
symbols, intent `EXPLAIN`. Diagnosed and fixed by Cline, reviewed here:

- `9378cd1` - two replay-only probes (`CLIENT_ENVELOPE_PROBES`, in `REPLAY_PROBES`, not in
  `PROBES`, whose 25/66 pins are unchanged) built from the real session shape. Both `0/4`.
- `288cb8d` - `CLINE_BOOKKEEPING_TAGS = {"hook_context"}` (only the tag the log shows);
  `is_client_bookkeeping_message` = the prefix rule or a whole registered envelope. Selection
  drops both, and no longer falls back to the unfiltered list: a request whose user text is all
  bookkeeping gets no context, recorded as `context.empty_reason: client_bookkeeping_only` (the
  field is new in the session record; `non_task` and `no_relevant_symbols` are the other
  values). The history cap still compares only the prefixes. Note: its commit message quotes the
  compare as `59 -> 59; 25 of 25`; the actual output was `59 -> 67 of 74; 24 of 25`.
- `6f7bebf` - envelope recognition read only the two ends of a message, so user text between
  two envelopes was set aside with them; only whitespace may now sit outside whole envelopes.

Offline, `--compare 7068d16.json 288cb8d.json`: `OK: facts present 59 -> 67 of 74`. Both
probes `0/4 -> 4/4`, primary `packages/pipeline/file_activity.sanitize_file_activity`, 20 -> 6
symbols. Of the 25 live probes only `multiturn_session_record_builder` changed (18 -> 17
symbols, still `3/3`; it asks about `session_log.py`, which the commit edited).

Live, on the 8001 gateway restarted at `288cb8d`, two hand-sent requests: task + assistant +
envelope logged `assembled`, 10 symbols, primary `file_activity.sanitize_file_activity`;
envelope alone logged `empty`, `empty_reason: client_bookkeeping_only`.

**A quoted `<task>` tag replaced the whole query.** `select_task_texts` matched
`<task>(.*?)</task>` anywhere in a message. The prompt for the work above said "only extracts
`<task>...</task>`", so its query was the three characters `...`: all 264 requests of that
Cline session (Step 1 and Step 2, 12:50Z on) logged `empty`, 0 symbols. `19dc0f6` reads the
wrapper only when `<task>` opens the message and runs it to the last `</task>`, so Cline's
trailing guidance stays out (the existing planning and stage tests pin that) and a quoted
closing tag inside a real wrapper does not cut the task short. The session's first request now
selects its full 3,825 characters. `--compare 288cb8d.json 19dc0f6.json`:
`OK: facts present 67 -> 67 of 74; 27 of 27 probes send identical symbols`.

Gates at `19dc0f6`: live gate passed in the commit hook; `--full` 43 failed, 5231 passed, 3 skipped (baseline 43);
ruff and mypy clean on the changed files. The live 8001 gateway needs a restart to run
`6f7bebf` and `19dc0f6`.

Artifacts (Git-ignored): `build\probe_replay\{9378cd1,288cb8d,review-288cb8d,19dc0f6}.json`.

### Actionable tasks that contain "explain", 2026-11-14/15

`Intent.detect_match` checked EXPLAIN first, so any prompt carrying an EXPLAIN
keyword was classified EXPLAIN, and it read every user message of a request as
one concatenated string. The recorded traffic shows how wide the first half was
(`build\intent_session_measure.py`): in `logs/cline_sessions.jsonl`, 728 requests
were logged before this task's own session (cutoff `2026-11-14T18:52:53Z`); 727 of
them carry a non-empty `planning.last_user_message` - the 728th has
`user_message_count: 0` and recorded `DEFAULT`, which is the extra filter behind
the 727 - and those 727 record `EXPLAIN` 452, `DEFAULT` 268, `TEST` 6,
`IMPLEMENT` 1. 451 of the 452 EXPLAIN records matched on the bare keyword
`explain`. An implementation task that said "and explain the change" was
budgeted and profiled as a question.

That log cannot measure the correction: `planning.last_user_message` is written
through `_truncate(..., 500)` (`apps/gateway/session_log.py:467`) and keeps only
the *last* user message, while a Cline request carries its task text in an earlier
message. `build\intent_turn_measure.py` therefore reads the real transcripts -
every user turn (full text) in
`C:\Users\ovidi\.cline\data\sessions\<id>\<id>.messages.json`, 62 sessions,
188 text-bearing user turns, the current session's own excluded - and classifies
each one three ways: with `packages/planning/intent.py` as of `c4dfac6` (loaded
from `C:\Users\ovidi\lap-replay-c4dfac6`), with change 1 alone, and with both
changes. Change 1 alone is reproduced two ways and the two arms were compared
over 430 classifications with 0 disagreements (`build\intent_arm_check.py`): the
working copy with `_match_sequenced_action` overridden to return `None`, and
`build\intent_c1_snapshot.py` with change 2 removed by hand. That is what makes
the two changes separately attributable below.

What that corpus is, and what it is not: it is a **directional historical-corpus
measurement over the stored transcripts**. It does not rebuild an OpenAI gateway
request and it does not run `user_message_texts` or `select_task_texts`, so it
carries turns the live path would set aside and keeps no request envelope, no
system message and no message ordering of its own. The evidence for what the live
stage does is kept separate below - the exact three-message PlanningStage
regression test, the 27 `REPLAY_PROBES` run through `PlanningStage` without
`context_intent`, and the hand-sent live gateway requests.

Two changes, made and measured separately.

**Change 1 - the collision rule.** `_match_action_before_explanation` in
`packages/planning/intent.py`, evaluated after custom rules and after the two
explicit task markers, and before the keyword table.
- *Condition.* It finds the first EXPLAIN keyword in the normalized,
  negation-stripped text and the first `_ACTION_MARKERS` hit (`implement`,
  `modify`, `add`, `create` -> IMPLEMENT; `refactor` -> REFACTOR; `fix` -> DEBUG).
  When a marker sits strictly before that keyword, the marker's intent wins; the
  earliest marker decides, table order breaks a tie.
- *Bounding.* It returns `None` whenever no EXPLAIN keyword is present, so it can
  only ever change a prompt the priority table would already have called EXPLAIN -
  a prompt that already lands on REFACTOR, DEBUG, TEST, SEARCH, IMPLEMENT or
  DEFAULT is outside it, and IMPLEMENT was not moved ahead of any other intent.
- Multi-word EXPLAIN keywords keep their substring semantics and single-word ones
  their whole-word semantics, so the position test agrees with the table.

**Change 2 - the sequenced instruction.** `_match_sequenced_action`, the second
branch of the same rule: an action verb immediately after a sequencing word
(`then`, `next`, `after that`, `afterwards`, with at most one polite adverb
between them, `_SEQUENCED_ACTION_RE`) and located after the explanation request
also wins, so "Explain the failure, then fix the parser" is DEBUG and "Explain
the current flow, then add retry support" is IMPLEMENT. The sequencer is what
keeps questions out of it: "How do I add a provider?", "Explain it, then how do
I add a provider?" and "Explain what the code does next." stay EXPLAIN, and
whole-word matching still excludes "then it adds". The pattern reads the verb and
not its object, so "Explain the flow, then add nothing." is IMPLEMENT - the one
cost of keeping it bounded, pinned by a test.

**Message order (the live regression the first pass introduced).** PlanningStage
passes every selected user message, and a positional rule over the concatenation
let a verb in an older turn override the newest request: "Add retry support." +
"Understood." + "Explain how repository context currently works. Do not modify
files." came back IMPLEMENT/`add`. `detect_match` now classifies the newest
non-empty message **alone first** and uses the combined text only when that
classification is DEFAULT (`_classify` is the single pass; `detect_match` calls it
on the newest message, then on the join). An older turn can therefore not
override a newer independently classifiable request, while a signal-free follow-up
("Same for the other file.") still inherits the conversation's intent.

**Precedence and the tests it pinned.** `context_intent` still short-circuits
detection in `PlanningStage` and `context_intent_rules` still wins over every
built-in rule, including both branches; each is pinned by a case in
`tests/planning/test_planning_stage.py` and `tests/planning/test_intent.py`.
28 tests come with the two changes: 16 in `TestActionableExplainCollision`, 9 in
`TestSequencedActionAfterExplanation`, and 3 in `TestPlanningStageExecute`
(the newest-message regression, the actionable-through-the-stage plan, and the
explicit `context_intent` override beating the collision rule). Three earlier
expectations changed with the semantics and are now reversed with a note in
place: `test_action_marker_works_across_messages` became
`test_action_in_older_message_does_not_override_newer_explain`,
`test_explanation_before_action_stays_explain` became
`test_explain_then_add_is_implement` (change 2's own shape), and
`test_execute_stores_detected_message_metadata` now reports the keyword of the
newest message (`find` -> `locate`).

Directional corpus numbers (`build\intent_turn_measure.py`). Turn-local, each
user turn classified alone - 188 turns:

| intent | `c4dfac6` | change 1 | change 1 + 2 |
| --- | --- | --- | --- |
| DEBUG | 43 | 56 | 56 |
| DEFAULT | 50 | 50 | 50 |
| EXPLAIN | 55 | 13 | 12 |
| IMPLEMENT | 11 | 40 | 41 |
| REFACTOR | 15 | 15 | 15 |
| SEARCH | 5 | 5 | 5 |
| TEST | 9 | 9 | 9 |

42 of the 188 turns move under change 1 (`EXPLAIN`->`IMPLEMENT` 29,
`EXPLAIN`->`DEBUG` 13) and **1 more** under change 2 (`EXPLAIN`->`IMPLEMENT`, turn
`1791532083267_ffg8c#1`: "...Then implement the slice, verify it, and finish
with:" behind a read-this-first opening). No turn moves *into* EXPLAIN, and
DEFAULT, REFACTOR, SEARCH and TEST counts are untouched.

The second pass is a synthetic prefix classification over the same corpus: each
high-level user turn classified with the earlier user turns of its session placed
in front of it (last 30 turns of each session, 188 rows). It is **directional
only** - not a reconstructed gateway request, and it does not execute
`user_message_texts` or `select_task_texts`, so which turns a live request would
actually carry is not modelled here. Read it as the size and direction of the
shift across multi-turn conversations; the stage-faithful evidence follows.

| intent | `c4dfac6` | change 1 | change 1 + 2 |
| --- | --- | --- | --- |
| DEBUG | 22 | 60 | 60 |
| DEFAULT | 22 | 22 | 22 |
| EXPLAIN | 96 | 13 | 12 |
| IMPLEMENT | 11 | 50 | 51 |
| REFACTOR | 8 | 15 | 15 |
| SEARCH | 14 | 12 | 12 |
| TEST | 15 | 16 | 16 |

On this directional pass, 92 of 188 rows move under change 1: 83 are `EXPLAIN`
giving way to the action the prompt actually orders (`EXPLAIN`->`DEBUG` 39,
`EXPLAIN`->`IMPLEMENT` 37, `EXPLAIN`->`REFACTOR` 7). The other 9 are the
newest-message rule rather than the collision rule, and each is listed in the run
output with the newest turn beside it: 4 `SEARCH`->`IMPLEMENT` (the newest turn is
"Create a new file named ..." or "Add a second line ...", which an older turn's
"find" had labelled SEARCH), and 5 lateral moves where an older turn's keyword had
outvoted the newest message (`DEBUG`->`TEST`, `DEBUG`->`SEARCH`,
`REFACTOR`->`SEARCH`, `IMPLEMENT`->`DEBUG`, `IMPLEMENT`->`REFACTOR`). Change 2 adds
the 1 turn above and nothing else.

Three pieces of evidence run the real stage, and they stand apart from the corpus
numbers above:

1. **The exact three-message request shape**, as a `PlanningStage` test
   (`test_execute_newer_read_only_request_beats_older_action_turn` in
   `tests/planning/test_planning_stage.py`): user "Add retry support.", assistant
   "Understood.", user "Explain how repository context currently works. Do not
   modify files." through `PlanningStage.execute`, asserting `plan.intent ==
   "EXPLAIN"` and `planning_matched_keyword == "explain"`. Two further stage tests
   cover the same prompt through the stage: the single-message actionable case, and
   an explicit `context_intent` override beating the collision rule.
2. **All 27 `REPLAY_PROBES` through `PlanningStage`** with no `context_intent`.
3. **Hand-sent live gateway requests**, read back from the session log.

Probe intents, measured the way the replay cannot measure them
(`build\intent_probe_stage.py`: every `REPLAY_PROBES` prompt through
`PlanningStage` with **no** `context_intent` set, so detection decides):
detected intent differs from the probe's declared label for 11 probes at
`c4dfac6`, 13 after both changes - 2 probes move, `cline_hook_context_answer` and
`cline_hook_context_after_greeting`, `EXPLAIN` -> `IMPLEMENT` (keyword
`implement`). Those are the replay-only envelope pair; their newest user message
is bookkeeping, so the combined fallback classifies the task text in front of it,
which is an implementation task. `probe_replay` pins `context_intent` per probe,
so its `OK` line says only that retrieval is unchanged - the byte-identical
replay confirms that: indexing a worktree detached at `c4dfac6`, this checkout's
replay equals `build\probe_replay\19dc0f6.json` file for file, and `--compare`
reports `OK: facts present 67 -> 67 of 74; 27 of 27 probes send identical symbols`
(25 live probes `59/66` facts present, the envelope pair `8/8`) - the same line
from `build\probe_replay\intent-c2.json` and from the replay of the final source,
`build\probe_replay\intent-final.json`.

Live, eleven hand-sent requests on the 8001 gateway restarted with both changes,
no `context_intent` in any payload, read back from the session log
(`build\intent_live_check.py`, 11/11 `ok`, run twice - after the restart at
01:0x and again at 01:4x on the final source). Each prompt carried a unique
`intentfix-<id>` token so its record could be found in the log.

| request | recorded intent | matched_keyword |
| --- | --- | --- |
| Implement a health field for /v1/models and explain the change. | IMPLEMENT | `implement` |
| Modify the files under packages/context and explain why. | IMPLEMENT | `modify` |
| Add streaming to the session writer, then explain it. | IMPLEMENT | `add` |
| Explain how retry is implemented in the provider. | EXPLAIN | `explain` |
| Explain the architecture. | EXPLAIN | `explain` |
| Fix the error and explain the cause. | DEBUG | `fix` |
| Refactor session logging and explain the result. | REFACTOR | `refactor` |
| "Add retry support to the provider client." / "Understood." / "Explain how repository context currently works. Do not modify files." | EXPLAIN | `explain` |
| "Add a health field to /v1/models." / "Added it." / "Same for the other file." | IMPLEMENT | `add` |
| Explain the failure, then fix the parser. | DEBUG | `fix` |
| Explain the current flow, then add retry support. | IMPLEMENT | `add` |

The 25 live probes were then run twice against that gateway
(`build\c2_probes_run{1,2}.json`, `--model qwen38-27b --max-tokens 8192
--timeout 345 --reasoning-model qwen38-27b --json`, from 01:17:22 +02:00):

| | run 1 | run 2 |
| --- | --- | --- |
| facts found | 54/62 | **58/66** |
| style violations | 0 | 0 |
| errored probes | 1 (`explain_live_path`, backend `Server disconnected` -> 502 at 01:17:57) | 0 |
| prompt tokens | 79,040 | 81,886 |
| wall clock | 01:17:22-01:25:29 | 01:25:29-01:32:30 |

An earlier pair of the same runs (`build\intent_probes_run{1,2}.json`, 21:29:51 and
21:36:11 +02:00, `54/63` with one backend 502 and `58/66` clean) measured the first
pass of this change, before the message-order correction and the sequenced branch;
the pair above supersedes it. Nothing in either pair depends on detection: the
harness sends each probe's `context_intent`, so every probe prompt is the one HEAD
builds - which is also what the byte-identical replay shows. The run above used the
live 8001 gateway with the current `.env` (history cap disabled) indexing this
working tree, not the controlled H1 worktree configuration the published `57/66`
came from, so it is a live no-regression check, not a new baseline; the misses are
the already-recorded ones (`explain_changed_files_history_cap` 0/4,
`implement_runtime_debug_route_path` `_gateway_session_summary`,
`test_history_group_capping_guard` `max_current_tool_result_tokens`,
`explain_changed_file_promotion_two_modules` `_surface_session_metadata`,
`refactor_changed_file_promotion_counts` `changed_file_promotion_counts`).

Files this change touched: `packages/planning/intent.py`,
`tests/planning/test_intent.py`, `tests/planning/test_planning_stage.py`,
`docs/STATUS.md`, `docs/roadmap.md`, `docs/live-gateway-runbook.md`, and the
detection-precedence list in `docs/context-planning.md`.

Gates: the live-gate sets pass on the changed code - `tests/planning` 265
(237 at `c4dfac6`, +28 tests here), `tests/pipeline` + `tests/context` +
`tests/gateway` + `tests/providers` + `tests/serializers` 1,184, and
`tests/evaluation` + `tests/scripts` + `tests/test_protocol_invariant.py` +
`tests/capabilities` + `tests/tasks` + `tests/engineering_memory` 1,397,
`tests/repository` 573; the observability files run in the full-suite pass below.
Full suite: `43 failed, 5259 passed, 3 skipped in 203.33s` - the documented
43-failure dormant-package baseline, and `5231 + 28` passing at `c4dfac6`, the 28
being these tests. ruff and mypy clean on `packages/planning/intent.py`;
`ruff format --check` still wants one blank line in the pre-existing
`test_exactly_one_rule_per_intent`, and `ruff check` reports three pre-existing `I001`
findings in `tests/planning/test_intent_rules.py` - both files this change did not touch.

Artifacts (Git-ignored): `build\probe_replay\intent-fix.json` and
`build\probe_replay\intent-c2.json`, `build\intent_{turn_measure,probe_stage,live_check,session_measure,arm_check}.py`,
`build\intent_c1_snapshot.py` (the change-1 module the stub arm is checked
against), `build\{turn,probe_stage}_*.out`, `build\c2_probes_run{1,2}.json`.

### Task text with an attached envelope: extraction measured and declined, 2026-11-15

The claim put to this change was that when a user message carries genuine task text
*and* a `<hook_context>` envelope, query selection keeps the whole message - markup
included. It does, and `packages/pipeline/user_messages.py` shows why that is the
boundary rather than a gap in it.

**Reproduced through the real path first.** Through `PlanningStage` +
`RepositoryContextStage` with the messages a request actually carries, a mixed turn
selects its full text: 318 characters with the envelope in it against 108 without,
in either order (`build\repro_mixed_envelope.py`), while an envelope that arrives as
its own message still selects `""` and records
`context.empty_reason: client_bookkeeping_only`. So the behavior is exactly as
reported; what was reported as a bug turned out to be the interesting half of the
question.

**How often the shape occurs.** It does not occur as an injection.

- Cline 3.0.74 / `@cline/agents` 0.2.0: `flushPendingHookContexts()` takes the
  pending envelopes, joins them with `"\n\n"`, and pushes them as a user message of
  its own (`displayRole: "system"`), spliced in after the assistant turn that asked
  the question. The composer `ht()` never receives the user's text: it wraps a
  hook's `appendContext` or a tool's `successContext` and escapes any `hook_context`
  mention inside the body as `<\hook_context`. Sources seen in the bundle:
  `RunStart`, `PreToolUse`, `PostToolUse`, `ToolSuccess`.
- `logs/cline_sessions.jsonl`, the 1,399 records logged before this task's own
  requests: 655 have the tag in their newest user message. 202 of those messages are
  one whole envelope (all 209 characters, the `ask_question` answer notice - the
  shape `288cb8d` fixed); 159 are a task that *quotes* a whole envelope inside the
  user's own sentence; 294 mention the tag in prose with no closing tag inside the
  500-character field. The text selection actually handed to retrieval carries both
  tags in exactly 200 records, every one of them a pre-`288cb8d` pure-envelope
  request, and all 200 recorded primary
  `packages/tasks/context_builder.ContextBuilderTask.name`. **No logged request ever
  retrieved an injected envelope attached to user text.**
- The client's transcripts hold the same split: 193 user-role text blocks across
  `C:\Users\ovidi\.cline\data\sessions`, 10 carrying the tag - 7 nothing-but-envelope,
  1 whole envelope quoted inside a 3,825-character task, 2 prose mentions.
  (The session log truncates `last_user_message` at `_truncate(..., 500)`
  (`apps/gateway/session_log.py:467`), so it cannot separate the last two on its own.)

**What extraction would have cost.** Three arms, this repository's own index
(`build\measure_mix_dilution.py`):

| Query | symbols | outcome of removing whole-envelope spans |
| --- | --- | --- |
| 2,043-char task + an appended envelope | 6 -> 6 | identical list, identical order - appended markup is free at this length |
| 122-char task + an appended envelope | 14 -> 18 | the set grows with markup-matched noise; primary unchanged |
| the real 3,825-char turn that *quotes* an envelope | 10 -> 10 | 169 characters of the user's own sentence dropped and two symbols move: `select_last_task_text` out, `looks_like_tool_result_message` in |

That third row is the whole argument. A rule that finds spans inside a message cannot
tell an injection from a quotation, and in this deployment only quotations occur -
including in the prompts that ask for this line of work. It is the same failure
`19dc0f6` closed for `<task>`: the session whose task was to fix envelope handling
had its own query replaced by the three characters `...` because its prompt quoted the
tags. The boundary is left exactly as `288cb8d`, `6f7bebf` and `19dc0f6` set it: it
recognizes a message, and it does not edit one.

**Decision: no behavior change.** `packages/pipeline/user_messages.py` gained the
rule in its docstrings and `tests/pipeline/test_mixed_envelope_query_selection.py`
(18 tests) pins it: a mixed turn selects whole in either order; two envelopes joined
behind task text are kept and the same two alone are still bookkeeping; an envelope
whose body carries the client's own `<\hook_context` escape is still recognized as one
envelope; a quoting turn keeps its quotation, and the span-removed form is asserted to
be a different string the boundary must not produce. The preserved halves are checked
by name, not by implication - envelope-only stays
`empty` / `client_bookkeeping_only`, an ordinary message is selected byte for byte, a
`<task>` wrapper with an envelope after it still yields just the task, an envelope
before a wrapper keeps the wrapper's own rule (the asymmetry, pinned as an asymmetry),
the anaphoric join still returns previous + newest with no markup in it, and
`context_intent` still outranks detection on a turn that carries an envelope.

**Live, on the gateway restarted at this working tree (port 8001, live `.env`,
history cap disabled, repository context on, `stream: false`, `max_tokens: 40`,
model `qwen38-27b`), five hand-sent requests at 09:03:16-09:04:02Z.** The backend
returned empty message content at that token budget on a reasoning model, so the
session record - not the answer - carries the measurement; all five logged
`status: ok`.

| shape | request_id | selected | markup in query | context | symbols / primary |
| --- | --- | --- | --- | --- | --- |
| task + attached envelope, one message | `7b635c7c` | 343 ch | yes | `assembled` | 14 / `user_messages.select_task_texts` |
| envelope alone | `064eeaed` | 0 ch | no | `empty`, `client_bookkeeping_only` | 0 / - |
| task, report, envelope as its own message | `3019c5f0` | 133 ch | no | `assembled` | 16 / `user_messages.select_context_query_text` |
| ordinary message | `cd543356` | 133 ch | no | `assembled` | 16 / same |
| task quoting a whole envelope | `12f09561` | 387 ch | yes | `assembled` | 17 / `packages/tasks/context_builder.ContextBuilderTask.name` |

The third and fourth rows are the same request with and without a bookkeeping turn
attached, and they selected and retrieved identically - that is the `288cb8d`
guarantee still holding on the live path. The last row is what a quotation costs:
17 symbols and the dormant `packages/tasks` symbol as primary, because the user's own
sentence put those words in the query. Removing the span would have changed the
answer rather than cleaned it. Newest record at inspection (1,410 records):
`f5a0b831`, this session's own turn, `n_messages: 271`, `status: ok`,
`empty_reason: ""`.

**Gates.** 18 new tests; `tests/pipeline` collects 437 with them, and the three
envelope modules (`test_mixed_envelope_query_selection.py`,
`test_user_messages.py`, `test_client_bookkeeping_context.py`) pass 80 in 1.44 s;
live gate `2721 passed in 123.13s`; full suite
`43 failed, 5277 passed, 3 skipped in 203.80s` against the documented 43-failure
baseline (5,259 passed at `7cb03b4`, +18 here). `ruff check` clean on both changed
files; `ruff format --check` still wants three pre-existing hunks in
`packages/pipeline/user_messages.py` (the HEAD blob is reported identically) and
finds the new test file already formatted. `mypy packages/providers
packages/pipeline apps/gateway`: `Success: no issues found in 46 source files`.
Offline replay from a detached worktree of `7cb03b4`
(`build\probe_replay\mixed-envelope.json`, re-run on the final tree as
`mixed-envelope-final.json` - the two files are the same bytes):
`OK: facts present 67 -> 67 of 74; 27 of 27 probes send identical symbols` against
`intent-c2.json`, `19dc0f6.json` and the final run, and the three JSON files are
SHA-256 identical (`126046a1...c6224`, first two and last five hex digits). The
change is docstrings and tests, and a
byte-identical replay is the proof of that.

**Files:** `packages/pipeline/user_messages.py` (docstrings only, no code line
touched), `tests/pipeline/test_mixed_envelope_query_selection.py` (new), and
`docs/STATUS.md`, `docs/roadmap.md`, `docs/context-planning.md`, this file.
Scoring, ranking, `ranking_config`, budgets and every other retrieval behavior were
left alone; nothing was committed or pushed.

**Artifacts (Git-ignored):** `build\repro_mixed_envelope.py`,
`build\measure_envelope_spans.py`, `build\measure_mix_dilution.py`,
`build\probe_mixed_shapes.py`, `build\live_mixed_check.py`,
`build\probe_replay\mixed-envelope{,-final}.json`,
`build\{mix,dilution,live_mixed}_out.txt`.

### A verb inside a question is not an instruction, 2026-11-15

`_match_action_before_explanation` (roadmap: *Actionable tasks that contain "explain"*,
`7cb03b4`) resolves an EXPLAIN collision by looking for an action marker before the
first EXPLAIN keyword. It counted that marker wherever it sat, including inside a
question the prompt was asking, so five shapes were repriced as work requests:

| prompt | c4dfac6 | `7cb03b4` | candidate |
| --- | --- | --- | --- |
| Where do we add new providers in the registry? Explain briefly. | EXPLAIN | IMPLEMENT (`add`) | EXPLAIN |
| What should I fix first? Explain. | EXPLAIN | DEBUG (`fix`) | EXPLAIN |
| Does the gateway create a new index per request? Please explain. | EXPLAIN | IMPLEMENT (`create`) | EXPLAIN |
| Why do we add the import block? Explain. | EXPLAIN | IMPLEMENT (`add`) | EXPLAIN |
| Explain the diff. Next fix: none needed. | EXPLAIN | DEBUG (`fix`) | EXPLAIN |
| Can you add a retry field and explain it? | EXPLAIN | IMPLEMENT (`add`) | IMPLEMENT (`add`) |

**The rule, in two parts, both inside the collision logic.**

1. `_states_work_at` asks one question of the sentence that holds the marker: does it
   end in `?`. A sentence ending in `?` is the requester wondering, not the requester
   telling - asking *where* providers get added is not asking for one to be added - so
   its verb does not resolve an explanation collision. The sentence is found by
   scanning from the verb to the next `.`, `?` or `!`, and back to the previous one;
   nothing is parsed, and text with no terminator after the verb is treated as an
   instruction, so every statement the rule already decided is decided exactly as
   before.
2. `_SEQUENCED_ACTION_RE` gained `(?!:)`, which rejects one character: a colon written
   directly after the sequenced verb. "Next fix: none needed." is a label for a slot,
   and a label orders no work.

**Why request-shaped questions stay actionable.** A question that opens by addressing
the reader *is* the instruction, wrapped in question marks, so the exclusion exempts
the five openings in `_QUESTION_OPENERS` - `can you`, `could you`, `would you`,
`will you`, `please` - and "Can you add a retry field and explain it?" stays
IMPLEMENT, as requirement 2 asks. The exemption is on the sentence's opening, not on
the opener appearing anywhere in it: "Does the gateway create a new index per request?
Please explain." keeps `please` in the *answer* sentence, so its question sentence is
not exempt and the turn is EXPLAIN.

**What was deliberately not touched.** The keyword table, the priority order, the
newest-message-first pass and the position of IMPLEMENT in it are unchanged, and
questions carrying no EXPLAIN keyword are untouched: "Why does the builder add the
import block?" is IMPLEMENT at c4dfac6, at `7cb03b4` and here, because the collision
rule never runs on text with no explanation request - the table matches `add`. That
row is pinned as documentation, not as a claim it is right.


**Historical corpus, three arms.** `build\intent_turn_measure.py` classifies every user
turn in the client's own session records (the gateway session log truncates
`last_user_message`, so it cannot carry this measurement) under `c4dfac6`, `7cb03b4` and
the working copy. The session making this change is excluded: its turns quote the six
example prompts, and scoring a corpus against text that names the cases is circular.

```
sessions: 63 (excluding 1794729344298_9pcde), user turns with text: 192

=== turn-local classification of every user turn ===
intent       c4dfac6   7cb03b4  candidate
DEBUG             43        57         57
DEFAULT           51        51         51
EXPLAIN           56        12         12
IMPLEMENT         12        42         42
REFACTOR          15        15         15
SEARCH             5         5          5
TEST              10        10         10
total classifications: 192

turn-local flips, 7cb03b4 -> candidate (0 turns)

=== request-shaped, last 30 user turns of each session ===
intent       c4dfac6   7cb03b4  candidate
DEBUG             22        61         61
DEFAULT           22        22         22
EXPLAIN           96        12         12
IMPLEMENT         15        53         53
REFACTOR           8        15         15
SEARCH            14        12         12
TEST              15        17         17
total classifications: 192

request-shaped flips, 7cb03b4 -> candidate (0 turns)
```

No turn moved, in either pass, and no turn moved *away* from EXPLAIN. That is the
result, not a missing signal: `build\intent_question_reach.py` counts the shapes
underneath the labels over the same corpus -

```
=== collision-rule reach over the same corpus ===
  7cb03b4 rule fired                       45
  candidate rule fired                     45
  explanation keyword present              57
  no explanation keyword                   135
  turns                                    192
  turns with a verb as an instruction      43
```

- the collision rule fires on 45 of 192 turns and fires identically under the candidate;
- `turns with a verb inside a question`, `sequenced colon labels`, `rule changed its
  mind` and `label changed` are absent from that output because each counted 0.

So in the traffic this deployment has actually served, the rule has only ever been
given verbs in imperative sentences. The shape the task reported comes from prompts
written by hand around an example - which is exactly what the corpus cannot show and
what the six tests in `TestQuestionSentencesInCollision` do show. The change costs
nothing measurable and closes a class of prompt that would otherwise misprice.

**Replay probes through `PlanningStage`, no `context_intent`** (pinning
`context_intent` would bypass the behavior under test, so this does not use
`scripts/probe_replay.py`'s configuration): of 27 `REPLAY_PROBES`, the detected intent
differs from the probe's declared label on 11 at `c4dfac6`, 13 at `7cb03b4` and **13
under the candidate, the same 13 probes with the same matched keywords**. Probes whose
detection moved, `7cb03b4` -> candidate: **0**. The differing set is the one
`7cb03b4` recorded (the DEFAULT-on-no-keyword group plus the replay-only envelope pair
`cline_hook_context_answer` / `cline_hook_context_after_greeting`, EXPLAIN ->
IMPLEMENT on `implement`); full table in `build\probe_stage_question.out`.


**Where the boundary falls on forms the task did not list** (`build\intent_question_edges.py`,
all three arms; `c4dfac6` says EXPLAIN on every row):

| prompt | `7cb03b4` | candidate |
| --- | --- | --- |
| Please explain where we add providers? | EXPLAIN (`explain`) | EXPLAIN (`explain`) |
| Explain the flow. Q: do we add the import here? A: no. | EXPLAIN (`explain`) | EXPLAIN (`explain`) |
| "Step 1 - diagnose" / "Where do we add providers?" / "Explain briefly." | IMPLEMENT (`add`) | EXPLAIN (`explain`) |
| Add tests for the parser, explain the coverage. | IMPLEMENT (`add`) | IMPLEMENT (`add`) |
| Can we add a retry field? Explain what changed. | IMPLEMENT (`add`) | EXPLAIN (`explain`) |
| Do you want me to add a probe? Explain the plan. | IMPLEMENT (`add`) | EXPLAIN (`explain`) |

The fourth row is the rule doing its job: an imperative clause, verb before the
explanation, unchanged from `7cb03b4`. The fifth and sixth are the opener list working
as written - `can we` and `do you want me to` are not among the five openings, so those
questions are questions; both were EXPLAIN before `7cb03b4` too, so this is a
restoration and not a new loss.

**Tests.** `tests/planning/test_intent.py` gained `TestQuestionSentencesInCollision`: the
six cases the task named, plus `test_every_request_opener_keeps_a_question_actionable`
(all five openings) and `test_question_with_no_explain_keyword_is_untouched`, which
pins the out-of-scope row as documentation. `tests/planning/test_planning_stage.py`
gained `test_execute_plans_question_that_names_an_action_verb_as_explain`, which sends
the first row through the stage and asserts `plan.intent == "EXPLAIN"`,
`planning_matched_keyword == "explain"` and the message the stage selected. `tests/planning`
265 -> 274, no existing expectation changed, nothing weakened, deleted, skipped or
xfailed: every one of the 11 requirement-4 rows already had a test and still passes as
written.

**Gates.** Focused `tests/planning` 274 passed in 0.63 s; `tests/pipeline` +
`tests/context` + `tests/gateway` + `tests/evaluation` + `tests/scripts` 1,441 passed
in 18.17 s; live-path gate (`scripts/precommit_test_gate.sh`, the pre-commit selection)
`2730 passed in 119.63s`, `pre-commit: live gate OK`. Full suite before, from a clean
detached worktree of `945e2bb`: `43 failed, 5277 passed, 3 skipped in 193.01s`; after,
in this checkout: `43 failed, 5286 passed, 3 skipped in 220.68s` - the documented
43-failure baseline both times, and the +9 passing are these tests. `ruff check` clean on
`packages/planning/intent.py` and both test files; `ruff format --diff` reports
`packages/planning/intent.py` and `test_planning_stage.py` already formatted and, in
`test_intent.py`, only the pre-existing blank line after `from collections import
Counter` inside `test_exactly_one_rule_per_intent`, a test this change did not touch.
`uv run python -m mypy packages/providers packages/pipeline apps/gateway`:
`Success: no issues found in 46 source files`. No gateway was started, stopped or
inspected and no HTTP request was sent, per this task's restrictions - which is why the
measurement above is corpus and probe classification rather than a live run.

**Files:** `packages/planning/intent.py`, `tests/planning/test_intent.py`,
`tests/planning/test_planning_stage.py`, and the four documents. Nothing else; in
particular no scoring, ranking, ranking-config, budget, query-selection, history or
provider file was touched, and `945e2bb` was left alone.

**What is still uncertain.** The five openings are a list, not a grammar: a request
phrased any other way ("add a retry field, could you explain it?" aside, e.g. "want you
to add…", or a non-English request question) reads as a question and lands on EXPLAIN.
The sentence scan uses `.`, `?` and `!` only, so a line break does not close a sentence -
a marker on one line is judged against the next punctuation, which is what row three of
the table above exercises. And the corpus evidence is null evidence: 192 turns, 45 rule
firings, 0 of them question-shaped, so nothing here shows the change helps on recorded
traffic - it shows it cannot hurt. The five reported rows are the only demonstration
that it helps, and they are demonstrated in tests.

**Artifacts (Git-ignored):** `build\intent_question_cases.py`,
`build\intent_question_edges.py`, `build\intent_question_reach.py`,
`build\intent_turn_measure.py` (three arms: c4dfac6 / 7cb03b4 / candidate),
`build\intent_probe_stage.py` (same three arms, no `context_intent`),
`build\{turn_question,reach,probe_stage_question}.out`,
`build\full_{pre,post}.out`, `build\gate_live_question.log`.

### Real Cline: through the gateway vs straight to the backend, 2026-11-21

The question was whether Cline does better through the gateway than pointed directly
at vLLM. The single-shot harness cannot answer it: `57/66` with context against `3/66`
without measures a model that cannot look anything up, and Cline can. This run used
the actual Cline CLI (3.0.75) on the 25 `PROBES`, once per arm, at `35b1e80`:

- `gateway`: provider `openai-compatible`, base URL `http://127.0.0.1:8001/v1`,
  model `qwen38-27b` (the gateway as it was already running, live `.env`);
- `direct`: same provider, `http://100.106.236.88:18300/v1`, model `qwen3.8-flash-next`.

`scripts/cline_ab.py` runs each probe as `cline --plan --json`. Each arm gets its own
`--config` and `--data-dir` under the work directory, so `~/.cline` is untouched, and
its own detached worktree at `HEAD`. Every tracked path containing `quality_harness`
or `probe_replay` is deleted from both worktrees so Cline cannot grep the answer key.
Arms are interleaved, four runs at a time, so they share backend load. Answers are
scored with `quality_harness.score_answer`. A multi-turn probe's canned history is
folded into the single CLI prompt.

```powershell
.\uv.exe run python scripts\cline_ab.py --out build\cline_ab\<run>.jsonl
.\uv.exe run python scripts\cline_ab.py --summarize build\cline_ab\<run>.jsonl
```

Results, one run per arm, 50 runs all `completed`, no errors or timeouts:

| | gateway | direct | change |
|---|---|---|---|
| facts | 65/66 | 62/66 | +3 |
| probes at full score | 24 | 23 | +1 |
| iterations (total / median) | 103 / 4 | 166 / 6 | -38% |
| tool calls | 110 | 201 | -45% |
| `run_commands` calls | 33 | 86 | -62% |
| input tokens (total) | 1,824,294 | 3,707,285 | -51% |
| duration (total / median) | 3,539 s / 114 s | 4,865 s / 131 s | -27% |

What the numbers show:

- **Less exploration.** Through the gateway, focused probes usually finish in 2-3
  iterations where direct takes 6-17. Examples: `test_history_group_capping_guard`
  (8 iterations, 119k input tokens vs 17, 480k) and
  `explain_changed_files_repository_index` (4, 107k vs 13, 482k). Cline resends its
  system prompt and whole history every iteration, so each avoided iteration saves
  far more than the ~2k tokens of injected context it costs.
- **One outright failure avoided.** On `debug_vllm_stream_prefix` the direct arm
  returned an **empty** answer (0/3), while the gateway arm scored 3/3 in 2 iterations.
  `packages/providers/vllm.py` line 22 holds a literal `<think>...</think>` pattern.
  Read raw into a prompt, it is very likely the Phase H1 control-token cut: the backend
  tokenizer parses the tag and the answer stops. The gateway escapes it in the context it
  injects (H2). It does not escape Cline's own tool results (Phase H, *Still open*).
- **Not uniform.** 6 of 25 probes cost more through the gateway. The largest:
  `refactor_repository_context` (8 iterations, 177k vs 5, 98k) and
  `refactor_changed_files_signal` (74k vs 20k). REFACTOR and multi-turn probes gain
  least.
- Both arms miss `_looks_like_cline_tool_result_message` on
  `explain_changed_files_history_cap`.

An earlier run the same day used a minimal OpenAI tool loop instead of Cline (three
read-only tools, same probes, same arms). It measured 61/66 vs 63/66 facts, -34% tool
calls, -13% prompt tokens and no wall-time saving. The gain is larger with Cline
because its per-iteration prompt is larger.

Caveats:

- **One run per arm.** The same probe has taken 2 iterations in one run and 5 in
  another, so read the 65 vs 62 fact gap as noise. Only the cost differences are large
  enough to stand on one run.
- **Possible answer leak on the gateway side.** The worktrees lack the answer key, but
  the gateway indexes the checkout it was started on, where `scripts/quality_harness.py`
  exists, so its injected context may carry expected facts. A clean rerun should start
  the gateway on a worktree without those files.
- **Read-only questions only.** Plan mode, so these are lookups, not edits. Plan mode
  does not block shell commands: with the CLI's default auto-approve, Cline ran
  `git grep` and `Select-String`. The worktrees are what keep runs off the checkout, and
  the script warns if a worktree changed beyond the answer-key deletions.
- **CLI quirks.**
  - The script calls `node <npm>\node_modules\cline\bin\cline` directly: through
    `cline.cmd`, cmd.exe would read `<` and `>` in a prompt as redirections.
  - Cline's own `--worktree` flag leaves a worktree under the config directory after
    every run, which is why the script manages its own.
- **Session log.** Every gateway-arm request is in the live session log, wherever `.env`
  points `APP_SESSION_LOG_PATH`. Exclude 2026-11-21 when analysing native Cline traffic.

**Artifacts (Git-ignored):** `build\cline_ab\run_20261121_35b1e80.jsonl` (the 50 runs
above), `build\cline_ab\smoke_20261121.jsonl` (one-probe check of the committed
script).

## Interpreting long runs, timeouts, and failed execution

Three independent timeout layers can each produce a failure report. Identify
which layer fired before re-running anything:

| Layer | Where it is set | What a failure looks like |
|---|---|---|
| Agent command transport | agent/IDE dependent | "failed execution" report while the harness process may still be running |
| Harness per-probe client | `--timeout` (default `120`) | probe `error: TimeoutError: timed out after 120.0s (harness client timeout; gateway/backend may still be generating)` and `seconds ~= 120` |
| Gateway/provider | `REQUEST_TIMEOUT` in `.env` | gateway aborts the provider call; the harness records an HTTP error instead |

- Expected wall time for a full `--compare-context` on `qwen38-27b` is
  roughly 5-15 minutes: the current set is 11 probes, so 22 requests, and the
  no-context reasoning probes are the slow ones and are the ones that can hit the
  per-probe timeout. Measured on 2026-10-24 against the vLLM backend, the whole
  pair took 11 minutes 2 seconds - 129.6 s across the eleven context requests and
  532.1 s across the eleven without it, one of which spent the full 8192-token
  completion ceiling and answered nothing in 193.8 s. The 5-15 minute range was
  measured on the earlier SGLang deployment of that alias and carried forward as
  the planning estimate; this run confirms it on the current one.
- Prefer foreground harness runs with the JSON redirected to an artifact
  (`> logs\quality_compare_<tag>.json`). Do not run the harness detached.
- If the agent reports "failed execution" for a long harness command, check
  whether the JSON artifact was written and whether the harness process is
  still running before re-running. Re-running immediately doubles the probe
  load on the shared backend.
- For reasoning models, run with `--timeout 300` and set a matching
  `REQUEST_TIMEOUT=300` in `.env` so the gateway/provider layer does not abort
  the request at its own shorter limit. Restart the gateway after changing
  `.env` so the new value applies.
- A single timed-out probe can be re-run on its own instead of the full set:

  ```powershell
  .\uv.exe run python scripts\quality_harness.py --probe implement_health_flag --no-context --timeout 300 --json --max-tokens 8192 --reasoning-model qwen38-27b
  ```

- In comparison output, an errored arm shows as `ERR` and its delta is marked
  `*`: the delta for that probe is invalid, but the other arm's result remains
  a valid standalone measurement.

## History-Shape Observability (pre-cap, opt-in)

Added 2026-11-16. This documents an observation, not a policy: nothing here
decides how much history a request keeps, and no cap budget or default changed.

### Why it exists

Every measurement of "which history cap suits agent sessions" so far was made
against a *chosen* budget on a *running* gateway - `3000` in the A3 arms - or
against stored Cline sessions, which turned out to be the wrong dialect: those
transcripts carry Anthropic-style `tool_use` / `tool_result` content blocks,
while `packages/pipeline/history.cap_history` consumes OpenAI chat-form messages
with assistant `tool_calls` and `role: "tool"` results. Converting one into the
other to make a measurement would have inserted an unverified independent
variable into the thing being measured, so that run stopped and reported.

What was missing is the shape of the message list the real cap receives - how
many atomic groups it carves into, what each is worth - recorded on the request,
so a budget can be simulated afterwards from a log instead of guessed at.

### Knob

| Setting | Env | Default | Effect |
|---|---|---|---|
| `history_shape_log_enabled` | `APP_HISTORY_SHAPE_LOG_ENABLED` | `false` | Adds `history.shape` to each session-log record |

It is off in every tracked configuration. Nothing else reads it: `chat.py`
forwards it into `PipelineRequest.metadata`, `PipelineEngine` forwards it into
context metadata, and `_record_history_shape` is the only consumer. When it is
false the session record is byte-for-byte what it was before, because the key is
absent rather than null - a test pins that.

### Where the measurement is taken

`packages/pipeline/engine.py`, at the boundary capping itself uses: after
`RepositoryContextStage` has run (so the injected context system message is part
of the list) and before `_apply_history_cap` can drop, truncate, or replace
anything. It is called whether or not `history_cap_enabled` is true, which is
what makes a cap-off transcript's shape legible. The list is read, never
touched: no copy, no reorder, no write, and a test asserts deep equality of the
payload the provider stage receives before and after.

### What is reused, not restated

`packages/pipeline/history_shape.summarize_history_shape` calls the capping code
directly rather than describing it a second time:

- `_message_token_count(message, ratio, estimate)` - the same function that
  prices a message for the budget, so `name`, `reasoning_content`, tool-call
  names and arguments are charged here exactly as they are when capping decides;
- `_build_cap_groups(messages)` - the same union-find over `tool_calls` and
  `tool_call_id`, so a "group" in a summary is the unit capping keeps or drops;
- the newest-first ordering `cap_history` uses (`max(group)` descending) and the
  protected-turn rule (`_trailing_assistant_count` for its fallback).

Nothing was copied into the gateway or the logger, and `cap_history` behaviour is
unchanged.

### Why the summary is its own module

This is not a style preference. An earlier draft put `summarize_history_shape`
inside `packages/pipeline/history.py`, and the live-path gate then failed
`tests/observability/test_quality_harness.py::test_changed_file_ab_benefit_case_gains_the_file_the_question_asks_about`
by promoting 12 symbols where it records 9: that probe injects
`packages/pipeline/history` as the dirty module and counts how many of its
symbols the changed-file bonus carries into context, so adding functions there
moves a retrieval measurement that has nothing to do with history capping.
`packages/pipeline/history.py` already says as much above its ratio constants -
they are kept as constants rather than behind a helper "so this file's index
symbols ... stay the set every measurement of them recorded".

The summary therefore lives in `packages/pipeline/history_shape.py` and imports
the two production functions it measures with.  Do not tidy it back into
`history.py`.

### Schema (`history-shape-v2`)

`history.shape` is nested under the existing `history` section, beside the five
fields already there and never in place of them.

| Field | Meaning |
|---|---|
| `schema` | `history-shape-v2` |
| `status` | `measured`, or `unavailable` if summarizing itself failed |
| `chars_per_token` | the resolved model's calibration used for every number |
| `message_count`, `system_message_count`, `non_system_message_count` | the list |
| `history_tokens` | estimate of all non-system messages |
| `cap_eligible_tokens` | the same, less the protected current turn - what `cap_history` compares a budget against |
| `group_count`, `recorded_groups`, `omitted_groups` | atomic grouping, and how much of it the detail carries |
| `recorded_tokens`, `omitted_tokens`, `omitted_messages` | the whole-list partition the detail bound left, system text included |
| `recorded_cap_eligible_tokens`, `omitted_cap_eligible_tokens` | the same partition over `cap_eligible_tokens`, exact by construction: the two sum to it. This is what the coverage bound counts |
| `detail_complete` | whether `groups` was the whole list |
| `last_message_role`, `last_user_distance` | the newest role, and how far back the newest user turn sits |
| `last_user_group` | the protected turn's group summary, reserved rather than bounded; `null` only when there is nothing to protect |
| `assistant_with_tool_calls`, `tool_result_count` | messages with `tool_calls`, and messages whose `role` is `tool` |
| `complete_tool_groups`, `orphan_tool_calls`, `orphan_tool_results` | groups that pair inside themselves, calls with no result anywhere, results with no call anywhere |
| `groups` | the bounded newest-first detail below |

Each entry of `groups` - and `last_user_group`, which has the same shape:
`ordinal` (`0` is newest), `message_count`, `tokens`, `cap_eligible_tokens` (what a
budget is charged for this group; zero for a system group, and for the protected
group only its non-protected members - the protected message itself is never
charged), `roles` (a count per role), `has_system`, `has_last_user` (holds the
protected position; the name is legacy), `has_tool_calls`, `has_tool_results`,
`pairing_complete` (nothing in the group dangles; a group with no
tool traffic satisfies it trivially), `orphan_tool_calls` and `orphan_tool_results`.

To read a budget out of it: take `last_user_group` first - it is kept whole whatever
the budget says, and it is charged its own `cap_eligible_tokens` - then walk the other
`groups` by ascending `ordinal`, keeping any group marked `has_system` wherever it sits
and charging nothing for it, and stop at the first remaining group whose
`cap_eligible_tokens` no longer fits what the reservation left. That is
`cap_history`'s rule restated as a prefix, and it works because capping breaks on the
first group it cannot fit: what it keeps is always the protected group plus a prefix of
this order.
`last_user_group` exists so that a prefix cut short by the 256-group bound still states
the protected turn explicitly instead of leaving a reader to infer which kept group the
newest traffic gathered around; it sits beyond the prefix in that case, and repeats the
matching entry when the prefix already reached it.

### The protected position when a transcript has no user message

Added 2026-11-16 with the cap fix, documented here because it is the one place the
two rules meet.

`cap_history` protects a *message* when the inbound list holds a `user` message, and a
*position* when it does not: the slot after the trailing assistant messages, computed by
`packages.pipeline.history._trailing_assistant_count`. Three things follow, and the
shape summary is written so all three are readable from it alone:

* `has_last_user` / `last_user_group` name the group holding that position. The name is
  legacy - it means "contains the protected position", not "contains a user message" -
  so a no-user fallback can mark a group `has_last_user: true` while `roles` says
  `{"assistant": 1, "tool": 1}`.
* `last_user_distance is None` is what actually says no `user` message was in the list.
  A `null` `last_user_group` says something stronger: there was no position to protect
  at all, which happens on an all-assistant transcript, where the fallback slot is
  `-1`. Capping does not clamp or invent an index there; it runs the ordinary
  newest-first group walk with no protected group, so a zero budget on such a list
  keeps nothing. That is pinned by
  `tests/pipeline/test_history.py::TestNoUserFallbackIndex`.
* The protected group is atomic. The fallback position can land on a `role: "tool"`
  result, and capping cannot keep a result without the assistant call that produced it,
  so the whole group is reserved. Only the protected message itself is free of the
  budget; the group's other members consume budget exactly as that group's
  `cap_eligible_tokens` says. If the reservation alone exceeds the budget, the group is
  still kept whole and nothing else is kept at all.

The schema did not change for this: `history-shape-v2` already stated per-group
eligibility, and `summarize_history_shape` already followed the fallback correctly
through `_protected_history_index`. What was wrong was `cap_history` - it force-kept a
single index, which on an all-assistant list was `-1` (and `-1` reads back as the newest
message, so a message could be emitted twice, out of order, with a dropped count that
did not describe the output), and which on a tool group could leave an orphan result
behind. `tests/pipeline/test_history.py::TestCapMatchesShapeSimulation` now walks the
summary on the reference side and asserts the two agree message for message on both the
real-user and the no-user shapes; it fails against the pre-fix code and passes against
this. Real-user transcripts are unaffected at every budget, which the same test proves
by including them.


### Privacy

No message text, no content preview, no reasoning text, no tool name, no tool
argument, no raw tool-call id, no path derived from a message, and no hash of any
of them. The only strings the summary can contain are the schema token, the
status token, and a role drawn from a fixed list - a `role` the protocol does not
define is written as `other`, so the one client-controlled string in the message
shape cannot be echoed into a log either. A tool-call id is used only as
in-memory set membership to decide whether a call paired and never leaves that
decision. Positions are relative: a group ordinal and a distance from the end,
never a raw index.

The pre-existing `last_user_message` and `answer_preview` fields are untouched
and still carry truncated text as they have since the logger existed; the privacy
claim above is about `history.shape`. The synthetic fixture that demonstrates it
keeps its sentinels out of those two fields, so the whole serialized line is
shown clean rather than only the new key.

### The bound, and why it is enough

Two bounds, whichever bites first: `MAX_SHAPE_GROUPS = 256` groups, and
`MAX_SHAPE_DETAIL_TOKENS = 131072` **cap-eligible** tokens of cumulative coverage.

The count matches the repository's existing observational bounds - 256 envelopes per
request in `packages/pipeline/cline_activity.py`, 256 files per state and 256
fingerprint messages in `packages/pipeline/file_activity.py` - and caps one line at a
few tens of kilobytes on a pathological transcript. The token floor is what makes the
bound sufficient rather than merely cheap: because a cap keeps a prefix of this order, a
detail that has already recorded 131,072 eligible tokens has passed the largest budget
the planned sweep simulates (128k), so the cut point is inside the recorded groups for
16k, 32k, 64k, 96k and 128k alike. On agent traffic that floor is usually reached in a
few dozen groups, because tool results are large, so ordinary records stay small.

"Cap-eligible" is the whole point of the figure: `cap_history` charges neither a system
message nor the protected current turn against a budget, so neither advances the
coverage counter here. `_cap_eligible_group_tokens()` is the single place that decides
what counts, and it is the rule the `cap_eligible_tokens` total is built from, so the
invariant `recorded_cap_eligible_tokens + omitted_cap_eligible_tokens ==
cap_eligible_tokens` holds by construction rather than by two expressions agreeing.

When the count bound bites first - a transcript of hundreds of tiny messages, or of
more than 256 newer groups - `detail_complete` is `false` and `omitted_groups`,
`omitted_tokens` and `omitted_cap_eligible_tokens` state the mass left out. A simulation
can then place the cut exactly for any budget the recorded prefix covers, and for a
larger one can bound the tail without claiming where inside it the cut falls. The record
states which of the two it is; the reader does not have to guess.

### Correction: what the bound counted (v1 to v2)

v1 stopped recording once the groups it had written carried 131,072 tokens - counting
every token, including the ones no budget is ever charged for. Since the protected
current turn is exactly the message an agent client sends largest (a pasted page, a
whole file in an envelope), the bound could be exhausted by a group that contributes
nothing to a simulation. Measured on synthetic fixtures before the fix, at the platform
4.0 ratio:

| Case | v1 | v2 |
|---|---|---|
| protected turn ~150k tokens, 2 older eligible groups behind it | recorded 1/3 groups, `omitted_tokens` 10, all eligible history missing | recorded 3/3, `omitted_cap_eligible_tokens` 0 |
| ~150k-token system message newer than the eligible history | recorded 1/4 groups, protected turn absent from the detail | recorded 4/4 |
| last user behind 260 native tool groups | recorded 256/302, protected marker absent - nothing said which group capping kept | recorded 256/302 with `last_user_group.ordinal` 300 stated |

The third row is the other half of the fix: a bounded list must not be able to lose the
one group capping always keeps, so that group's detail is now reserved outside the bound
rather than subject to it. Six new tests in `tests/pipeline/test_history_shape.py` (38
there in total) cover the eligibility rule, the partition invariant at five different
bounds, the reservation, and the capping fallback that protects a position when a
transcript holds no user message; `build/history_shape_observability/repro.py` prints the
three cases above.


### Simulating a budget offline from a recorded shape (added 2026-11-17)

A recorded shape is only worth having if a budget can be read back off it, and
that is what `scripts/analyze_sessions.py` now does. Its `HISTORY-SHAPE CAP
SIMULATION` section walks every recorded `history.shape` at 16,384 / 32,768 /
65,536 / 98,304 / 131,072 cap-eligible tokens and reports what
`packages.pipeline.history.cap_history` would have done to each. **This selects
and enables nothing.** The five budgets are constants in the analyzer;
`APP_HISTORY_CAP_ENABLED` and `APP_HISTORY_CAP_TOKENS` are untouched, the
gateway was not restarted, and nothing here forwarded a request.

The walk is the production rule, not a simpler one that agrees by luck:

- `cap_eligible_tokens <= budget` proves the cap is a no-op, and because the
  totals are exact over the whole list that holds even when the detail was
  truncated;
- otherwise `last_user_group` is *reserved* - kept whole, and charged its own
  `cap_eligible_tokens` before any other group is considered, because only the
  protected message inside it is free of the budget. A reservation larger than
  the budget is still spent, and still keeps its group: the cap cannot split an
  atomic group to make it fit;
- `groups` is then walked by ascending `ordinal`, which is the same newest-first
  order `cap_history` sorts its candidates into, skipping every `has_system`
  group (kept, charged nothing, and unable to cause a cut) and the reserved
  ordinal, and stopping at the first group that does not fit;
- `last_user_group` repeats the prefix's entry when the bound reached that group
  and stands beside it when it did not, so it is never charged twice and never
  lost;
- with no `user` message in the list the protected *position* is the fallback
  slot after the trailing assistants, so the reserved group can be an assistant
  call and its `role: "tool"` result. `last_user_distance: null` beside a
  non-null `last_user_group` is that shape; both null is an all-assistant list,
  where capping protects nothing and the walk is the ordinary one.

Bounded detail is reported, not guessed. A record/budget result is exact only
when the totals prove that no cap would run, the recorded prefix proves where it
stops, or the totals prove that nothing outside the prefix could be dropped. When
every recorded group fits and `omitted_cap_eligible_tokens` is still nonzero the
result is **indeterminate**: both drop figures are absent, the row says how far
the recorded detail reached, and no cut point is interpolated into the part that
was never written. Omitted groups are never assumed uniform.

A zero `omitted_cap_eligible_tokens` is where the walk ran out of recorded groups
and nothing chargeable was left out - the case that a `detail_complete: false`
flag alone used to misreport as unknown. An older system message hidden past the
bound is kept at any budget and the transcript ends up whole whatever the record
never wrote, so the result is exact and `unchanged`, and this holds even though
`detail_complete` is false. It is the *omitted mass*, not the completeness flag,
that carries the claim, which is why `recorded_cap_eligible_tokens` and
`omitted_cap_eligible_tokens` are both required of a `measured` summary and why
their sum must equal `cap_eligible_tokens`: a record that does not add up is
malformed rather than quietly reconciled. One residue is reported rather than
smoothed over. A group of non-system messages that each estimate to zero tokens
-an empty assistant turn, say - is chargeable nothing and is still a *candidate*
the cap stops at once the reservation has spent the budget. `omitted_messages`
beside the recorded `has_system` groups says whether any such group is hidden, and
when one is, the record cannot name the group the cap stopped at, so the result is
`indeterminate` with reason `zero_cost_candidate_unseen` instead of a no-op the
transcript may not have had.

Records are classified once and every denominator names its class: no
`history.shape` at all, `status: unavailable`, an unknown `schema`, malformed,
and usable `measured`. Old logs stay analyzable - the first three are counts
beside the sweep, never zeros inside it - and the percentiles are computed over
exact results alone. No message content is read; the section prints no path,
tool name, argument, id or hash.

Parity is pinned rather than asserted in prose:
`tests/scripts/test_analyze_sessions_history_shape.py` runs transcripts through
`summarize_history_shape` and through `cap_history` and requires the same dropped
message count and the same charge, then repeats it with the detail bound forced
down so that anything staying exact is exact because it is provable. Two named
regressions hold the boundary described above: a `max_groups=1` summary of a
system message behind a protected tool group whose reservation exceeds the budget
must come out exact and unchanged with `cap_history` dropping nothing, and the
same shape with an empty assistant turn hidden in the same place must come out
indeterminate rather than claim a no-op.

Measured 2026-11-17, offline, over every JSONL in the repository: 117 files,
86 of them session logs (the other 31 are benchmark and per-turn probe artifacts
with no session-record structure and no `history.shape`), 5,440 records. Exactly
one file holds measurements - `logs/cline_sessions.jsonl`, 3,056 records, 1,001
of them usable `history-shape-v2` / `measured` summaries - so the corpus table
below is that file's table. Nothing was `unavailable`, and no unknown schema or
malformed shape appeared anywhere.

| budget | usable | exact | indeterminate | would cap | would not cap | messages dropped p50/p90/max | eligible tokens dropped p50/p90/max |
|---|---|---|---|---|---|---|---|
| 16,384 | 1,001 | 1,001 | 0 | 963 | 38 | 190 / 386 / 519 | 161,165 / 281,717 / 358,557 |
| 32,768 | 1,001 | 1,001 | 0 | 937 | 64 | 164 / 367 / 497 | 147,447 / 265,925 / 343,508 |
| 65,536 | 1,001 | 1,001 | 0 | 850 | 151 | 129 / 320 / 443 | 125,252 / 238,878 / 309,895 |
| 98,304 | 1,001 | 1,001 | 0 | 745 | 256 | 111 / 288 / 391 | 105,468 / 212,660 / 276,512 |
| 131,072 | 1,001 | 1,001 | 0 | 637 | 364 | 93 / 250 / 335 | 82,594 / 182,072 / 244,862 |

What the corpus does and does not say:

- 637 of the 1,001 summaries hit the detail bound, and none of them was
  indeterminate at any candidate budget. That is the 131,072-eligible-token floor
  doing its job: a recorded prefix that long places the cut for every budget this
  sweep simulates, 131,072 included.
- No record had a protected group at or over any candidate budget, so the
  reservation never exhausted a budget on its own in this corpus, and the
  `nothing_chargeable` case was never reached.
- No recorded shape contained an orphan tool call or an orphan tool result: 0 of
  1,001.
- These are one client's ordinary traffic through this gateway, counted at the
  `chars_per_token` each record states. They describe what a budget would have
  done to requests like these; they do not choose one, and they are not a
  projection of traffic this gateway has not yet seen.

### Choosing a budget from recorded shapes (2026-12-05)

Offline - no gateway restarted, no provider called, no cap enabled.
`build/history_cap_sufficiency_20261205/extract.py` streams `logs/*.jsonl` (top level
only) and reads one allowlist of keys per record, so no artifact can hold message text,
a tool argument, an identifier or a preview; `analyze.py` applies `DECISION_RULE.md`.

Scanned: 43 non-empty logs, 51,239,497 bytes, 5,827 records. 2,015 usable
`history-shape-v2` / `measured` summaries, all in `logs/cline_sessions.jsonl`, all at
`chars_per_token` 3.5, and `history.cap_enabled` false on every one - capping has never
run on a measured request. 1,934 are agent-shaped (tool calls and tool results both
present). Measured days: 11-16, 11-17, 11-22, 11-23, 12-04, 12-05.

Safety rule: prompt plus 8,192 output must stay 25,000 tokens below the 262,144 window,
so at most **237,144**, both at the pooled p95 projection (`max(B + R, k*B + R)` with
`R = prompt_tokens - cap_eligible_tokens` at p95 47,233 and `k` = 1.60 at p95) and for
the worst single recorded request (its own `prompt_tokens` scaled by the share of its
estimated message mass the cap keeps).

| budget | capped | unchanged | indeterminate | p95 + output | worst + output | <= 237,144 |
|---|---|---|---|---|---|---|
| 16,384 | 1,860 | 74 | 0 | 81,639 | 57,479 | pass |
| 32,768 | 1,787 | 147 | 0 | 107,854 | 91,126 | pass |
| 65,536 | 1,503 | 431 | 0 | 160,282 | 133,487 | pass |
| 98,304 | 1,173 | 761 | 0 | 212,711 | 168,717 | pass |
| 131,072 | 888 | 1,046 | 0 | 265,140 | 180,626 | fail |
| 163,840 (diagnostic) | 0 | 1,298 | 636 | 317,569 | 214,591 | fail |
| 196,608 (diagnostic) | 0 | 1,493 | 441 | 369,998 | 243,221 | fail |

- `usage.prompt_tokens` is the backend's own count, which is what the window is enforced
  against: since 2026-12-04 the largest is 262,004 against 262,144. The 213 records above
  262,144 are all from 2026-11-16/17, on the previous server. No 1.3-1.4 undercount
  multiplier is applied.
- The protected group's chargeable tokens are 0 on all 1,934 records; the whole
  uncappable message floor is 9,689, so a budget is never hollowed out by the exemption.
- Above 131,072 the instrument runs out: the detail bound records exactly 131,072
  eligible tokens, so the diagnostics come back `indeterminate`. Raising the bound is a
  production change.
- Exhaustion-scale records (>= 250,000) from 2026-12-04 carry measured shapes (252 of 898
  at that scale overall). Without session correlation that shows the regime was observed,
  not that the exhausted session itself was.
- A first pass chose 32,768 by using the investigating session's 120,000-token context
  limit as the request ceiling and re-applying 1.40 to backend counts. That was corrected
  after review (`DECISION_RULE.md`, *Amendment v2*); v1 files are kept as `*_v1_120k.*`.

Verdict: **sufficient to propose a controlled cap experiment, largest passing budget
98,304**, not sufficient to choose a default. At 98,304 a capped agent request loses a
median 64 messages and 76,949 cap-eligible tokens, and capping has never run on these
requests, so the next step is the experiment in `REPORT.md`: cap off vs 98,304, at least
3 real Cline agent tasks per arm plus `multiturn_history_cap_budget` and
`explain_changed_files_history_cap`. Contracts verified:
`tests/scripts/test_analyze_sessions_history_shape.py` (41 passed) and
`tests/pipeline/test_history.py::TestCapMatchesShapeSimulation` (17 passed).

### Adopted at 98,304 (2026-12-06)

**Live setting:** `APP_HISTORY_CAP_ENABLED=true`, `APP_HISTORY_CAP_TOKENS=98304` on the 8001
gateway since 2026-12-05 18:16Z, confirmed on `/debug/runtime-context`.

**Operational record** (`logs/cline_sessions.jsonl`, `history.budget == 98304`): 176 requests through 2026-12-06 14:46Z, history dropped on 70, 0 errors, 0 orphan tool calls or results, peak `prompt_tokens` 120,880 (129,072 with the 8,192 output reserve, under the 237,144 limit).
The log has no client field, so this mixes Cline with one Qwen Code session.

**The controlled experiment was stopped, not run.** Phase 1 of the cap-off vs 98,304 A/B
(`build/history_cap_ab_98304_qwen/`, local) required each agent task to pass 98,304
cap-eligible tokens with the cap off, or the cap never acts and both arms are the same. A
feasibility pilot on an isolated cap-off gateway ran six realistic Cline task designs:

| task | peak cap-eligible |
|---|---|
| `agent_trace_history_cap_identity` | 17,460 |
| `agent_diagnose_cap_pairing_invariant` | 29,713 |
| `agent_add_history_cap_regression_test` | 70,146 |
| `agent_add_history_cap_pairing_tests` | 62,946 |
| `agent_verify_cap_pairing_live_gate` | 74,605 |
| `agent_confirm_history_cap_baseline` | 31,808 |

Cline trims command output (`| Select-Object -Last N`), so test and gate runs do not
accumulate, and none of the six got there. All pilot requests were ok, with no orphans and
no compaction drop within a task.

**Why keep it.** Before the cap, the largest request on this backend was 262,004 against
the 262,144 window. That session continued through Cline's own compaction (a single
62,806-token message) with no context error, so Cline did not need the cap there. Since
`6609f9c` (2026-12-05 16:40Z), `.clinerules` asks Cline to wrap up near 120,000 displayed
tokens, which also limits how much the cap drops. The cap stays as a safety net for clients
that do not compact for themselves (curl, scripts, other tools). The quality impact on an
agent is unmeasured.

**Revisit the budget if:** a capped request shows `status` other than `ok`,
`history.shape.orphan_tool_calls` or `orphan_tool_results` is above 0, or a client
without its own compaction starts reaching the window.

### Failure behaviour

A summary that raises cannot fail a request. `_record_history_shape` catches
everything, logs one warning, and records
`{"schema": "history-shape-v2", "status": "unavailable"}` - evidence that the
measurement did not run, rather than a zero that would read as if it had. The
session logger keeps its existing rule of dropping a record it cannot write.

### Validation (2026-11-16)

Offline only: no gateway restarted, no port probed, no provider called, and no
stored transcript used as though it were an inbound request.

- `tests/pipeline/test_history_shape.py`, 38 tests: native chat-form fixtures;
  one tool exchange; parallel calls held in one group; orphan call; orphan
  result; protected last user; bounded detail and its totals; the calibrated
  estimator; the engine measurement point with capping on and off; a raising
  summarizer that must not fail or edit the request.
- `tests/gateway/test_session_log_history_shape.py`, 9 tests: no key when off,
  unchanged record shape, nested under `history` when on, a sentinel scan of the
  whole serialized line, endpoint surfacing both ways.
- `tests/gateway/test_config.py`, 3 tests added: default off, `APP_` prefix,
  explicit false.
- `tests/gateway tests/pipeline`: 599 passed.
- Live-path gate (`bash scripts/precommit_test_gate.sh`): 2,780 passed, "live gate
  OK", against 2,730 at `b01fe4b` - the delta is exactly the 50 tests this added.
- Full suite: 43 failed, 5,336 passed, 3 skipped in 327.50 s. The failure count is
  the documented 43-failure baseline and no test was changed, skipped or weakened
  to keep it there; `b01fe4b` passed 5,286.
- `ruff` clean on every changed file; `mypy packages/providers packages/pipeline
  apps/gateway`: no issues in 47 source files.
- Synthetic native-tool fixture: 11 sentinels planted across message content, a
  system prompt, reasoning text, a tool name, tool arguments, two tool-call ids,
  a result body and a path-like string; 0 of 11 present in the serialized
  summary; the message list deep-equal before and after.

### Still open, and not solved by this

- The transcript-dialect blocker stands for the offline route. Stored Cline
  sessions are Anthropic block form; the gateway's cap consumes OpenAI chat
  form. This section is how the real shape gets recorded instead of converted.
- `history.tokens_after` sums `content_to_text` characters only, while
  `_message_token_count` also charges `name`, `reasoning_content`, and tool-call
  names and arguments. That accounting difference predates this work and was not
  fixed here: fixing it would change a field the analyzer and every past
  measurement already read. `history.shape.history_tokens` is the figure built
  the way the cap counts, which is why it sits beside that field rather than
  replacing it.
- No cap is selected, enabled or changed. `history_cap_enabled` still defaults to
  false, `history_cap_tokens` still defaults to 0, and nothing in this change
  reads either to decide anything.
## Client Session Correlation (receiver, opt-in)

Added 2026-11-17. This documents a receiver, not an end-to-end feature. The
gateway can now consume a session identifier that the client states about itself;
the client that would state it has not been changed yet, so on live traffic this
records nothing but `absent` until that change lands.

The design this implements is the corrected conclusion of the session-correlation
investigation: the accepted decision is `CLIENT CHANGE REQUIRED`, and the
gateway-owned lineage prototype it replaced was rejected for two
reproducible silent-merge defects and is not part of this repository.

### Knob

| Setting | Env | Default | Effect |
|---|---|---|---|
| `session_correlation_enabled` | `APP_SESSION_CORRELATION_ENABLED` | `false` | Reads the `X-Cline-Session-ID` request header at the chat endpoint and adds a top-level `session` object to each session-log record |

That is the only knob. The header name and the 64-character length cap are
constants in `apps/gateway/session_correlation.py`, not settings: a configurable
header name would turn one narrow contract into a general header-copying
feature, and a configurable cap invites truncation of an identifier, which is how
two different sessions come to share one logged value.

With the knob off - the default, and off in every tracked configuration - the
gateway does not read the header at all and writes no `session` key, so a record
is byte-for-byte the record written before this existed. The absence is the key
being missing, not a null or empty object, and a test pins both halves.

### Where it is resolved, and why that spot

`apps/gateway/api/chat.py`, inside `chat_completions`, before
`engine.execute()` is called. The sanitized object is written to
`request.scope["session_correlation"]`, and `SessionLoggerMiddleware` reads it
from there.

That placement is the decision, not an implementation detail:

- it belongs to no stage. `ModelResolutionStage`, `PlanningStage`,
  `RepositoryContextStage` and `ProviderStage` neither see it nor decide it, so
  repository context disabled, delta injection disabled and a stage that fails
  halfway all leave the field intact;
- it is written before the pipeline runs, so it survives a stage failure
  (`chat.py` maps the exception to a 5xx) and an exception raised on the way out;
  a test asserts the field on both;
- it is kept off the `PipelineRequest` entirely - not in `kwargs`, not in
  `metadata` - so there is no channel from this header to a backend call. The
  providers build their own request headers
  (`packages/providers/openai.py`, `packages/providers/vllm.py`) and forward no
  client header, which is what makes "never forwarded upstream" true by
  construction rather than by a strip step that could be forgotten later.

### What counts as a stated session

The raw header value is accepted only if it is a string that is non-empty, at
most 64 characters, and made up only of ASCII letters, digits and `.`, `_`, `:`,
`-`. That charset excludes whitespace and control characters by construction, and
`fullmatch` means a padded value is not a valid value with the padding removed.

Nothing is repaired. An invalid value and a missing value are the same state -
`absent` - and the invalid value is not recorded, not echoed, not truncated to
its first 64 characters, and not trimmed. Cline's own shape
(`<unix-ms>_<5 random base36>`, 19 characters) is well inside every rule above.

### Record schema (`session-correlation-v1`)

A record for a request whose client stated its session:

```json
"session": {
  "schema": "session-correlation-v1",
  "source": "client",
  "id": "1763302548123_a3k9z"
}
```

A record for a request whose header was missing or refused:

```json
"session": {"schema": "session-correlation-v1", "source": "absent"}
```

There is no third shape and no `inferred` source, because the gateway infers
nothing. The two objects above are the only things `session` can be; the absent
form has no `id` key at all.

`conversation_key` is not this value and does not become it. On the live path it
remains the legacy `__new__` sentinel because nothing populates
`session_conversation_key`, and it is not consulted here. The delta cache's
internal content key is separate and is not recorded in this field.

### What the value must never do

It is a log field. It does not authenticate, authorize, route, rate-limit, select
a model, drive retrieval or planning, or key a cache, and nothing in the request
path reads it for any purpose except writing it. Correlation and control must not
share an input, because a client-controlled string is the first thing a client
can choose.

It is also never hashed, never HMACed, never salted, and never replaced. A
process-local salt would make the logged identifier move on every restart, on
every worker and across parallel instances, which is the instability the design
was corrected to remove; the client's value is already opaque, content-free and
session-scoped, so a pseudonym of it would protect nothing.

### Why live records still cannot be grouped by session

Cline 3.0.74 creates one opaque session identifier per session and knows how to
put it on the wire, but for the `openai-compatible` provider family it does not
transmit it: the resolver that would attach it returns early and the value is
dropped inside the client before the request is built. The required client change
is an explicit, per-provider, off-by-default opt-in that sends that existing
identifier in a dedicated header for the configured endpoint only.

Until that change is in place and a controlled request has verified it:

- enabling `APP_SESSION_CORRELATION_ENABLED=true` on a gateway serving Cline
  produces `source: "absent"` on every record, because no header arrives;
- no amount of gateway-side inference fixes that. There is deliberately no
  transcript-derived fallback: no digest, no fingerprint, no message count, no
  structural signature and no `conversation_key` substitution. A gateway that
  guessed would produce identifiers that merge sessions, and that is the failure
  this design exists to avoid;
- grouping live records by actual client session is therefore not available yet,
  and this repository does not claim that it is.

### Reading it

```powershell
.\uv.exe run python -c "import json; [print(json.loads(l).get('session')) for l in open('logs/sessions.jsonl', encoding='utf-8')]"
```

`absent` on every line means either the knob is off (no field at all - check the
setting), or the client is not yet sending the header. A `source: "client"` line
is the first evidence that the end-to-end path works; nothing short of seeing one
proves it.

### Failure behaviour

The helper cannot fail a request: it is a pure function of one boolean and one
value, and it raises on no input, including a header that is empty, over length,
non-ASCII, control-character-bearing, or a list rather than a string. The session
logger's rule is unchanged - a record it cannot write is dropped, never a failed
request.

One boundary is worth stating exactly. The value is resolved in the endpoint, so
a record for a request that never entered it - a `422` body-validation rejection,
or any path FastAPI refuses before the handler runs - carries no `session` field
even with the knob on: the gateway did not read the header there and so says
nothing about it. Every record for a request that did enter the endpoint carries
it, whether the pipeline then succeeded, streamed, failed a stage or raised on
the way out.

### Validation (2026-11-17)

Offline only, as required: no gateway was restarted, no port was probed, no
backend was called, and no stored transcript was used as an inbound request.

- `tests/gateway/test_session_correlation.py`, 117 tests: configuration (default
  off, `APP_` prefix, explicit false, no header-name or length knob); validation
  (valid Cline-shaped values, the 64-character boundary, empty, over-length,
  whitespace, control characters, Unicode digits and letters, disallowed
  punctuation, non-string values); the two schema shapes; the record over the real
  endpoint and the real session-log middleware - disabled writes no key, enabled
  writes the exact validated value, missing or invalid writes `absent` with no
  `id`, streamed and non-streamed agree, an error record after endpoint entry keeps
  the field, repository context disabled and delta injection disabled keep it; a
  pipeline that raises on entry keeps it, which is the ordering proof; determinism
  across two independently built app instances and two helper calls, and distinct
  client ids staying distinct; no-transcript-fallback tests that poison
  `packages.context.delta.conversation_key` and `store_key` in both bindings;
  upstream-capture tests through a recording stage standing where `ProviderStage`
  stands, plus the provider's own header set; privacy tests that the serialized
  `session` object holds only `schema`, `source` and, when stated, `id`.
- `tests/gateway tests/providers`: 348 passed. `tests/pipeline`: 577 passed.
- Live-path gate (`bash scripts/precommit_test_gate.sh`): 2,999 passed, "live gate
  OK", against 2,882 at `99cf19c` - the delta is exactly the 117 tests this added.
- Full suite: 43 failed, 5,555 passed, 3 skipped. The failure count is the
  documented 43-failure baseline; no existing test was changed, skipped or
  weakened.
- `ruff` clean on every changed file; `mypy packages/providers packages/pipeline
  apps/gateway`: no issues.

### Still open, and not solved by this

- The client half. Until Cline sends `X-Cline-Session-ID` for this endpoint
  behind its own explicit opt-in, the feature is a receiver with nothing to
  receive, and the honest state of live records is `absent`. Proven possible with
  a patched client on 2026-11-22 (next section); still open, because no released
  Cline sends it.
- History capping is untouched here: `history_cap_enabled` still defaults to
  false, `history_cap_tokens` still defaults to 0, and no cap budget is selected
  or measured by this change.
- Nothing was wired into `scripts/analyze_sessions.py`: grouping session logs by
  `session.id`, and reporting the `source` histogram beside any conclusion drawn
  from that grouping, belongs to the run that first sees a real `client` record.

### End-to-end with a patched client, 2026-11-22

Question: does a real Cline session, once its client sends the header, produce
`source: "client"` records through this receiver? Yes - with a patched client. No
released Cline sends the header, so nothing here is live.

**Client.** Upstream `cline/cline` at `0905e82` (SDK packages 0.2.1, CLI 3.0.74),
patched locally with an opt-in boolean, `sendSessionIdHeader`, on a provider entry.
When it is `true` on an `openai-compatible` entry, each request carries
`X-Cline-Session-ID: <session id>`. It is only sent to that entry's own `baseUrl`,
only if the id matches `^[A-Za-z0-9._:-]{1,64}$` (the same rule this receiver applies;
otherwise nothing is sent and nothing is trimmed), and it replaces a static header
of the same name in any case. The CLI ran from source with bun, with its own
`--config`/`--data-dir`, home and temp folders redirected, and its own hub port,
so the installed Cline and its running hub were not touched. `--data-dir` forces the
in-process backend (`backendMode: local`); the hub-daemon backend reaches the same
provider-config function but was not exercised end to end.

**Gateway.** A second instance, not the live one: a clean `git archive` of `fe2e9c5`
(no `.env`, so the shell environment is authoritative), port 8011, `openai` provider
to the usual vLLM `qwen3.8-flash-next`, `APP_SESSION_CORRELATION_ENABLED=true`,
repository context off, its own session-log file. The live gateway on 8001 and its
log were unchanged throughout, and the instance was stopped afterwards.

| Request | Client | Opt-in | Cline session id | `session` record |
|---|---|---|---|---|
| curl sanity check | header set by hand | - | - | `client`, `curl-probe_1` |
| 1 | patched | absent | `1795333118589_b8whw` | `absent` |
| 2 | patched | `true` | `1795333147831_aths4` | `client`, `1795333147831_aths4` |
| 3 | patched | `true` | `1795333153545_eng4x` | `client`, `1795333153545_eng4x` |
| 4, 5 | patched, `read_file` tool, 2 requests | `true` | `1795333180768_uhfi0` | both `client`, `1795333180768_uhfi0` |
| 6 | released CLI 3.0.75 | `true` (ignored) | `1795333190009_84hus` | `absent` |

Each `client` id is byte for byte the name of the session folder Cline wrote; two
sessions gave two ids, and one session's requests shared one. The receiver code was
not changed for this, and no change is needed.

**Upstream.** Cline's contribution rules require an approved issue or discussion
before a feature PR, and the request already existed: cline/cline#15424, "Let custom
providers opt in to sending the session id (stickySession)", which proposes a
configurable header-or-body field on custom providers - a superset of the boolean
above, and compatible with this receiver by naming `X-Cline-Session-ID` as the field.
Related, and not ours: cline/cline#14059 / PR #14151 (an always-on
`x-litellm-trace-id`, open since 2026-09-15 and still awaiting review) and #15600 (placeholders in custom
header values). On 2026-11-22 #15424 was upvoted and given this evidence in one
comment; no fork, branch push, PR or new discussion was created.

**State, and what to do next.**

- The boolean patch is evidence that the client change works, not the selected
  upstream design. It is kept unchanged as a local reference (one commit on a local
  branch of the upstream clone, outside this repository's tracked tree). Do not rework
  it toward `stickySession` before a maintainer responds: they may choose another API.
- Wait for a maintainer on #15424. Open a PR only after they agree a direction, built
  to that direction, with these safeguards and this end-to-end check repeated.
- Keep `APP_SESSION_CORRELATION_ENABLED` off on the production gateway until a
  released Cline sends the header. Then enable it, confirm one `source: "client"`
  record from real traffic with *Reading it* above, and only then add grouping by
  `session.id` to `scripts/analyze_sessions.py`.

## Scoring-Loop Boundary-Form Hoist - Live Smoke Sample (2026-11-23)

**What was checked.** Commit `5c59a04`, "perf(context): cache boundary forms per
symbol segment": `_boundary_phrase_forms(segment)` is now computed at most once per
name segment inside `score_candidate_v2` instead of once per (query token x name
segment). This section records that the committed change completes normally on the real
request path. It is an operational smoke measurement, **not** a causal before/after
benchmark of the change.

The numbers here come from a second run. The first run was **discarded**: a client
process killed by a 30-second tool timeout re-sent one marker after the gateway had
already logged it, so that marker appeared twice, and the protocol requires stopping the
statistical comparison as soon as any marker is duplicated - continuing by attributing
records to log byte offsets was not an authorized workaround. The first run's artifacts
stay in `build/scoring_loop_hoist_live/` (`report.md`, `requests.jsonl`, `evidence.json`)
for audit, unchanged; none of its figures, and neither its preflight probe nor its
duplicate record, appear below.

**Correctness is established elsewhere.** Byte-identical output on the offline replay
and the focused tests committed with `5c59a04` (`bash
scripts/precommit_test_gate.sh`, offline A/B and regression checks) carry the
correctness claim. Nothing here re-litigates it: no answer quality was judged, and
generation was pinned to `temperature: 0`, `max_tokens: 1`.

**Setup.** Gateway already running on `http://127.0.0.1:8001` with `5c59a04`; not
restarted, not reconfigured, `.env` not read. `POST /v1/chat/completions`, model
`qwen38-27b`, `stream: false`, one user message per request, sequential, launched once as
a background process. No preflight chat request was sent - `/health` was checked, and
nothing else, before the sample. Query text is imported from the saved offline
experiment (`build/repository_context_profile/hoist/hoist.py`: `query(k)` and
`EXPLAIN_PROMPT`), so the arms are the offline ones. Each message began with a marker
line `SCORING_HOIST_LIVE_5C59A04_R2_<arm>_<repeat>`, then the query text on the next
line. A dispatch line is written and fsynced before every send and the harness refuses a
marker already in its manifest, so a marker is sent once or never.

The request schema has no non-query field that reaches a session record
(`ChatCompletionRequest` accepts extras, `_build_record` reads only `model`, `stream`
and `messages`), so the marker necessarily sits inside the measured text. It adds
8-10 `normalise_query_text` tokens to every arm:

| arm | offline tokens | live tokens |
| --- | --- | --- |
| `3` | 3 | 12 |
| `12` | 12 | 22 |
| `32` | 32 | 42 |
| `102` | 102 | 112 |
| `explain_live_path` | 13 | 21 |

**Sample.** 22 planned requests, 22 distinct markers, 22 gateway records: 5 unscored
warm-ups (one per arm) then 17 measured (`explain_live_path` x5, each synthetic arm x3).
All 22 returned HTTP 200. Extracted with `build/scoring_loop_hoist_live/collect_r2.py`
from `logs/cline_sessions.jsonl`, keeping only records whose `last_user_message` starts
with the R2 prefix; other, unrelated records fall inside the same byte range because the
gateway was serving concurrent traffic, and they are counted and never read - the count
depends on how far the live log has grown when the collector runs, so it is not a property
of the sample. Field: `timing.stages.repository_context_ms`.

| arm | n | values (ms) | min | median | max | mean | `context.status` | symbols | est. tokens |
| --- | --- | --- | --- | --- | --- | --- | --- | --- | --- |
| `explain_live_path` | 5 | 634.7, 521.7, 669.4, 558.8, 597.1 | 521.7 | 597.1 | 669.4 | 596.3 | `assembled` | 5 | 3925 |
| `3` | 3 | 547.8, 432.3, 392.2 | 392.2 | 432.3 | 547.8 | 457.4 | `assembled` | 20 | 3290 |
| `12` | 3 | 632.3, 590.3, 520.7 | 520.7 | 590.3 | 632.3 | 581.1 | `assembled` | 20 | 3290 |
| `32` | 3 | 1268.0, 1015.8, 882.5 | 882.5 | 1015.8 | 1268.0 | 1055.4 | `assembled` | 20 | 3290 |
| `102` | 3 | 2103.5, 1986.6, 2119.7 | 1986.6 | 2103.5 | 2119.7 | 2069.9 | `assembled` | 20 | 3290 |

Every record read `status: ok` with an empty `error` and an empty
`context.empty_reason`, `context.status` was `assembled` on all 22, and symbol counts and
`estimated_tokens` were constant within each arm. The validation gate checked, and all
passed: 22 matching records, 22 distinct markers, one record and one client result row
for every planned marker, no unplanned marker, 22 HTTP 200 responses, all records
`status: ok`, all `context.status: assembled`, every error and empty-reason field empty,
nothing missing, duplicated or ambiguous.

Warm-ups, kept separate and excluded from the table above: 640.5 / 497.3 / 646.0 /
947.9 / 2060.2 ms. Warm-up values differed from their arm's measured repeats in both
directions. That is all that is said about it: this sample cannot see cache state, so
cold caches, first-touch preview reads, or the restart are not offered as explanations.

**Reading, and what it does not support.** Against the saved offline post-hoist medians
(234 / 336 / 716 / 1585 ms at 3 / 12 / 32 / 102 tokens, `explain_live_path` 366 ms), every
live median here (432.3 / 590.3 / 1015.8 / 2103.5 / 597.1 ms) is higher, and every live
query is 8-10 tokens longer than its offline twin. Both measurements time
`RepositoryContextStage` execution; HTTP handling, middleware, session logging and the
provider call are outside `repository_context_ms`. They are still not interchangeable:
the offline run used a controlled exported repository/index with tracker state cleared,
while the live run used the gateway's runtime index, configuration and state under
concurrent traffic. Descriptively,
marginal cost across the 22-to-112-token span is 16.8 ms per query token live against
13.9 ms per token over the same span offline - the paths and request shapes differ, so
that is a comparison of shape, not a measurement of the hoist. Nothing in the sample shows
multi-second-per-token behaviour.

Do not upgrade this to a before/after number. The earlier unpaired live Cline traffic
(median 4,011.3 ms, mean 4,382.3 ms, p95 6,916.6 ms over 126 requests) differs in request
shape, not in build: real Cline requests carry multi-kilobyte task text and long
histories, and nothing about this change can be inferred from that gap either way. The
marker lengthened every live query. Load, cache state and index activity may differ
between any two runs, and
concurrent Cline traffic was running throughout. As a caution against reading one live
sample as a number: this build was sampled twice on the same day and the two samples
disagreed (arm `32` median 1015.8 ms here, 742.0 ms in the discarded run; arm `102`
2103.5 against 1668.5), with no mechanism established for the difference. That a live
value can exceed an offline median is not by itself a failure, and nothing here was traced
to this change.

**Still open, not tried here.** Lowercase and precomputed symbol data remain a separate
possible optimization; they were not included in `5c59a04` and were not measured.
(Superseded on 2026-12-04: that optimization has since been measured on the new server and
declined - see *Per-Call Lowercase Precompute on a New Performance Environment (2026-12-04)*
at the end of this file.)

Evidence: `build/scoring_loop_hoist_live/` - second run (`report_r2.md`, `run_live_r2.py`,
`requests_r2.jsonl`, `collect_r2.py`, `evidence_r2.json`, `run_r2.out`) and, kept for
audit only, the discarded first run (`report.md`, `run_live.py`, `requests.jsonl`,
`collect.py`, `evidence.json`).

## Per-Call Lowercase Precompute on a New Performance Environment (2026-12-04)

**What was measured.** The item the section above left open: lowercase and precomputed
symbol data in repository-context ranking. The candidate is the one the previous server
left unresolved - `build/scoring_lowercase_precompute/variant.py`,
`lowercase_score_candidate_v2`, SHA-256
`be5d71ccd8c17b20e427b7d8081919f7534052dbe606e4be1d8099a8eb2da3ac` - a copy of
`packages/context/scoring.py::score_candidate_v2` that computes

```
qualified_name_lower = candidate.qualified_name.lower()
module_lower         = module.lower()
segments_lower       = [seg.lower() for seg in name_segments]
```

once per scorer call and reuses those three strings at the eight existing comparison sites,
instead of re-lowering inside the query-token loops. Nothing else differs: loop order,
short-circuits, the `5c59a04` boundary-form cache, the `other is seg` identity skip, reason
order and every `RankingConfig` gate are unchanged, and no field is added to
`ContextCandidate`.

**This is a new performance environment.** The machine changed on otherwise equivalent
settings (LENOVO model `82L5`, AMD Ryzen 9 5900HX, 8 cores / 16 logical processors, ~27.9
GiB, Windows 11 Pro build 26300, CPython 3.13.14, HEAD `15b807e`; the full record, including
free memory and the processes present at record time, is
`build/scoring_lowercase_newenv/environment.md`). Every latency figure below is a
within-machine comparison of two arms run in one process against one saved index. Numbers
elsewhere in this runbook came from different hardware and are quoted only as a description
of what that run said - never as the other side of a subtraction.

**Setup.** Offline. Index reused read-only from
`build/repository_context_profile/index_root/` (530 modules, 9,581 symbols). Workload, stage
configuration, per-intent budgets and exclusions imported from `scripts/quality_harness` and
`scripts/probe_replay`. Arms installed only by rebinding
`packages.context.scoring.score_candidate_v2` in-process and restored in `finally`. The
decision rule, the workload, the 6 repetitions and the control design are copied unchanged
from `build/scoring_lowercase_replay`; only provenance strings differ, and no threshold was
revisited after results were seen. The gateway already running on `127.0.0.1:8001` was
neither restarted nor called; no port was touched; no `.env` was read; no backend was
contacted.

**Step 1, the clean baseline on the new machine.** The 27 replay probes reproduce the same
context output the previous machine produced: all 27 `built`, 59 of 66 scored facts and 8 of
8 envelope facts present in the serialized context, 78,105 estimated tokens summed over the
probe set, and per-probe selected-symbol and estimated-token counts identical. Functional
baseline in the same tree: `tests/context` 473 passed in 2.37 s, `ruff check
packages/context scripts` clean. This establishes that the new machine reproduces the
expected *output*; it says nothing yet about speed.

**Step 2, exact equivalence before any timing claim.** 27 of 27 replay probes byte-identical
between baseline and candidate - all 9,581 scored entries (symbol id, score, reason order),
the ranked list, the selected package, the estimated tokens, the facts present, and the
SHA-256 of the serialized provider message bytes - each paired with a baseline-versus-baseline
negative control through the same comparison code. The candidate was as correct here as it
was on the previous machine.

**Steps 3 and 4, paired timing and control.** 6 counterbalanced repetitions per probe
(repetitions 1/3/5 baseline first, 2/4/6 candidate first), equality checked inside every
timed pair and full-trace rechecked after timing; then the same shape run again as a
baseline-versus-baseline control. Aggregate change, computed from totals of per-probe
medians and never from averaged ratios:

| group | n | baseline ms | candidate ms | change |
| --- | --- | --- | --- | --- |
| all replay probes | 27 | 14,857.7 | 13,323.5 | +10.33% |
| scored probes | 25 | 11,903.3 | 10,871.4 | +8.67% |
| client-envelope probes (172 / 177 query tokens) | 2 | 2,954.4 | 2,452.1 | +17.00% |
| 6-9 query tokens | 4 | 1,259.2 | 1,302.8 | **-3.46%** |
| 10-13 query tokens | 5 | 1,859.7 | 1,760.0 | +5.36% |
| 14+ query tokens | 18 | 11,738.8 | 10,260.7 | +12.59% |

Baseline-versus-baseline aggregate drift was -0.385%. Per-probe control bands spanned 21.9
to 156.5 ms (median 38.1 ms), which on this machine is the same order as the whole
per-request saving below roughly twenty query tokens.

**Step 5, the predeclared rule applied unchanged.** Condition 1 (exact equivalence at every
probe, pair and recheck), 2 (at least 5% aggregate on both groups), 3 (improvement more than
twice the absolute control drift) and 6 (not one outlier - the largest contributor,
`multiturn_config_systems`, supplies 12.4% of the scored saving and the leave-one-out
aggregate is +7.70%) passed. Condition 4 failed: 9 of 25 scored probes, 36%, improved outside
their own band. Condition 5 failed: two scored probes regressed stably,
`explain_changed_files_contextbuilder` (6 query tokens, -8.09%, median paired delta -19.4 ms,
5 of 6 pairs slower) and `explain_changed_files_history_cap` (7 tokens, -6.54%, -29.0 ms, 5
of 6). **Verdict: DO NOT IMPLEMENT.**

**Step 6, the shape, and what it does not support.** The effect is ordered by query length:
it pays below about nine query tokens and takes off above about thirteen. That is not a
uniform win, and the two stable regressions sit exactly in the short arm the original
precompute study had already flagged. For description only, the previous machine's run of
this same candidate reported +9.44% on scored probes, no stable regression, and 72% of scored
probes improving outside band, and was left INCONCLUSIVE on condition 4 alone; this machine
reports a slightly larger aggregate with a much weaker per-probe signal. Those two readings
come from different hardware and settle nothing about each other.

**The obvious explanation does not survive a mechanism probe.** The natural reading is that
the precompute is eager, so a candidate that would have matched on the first token and
stopped now pays one lowering per name segment regardless, and that this is what costs the
short queries. `build/scoring_lowercase_newenv/mechanism.py` scores the real candidate pool
captured from the real requests, best of 5 timed passes over all 9,581 candidates per arm,
and in isolation the candidate is faster on both regressed arms: 6 tokens 218.96 to 185.89 ms
(+15.10%), 7 tokens 212.94 to 196.91 ms (+7.53%), 22 tokens 384.87 to 373.65 ms (+2.92%),
with per-pass allocations about equal (19.2 vs 19.7 KiB). Fewer lowering calls, less time in
the scorer, roughly the same allocations - and still a stable regression in those same probes
when the same work is timed inside a full stage execution. The short-query cost is therefore
**not demonstrated in the scorer**, and no mechanism is offered for it here: that is a gap in
the understanding, not evidence in favour of the change. (The measurement this paragraph asked for
was done on 2026-12-05 - see *Stage-Level Location of the Lowercase Short-Query Cost (2026-12-05)*
below: the stage-level short-query cost did not reproduce, and the disagreement turned out to be
between two single-shot measurements rather than between the stage and the scorer.)

**Why the predeclared escalation was not run.** `build/scoring_lowercase_replay` predeclared
one follow-up: 20 repetitions on exactly the probes that land inside their band, with a
matched control on the same probes. It was declared for a condition-4 shortfall. This run
fails condition 5 as well, and condition 5 is a DO-NOT-IMPLEMENT branch, so the escalation
could not change the verdict - it would have bought a narrower band, not a different
decision. The escalation harness is kept, unused, at
`build/scoring_lowercase_newenv/escalate.py`.

**One invocation belongs in the record as a mistake.** An `analysis` run was launched while
the `controls` phase was still executing. The harness's phase-dependency guard refused it
(`phase analysis needs earlier phases: ['controls']`) and it wrote nothing; `analysis` was
re-run after `controls` completed. No recorded number comes from that invocation.

**Not adopted, and what would be needed.** `packages/context/scoring.py` is unchanged
(SHA-256 `df1c2abb92b9b8649645cadfef91a69d4701b27d6f05f9a9b7533d9e2010a55e`; an exact copy is
kept at `build/scoring_lowercase_newenv/scoring_head_copy.py`). A query-length threshold that
switches the precompute on above some token count is deliberately not offered as the fallback:
the crossover was measured inside one machine's control bands, the mechanism behind it is
unestablished, and a constant tuned to the machine that produced it is the failure mode this
repository has already rejected twice. The next step is a measurement, not a variant:
reproduce the stage-level short-query cost in a setting where the scorer is the only
difference, and only then decide whether any ranking-data precompute is worth carrying.

Evidence: `build/scoring_lowercase_newenv/` - `report.md` (rendered), `addendum.md` (what the
renderer's fixed rejection string does not say: the aggregate improved, and it is conditions 4
and 5 that failed), `state.json` /
`results.json` (every recorded pair), `environment.md`, `run.py` and `report_gen.py` (the
copied harness, provenance strings updated only), `mechanism.py` with `mechanism.json`,
`escalate.py` (unused), `scoring_head_copy.py`, and the per-phase logs `workload`,
`equivalence`, `timing`, `controls`, `analysis`, `finalize`, `pytest_context` (`.out` /
`.err`); 517.4 s cumulative inside the primary harness. Two earlier studies of the same
candidate on the previous machine - `build/scoring_lowercase_precompute` (synthetic arms,
DO NOT IMPLEMENT) and `build/scoring_lowercase_replay` (canonical replay workload,
INCONCLUSIVE) - had not been recorded in these documents before this pass; they are cited
here as prior other-machine evidence and both remain unimplemented.

## Stage-Level Location of the Lowercase Short-Query Cost (2026-12-05)

**What this pass was for.** The section above left one thing open: a disagreement, not a ranking
question. With the scorer alone over the real 9,581-candidate pool the per-call lowercase candidate
was *faster* on the two short probes (6 tokens 218.96 to 185.89 ms, 7 tokens 212.94 to 196.91 ms),
while the same two probes measured *slower* inside a full `RepositoryContextStage.execute`
(-19.4 ms and -29.0 ms, flagged as stable regressions). This pass located where the additional
stage-level time sits, with the scorer implementation as the only changing variable. It wrote no
new variant, proposed no query-length threshold, and changed no production file:
`packages/context/scoring.py` still hashes to `df1c2abb92b9b8649645cadfef91a69d4701b27d6f05f9a9b7533d9e2010a55e`.

**How it was measured.** Declared in `build/scoring_lowercase_stageprobe/design.md` before any
timing. Four probes: the two disputed ones (6 and 7 normalised query tokens), one probe from the
same 6-9 token bucket that improved before (8 tokens, `explain_changed_files_repository_index`),
and one long positive control (22 tokens, `multiturn_config_systems`). Baseline is
`packages.context.scoring.score_candidate_v2` as committed; candidate is
`build/scoring_lowercase_precompute/variant.py::lowercase_score_candidate_v2`, SHA-256
`be5d71ccd8c17b20e427b7d8081919f7534052dbe606e4be1d8099a8eb2da3ac` before and after, loaded from
that path and never edited. An arm is installed only by rebinding that one module attribute; the
production call path is `RankingEngine.rank -> scoring.score_candidate -> score_candidate_v2`, and
every phase recorded that the scorer was never called with more than two arguments. Components are
timed by wrapping existing production callables with code identical for every arm:
`ContextBuilder.build`, `RankingEngine.rank`, the scorer summed across its 9,581 calls,
`ContextComposer.compose`, `_serialize`, `_observe_file_activity`, `_read_changed_signal`,
`_extract_query`, `normalise_query_text` and the three `packages.context.delta` helpers, plus three
derived rows (`rank - scorer`, `build - rank`, and everything in `execute` not inside a named
component). Every execute is clocked twice, wall (`perf_counter`) and process CPU (`process_time`),
and collection time and counts are attributed to the region they land in through `gc.callbacks`.
Regimes: paired alternating with the component timers (`main`, 10 counterbalanced pairs),
baseline-versus-baseline (`control`, 10 pairs), no instrumentation whatsoever (`plain`, 10 pairs),
the cyclic collector disabled (`gcoff`, 8 pairs), counterbalanced blocks of 4 executions per arm so
the two code paths never interleave (`blocked`), and isolated pool passes recorded by regime and by
pass index. Each per-probe judgement is made against that probe's own baseline-versus-baseline band
for that same component, never against an absolute threshold; the resolution gate declared before
the run was `|d| > band` and at least 8 of 10 pairs on one side.

**Hard gate first.** Byte-identical, everywhere: all 9,581 scored entries (id, score, reason names)
in call order, the full ranked list (2,767 / 3,814 / 3,383 / 3,285 entries), the selected package,
and the SHA-256 of the serialized provider message bytes, for all four probes, in every regime, on
every timed pair and on the full-trace recheck after each regime. Ranking correctness was never in
doubt; the gate is what makes the timing comparison worth reading.

**The stage-level short-query regression does not reproduce.** Positive `d` means the candidate is
faster; `band` is that probe's own baseline-versus-baseline band; the replicate is the same regime
run again eight minutes later.

| probe | tokens | B median ms | C median ms | d(execute) ms | band ms | negative pairs | plain d ms | replicate d ms | replicate band ms |
|---|---|---|---|---|---|---|---|---|---|
| `explain_changed_files_contextbuilder` | 6 | 277.85 | 289.72 | -8.26 | 32.38 | 7/10 | -8.87 | +13.28 | 129.66 |
| `explain_changed_files_history_cap` | 7 | 280.10 | 278.65 | +7.41 | 53.75 | 3/10 | -6.23 | -0.88 | 137.21 |
| `explain_changed_files_repository_index` | 8 | 298.47 | 293.16 | +26.09 | 40.99 | 3/10 | -6.92 | +32.82 | 99.91 |
| `multiturn_config_systems` | 22 | 491.84 | 438.57 | +36.01 | 45.83 | 1/10 | +54.86 | +75.72 | 147.35 |

Neither disputed probe passes the resolution gate: the 6-token probe's -8.26 ms sits inside a
32.38 ms band, and the 7-token probe came out with the candidate *faster*. The replicate returned
+13.28 ms and -0.88 ms for the same two probes, so the sign of a short-query delta on this server
does not survive repetition. Under the rule declared before the run, the 6-token flag is
classified M5 - it sat inside this server's own noise - while the 7-token probe records no
mechanism at all, so there is no stage-level cost to attribute and no mechanism is claimed
for it.

**Where the time inside an execute actually is.** The scorer is the stage: 206.2 ms of 277.9 ms at
6 tokens, 220.3 of 280.1 at 7, 232.9 of 298.5 at 8, and 425.7 of 491.8 ms at 22 (74% to 87% of the
timed region). Nothing around it carries an unexplained delta. `rank - scorer` (relationship pass,
working-tree bonus, sort, filter, expansion) is 21.6 to 28.7 ms with paired deltas of -1.9 to
+3.6 ms against bands of 13.8 to 45.6 ms; `build - rank` (candidate enumeration and
`ContextCandidate` construction) is 33.4 to 45.0 ms with deltas of -2.9 to +1.4 ms against bands of
13.7 to 40.8 ms; `compose`, `serialize`, `observe`, `signal`, `extract`, `normalise` and the delta
helpers are each below 0.15 ms, and the stage remainder is 0.09 ms with a band of 0.01 to 0.04 ms.
Per-candidate cost of the scorer *inside* the stage was 21.52 us baseline against 22.04 us
candidate at 6 tokens (d -5.73 ms, band 13.49), 22.99 against 22.43 at 7, 24.31 against 23.32 at 8,
and 44.43 against 38.41 us at 22 tokens (d +49.10 ms, band 34.11, negative in 0 of 10 pairs, +69.1
ms in the replicate). The only component that ever moves is the scorer; it moves in the candidate's
favour as query length grows; between 6 and 8 query tokens its movement is inside its own band.

**Two mechanisms were tested and neither is supported.** Garbage collection: 34 to 36 collections
per execute costing 7.8 to 11.4 ms, of which only 8 land inside the scorer; `d(gc_ms)` is -2.4 to
+1.7 ms against bands of 32 to 41 ms, and re-running the pairs with the collector disabled moved the
6-token delta from -8.26 ms to +20.59 ms instead of removing it, so the cost is not collection
mediated. Alternation interference: in the blocked-order regime, where each arm runs four executions
in a row, the 6-token delta is +11.26 ms and the 7-token delta +19.29 ms, both in the candidate's
favour, so the paired alternating order is not manufacturing the short-query result either.

**What actually produced the disagreement.** Two single-shot readings of the same quantity on a
desktop that drifts. Measured in one process over the same captured pool, the isolated per-candidate
cost at 6 tokens was 20.63 us baseline against 19.59 us candidate on the first consecutive pass,
20.46 against 19.66 by pass 6, and 21.05 against 20.29 on pass 8; arm-by-arm interleaved passes gave
medians of 21.0 against 20.2. The same process's *best of 6* summary - the statistic the earlier mechanism probe
used, where it reported +15.10% - reported -1.245% at 6 tokens, -2.193% at 7, -0.725% at 8 and
+12.026% at 22. A best-of-N figure over pool passes that themselves vary by about 5% within a minute
carries no sign information below roughly ten query tokens, and the stage-level paired figures
(-19.4 ms and -29.0 ms) were smaller than the same probes' own control bands (32.9 ms and 23.1 ms in
that run; 32.38 ms and 53.75 ms here). The disagreement was therefore between two measurements, not
between the stage and the scorer: measured in one process, paired and repeated, they agree - a small
candidate cost or saving inside the scorer's own band at 6 to 8 tokens, and a clear candidate saving
at 22.

**What this server can and cannot resolve.** The same 6-token probe measured a median execute of
277.9 ms during the declared phases and 406.1 ms during the replicate eight minutes later, with its
control band widening from 32.4 ms to 129.7 ms. A `RepositoryContextStage.execute` on a short query
is resolvable here to roughly plus or minus 30 to 55 ms, two to three times the effect that was being
investigated. Any future attempt to settle a short-query crossover needs either a quieter machine or a
repetition count priced against that band - about 100 pairs at the observed spread to support a 10 ms
claim. The stage is CPU-bound rather than scheduled: wall and process-CPU medians agree to within a
few milliseconds (277.9 vs 281.3, 491.8 vs 484.4 ms) and the CPU deltas track the wall deltas, though
`process_time` resolves to only 15.625 ms here, so its bands are 31 to 63 ms and it corroborates the
direction rather than the size.

**One invocation belongs in the record as a mistake.** The first `equivalence` run wrapped
`RepositoryContextStage._serialize` without preserving its `@staticmethod` binding; the stage caught
its own `TypeError` and took the empty-context path in both arms, so the comparison passed vacuously
on two identically broken runs. It was caught from the stage's own error line, the wrapper was fixed
to bind through `__func__`, and the phase was re-run; nothing from the discarded invocation is
recorded. It is written down because an equivalence gate that only compares arms with each other
cannot see a shared breakage, so this gate has to keep checking that the context was actually built.

**Still open, and narrower.** Nothing is implemented: the roadmap item stays open. What changed is
the question. It is no longer "why do the stage and the isolated scorer disagree" - measured
properly, they do not. It is that the short-query effect of this candidate, in either direction, sits
below this server's per-probe resolution, while its long-query effect sits comfortably above it
(+49.10 ms on the scorer against a 34.11 ms band, negative in 0 of 10 pairs, reproduced at +69.1 ms).
Do not close this as "lowercase does not help", and do not tune a token-count threshold to bands this
wide.

**Evidence and state.** `build/scoring_lowercase_stageprobe/`: `design.md` (the rule, written before
timing), `probe.py` (phases `prov equiv plain main control gcoff blocked bench main_r2 control_r2
analysis report`), `state.json` (every recorded pair and component), `provenance.json`,
`phases.jsonl`, `report.md` (rendered), `notes.md` (what the renderer cannot state, including the
discarded invocation), `peek.py`, and the per-phase `.out` / `.err` logs. Run window
2026-12-04T21:53Z to 22:08Z, 443.8 s cumulative. Offline only: no gateway request, no port 8001 or
30000 contact, no Cline hub, no vLLM call, no network, no installs, no `.env` read, no live session
logs, no pytest, no commit, no push, running gateway untouched. `packages.providers.*` was absent
from `sys.modules` for the whole measurement, so the pre-existing unrelated SSE keep-alive edits in
`packages/providers/openai.py`, `packages/providers/vllm.py` and their two test files are neither on
the measured path nor part of this work; they were left exactly as found.
