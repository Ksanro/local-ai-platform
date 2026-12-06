# Current Status

This file is the current runtime snapshot. It intentionally describes only
what matters for the live gateway path and calls out dormant code explicitly.

Last reviewed: 2026-12-06 (Dormant-code retirement, no runtime change. The July 2026
agent framework, never wired into the gateway, was removed in one commit: `advisors`,
`architecture`, `autonomous`, `benchmark`, `bootstrap`, `capabilities`, `controller`, `core`,
`execution`, `modification`, `patches`, `platform`, `session`, `tasks`, `telemetry`,
`verification`, `workflows`, the four unregistered pipeline stages, `repository.dependencies` /
`diagnostics` / `impact`, the evaluator and telemetry modules of `evaluation` / `observability`,
and two orphaned `context` modules: about 37,700 package, 53,700 test and 10,300 doc lines.
What stays was found by an import graph from `apps/` and `scripts/`. Full suite: **43 failed,
5,620 passed, 3 skipped before; 0 failed, 2,762 passed, 3 skipped after** (the 43 were all in
removed code). Live gate 2,722 passed. Repo-wide ruff 211 to 30. See `docs/RETIRED_CODE.md`
for the commit and how to read or restore the old code.)

Previous review: 2026-12-06 (History cap **adopted at 98,304 cap-eligible tokens** and closed as an
open item. It has been live on the 8001 gateway since 2026-12-05 18:16Z
(`history_cap_enabled=true`, `history_cap_tokens=98304`, confirmed on `/debug/runtime-context`).
Operational record: 176 requests through 2026-12-06 14:46Z, history dropped on 70, 0 errors, 0 orphan tool calls or results, peak `prompt_tokens` 120,880 (129,072 with the 8,192 output reserve, under the 237,144 limit). The log cannot tell clients apart, and this includes a
Qwen Code session. The quality question (does dropping old history hurt an agent late in a
long task?) was **not measured, and was stopped as untestable for now**: a cap-off feasibility pilot ran six
realistic Cline task designs and none built the history the cap acts on (peaks 17,460 to
74,605 cap-eligible against 98,304), because Cline trims tool output itself. Caveats: since
`6609f9c` (2026-12-05 16:40Z) `.clinerules` asks Cline to wrap up near 120,000 displayed
tokens, which limits how much the cap can drop. Before the cap, the largest request on this
backend was 262,004, and that session continued through Cline's own compaction with no
context error. So the cap is kept as a safety net for clients that do not compact. Revisit
the budget only if a capped request shows an error or an orphan, or a client starts hitting the
window. Evidence: `build/history_cap_ab_98304_qwen/HANDOFF.md` (local), runbook *Adopted at
98,304 (2026-12-06)*.)

Previous review: 2026-12-05 (No runtime change. The open item "a history cap suited to agent
sessions" was asked whether the recorded `history.shape` evidence is enough to pick a cap.
Answer: **sufficient to propose a controlled cap experiment; the largest budget that passes is
98,304 cap-eligible tokens** (16,384, 32,768 and 65,536 also pass), not sufficient to pick a
default. Safety rule: a request must stay 25,000 tokens below the 262,144 window, prompt plus
8,192 output, so at most 237,144 - at the pooled p95 projection and for the worst recorded
request. At 98,304 those are 212,711 and 168,717; 131,072 fails at 265,140. `usage.prompt_tokens`
is the backend's own count, so no extra undercount multiplier applies (since 2026-12-04 the
largest is 262,004 against the 262,144 window). 2,015 usable `history-shape-v2` records, 1,934
agent-shaped, read through a key allowlist so no artifact holds message text. Exhaustion-scale
records from 2026-12-04 carry measured shapes; without session correlation that does not prove
the exhausted session itself is among them. A first pass chose 32,768 by mistaking the
investigating session's 120,000-token context limit for a request ceiling; it was corrected
after review and is kept as `*_v1_120k.*`. Capping stays off and shape logging stays on; next is
a controlled experiment, cap off vs 98,304, at least 3 real Cline tasks per arm. Evidence:
`build/history_cap_sufficiency_20261205/` (`DECISION_RULE.md` incl. *Amendment v2*, `REPORT.md`,
`summary.json`), `docs/live-gateway-runbook.md`, *Choosing a budget from recorded shapes
(2026-12-05)*.)

Previous review: 2026-12-05 (No new phase, and no code change in this pass: the one open question left
by the lowercase / precomputed-symbol-data item - why the isolated scorer measured the candidate as
faster on two short-query probes while a full `RepositoryContextStage.execute` measured those same
probes as regressed - was measured, and it dissolved. The design and decision rule were declared in
`build/scoring_lowercase_stageprobe/design.md` before any timing: four probes at 6, 7, 8 and 22
normalised query tokens, arms swapped only by rebinding `packages.context.scoring.score_candidate_v2`
so the scorer implementation is the only changing variable, 10 counterbalanced pairs, a
baseline-versus-baseline band per probe for every component, plus uninstrumented, gc-disabled,
blocked-order and isolated-pool regimes, with every component of `execute` timed by identical wrapper
code for both arms. The hard gate held: byte-identical ranking and serialized context for all four
probes - all 9,581 scored entries in call order, the ranked list (2,767 / 3,814 / 3,383 / 3,285
entries), the selected package and the serialized message bytes - on every timed pair and on each
post-regime full-trace recheck. Result: no reproducible stage-level regression on either disputed
probe (`explain_changed_files_contextbuilder` -8.26 ms against its own 32.38 ms band, 7 of 10 pairs
negative; `explain_changed_files_history_cap` +7.41 ms, candidate faster), and an independent
replicate of the same regime eight minutes later returned +13.28 ms and -0.88 ms, so the short-query
sign does not survive repetition on this server. The time is not hiding in the stage: the scorer is
74-87% of a timed execute, and `rank - scorer`, `build - rank`, compose, serialize, observe, the delta
helpers and the stage remainder all sit inside their own bands; garbage-collection mediation (34-36
collections per execute, only 8 inside the scorer) and alternation interference were both measured and
both rejected. Both halves of the old disagreement turned out to be single shots - the isolated
best-of-N statistic flips sign when the same pool is measured by pass index in one process (19.59 us
per candidate against 20.63 us on pass 1, and -1.245% on best-of-6 at 6 tokens), and the old
-19.4 / -29.0 ms flags were smaller than those probes' own control bands. This server resolves a
~280 ms short-query execute to roughly plus or minus 30 to 55 ms, and the same probe's absolute time
drifted from 277.9 ms to 406.1 ms between phases, so the item stays open with a narrower question:
short-query effects of this shape are under this machine's resolution, and only the long-query effect
is measurable (+49.10 ms on the scorer against a 34.11 ms band, negative in 0 of 10 pairs, replicated
at +69.1 ms) - which is descriptive, not a reason to adopt. Nothing implemented, no new variant, no
query-length threshold. Offline only: no gateway request, no port 8001 or 30000 contact, no `.env`
read, no backend call, the running gateway untouched, nothing committed; `packages.providers.*` never
entered `sys.modules`, so the worktree's unrelated pre-existing SSE keep-alive edits stayed off the
measured path and unmodified. Evidence: `build/scoring_lowercase_stageprobe/` (`design.md`,
`report.md`, `state.json`, `notes.md`) and `docs/live-gateway-runbook.md`, *Stage-Level Location of
the Lowercase Short-Query Cost (2026-12-05)*.)

Previous review: 2026-12-04 (No new phase, and no code change in this pass: the roadmap's
open lowercase / precomputed-symbol-data item was measured on the new server and declined, so
`packages/context/scoring.py` is byte for byte what it was. The machine hosting this platform
changed on otherwise equivalent settings and is treated as a new performance environment. Its
clean baseline reproduces the expected output - all 27 canonical replay probes `built`, 59 of
66 scored facts and 8 of 8 envelope facts present in the serialized context, 78,105 estimated
tokens summed over the set, `tests/context` 473 passed in 2.37 s, `ruff check
packages/context scripts` clean - and none of its latency figures is compared causally with
the 2026-11-23 measurements. Candidate: the same per-call lowercase precompute the previous
machine left unresolved (one `qualified_name.lower()`, one `module.lower()` and one lowered
name-segment list per `score_candidate_v2` call, reused at the eight comparison sites; SHA-256
`be5d71ccd8c17b20e427b7d8081919f7534052dbe606e4be1d8099a8eb2da3ac`), byte-identical at every
check: 27 of 27 replay probes, all 9,581 scored entries, the ranked list, the selected
package and the serialized provider message bytes. Paired timing against the committed
baseline - 6 counterbalanced repetitions, rule and workload copied unchanged,
baseline-versus-baseline control drift -0.385%, per-probe bands 21.9 to 156.5 ms - gives
totals of per-probe medians +10.33% over all replay probes and +8.67% over scored probes,
+17.00% on the 172/177-query-token client-envelope arms, and -3.46% across the 6-9-token
bucket with two stable regressions (`explain_changed_files_contextbuilder` -8.09%,
`explain_changed_files_history_cap` -6.54%); only 36% of scored probes improve outside their
own band. Under that predeclared rule this is DO NOT IMPLEMENT, and nothing was implemented.
The obvious mechanism - the precompute is eager, so a candidate that would have matched on the
first token pays for segments it would never lower - does not survive the scorer alone: on the
real 9,581-candidate pool the candidate is faster on both regressed arms (6 tokens 218.96 to
185.89 ms, 7 tokens 212.94 to 196.91 ms) with about equal allocations, so the short-query cost
measured inside a stage execution is unexplained, and that gap is the open question rather than
a reason to adopt. The 20-repetition escalation the previous run predeclared was not run: it
was declared for a condition-4 shortfall only, and this run also fails the stable-regression
condition, whose DO-NOT-IMPLEMENT branch is decisive. Offline only: no gateway request, no
port 8001 or 30000 contact, no `.env` read, no backend call, the running gateway untouched,
nothing committed. Evidence: `build/scoring_lowercase_newenv/` (`report.md`, `state.json`,
`environment.md`, `mechanism.json`, `escalate.py` unused) and `docs/live-gateway-runbook.md`,
*Per-Call Lowercase Precompute on a New Performance Environment (2026-12-04)*.)

