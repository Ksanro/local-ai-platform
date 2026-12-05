# QWEN.md

Context for Qwen Code in this repository. The rules live in the files imported
below; this file only points at them so there is one source of truth.

## Project rules and runtime truth

@CLAUDE.md

## Agent operating rules (shared with Cline)

@.clinerules

## Test gate procedure

@.cline/skills/test-gate/SKILL.md

## Qwen Code specifics

- Never read, print, search or edit `.env` in the repository root. It holds the
  gateway's credentials and configuration. `.qwen/.env` is a local placeholder
  for this client only; do not read or change it either.
- You reach the model through the local gateway on port 8001. Do not stop,
  restart or reconfigure that gateway unless the task explicitly says so, and
  never touch anything on port 30000.
- Where the imported rules name Cline-specific behaviour (its context display,
  its tool transport), apply the same intent to your own tools and context.
