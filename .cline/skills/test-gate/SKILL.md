---
name: test-gate
description: Run the repository test gate (live-path or full-suite baseline) and report the result. Use before committing, after code changes, or when asked to run tests, the gate, or the baseline.
---

# Test gate

Two modes, both driven by `scripts/precommit_test_gate.sh`.

| Mode | When | Pass condition |
|---|---|---|
| Live-path (default) | After any change to `apps/` or live `packages/`; what the pre-commit hook runs | pytest exit 0 |
| Full (`--full`) | When asked for the baseline, or before/after a broad change | Failure count <= 43 (Python 3.13) |

## Commands (PowerShell)

Run from the repo root. Always use Git's bash by full path: a bare `bash`
is the WSL stub on this machine and has no distro installed.

Live-path gate:

```powershell
& 'C:\Program Files\Git\bin\bash.exe' scripts/precommit_test_gate.sh 2>&1 | Select-Object -Last 15
```

Full-suite baseline:

```powershell
& 'C:\Program Files\Git\bin\bash.exe' scripts/precommit_test_gate.sh --full 2>&1 | Select-Object -Last 15
```

The live-path gate takes about 2 minutes (3062 tests); the full suite takes
longer. Wait for the command to finish rather than polling or rerunning it.

Keep the `Select-Object -Last 15`: the full suite prints thousands of lines.
The last lines contain the pytest summary and the gate verdict
(`live gate OK`, `live gate FAILED`, or the full-suite count against the baseline).

To inspect a single failing test, rerun only that test:

```powershell
uv run python -m pytest -q <path>::<test_name> 2>&1 | Select-Object -Last 40
```

Use `python -m pytest`, never bare `pytest` (blocked by Windows Application Control).

## Interpreting the result

- The full suite's 43 failures are expected. They are in dormant packages
  (`autonomous` 26, `observability` 12, `integration/test_engineering_flow` 4,
  `modification/test_engine.py` 1). They are not caused by your change.
- A change is clean only if the live-path gate passes and the full-suite
  count does not increase. Report before and after counts when you ran both.
- If the live-path gate fails, report the failing test names and the
  assertion lines. Do not fix tests you were not asked to touch.

## Rules

- Never weaken, delete, `skip` or `xfail` a test to make the gate pass.
  If a test looks wrong, stop and say so.
- Never commit with `--no-verify` to bypass the hook.
- Paste the real summary lines in your report. Do not report a pass you did not see.
- If the gate command itself fails to start twice (path error, uv not found),
  stop and report the exact command, exit code and output.