Previous review: 2026-11-23 (No new phase, no gateway code change in this pass. The
committed scoring-loop hoist at `5c59a04` - `_boundary_phrase_forms` cached per name
segment in `score_candidate_v2`, so it runs at most once per segment instead of once
per query token x segment - has been smoke-validated on the live gateway. Correctness
of that change rests on the earlier byte-identical offline replay and the tests
committed with it; this pass only confirmed the stage completes normally on the real
request path. A first attempt at the sample was **discarded**: a client killed by a
tool timeout re-sent one marker, so a marker appeared twice in the log, and the
protocol requires stopping the statistical comparison when any marker is duplicated.
The sample below is a clean second run - prefix `SCORING_HOIST_LIVE_5C59A04_R2_`, no
preflight chat request, 22 sequential marked requests through `http://127.0.0.1:8001`
(`qwen38-27b`, `temperature: 0`, `max_tokens: 1`) producing exactly 22 records under 22
distinct markers: 5 unscored warm-ups plus 17 measured (`explain_live_path` x5, three
repeats each of the synthetic arms at 12 / 22 / 42 / 112 marked query tokens). All 22
returned HTTP 200 and were logged `status: ok`, `context.status: assembled`, with no
`error`, no `empty_reason`, and `symbols_selected` and `estimated_tokens` constant
inside each arm. `timing.stages.repository_context_ms` medians: 597.1 (`explain_live_path`),
432.3, 590.3, 1015.8, 2103.5 ms. Marginal cost 16.8 ms per query token against 13.9
ms/token across the same span offline, descriptively only - the paths and request shapes
differ - and no multi-second-per-token behaviour. This is an operational smoke sample,
**not** a paired live before/after comparison: the marker sits on its own line inside the
measured message and adds 8-10 query tokens to every arm, every live median sits above
its offline counterpart, the offline run used a controlled exported repository/index
with cleared tracker state while the live run used runtime index/config/state, and load
may have differed. No
mechanism is claimed for the warm-up values differing from the measured repeats. See
`docs/live-gateway-runbook.md`, *Scoring-Loop Boundary-Form Hoist - Live Smoke Sample
(2026-11-23)*, and `build/scoring_loop_hoist_live/report_r2.md`. Lowercase and
precomputed symbol data stay a separate, untried optimization and are not part of this
change.)

Previous review: 2026-11-22 (No new phase, no gateway code change. The stale
`explain_changed_files_history_cap` tuning item is closed as investigated, with no runtime
change, and the reading that the Phase G items were still open is corrected: docstring dedup
shipped at `7068d16`. The probe's `0/4` with the changed-file signal off - the default the live
baseline is measured with - is a selection miss: only two nested helpers of
`packages/pipeline/history`, `_build_cap_groups.find` and `_build_cap_groups.union`, are selected
for it as supporting previews, and none of the four symbols carrying its facts is. Its `3/4` with
the signal on and that file the only dirty module is a preview-pool miss: eleven of its symbols
are selected, and `_truncate_message_content`, which holds the history-cap truncation marker,
sits at rank 12 of 20 behind a 512-token supporting pool spent by `list_models`,
`_build_cap_groups.union` and part of `_build_cap_groups`. The measurements come from an offline
context replay whose run timed out before writing its report; its saved artifacts were reviewed
and used to reconstruct the result, nothing was rerun, and no gateway was restarted or called:
`59/66` scored facts and `8/8` replay-only facts clean, `62/66` and `8/8` with `history.py`
dirty and the signal enabled. Those are facts present in the serialized
repository context, not model-answer scores, and they do not replace the live `57/66` baseline.
The narrowest experiment hoisted that helper only when it was already inside the 20-symbol window
behind `CHANGED_FILE`; it left the clean replay identical (0 of 27 rows differ) and added the
marker in the dirty one (1 of 27 rows, about 16 estimated tokens), and it is rejected as a
production change - it names one helper, no general rule was demonstrated, and it acts only behind
a feature that stays off by default - kept only as evidence that a narrowly reordered opt-in arm
can expose the marker. Separately, `APP_HISTORY_SHAPE_LOG_ENABLED` is now enabled on the live
gateway: a request after the corrected restart recorded `history.shape.schema` =
`"history-shape-v2"` with `status` = `"measured"` while `history.cap_enabled` stayed false, which
selects and enables no cap. See `docs/live-gateway-runbook.md`, *Offline context replay of the
supporting-preview pool, 2026-11-22 (no runtime change)*.)

Previous review: 2026-11-22 (No new phase, no gateway code change. The client half of
explicit session correlation has been proven with a patched client, and it is still
not live. A locally patched Cline CLI (built from upstream `cline/cline`, an opt-in
`sendSessionIdHeader` boolean on an `openai-compatible` provider entry) sent
`X-Cline-Session-ID` to a second gateway built from `fe2e9c5` with
`APP_SESSION_CORRELATION_ENABLED=true`, and every opted-in request was recorded as
`source: "client"` with Cline's own session id, byte for byte - including both requests
of one tool-using session, which carried the same id. The same patched CLI without the
opt-in, and the released CLI 3.0.75 with it, were recorded as `source: "absent"`: no
released Cline sends the header. The receiver needed nothing; it behaved exactly as
specified on 2026-11-17. Upstream, the request already existed as discussion
cline/cline#15424 ("Let custom providers opt in to sending the session id
(stickySession)", a configurable header-or-body field), so no competing request or PR
was filed; it was upvoted and given the end-to-end evidence, and is the blocker, with
no maintainer response yet. The boolean patch is evidence that the client change works,
not the selected upstream design - the maintainers may choose a different API - and is
kept unchanged as a local reference. The production gateway keeps
`APP_SESSION_CORRELATION_ENABLED` off until a released Cline sends the header. See
`docs/live-gateway-runbook.md`, *Client Session Correlation (receiver, opt-in)*,
*End-to-end with a patched client, 2026-11-22*.)

Previous review: 2026-11-17 (No new phase. The gateway half of explicit client
session correlation landed, and it is a receiver, not an end-to-end feature.
`APP_SESSION_CORRELATION_ENABLED` (false by default, false in every tracked
configuration) lets `apps/gateway/api/chat.py` read one dedicated request header -
`X-Cline-Session-ID` - before `engine.execute()`, validate it, and put the result on
the ASGI scope for the session logger, which adds a top-level `session` object:
`{"schema": "session-correlation-v1", "source": "client", "id": <value as sent>}`, or
`{"schema": "session-correlation-v1", "source": "absent"}` with no `id` key when the
header was missing or refused. That knob is the only knob - the header name and the
64-character cap are constants, because a configurable header name would make this a
header-copying feature and a configurable cap would invite truncating an identifier -
and an invalid value is refused whole, never trimmed, cut or repaired. The accepted
design is the corrected conclusion of the session-correlation investigation, `CLIENT
CHANGE REQUIRED`, so the gateway-owned lineage prototype and its transcript
fingerprint did not come with it: nothing here is derived from message content,
nothing is hashed, salted or minted, `packages.context.delta.conversation_key` and
`store_key` are not consulted and the top-level `conversation_key` field is unchanged,
and the value never reaches a backend - it is kept off the `PipelineRequest` and the
providers build their own headers. Cline 3.0.74 does not yet transmit the header for
`openai-compatible`, so turning the knob on today records `source: "absent"` on every
request and live records still cannot be grouped by actual client session; no
gateway-side inference exists to substitute for that, and history capping is untouched
here (`history_cap_enabled` false, `history_cap_tokens` 0, no budget selected).
Validation: 117 new tests in `tests/gateway/test_session_correlation.py` and no
existing expectation changed, skipped or weakened - `tests/gateway tests/providers`
348, `tests/pipeline` 577, live-path gate 2,999 passed against the 2,882 recorded at
`99cf19c`, the delta being exactly those 117, and full suite 43 failed / 5,555 passed /
3 skipped, the documented baseline. ruff clean on every changed file; `mypy
packages/providers packages/pipeline apps/gateway` clean. Offline only: no gateway
restarted, no port touched, no backend called, no `.env` read. See
`docs/live-gateway-runbook.md`, *Client Session Correlation (receiver, opt-in)*.)

Previous review: 2026-11-16 (No new phase. Two defects in
`packages/pipeline/history.cap_history`, both reachable only when the inbound list holds
no `user` message, and both of them the cap disagreeing with what
`packages/pipeline/history_shape.py` had been recording correctly all along. First: the
no-user fallback position is `len(messages) - 1 - _trailing_assistant_count(messages)`,
which on an all-assistant transcript is `-1`; that `-1` went into the kept set and got
read back as `messages[-1]` - the newest message surfacing where nothing should have
survived, sometimes beside itself, always with a `dropped_count` that did not describe
the list that came out (three messages at a zero budget came back as one message and
"dropped 2"). Second: the fallback is a position, not a user turn, and it can land on a
`role: "tool"` result inside an assistant/tool atomic group; the old code force-kept that
one message, priced the group including it, and could drop the assistant call that
produced it - emitting an orphan tool result, which is what capping's own pairing rule
forbids. Now an index outside the list is neither invented nor clamped: it protects
nothing, so an all-assistant list runs the ordinary newest-first group walk and a zero
budget can keep nothing (pinned explicitly). A valid protected position reserves its
whole group atomically, and only the protected message itself is free of the budget - the
rest of that group is charged its `cap_eligible_tokens` before any other group sees what
is left, and when the reservation alone exceeds the budget the group is still kept whole
and nothing else is. A transcript that does hold a user message is unaffected at every
budget: a `user` message is always its own atomic group, so the reserved group is the
same single message, the candidate set is the same, and every candidate's charge equals
what it was already charged - which `TestRealUserBehaviourUnchanged` asserts by replaying
the pre-fix rule itself. No schema bump: `history-shape-v2` already stated all of it, so
`has_last_user` is now documented as "contains the protected position" (the name is
legacy), `last_user_distance is None` as the field that says there was no user message at
all, and a `null` `last_user_group` as "nothing was protected". This file's earlier note
that a bounded detail must not lose `last_user_group` still holds; what changed is that
the cap now keeps the group that note describes. `packages/pipeline/history.py` gained no
symbol - 11 function symbols, the same set as `b0765cc` - and no signature moved, so no
retrieval measurement shifted. Validation: 102 new tests in `tests/pipeline/test_history.py`
(181 there, up from 79), including a differential test that walks a recorded summary and
compares message lists against the real cap over both real-user and no-user fixtures; 32
of them fail against `b0765cc` and none of the real-user controls do. No existing
expectation changed, skipped or weakened: history and history-shape 219 passed, session
log and history shape 37, `tests/pipeline tests/gateway` 701, live-path gate 2,882
against the 2,780 the previous review recorded - the delta is exactly those 102 - and
full suite 43 failed / 5,438 passed / 3 skipped, the documented baseline with an
identical failure distribution, against 5,336 passed at `b0765cc`. ruff clean on every
changed file; `mypy packages/providers packages/pipeline apps/gateway` clean over 47
files. Offline only: no gateway restarted, no port touched, no provider called, no stored
transcript used as an inbound request. See `docs/live-gateway-runbook.md`, *The protected
position when a transcript has no user message*.)

Previous review: 2026-11-16 (No new phase. The history-cap question was missing an input,
not a decision: nobody had ever recorded the shape of the message list a cap would run
on. The offline attempt stopped correctly for that reason - stored Cline transcripts are
Anthropic `tool_use`/`tool_result` blocks, while `packages/pipeline/history.cap_history`
consumes OpenAI chat-form messages with assistant `tool_calls` and `role: "tool"`
results, and converting one dialect into the other would have measured the converter.
What lands here is that input, observed and nothing else. `APP_HISTORY_SHAPE_LOG_ENABLED`
(false by default, false in every tracked configuration) adds `history.shape` to the
session log: the inbound list counted by `packages.pipeline.history._message_token_count`
at the resolved model's `chars_per_token`, carved by the real `_build_cap_groups`, and
listed newest-first so a "keep groups until the budget is exhausted" policy can be
simulated later at 16k/32k/64k/96k/128k. Structure and numbers only - no content,
preview, reasoning, tool name, argument, tool-call id, derived path, hash or raw index;
an unrecognized `role` is written as `other` rather than echoed. The detail is bounded at
256 groups or 131,072 **cap-eligible** tokens of coverage, whichever bites first - never
system or protected-turn tokens, which capping charges nothing - and a summary that hits
the bound says so (`omitted_groups`, `omitted_tokens`, `omitted_cap_eligible_tokens`,
`detail_complete`), with the protected turn's own group reserved beside the list
(`last_user_group`) so a 256-group cut cannot silently lose it. That is
`history-shape-v2`: v1 counted every token toward the floor, so a current turn larger
than 128k recorded one group - itself - and omitted all the eligible history a
simulation needs; a review caught it, and the three cases are now pinned by tests.
Measured at the
capping boundary - after `RepositoryContextStage`, before `_apply_history_cap` - and
recorded whether or not capping is enabled; it cannot fail or edit a request, and a
summary that raises logs `status: unavailable` instead of a number that would read as if
it had run. One design fact the live gate forced: the summary first lived in
`packages/pipeline/history.py`, and the `gains_the_changed_file` A/B case in
`tests/observability/test_quality_harness.py` moved from 9 promoted symbols to 12 - that
module's index symbol set is itself a measured quantity, exactly as its header says. It is
now `packages/pipeline/history_shape.py`, importing the two production functions rather
than restating them, and `history.py` is byte-for-byte unchanged. Validation: 50 new tests
(38 pipeline, 9 session-log, 3 config), no existing expectation changed and none weakened;
live-path gate 2,780 passed against 2,730 at `b01fe4b`; full suite 43 failed / 5,336
passed / 3 skipped, the documented 43-failure baseline, against 5,286 passed before; ruff
clean on every changed file; `mypy packages/providers packages/pipeline apps/gateway`
clean over 47 files; a synthetic native-tool fixture emitted the summary with 11 sentinels
planted and 0 found, input messages deep-equal before and after. No cap was chosen,
enabled, or changed: `history_cap_enabled` and `history_cap_tokens` are untouched. See
`docs/live-gateway-runbook.md`, *History-Shape Observability (pre-cap, opt-in)*.)

Previous review: 2026-11-15 (Intent detection repriced a question as a task: `_match_action_before_explanation`
counted an `_ACTION_MARKERS` verb sitting **inside a question the prompt was asking**, so "Where do we add new
providers in the registry? Explain briefly." was IMPLEMENT(`add`), "What should I fix first? Explain." was
DEBUG(`fix`), "Does the gateway create a new index per request? Please explain." and "Why do we add the import
block? Explain." likewise - all five reported rows were EXPLAIN at c4dfac6 - and `_SEQUENCED_ACTION_RE` also
fired on "Explain the diff. Next fix: none needed.", where `fix:` is a label, not an instruction. Two
deterministic narrowing edits inside the collision logic, nothing else: `_states_work_at` asks one thing of the
sentence holding a marker, whether it ends in `?`, and such a verb no longer resolves the collision unless the
sentence opens by addressing the reader (`_QUESTION_OPENERS`: `can you`, `could you`, `would you`, `will you`,
`please` - so "Can you add a retry field and explain it?" stays IMPLEMENT, and "…per request? Please explain."
stays EXPLAIN because `please` opens the answer, not the question); and the sequenced pattern gained `(?!:)`,
which rejects only a colon written directly after the verb. Text with no terminator after the verb counts as an
instruction, so statements are decided exactly as before, and the keyword table, the priority order, the
newest-message-first pass and IMPLEMENT's place in it are untouched - "Why does the builder add the import
block?" has no EXPLAIN keyword, so the rule never runs on it: IMPLEMENT at c4dfac6, `7cb03b4` and here.
Measured on the real transcripts (63 sessions, 192 text-bearing user turns, this session's excluded, three
arms): turn-local DEBUG 43/57/57, DEFAULT 51/51/51, EXPLAIN 56/12/12, IMPLEMENT 12/42/42, REFACTOR 15/15/15,
SEARCH 5/5/5, TEST 10/10/10 and **0 flips** `7cb03b4` -> candidate, with the same 0 in the request-shaped pass;
the reach probe explains why - the rule fires on 45 of the 192 turns, on 43 of them from a verb in an
imperative sentence, on 0 from a verb in a question and on 0 colon labels, so this is null-evidence-in-corpus,
no-harm-in-traffic. 27 `REPLAY_PROBES` through `PlanningStage` with no `context_intent`: detected != declared on
11 at c4dfac6, 13 at `7cb03b4`, 13 here, the same 13 probes and keywords, 0 moved. Nine new tests (eight in
`TestQuestionSentencesInCollision`, one through the stage), `tests/planning` 265 -> 274, no existing
expectation changed and none weakened; live-path gate 2,730 passed, full suite 43 failed / 5,277 passed before
from a clean worktree of `945e2bb` and 43 failed / 5,286 passed after, ruff and mypy clean on the changed
files. No gateway probe was run, by instruction. Evidence: `docs/live-gateway-runbook.md`, *A verb inside a
question is not an instruction*.)

Previous review: 2026-11-15 (A user message that carries task text **and** a `<hook_context>` envelope is
selected whole, markup included - measured rather than "fixed". The shape is not something Cline sends:
`@cline/agents` 0.2.0 `flushPendingHookContexts` joins the pending envelopes with `"\n\n"` and pushes them as
**their own** user message (`displayRole: "system"`), and the composer escapes a body's `hook_context`
mentions as `<\hook_context`. In the 1,399 records logged before this task's own requests, 202 newest-user
messages are one whole 209-character envelope (all 200 that retrieved before `288cb8d` got
`packages/tasks/context_builder.ContextBuilderTask.name`), 159 quote a whole envelope inside the user's own
task, and the text selection carried both tags in exactly 200 records - all of them that pre-fix set, none a
mixed message; over 193 user turns in the client's transcripts the split is 7 / 1 / 2 with zero injections.
What extraction would have cost, on this repository's own index: a 2,043-character task with an appended
envelope retrieves the same 6 symbols either way, a 122-character task goes 14 -> 18, and the real
3,825-character turn that *quotes* an envelope loses 169 characters of the user's sentence and moves two
symbols (`select_last_task_text` out, `looks_like_tool_result_message` in) - the `19dc0f6` failure mode, one
tag vocabulary over. So `packages/pipeline/user_messages.py` gained the rule in its docstrings and nothing
else, and `tests/pipeline/test_mixed_envelope_query_selection.py` (18 tests) pins the boundary and the four
preserved halves: envelope-only still `empty` / `client_bookkeeping_only`, ordinary messages selected byte for
byte, `<task>`-marker and `context_intent` precedence intact, the anaphoric join unchanged. Live on the
restarted 8001 gateway, five hand-sent requests: mixed 343 characters with markup, `assembled`, 14 symbols;
envelope alone `empty` / `client_bookkeeping_only`; the client's own task-then-envelope shape and the plain
task identical at 133 characters and 16 symbols; the quoting turn 17 symbols with the dormant `packages/tasks`
primary, because the user's sentence put those words there. Replay byte-identical
(`67 -> 67 of 74; 27 of 27 probes send identical symbols`), live gate 2,721 passed, full suite
`43 failed, 5277 passed` at the documented baseline, ruff and mypy clean on the changed files. Evidence:
`docs/live-gateway-runbook.md`, *Task text with an attached envelope: extraction measured and declined*.)

Previous review: 2026-11-15 (Intent detection classified an actionable task as `EXPLAIN` whenever its
text carried an EXPLAIN keyword, because `Intent.detect_match` checks EXPLAIN first over all user
messages joined: of the 728 requests logged in `logs/cline_sessions.jsonl` before this task's own
session, the 727 that carry a non-empty detection input say `EXPLAIN` 452 times, 451 of them on the
bare word `explain`, which is what priced the Cline tasks and the `<hook_context>` sessions.
`packages/planning/intent.py` changes that twice, both bounded. (1) `_match_action_before_explanation`:
when an action marker (`implement`, `modify`, `add`, `create` -> IMPLEMENT; `refactor` -> REFACTOR;
`fix` -> DEBUG) sits before the first EXPLAIN keyword, the action's intent wins; a sequenced mutation
after it ("Explain the failure, then fix the parser") also wins. With no EXPLAIN keyword in the text
the rule returns nothing, so it can only ever change a prompt the priority table already called
EXPLAIN, and IMPLEMENT was not moved ahead of any intent in general. (2) The newest non-empty user
message is classified **alone first** and the combined text is used only when that is DEFAULT, so a
verb in an older turn cannot override a newer request - the first pass at (1) read the concatenation
and mispriced "Add retry support." + "Understood." + "Explain how context works. Do not modify
files." as IMPLEMENT/`add`; it is EXPLAIN/`explain` now, pinned by a three-message PlanningStage
test, and a signal-free follow-up ("Same for the other file.") still inherits the task's intent.
`context_intent` and `context_intent_rules` keep their precedence. Over the real transcripts - 188
text-bearing user turns in 62 sessions under `C:\Users\ovidi\.cline\data\sessions` (the gateway
session log truncates `last_user_message`, so it cannot carry this measurement) - EXPLAIN drops
55 -> 12 turn-local and 96 -> 12 request-shaped, and no turn moves into EXPLAIN; through
`PlanningStage` with no `context_intent`, 2 of 27 `REPLAY_PROBES` change label, the replay-only
envelope pair EXPLAIN -> IMPLEMENT. `tests/planning` grows 237 -> 265 with two earlier expectations
reversed on purpose, the full suite holds the documented baseline (`43 failed, 5259 passed`), and
the offline replay stays byte-identical to `19dc0f6`: `OK: facts present 67 -> 67 of 74; 27 of 27
probes send identical symbols`. Eleven hand-sent requests on the restarted gateway recorded the
expected intent and keyword, and two live 25-probe runs on that gateway scored
`58/66` with no error and `54/62` with one probe lost to a backend 502 (live `.env`, history cap disabled, so not the controlled configuration).
Evidence: `docs/live-gateway-runbook.md`, *Actionable tasks that contain "explain"*.)

Previous review: 2026-11-14 (A module named by path now contributes its module-level
definitions in turn, ordered by score then file position, instead of one symbol chosen by an
alphabetical tie (`1a3f8ee`), and a symbol's docstring is no longer delivered a second time when
its source span already carries it (`7068d16`). Live, two runs at `7068d16`: `57/66` with
context (`54/66` before), original 11 still `26/30`. Separately, the live `.env` history cap of
3000 tokens dropped up to 191 of 197 messages in a long Cline session; it is now disabled in
`.env`. Later the same day, query selection: a Cline follow-up turn whose newest user message
is the `<hook_context>` envelope now retrieves for the user's task (`288cb8d`, `6f7bebf`;
before, 200 logged requests were answered out of dormant `packages/tasks`), a turn whose user
text is all bookkeeping gets no context with `empty_reason: client_bookkeeping_only`, and a
`<task>` wrapper counts only when it opens the message (`19dc0f6`; a prompt quoting
`<task>...</task>` had been queried as `...`). Offline `67/74` on `REPLAY_PROBES`, the 25 live
probes unchanged. Evidence: `docs/live-gateway-runbook.md`, *Named-module contributions and
docstring delivery* and *Client bookkeeping and the task wrapper*.)

Previous review: 2026-11-13 (A Cline `hi` injected 20 unrelated symbols. Fixed three ways:
the symbol index now honours `.gitignore` and the default ignored directories; a query that is
only a greeting or thanks gets no repository context (`reason=non_task`); and query tokens
under 3 characters no longer match as substrings in ranking. Live, two runs at `a23faa2`:
`54/66` with context. The one fact lost against H2 had come from `py` matching `copy`.
Evidence: `docs/live-gateway-runbook.md`, *Short-token substring matching*.)

Earlier review: 2026-11-10 (Phase H2: the repository-context block now escapes chat-template
control tags - `<think>` becomes `&lt;think>`, `<|im_start|>` becomes `&lt;|im_start|>` - with
a one-line legend only when something was escaped; client messages are untouched. Live, two
runs: `55/66` with context, `3/66` without. Evidence: `docs/roadmap.md` Phase H item 3 and
`docs/live-gateway-runbook.md`, *Phase H2*.)

Previous review: 2026-11-10 (Phase H1, probe-set expansion; no runtime change. `PROBES` now
has 25 probes and 66 expected facts. Measured live at `4d98e13`, two runs from a worktree with
changed-file ranking off: `53/66` with context in both, `3/66` without; the original 11 probes
still score `26/30` at the same 33,777 prompt tokens. Found the same day: literal chat-template
tags in injected source (`<think>`, `<|im_start|>` and the like) are parsed by the backend's
tokenizer as control tokens, which cut answers on think-tag questions; the stop itself is the
normal `<|im_end|>`. No serving setting changed; the fix, H2, is proposed. Evidence: `docs/roadmap.md`
Phase H and `docs/live-gateway-runbook.md`, *Phase H1*.)

Previous review: 2026-11-09 (Phase G, Per-Symbol Source Delivery. Two runtime changes are on
the live path:

- `bc87179`: `RepositoryIndex` hands `ContextBuilder` each symbol's own source span
  (decorators through `end_lineno`) instead of its whole module.
- `67a7f7f`: each delivered module's top-level import lines are added once, to its first
  delivered candidate.

Measured live at `67a7f7f` with A1's configuration: `26/30` expected facts with context in
both of two runs, against `2/30` without it. A1 measured `25/30`. Every probe matches or
beats `bc87179`. `explain_changed_files_history_cap` is `0/4`, the open item. Evidence:
`docs/roadmap.md` Phase G and `docs/live-gateway-runbook.md`, *Phase G*.)

Previous review: 2026-11-07 (documentation-only; no runtime fact in this file changed). Phases
A to E of the 2026-10-24 sequence remain complete. Phase F, Repository Context Quality Per
Token, reproduced the current controlled baseline (F1), classified offline the five facts its
context arm did not deliver (F2), and tested one bounded candidate - the primary symbol's
share of the unchanged 4096-token budget (F3, F4). The candidate failed its offline
prediction and the live-path gate, so it was rejected and reverted, and F5 was not run.
No Phase F runtime change was accepted: `ContextBuilder`'s `primary_symbol_max_tokens`
default remains 2048. Detailed evidence is in `docs/roadmap.md`, Phase F, and
`docs/live-gateway-runbook.md`, the Phase F1, F2 and F3/F4 sections.)

Previous review: 2026-10-31 (two things, one pass. Roadmap Phase A item 3 is closed: history capping now
estimates message tokens with the resolved model's `chars_per_token` (`qwen38-27b`: `3.5`) instead of the
global `4.0`, after finding that `cap_history` had accepted an `estimate` callable it never called, and it
now budgets against the routed model's `definition.context_window` - a branch verified offline, because
every live arm forced `APP_HISTORY_CAP_TOKENS=3000`. Measured on vLLM `qwen3.8-flash-next`:
`multiturn_history_cap_budget` `3/3` and style-clean on both arms, and one controlled Cline A/B where the
same transcript at the 3000-token cap forwards four of seven messages instead of seven, dropping 0 to 3.
Second, this snapshot was compacted: the RepositoryContextStage changed-file, B1-B4, C1 and pre-A3
measurement narrative moved verbatim to docs/live-gateway-runbook.md, leaving a current summary and links.
Evidence: docs/live-gateway-runbook.md, "Calibrated History-Cap Estimation (roadmap A3)".)

Previous review: 2026-10-30 (roadmap Phase B item 5 closed the change-aware ranking decision: no change - the
feature stays off by default, `RankingConfig.WEIGHT_CHANGED_FILE` stays `+25`, and the `+5` candidate is inert,
changing no outcome across 528 live requests over four dirty-file layouts. The context side is deterministic;
one probe carries the answer: `explain_changed_files_history_cap` goes 3/12 to 8-11/12 on the one-file layout
(arm replayed - same context, same `+2,694` tokens) and 3/12 to 0/12 on the eight-file one. Evidence:
docs/roadmap.md, Phase B item 5.)

Review before that: 2026-10-25 (roadmap item C1 now measures what a conversation's agent
touches, on the live path: `RepositoryContextStage` reads the Cline tool-result
envelopes already in the request, normalizes every target against the repository
root, and records count-only activity in a bounded store of transcript-prefix
states, which the chat endpoint maps through `sanitize_file_activity` and the session
logger writes as
`context.file_activity` - fifteen counters and two state tokens, `unavailable` being
the shape that says nothing was looked at rather than that nothing was touched, and
`partial` the one that says an envelope was seen and a bound refused to read it. Every
number describing what the client reported is a snapshot recomputed from the transcript
of the request being answered rather than a tally carried across turns, because a Cline
client resends its whole conversation every turn and there is nothing to accumulate;
what that replaced was a counter that read a file touched on turn one as fifteen by turn
fifteen and explained the drift with a `replay_suppressed` field, which no longer exists.
What a header attempted is likewise kept apart from what the client's own result line
said happened: `files_modified` counts files whose write was confirmed, and an attempt
that confirmed nothing is reported in `modification_attempts`,
`modifications_not_modified` and `modifications_unknown` instead, by per-file precedence
rather than by whichever envelope arrived first. Aligning its tests with the running code
settled two claims that read the wrong way round - a target that does not exist is still
measurable, containment being resolved with `realpath(strict=False)`, and a file dropped
by the per-state bound is counted as beyond-bound rather than rejected - and
exposed one real bug: a Windows drive-absolute target was treated as relative and joined
onto the root, landing outside it, and is now recognized as absolute first. The C1 path that
does this is observational, and so is all of it: the two places where widening envelope
recognition had quietly changed what the model is shown - the history cap truncating write and
replace results, and planning text selection ignoring them - are reverted to the pre-C1 set,
which is now a derived view of one registry rather than a second literal list
(`docs/live-gateway-runbook.md`, section *Conversation File Activity (roadmap C1)*, and the
corrections recorded under *Verification status*). That section also carries the live evidence:
four requests through a gateway restarted from `f74d16d` on 2026-10-26, which is a scripted
transcript rather than native Cline traffic, and a survey of this repository's own session
records for what a real client sends. C1's incremental latency was measured against a
feature-off arm on 2026-11-03 (roadmap E3): after two fixes it is 1.6 ms per request at the
median calibrated conversation and 5.6 ms at a p99 shape larger than the context window
allows; the first request to name a path still pays its `realpath`. Before that, B4
removed the mandatory per-request counterfactual cost from change-aware ranking: the
no-bonus comparison build now
sits behind `APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED`, off by
default, so an ordinary enabled request that fires the changed-file bonus builds
and sends its context once and records `changed_baseline_status=not_sampled` - a
state of its own, not a measured no-change - while every counter that needs no
counterfactual stays exact, and a diagnostic run that opts in gets precisely the
measurements B3 recorded. B3's numbers below stand as recorded, and the item that
produced them is unchanged. Earlier the same day, B3 validated change-aware
ranking live: three
A/B pairs of two gateways, run from one detached worktree of `57bd045` holding no `.env`
with one comment-only marker dirty per pair, three repeats per arm, against
`qwen3.8-flash-next` on the vLLM backend through the alias `qwen38-27b` - eviction/guard
`9/9` on both arms, which is the promotion guard surviving final serialization; gain
`3/12` off against `8/12` on, still the discriminating pair; negative control `9/9` in both
arms with a real context difference and no score difference; the observable context
fingerprint identical inside every arm across its three repeats while the answers varied (a
session record carries no ordered supporting-symbol list, so ordered determinism stays an
offline-probe and unit-test claim); no error, timeout, budget overrun or style regression in
eighteen requests, and no unexplained or material latency regression at that sample size - 9.7 s
more across the nine enabled requests, ~450 ms of each one being the counterfactual baseline
build, which B4 has since made opt-in. `RankingConfig.WEIGHT_CHANGED_FILE`
stays `+25`, the feature stays off by default, and a passing B3 does not authorize switching
it on. Before that, roadmap item B1 chose and implemented one offline safety
rule for change-aware repository-context ranking: a promoted changed-file symbol may no
longer push the best un-promoted symbol of a module the query matched out of the ranked
positions that reach the prompt with source text, and the symbol it restores is found
by scanning every symbol the promotion passed over rather than the first one.
Measured on this checkout's index at
the configured 4096-token budget, the eviction case holds `3/3` facts where it held
`0/3`, the gain case still reaches `4/4`, the negative control and the path-token gate
case are unchanged row for row, and every one of the 12 sweep flip weights is identical.
`RankingConfig.WEIGHT_CHANGED_FILE` stays `+25` and the feature stays off by default.
Before that, 2026-10-24: roadmap item A1 measured the current controlled quality
baseline: the 2026-10-24 `--compare-context` run at commit `0371d64`, `25/30` expected
facts with repository context against `4/30` without it, style `11/11` ok in both arms,
no errored and no timed-out request, taken from a detached worktree with changed-file
ranking off and recorded below and in `docs/live-gateway-runbook.md`. The `20/20` figures
below belong to the earlier 8-probe, 20-fact set and stay measurements of it; `PROBES`
has 11 entries and 30 expected facts now.)

Previous review: 2026-10-13 (`qwen38-27b` aliases the `qwen3.8-flash-next`
checkpoint on the vLLM backend at `http://100.106.236.88:18300/v1`, which is
reachable; SGLang is no longer in use - the measurements below that name it were
made on it before the endpoint moved. Its 2026-10-10 20/20 quality baseline,
context-on/context-off
comparison, and `chars_per_token=3.5` revalidation are recorded below. The
opt-in change-aware repository-context ranking added on 2026-10-09 remains off by
default. Its live A/B was run on 2026-10-12: one prompt, one
`APP_REPOSITORY_CONTEXT_MAX_TOKENS=4096` budget, three repeats, the two gateways
differing only in `APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED` - feature off
`9/9`, feature on `0/9`, because the dirty module evicted
`packages/repository/index/builder.py` from the enabled arm's context. Its other half
was measured on 2026-10-13 on the pair `gains_the_changed_file` /
`explain_changed_files_history_cap`, with both gateways started inside one detached
worktree of the current commit so that `packages/pipeline/history.py` was the only
dirty indexed module either could see: feature off `3/12`, feature on `8/12` at the
same 4096-token budget, because the cap's own symbols arrived and nothing the other
arm had was lost. Its promotion is observable
counterfactually - the stage re-ranks the same request without the working-tree
bonus and reports, in count-only fields, whether that changed the context it sent;
`scripts/analyze_sessions.py` summarizes those fields from session JSONL without
reading prompts, answers, paths or symbols. On 2026-10-11 the size of that bonus
was measured offline and left at `+25`; the 2026-10-12 run priced the cost side of
turning it on and the 2026-10-13 run the benefit side, so the weight stays an open
decision - now with a number on both sides of the same ledger, and the feature still
opt-in because the flag is global and takes both effects together - see below.)

Previous review: 2026-09-19 (Git Change Snapshot v1 added as a script-reachable,
read-only repository utility, and the dormant `packages.capabilities` inventory was
recounted with repository commands the same day. The live gateway path itself was
unchanged since the 2026-09-09 review).

## Product Shape

Local AI Platform is an OpenAI-compatible gateway for coding agents. It sits
between agents and a self-hosted OpenAI-compatible backend, injects ranked
repository context, optionally caps forwarded chat history, and records
session logs for measurement.

## Live Request Path

The live path is registered in `apps/gateway/main.py` during application
lifespan startup:

```text
FastAPI /v1/chat/completions
  -> ModelResolutionStage
  -> PlanningStage
  -> RepositoryContextStage
  -> PipelineEngine history cap
  -> ProviderStage
  -> vLLM backend (OpenAI-compatible, via the "openai" provider)
```

### ModelResolutionStage

Resolves the client-facing `model` to a `ResolvedModel` using either
`APP_MODELS_CONFIG` or fallback single-provider mode. The resolved definition
contains provider, backend model, context window, max output tokens, and
capability metadata.

### PlanningStage

Extracts user text, including OpenAI list-form content used by Cline, detects
intent deterministically, and stores a `ContextPlan` for repository-context
selection. Cline tool-result envelopes sent as user-role text are ignored for
intent selection so search/read/command output does not override the original
task. Ambiguous inspection words such as `investigate`, `inspect`, and `check`
route conservatively to `SEARCH` unless stronger signals such as `failing`,
`error`, or `bug` indicate `DEBUG`.

Clients can force repository-context planning with `context_intent` in the
request body or `X-Context-Intent` in headers. Local deployments can also add
deterministic custom intent phrases with `APP_CONTEXT_INTENT_RULES`, a JSON
object such as `{"IMPLEMENT":["adauga"],"SEARCH":["cauta"]}`. Precedence is:
explicit request override, custom rules, then built-in defaults.

### RepositoryContextStage

Selects ranked symbols and modules from the startup repository index and injects the composed context into the
provider-bound messages. `APP_REPOSITORY_CONTEXT_ENABLED=false` turns the stage off; `APP_REPOSITORY_CONTEXT_MAX_TOKENS`
(default `4096`) is the budget ranking, relationship expansion and final trimming enforce - the builder keeps the
primary symbol first, drops lower-ranked support, then trims oversized primary source - and
`APP_REPOSITORY_CONTEXT_INTENT_BUDGETS`, optional and empty by default, overrides it per planner intent, explicit
request metadata still winning. Delta injection (`APP_CONTEXT_DELTA_INJECTION=true`,
`APP_CONTEXT_DELTA_CACHE_SIZE=256`) suppresses symbols already sent; logs record `context.estimated_tokens` and
`context.max_tokens` so context size is measurable apart from provider prompt tokens. Test files are indexed
(`APP_REPOSITORY_EXCLUDE_TESTS=false`) for TEST-mode retrieval of the real validation files, penalized for ordinary
non-test queries, and credited by a test-target signal and descriptive filename tokens for test-seeking queries.

Since `bc87179`, each selected symbol's text is its own source span: earliest decorator line through `end_lineno`,
from `Symbol.start_lineno`/`end_lineno`. Its docstring and location come from that span too. A symbol indexed without
an end line falls back to the old whole-module answer. The primary symbol gets up to `primary_symbol_max_tokens`
(2048) of that span, and supporting symbols share a 512-token preview pool, rank-first. Two query branches widen the
pool: history-cap queries get 2048 with a 128-token cap per symbol, and multi-module comparisons get 2048 with a 512
cap. Since `67a7f7f`, the first candidate delivered from each module also carries that module's top-level
`import`/`from` lines, once per request. They sit outside that candidate's cap and are charged by `_enforce_budget`.

Change-aware ranking is opt-in: `APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED=false`. Enabled, startup takes one
read-only Git snapshot through `packages.repository.git_changes` - no new Git command, nothing persisted - reduced to
at most `MAX_CHANGED_PATHS` (200) index module keys, and ranking adds one flat `RankingConfig.WEIGHT_CHANGED_FILE`
(`+25`) only to candidates already carrying a query-match or relationship reason: clearing `MINIMUM_CANDIDATE_SCORE`
alone is not enough, since public symbols earn name and type bonuses regardless of the query, so the bonus reorders
the same pool instead of enlarging it. The B1/B2 bound keeps a promotion from costing the best un-promoted symbol of
a query-matched module one of the `RankingConfig.PROMOTION_ANCHOR_SLOTS` (2) positions that reach the prompt with
source text; no guard runs when the bonus touched nothing. `APP_REPOSITORY_CONTEXT_CHANGED_FILES_TTL_SECONDS`
(default `0`) refreshes it off the request path through `packages.repository.changed_files_refresh`; a clean tree, no
Git metadata or a failed snapshot falls back.

Counterfactual comparison is a separate opt-in, `APP_REPOSITORY_CONTEXT_CHANGED_FILES_COMPARISON_ENABLED=false`: it
switches on neither the bonus nor the snapshot and changes nothing sent; without it an ordinary enabled request
records `changed_baseline_status=not_sampled` and its three difference fields stay inert. Seven path-free telemetry
fields - state tokens `changed_files_signal`, `changed_baseline_status`; counts `changed_files_count`,
`changed_symbols_selected`; booleans `changed_context_differs`, `changed_symbols_promoted`,
`changed_primary_promoted` - ride the log line, the stage result and the session record's `context` block, describe
the context as finally sent, and never carry paths, module names, symbol names, file contents or Git output.

The decision stands: changed-file ranking stays off by default, `+25` is the shipped weight, the `+5` candidate
measured inert on four dirty-file layouts, and no evidence authorizes default-on. Roadmap C1 observation on this same
path is unconditional - not a ranking input, not a feature flag: `context.file_activity` carries seventeen path-free
keys, fifteen counters plus `state` (`none`: nothing the transcript held that the gateway recognizes as a supported
activity envelope; `unavailable`: the measurement could not run; `partial`: a bound excluded events, so the totals
are floors) and `correlation`, whose `tracker_miss` means incomplete supplied-context lineage, sticks for the rest of
the conversation, and makes its zero not a measurement. Limits: latency unmeasured against a feature-off arm,
unrecognized spellings not counted, and a file a model changes through a shell command not attributed.

Since 2026-11-02 C1 also reads Cline 4.x native tool calls (`read_files`, `editor`, `search_codebase`, `run_commands`
as assistant `tool_calls` plus `role: "tool"` results), not only the older text envelopes. A native-Cline probe found
that the gateway had been dropping a client's `tools` field and that the serializer rejected `role: "tool"`
messages, so a native tool-calling client could not use tools through the gateway at all; both are fixed (`8695063`).
Roadmap E2 then validated C1 on a real Cline 4.1.26 task through an isolated gateway (2026-11-02): 12 requests, 12
records, and a final snapshot matching Cline's own task record call for call.

`scripts/analyze_sessions.py` now summarizes those records offline in a count-only FILE ACTIVITY section that reads
only the seventeen keys and never sums a counter across records, because every one of them is a snapshot of the
transcript its request carried. Do not read a `context.file_activity` `state=none` as "feature off": it means the
gateway looked at a transcript and found no recognized activity envelope, which is a measured zero, while
`changed_files_signal=off` is the token that means the changed-file ranking feature was off and nothing was looked at.

Evidence: `docs/roadmap.md` Phase B items 1-5; in `docs/live-gateway-runbook.md`, *Intent Context Budgets*,
*Intent budget measurements*, *Token-estimate investigation, 2026-08-10*, *Context-selection determinism,
2026-08-22*, *Change-Aware Ranking (Optional)*, *The Phase B1 promotion guard*, *Replicated changed-file A/B,
2026-10-12*, *Isolated-worktree benefit A/B, 2026-10-13*, *Isolated-worktree promotion-guard A/B, 2026-10-25
(roadmap B3)*, *Conversation File Activity (roadmap C1)*.

### History Capping

When `APP_HISTORY_CAP_ENABLED=true`, `PipelineEngine` caps non-system
conversation history to `APP_HISTORY_CAP_TOKENS`, or derives a budget from
the resolved model when the explicit value is `0`. Since roadmap A3 it estimates
what that text is worth with the resolved model's `chars_per_token` rather than
the global `4.0` - the same calibration repository context has used since
2026-09-09 - so `qwen38-27b`'s `3.5` decides which messages fit the budget and
how `history.tokens_after` is measured, while a model that overrides nothing is
capped exactly as before. Live setting since 2026-12-05: enabled at an explicit
98,304 on the 8001 gateway (runbook, *Adopted at 98,304 (2026-12-06)*). The derived budget reads that model's real window,
`ResolvedModel.definition.context_window`, less the generation, repository-context
and safety reserves; `8192` stands only when neither the definition nor the resolved
object names a usable window, where before it stood for every request because the
read looked for `context_window` on the resolved object, which that type does not
have.

Two rules hold on the no-user path, where there is no last user message to
protect. The pass protects a *position* instead - the slot after the trailing
assistant messages - and it uses that position only when it is a real index: an
all-assistant list has nothing to protect, and no index is invented or clamped
for it, so the ordinary newest-first group walk runs and a zero budget can keep
nothing. When the position is real it belongs to one atomic group, and the whole
group is reserved: a protected `role: "tool"` result cannot be forwarded without
the assistant call that produced it. Only the protected message itself is free of
the budget; the rest of that group spends `cap_eligible_tokens` before any other
group gets what is left, and if the reservation alone exceeds the budget the
group is still kept whole and nothing else is. Both rules are what
`history-shape-v2` has always recorded, and
`tests/pipeline/test_history.py::TestCapMatchesShapeSimulation` now asserts the
two agree message for message. A transcript that does hold a user message is
unaffected at every budget, because a user message is always its own group. See
`docs/live-gateway-runbook.md`, *The protected position when a transcript has no
user message*.

Measured result with Cline/vLLM:

- cap code runs and is visible in session logs
- `3000` token cap dropped history in 3 of 5 measured requests
- mean prompt tokens dropped by about 4.8k
- mean provider wait improved by about 1.85s
- repository context remains a major contributor to total prompt size
- current oversized Cline tool-result envelopes are capped before provider
  forwarding; a live `answer_preview` search-result turn dropped from about
  `104,956` prompt tokens to a max of `20,321` prompt tokens while preserving
  the final task answer quality

#### History-shape observability (added 2026-11-16, off by default)

Choosing a cap needs the shape of the message list a cap would run on, and that
had never been recorded: every number so far came from a budget chosen first and
measured after. `APP_HISTORY_SHAPE_LOG_ENABLED` now summarizes it into
`history.shape` in the session log - counts, group sizes and roles, never text.
It is observation only: enabling it changes no budget, drops no message, and
decides nothing about capping, and it is off in every tracked configuration.

- Measured where capping is measured: after `RepositoryContextStage`, before
  `_apply_history_cap` replaces anything, and whether or not the cap is enabled.
- Counted and grouped by the production code, not a copy of it:
  `_message_token_count` at the resolved model's `chars_per_token`, and
  `_build_cap_groups` for the atomic units, both imported by
  `packages/pipeline/history_shape.py` from `packages/pipeline/history.py`.
- Privacy-bounded by construction: the summary can hold no content, preview,
  reasoning text, tool name, tool argument, tool-call id, derived path or hash,
  and no raw message index. An unrecognized `role` is written as `other` rather
  than echoed, so the one client-controlled string in the shape cannot reach a
  log either.
- Bounded detail: the newest groups, until they carry `131,072` **cap-eligible**
  tokens or `256` groups have been written, whichever comes first, with
  `omitted_groups`, `omitted_tokens`, `omitted_cap_eligible_tokens` and
  `detail_complete` stating what was left out. The token floor is what makes it
  enough to simulate the planned 16k/32k/64k/96k/128k sweep, because capping keeps a
  prefix of exactly this order. Eligible means eligible: a system message and the
  protected current turn are recorded but charge the counter nothing, since capping
  charges them nothing, and `recorded_cap_eligible_tokens +
  omitted_cap_eligible_tokens == cap_eligible_tokens` holds by construction. The
  protected turn's own group detail is reserved outside the bound (`last_user_group`),
  so more than 256 newer groups cannot lose the marker for the group capping always
  keeps. This replaced v1, which counted every token toward the floor and therefore
  let an oversized current turn buy the detail out of the history it exists to record.
- Cannot fail a request: a summary that raises logs
  `{"schema": "history-shape-v2", "status": "unavailable"}` and the request
  proceeds untouched.

Two limitations it records rather than resolves. The offline route through
stored Cline sessions is blocked by dialect, not by arithmetic: those transcripts
are Anthropic `tool_use`/`tool_result` blocks and this code path consumes OpenAI
chat-form messages, so converting them would have measured the converter. And
`history.tokens_after` still sums content characters only, while
`_message_token_count` - and therefore `history.shape.history_tokens` - also
charges `name`, `reasoning_content` and tool-call names and arguments; that
accounting difference predates this and was left alone rather than changing a
field the analyzer and earlier measurements already read. See
`docs/live-gateway-runbook.md`, *History-Shape Observability (pre-cap, opt-in)*.

##### Reading a budget back off a recorded shape (added 2026-11-17)

`scripts/analyze_sessions.py` gained a `HISTORY-SHAPE CAP SIMULATION` section
that replays the production rule over recorded shapes at 16,384 / 32,768 /
65,536 / 98,304 and 131,072 cap-eligible tokens: reserve `last_user_group` and
spend its `cap_eligible_tokens` first, walk `groups` newest-first skipping
system groups and the reserved ordinal, and stop at the first group that does not
fit. It is analysis in a script - no cap is selected, enabled or configured, and
neither `cap_history` nor `summarize_history_shape` was touched. Because the
detail a shape records is bounded, a result is reported as exact only where the
totals prove no cap would run, the recorded prefix proves where it stops, or the
eligible-token partition together with the omitted-message and system-message
counts proves that everything left out is system text the cap keeps regardless -
the case where a summary is short only because an old system message fell past
the bound, which is a settled transcript and not an unknown one. Both partition
fields are now required of a measured summary and a
disagreement classifies as malformed rather than being clamped. The rest are
counted `indeterminate` and kept out of every percentile.
`tests/scripts/test_analyze_sessions_history_shape.py` pins the equivalence
against `cap_history` itself, with and without that bound forced down.

Measured over every JSONL in the repository (117 files, 86 of them session logs,
5,440 records): 1,001 usable `history-shape-v2` measurements, all of them in
`logs/cline_sessions.jsonl`, and the analyzer still runs cleanly over the 4,439
records that predate the knob. Every one of those 1,001 is exact at every
candidate budget - 963 would have capped at 16,384, falling to 637 at 131,072 -
with no `unavailable`, unknown-schema or malformed shape, no orphan call or
result, and no record whose protected group alone reached a candidate budget.
That is 1 of roughly 86 session logs in the repository carrying measurements,
because the knob is still off in every tracked configuration: what an ordinary
budget does to traffic this gateway has not yet seen stays a live observation
this repository has not made, and no cap is chosen or recommended here. See
`docs/live-gateway-runbook.md`, *Simulating a budget offline from a recorded
shape*.

### ProviderStage

Builds the provider payload from `NormalizedRequest`, swaps `model` to
`backend_model`, preserves protocol fields, and calls the resolved provider.

The current local `.env` routes one live backend through `APP_MODELS_CONFIG`
(no empty-string fallback mode):

| client model | provider | base_url | backend_model | context_window | notes |
|---|---|---|---|---|---|
| qwen38-27b | openai | http://100.106.236.88:18300/v1 | qwen3.8-flash-next | 262144 | vLLM server (`owned_by: vllm`, `max_model_len: 400000` on `/v1/models`, checked 2026-10-12); gateway alias retained for client compatibility |

The endpoint answers a direct `GET /v1/models` from this machine, so a connection
failure on a live probe is the local gateway on `:8001` not running, not the
backend being down. The configured `context_window` (262144) stays below the
server's advertised `max_model_len` (400000); nothing was changed for this
review, and the router does not read the server value.

SGLang routing was configured and live-smoked on 2026-08-20. The gateway
exposed `qwen38-27b` and
`scripts/quality_harness.py --delta-context --json --model qwen38-27b
--max-tokens 8192 --session-log-path logs\implement_budget_A_4096_20260801.jsonl`
returned `ok: true`. Primer context selected
`packages/pipeline/history.cap_history` with 1843 estimated context tokens;
follow-up context selected `packages/pipeline/history._build_cap_groups` with
1844 estimated context tokens and `symbols_suppressed=1`. Both answers scored
all expected facts with no style violations.

The current controlled quality baseline is the 2026-10-24 `--compare-context` run
(roadmap item A1): commit `0371d64`, code and repository index from the detached
worktree `C:\Users\ovidi\lap-ab-a1-0371d64`, one gateway on `127.0.0.1:8011` started
from the environment `scripts/ab_launcher.py` wrote
(`APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED=false`, `REQUEST_TIMEOUT=300`, harness
`--timeout 345`, `APP_REPOSITORY_CONTEXT_MAX_TOKENS=4096` with
`SEARCH/TEST/DEBUG=2048,REFACTOR/IMPLEMENT/EXPLAIN=4096`, `APP_HISTORY_CAP_ENABLED=true`
and `APP_HISTORY_CAP_TOKENS=3000`, `chars_per_token=3.5`), against the vLLM backend
`http://100.106.236.88:18300/v1`, whose `/v1/models` serves one checkpoint,
`qwen3.8-flash-next` (`owned_by: vllm`, `max_model_len: 400000`), through the alias
`qwen38-27b`. Over the complete 11-probe / 30-fact set it scored `25/30` with repository
context versus `4/30` without it, style `11/11` ok in both arms, 33109 prompt tokens in
129.6 seconds against 2221 in 532.1 seconds - `+21` facts for `+30888` prompt tokens on
one per-request flag. Nothing errored and nothing timed out. The context arm is missing
five facts (`select_last_task_text`, `packages/context/builder.py`, and
`max_current_tool_result_tokens`, `_looks_like_cline_tool_result_message` and
`[... truncated by gateway history cap ...]` on `explain_changed_files_history_cap`),
and one no-context request spent all 8192 completion tokens on hidden reasoning and
returned an empty answer in 193.8 seconds, which is a measured model behaviour at the
documented ceiling rather than a failed request. Artifact:
`logs\quality_compare_qwen38_vllm_20261024.json`; persisted as engineering-memory session
`quality_harness_compare-20261024T173757728411-2a4297e1`. The exact commands, the checks
run before it, and the per-probe table are in `docs/live-gateway-runbook.md`, "Current
controlled baseline, 2026-10-24 (roadmap A1)".

The previous single-run baseline was completed on 2026-10-10, when this alias still
resolved to the SGLang deployment (`scripts/quality_harness.py --json --model
qwen38-27b --max-tokens 8192 --reasoning-model qwen38-27b`): clean TOTAL 20/20 expected
facts, style 8/8 ok, 25093 prompt tokens, 99.2 seconds, saved at
`logs\quality_baseline_qwen3_8_flash_next_20261010.json` and persisted as
engineering-memory session `quality_harness-20261009T214258101237-9d6f90f9`.
That was the 8-probe, 20-fact set, and so was the same-backend context comparison
that scored 20/20 with context versus 3/20 without it; context-on completed in 93.1
seconds versus 454.1 seconds without context because the no-context arm spent far more
completion tokens guessing. The gateway alias `qwen38-27b` has routed to
`qwen3.8-flash-next` via vLLM, serving the same checkpoint, since that move.

The previous `qwen3.8-27b` baseline remains historical: on 2026-08-22 it
scored 20/20 with style 8/8, 28013 prompt tokens, and 144.6 seconds, persisted
as session `quality_harness-20260821T214629502370-6d519523`.

An exploratory changed-file-ranking A/B was also run on 2026-10-10 against
`qwen3.8-flash-next`, using a temporary dirty marker in
`apps/gateway/core/config.py` and otherwise identical gateway processes. The
off arm scored 15/20 and the on arm 19/20, but the difference came from
`explain_live_path` model variance (the off arm exhausted all 8192 completion
tokens), not the changed module. `multiturn_config_systems`, the probe that
actually retrieved the dirty module, scored 2/2 in both arms with the same
4172 prompt tokens and the same primary symbol. This is not evidence that the
promotion improves quality; the feature remains off by default. Summary:
`logs\quality_changed_files_ab_qwen3_8_flash_next_20261010_summary.json`.

Previous measured backends included `qwen36` on vLLM at
`http://100.106.236.88:8000/v1` and `qwen27` on llama.cpp at
`http://100.106.236.88:8080/v1`; keep older measurements labeled with their
actual model/backend.

Historical smoke: `quality_harness.py --probe multiturn_history_cap_budget
--json --max-tokens 900 --model qwen27` scored 3/3 routed through
OpenAIProvider to the llama.cpp backend.

**qwen36 max-tokens consideration:** qwen36 is a reasoning model that spends
significant tokens on hidden reasoning before the visible answer. Measured
against the same `multiturn_history_cap_budget` probe: 0/3 at `--max-tokens 900`
(empty completion), 3/3 at `--max-tokens 2048` (completion_tokens=1010). This
is not a routing or provider bug -- 900 tokens simply isn't enough headroom for
this model. The harness default is `--max-tokens 400` (see
`scripts/quality_harness.py` DEFAULT_MAX_TOKENS), so future qwen36 measurement
runs should use `--max-tokens 2048` or higher.

## What Is Implemented And Reachable

- FastAPI gateway endpoints: `/health`, `/version`, `/v1/models`,
  `/v1/chat/completions`
- read-only `GET /debug/runtime-context` introspection endpoint: live and
  read-only, it returns settings-driven context flags, `routing_mode`,
  `models[]` (whitelisted, no `api_key`), `repository_context_intent_budget_map`,
  a persisted `quality_baseline`, and a persisted `gateway_session_summary`
- vLLM provider
- vLLM/OpenAI-compatible provider response cleanup for leading empty
  `<think></think>` blocks emitted by some llama.cpp/Qwen chat templates
- provider registry and factory
- model registry and model router
- normalized request boundary
- protocol compatibility tests
- repository index builder
- planning and intent detection
- repository-context injection
- delta context injection
- opt-in change-aware repository-context ranking (symbols the query already
  matched get one bounded `+25` bonus when their file is locally modified; the
  weight was retained at `+25` and the decision closed on 2026-10-30 by
  roadmap Phase B item 5; off by default, `apps/gateway/main.py` ->
  `RepositoryContextStage` -> `ContextBuilder` -> `RankingEngine`)
- history capping
- opt-in pre-cap history-shape summary in the session log
  (`APP_HISTORY_SHAPE_LOG_ENABLED`, default off: `apps/gateway/api/chat.py` ->
  `PipelineEngine` -> `packages.pipeline.history_shape.summarize_history_shape`
  -> `history.shape`), which counts and groups the inbound message list with the
  cap's own estimator and the cap's own atomic grouping and changes nothing a
  request does. It is a module of its own because adding symbols to
  `packages/pipeline/history` moves the `explain_changed_files_history_cap`
  changed-file measurement, which counts that module's promoted symbols
- session JSONL logging
- opt-in, off-by-default client session correlation receiver: `apps/gateway/api/chat.py`
  reads the dedicated `X-Cline-Session-ID` request header before `engine.execute()`,
  `apps/gateway/session_correlation.py` validates it, and the session log gains a
  top-level `session` object carrying the validated client-stated identifier
  (`source: "client"`) or stating that nobody stated one (`source: "absent"`, no `id`
  key). `APP_SESSION_CORRELATION_ENABLED`, default off. It is a log field only: never
  forwarded upstream, never used to route, authorize, rate-limit, select or cache,
  never hashed or minted, and never inferred from the transcript - Cline 3.0.74 does
  not yet send the header for `openai-compatible`, so live records say `absent`
- session log analyzer, including a count-only FILE ACTIVITY section that
  summarizes roadmap C1's `context.file_activity` records as per-record
  transcript snapshots without summing any counter across records
- session analyzer context-cost by-intent table for comparing REFACTOR versus
  EXPLAIN budget use from live session logs
- CI focused on the documented live gateway path instead of dormant packages
- live gateway quality harness
- live Cline/vLLM A/B measurement protocol
- quality-harness style/compliance signal for unwanted reasoning preambles and
  tool/thinking chatter (`style_violations`, `style_ok`)
- local-agent coding workflow catalog (`scripts/local_agent_coding.py`) for a
  staged Cline/qwen27B planning, Claude-extension/qwen35B implementation,
  Claude CLI review/tests, and Codex coordination branch; `style_preamble_cleanup`,
  `delta_context_live_smoke`, and `context_budget_ranking` (`REFACTOR`/`EXPLAIN`
  budget tuning, measured 2026-08-09) are all complete
- multi-turn Cline-like quality-harness probes (`QualityProbe.history`) -
  `multiturn_history_cap_budget`, `multiturn_config_systems`; prior
  user/assistant turns are sent before the scored final prompt
- qwen36 live `scripts/quality_harness.py --compare-context` run (previous
  backend) scored `20/20` with repository context versus `2/20` without
  context across the full 8-probe set, including the multi-turn probes
- delta-context quality-harness smoke probe (`scripts/quality_harness.py
  --delta-context`) that sends two sequential live requests and verifies the
  follow-up session record reports suppressed repeated symbols; the live run
  found the session-log middleware flushes after the HTTP response reaches
  the client, so the harness retries reads
  (`_read_session_log_records_with_retry`) instead of racing the write
- `docs/live-gateway-runbook.md` documents how to start the gateway, check it,
  and run the delta-context smoke from a fresh PowerShell or Bash/Git Bash
  terminal, including `.env`/session-log-path alignment
- `packages.evaluation.quality_harness_report` (`evaluate_results`,
  `evaluate_comparison`) via `scripts/evaluate_quality_harness.py` — scores
  quality-harness `--json` output (score, missing facts, prompt tokens,
  latency, context delta)
- `packages.engineering_memory.quality_harness_records`
  (`build_quality_harness_record`, `build_quality_harness_comparison_record`)
  via `scripts/evaluate_quality_harness.py --persist` — stores quality-harness
  evaluations as deterministic `EngineeringSessionRecord`s (model, gateway
  commit, config snapshot, score, token cost, notes) through the existing
  `EngineeringMemory`/`MemoryStorage` layer
- `packages.evaluation.quality_run` (`QualityRun`, `build_quality_run`,
  `build_quality_run_from_comparison`) via
  `scripts/evaluate_quality_harness.py --quality-run [--quality-run-path]` —
  a flat, storage-agnostic run summary (run_id, model, mode, totals, per-probe
  rows with context-delta fields when in `--compare-context` mode). Optional;
  does not replace `EngineeringMemory` and has no persistence of its own.
- `packages.observability.quality_history` (`summarize_quality_history`,
  `load_quality_history`) via `scripts/quality_history.py` — read-only summary
  of persisted quality-harness `EngineeringMemory` records: run counts,
  workflow aggregates, latest context score delta, prompt-token averages, and
  recent missing facts.
- `packages.engineering_memory.session_log_records`
  (`build_session_log_record`, `build_session_log_summary`) via
  `scripts/ingest_session_log.py` — ingests structured gateway session logs
  (`logs/sessions.jsonl`) into `EngineeringMemory` as `gateway_session` records;
  one full-file rewrite per new record stored (fine for periodic runs, not
  designed for high-frequency ingestion).
- `packages.observability.session_log_history` (`summarize_session_log_history`,
  `load_session_log_history`) via `scripts/session_log_history.py` — read-only
  summary of persisted session-log `EngineeringMemory` records: success rate,
  median latency, intent distribution, error breakdown, history-cap rate.
- `packages.repository.git_changes` (`capture_change_snapshot`,
  `parse_porcelain_v2`, `GitChangeStatus`, `GitFileChange`, `GitChangeSnapshot`,
  `GitUnsafeCommandError`) via `scripts/git_change_snapshot.py` — Git Change
  Snapshot v1: a script-reachable, strictly read-only Git integration that
  reports repository-root, branch, HEAD, upstream, ahead/behind, staged,
  unstaged, untracked, renamed/copied (old and new path), deleted, and
  conflicted paths plus a clean/dirty flag. Its subprocess boundary enforces an
  exact two-vector allowlist
  (`git rev-parse --show-toplevel` and `git status --porcelain=v2 -z --branch`
  with `--no-optional-locks` and `--untracked-files=all`) and raises
  `GitUnsafeCommandError` for anything else — including prefix, suffix and
  reordered variants — before a process starts. It parses NUL-delimited porcelain
  v2 only, never stages, commits, resets, checks out, cleans, fetches, or pushes,
  and orders every collection deterministically. It stays out of the request
  path itself - no endpoint and no memory persistence - but
  `packages.repository.changed_files` now feeds its snapshot into
  repository-context ranking when
  `APP_REPOSITORY_CONTEXT_CHANGED_FILES_ENABLED=true` (off by default).

## What Exists But Is Dormant

These packages are not part of the live gateway path unless explicitly wired
later:

- `packages.capabilities` — the Capability Framework v1 prototype is complete and
  covered by focused tests, but it is not reachable from the live gateway: no
  `apps/gateway` or live `packages/pipeline` module imports it, no capability is
  registered by default, and no provider execution happens through it. It
  contains nine capabilities (Explain, Debug, Refactor, Implement Feature,
  Generate Tests, Review, Architecture Review, Bug Investigation, and
  Pull Request Review — the last one being a different, non-`Capability`-ABC
  orchestration shape that only builds a `TaskRequest`). The roster, the exact
  dormant boundaries and the activation prerequisites live in
  `docs/dormant-code-backlog.md`; the design itself is in `docs/capabilities.md`
- `packages.tasks`
- `packages.workflows`
- `packages.advisors`
- `packages.autonomous`
- `packages.verification`
- `packages.patches`
- `packages.modification`
- `packages.session`
- `packages.bootstrap`
- `packages.controller`
- `packages.evaluation` — except `quality_harness_report.py`, activated for
  the quality harness; `evaluator.py`/`registry.py`/`WorkflowEvaluator` remain
  dormant, still bound to the unactivated workflow stack
- `packages.execution`
- `packages.observability` — except `quality_history.py` and
  `session_log_history.py`, both activated (quality-harness history and session-log
  history summaries respectively); the telemetry/event/tracing stack remains dormant
- `packages.architecture`
- `packages.benchmark`
- `packages.engineering_memory` — except `quality_harness_records.py` and
   `session_log_records.py`, both activated (quality-harness evaluations and
   live gateway session ingestion respectively); the controller/execution/
   verification wiring and semantic memory surface remains dormant

They may contain tests and useful designs, but they should not be treated as
runtime behavior.

Approximate dormant-package footprint. The `packages.capabilities` row was
recounted with repository commands on 2026-09-19; the other rows still reflect
the 2026-08-01 pass and are estimates, not measured inventory:

| Area | Package files | Test files | Approx. lines | Backlog posture |
|---|---:|---:|---:|---|
| `packages.evaluation` | 6 | 6 | 1.6k | `quality_harness_report.py` slice activated; `evaluator.py`/`registry.py` still dormant. |
| `packages.engineering_memory` | 5 | 5 | 2.8k | `quality_harness_records.py` and `session_log_records.py` slices activated; controller wiring still dormant. |
| `packages.observability` | 8 | 10 | 6.0k | `quality_history.py` and `session_log_history.py` slices activated; telemetry/tracing stack still dormant. |
| `packages.capabilities` | 15 | 13 | 4.5k (package only) | Capability Framework v1 prototype complete: 8 `Capability` subclasses plus the non-ABC `PullRequestReviewCapability`; overlaps current planning/context path, not reachable from the live gateway. |
| `packages.tasks` / `workflows` | 27 | 17 | 4.8k | Keep dormant until an execution loop is product-proven. |
| Controller/execution/verification stack | 29 | 28 | 7.0k | Large future stack; not on the gateway hot path. |
| Modification/patches/session/bootstrap/autonomous/advisors/architecture/benchmark | 49 | 46 | 12.5k | Inventory before wiring; use only with a concrete measured need. |

The `packages.capabilities` figures are the measured ones: 15 Python files and
4,504 lines of package code, 13 `test_*.py` modules plus a shared
`assembly_probes.py` helper and `tests/capabilities/__init__.py` (15 files,
14,765 lines of test code), and 691 focused tests passing
(`.\uv.exe run python -m pytest tests\capabilities -q`). "Approx. lines" counts
package code only for every row.

## Configuration Notes

There are two configuration systems:

| System | Prefix | Examples |
|---|---|---|
| Gateway settings | `APP_` | `APP_DEFAULT_MODEL`, `APP_MODELS_CONFIG`, `APP_HISTORY_CAP_ENABLED` |
| vLLM provider raw env | none | `VLLM_BASE_URL`, `VLLM_API_KEY`, `REQUEST_TIMEOUT`, `DEFAULT_MODEL` |

`DEFAULT_MODEL` and `APP_DEFAULT_MODEL` are different. `.env` is loaded with
`override=True`, so changing shell environment variables will not override
values already present in `.env`.

## Testing Reality

Use focused gates for live-path changes. Full-repo tests and lint still include
dormant packages with known failures and pre-existing lint debt. The local
pre-commit hook enforces the live-path gate (`scripts/precommit_test_gate.sh`);
the known full-suite failure baseline (43 on Python 3.13) is an opt-in `--full`
check - see `TESTING.md` "Pre-commit hook".

Recommended live-path checks:

```powershell
.\uv.exe run python -m pytest tests\pipeline tests\gateway tests\providers tests\planning tests\context tests\repository -q
.\uv.exe run python -m ruff check apps\gateway packages\pipeline packages\providers packages\planning packages\context packages\repository scripts
.\uv.exe run python -m mypy packages\providers packages\pipeline apps\gateway
.\uv.exe run python scripts\git_change_snapshot.py --json .
.\uv.exe run python scripts\quality_harness.py
.\uv.exe run python scripts\quality_harness.py --compare-context
.\uv.exe run python scripts\quality_harness.py --delta-context --session-log-path logs\sessions.jsonl
.\uv.exe run python scripts\quality_harness.py --json | .\uv.exe run python scripts\evaluate_quality_harness.py -
```

The mypy gate passes with the dormant `packages/pipeline/stages/workflow_stage.py`
module excluded via a pyproject override; CI's mypy step uses the same live-path
scope.

The count-only changed-file promotion counters ride the same gate:
`tests/pipeline/test_changed_file_promotion_counts.py`,
`tests/gateway/test_changed_file_session_metadata.py`,
`tests/scripts/test_analyze_sessions_promotion.py`, plus the existing
`tests/pipeline/test_repository_context_changed_files.py`,
`tests/pipeline/test_repository_context_stage.py` and
`tests/context/test_changed_file_ranking.py` - 182 tests with roadmap B4 and its
review fix in the tree, 139 when the count was first recorded. Measured on
2026-10-10 (Python 3.13.14) with this work in the tree,
`bash scripts/precommit_test_gate.sh --full` ran the whole suite at the documented
dormant baseline: `43 failed, 4645 passed, 3 skipped`, gate output
`full suite OK (43 failures, baseline 43)` - the 43 being the 26 in
`tests/autonomous`, 12 in `tests/observability`, 4 in
`tests/integration/test_engineering_flow` and 1 in `tests/modification` that
CLAUDE.md records as expected, none of them in the live path. The live-path gate
alone, `bash scripts/precommit_test_gate.sh`, ran `2043 passed` with 0 failures.
On this machine the gate is invoked through Git's bundled bash
(`& 'C:\Program Files\Git\bin\bash.exe' scripts/precommit_test_gate.sh`), because
a bare `bash` resolves to the WSL stub, which has no distribution installed.

### Dependency Reproducibility

The live-path gates install from the committed `uv.lock`. CI pins uv 0.11.28 - the uv that
generated that lock - and runs `uv sync --locked`, so a `pyproject.toml` that has drifted
from the lock fails the job instead of silently re-resolving. Until 2026-10-24 three things
kept a clean worktree from reproducing this checkout's environment: `pyproject.toml`
declared `httpx2`, a different distribution that provides no `httpx` module, while
`packages/providers/openai.py` and `packages/providers/vllm.py` import `httpx`; `uv.lock`
was gitignored, so a fresh worktree had nothing pinned to install and `uv run` re-resolved
against the live index; and the dev group omitted `pytest-asyncio`, which the async
provider tests need, so it passed only because this checkout's `.venv` happened to carry an
installed copy. All three are fixed.
`tests/gateway/test_dependency_reproducibility.py` guards them without touching the network:
`httpx` declared and `httpx2` not, the lock resolving `httpx` with no `httpx2`/`httpcore2`,
`uv.lock` absent from the ignore rules, and `packages.providers.openai`,
`packages.providers.vllm` and `apps.gateway.main` importing from the working tree. The
interpreter itself is still unpinned - there is no `.python-version` file, so a fresh
environment uses whatever Python uv discovers, against `requires-python = ">=3.12"`.

## Current Open Issues

- Repository context can dominate prompt size; history capping alone is not the
  full latency lever. Configurable repository-context budget enforcement and
  targeted retrieval promotions now exist. The current measured baseline is the
  2026-11-09 Phase G run on the vLLM `qwen3.8-flash-next` backend at `67a7f7f`:
  `26/30` expected facts with context in both of two runs versus `2/30` without
  it, 33777 prompt tokens against 2221, on the full 11-probe set. The
  2026-10-24 A1 run at `0371d64` (`25/30` versus `4/30`, style `11/11`, 33109
  against 2221) remains the record of what it measured. Historical measurements on the earlier 8-probe set - the
  2026-10-10 qwen38-27b/SGLang full baseline (the backend that alias pointed at
  before the move to vLLM) clean at `20/20` with style `8/8`, and the qwen36
  `--compare-context` run at `20/20` with context versus `2/20` without - remain
  valid for what they measured and are not comparable to it as written.
  `SEARCH`/`TEST`/`DEBUG`/`EXPLAIN` have measured budget overrides; `REFACTOR`
  was measured and reverted to the shared default after a replicated
  regression - see `docs/roadmap.md` section 3 and the runbook's "Intent Context Budgets"
  section for the measured numbers. The five facts that baseline's context arm did not
  deliver were the subject of `docs/roadmap.md` Phase F, Repository Context Quality Per
  Token, which closed 2026-11-07 as a measured negative result with no runtime change.
  Promotion order and same-file module-docstring accounting in the budget pass are
  recorded there only as possible future investigations, each needing its own milestone.
  Phase G then changed delivery itself (per-symbol spans, module import lines). It
  left `explain_changed_files_history_cap` at `0/4` live: the truncation marker
  sits 253 preview tokens deep at rank 11, past the 512-token supporting pool. G2
  found no split of that pool that reaches it. What G2 measured stands as recorded, but the
  probe is not awaiting a builder fix: it was closed on 2026-11-22 as investigated, with no
  runtime change, and the default-off `0/4` has a different cause from the opt-in `3/4` - with
  the changed-file signal off no symbol of `packages/pipeline/history` that carries any of the
  four facts is selected at all, and with it on the marker helper is rank 12 of 20 (it was rank
  11 at Phase G2), past the 512-token supporting pool. At 11 probes the run-to-run noise
  was about 1 fact in 30, so Phase H1 expanded the set to 25 probes and 66 facts
  (`53/66` with context versus `3/66` without at `4d98e13`). Two of those misses came
  from literal think tags in injected source reaching the model as control tokens;
  Phase H2 escapes them (`55/66` with context versus `3/66` without). Since `a23faa2`
  (no substring matching for query tokens under 3 characters) the current measured
  baseline was `54/66` with context, in both of two runs (74423 context-arm prompt
  tokens); the lost fact had reached the prompt only through `py` matching `copy`.
  Since `7068d16` (named-module contributions, docstring delivered once) it is
  `57/66`, in both of two runs (73999 context-arm prompt tokens).
- The model often includes reasoning/preamble despite terse system prompts; the
  quality harness now records deterministic style violations separately from
  required-fact score.
- Repository-context token estimates now use a per-model calibrated
  characters-per-token ratio (`ModelDefinition.chars_per_token`, default
  `4.0`; qwen38-27b `3.5`), live-validated 2026-09-09: measured context-cost
  overages went 5/8 at 4.0 -> 0/8 at 3.5 with no quality or style regression.
  History capping joined it on 2026-10-31 (roadmap A3), measured on the vLLM
  `qwen3.8-flash-next` deployment: one scripted Cline transcript under
  `APP_HISTORY_CAP_TOKENS=3000` is forwarded whole at `4.0` and cut from seven
  messages to four at `3.5`, identically across three repeats, with no quality
  or style regression and no new error - `docs/live-gateway-runbook.md`. True
  tokenizer integration is out of scope/deferred.
- Live session logs cannot yet be grouped by actual client session. The gateway
  receiver is in place and off by default (`APP_SESSION_CORRELATION_ENABLED`); the
  open item is the client, which does not transmit `X-Cline-Session-ID` for the
  `openai-compatible` provider in any released Cline (3.0.74, and 3.0.75 checked
  2026-11-22). Enabling the gateway knob before that change lands records
  `session.source: "absent"` on every request, and there is deliberately no
  transcript-derived fallback to substitute - the gateway-owned lineage design that
  would have supplied one was rejected for two reproducible silent-merge defects.
  A controlled request from a locally patched Cline did produce `source: "client"`
  on 2026-11-22, so the path is proven; it is not live, because no released client
  sends the header. Upstream blocker: cline/cline#15424, awaiting a maintainer.
  The production knob stays off until a released Cline sends the header.
