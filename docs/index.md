# Documentation Index

This index separates runtime documentation from older design and scaffold
documents. When files disagree, prefer the runtime docs below.

## Authoritative Runtime Docs

- [README](../README.md) - human quick start and project overview
- [CLAUDE](../CLAUDE.md) - operating rules for agents and contributors
- [TESTING](../TESTING.md) - live measurement and test protocol
- [Current Status](STATUS.md) - current live gateway snapshot
- [Roadmap](roadmap.md) - current goals and deferred work
- [Retired Code](RETIRED_CODE.md) - the July 2026 agent framework, removed 2026-12-06, and how to see it
- [Execution Flow](execution-flow.mmd) - live gateway pipeline diagram

## Live Gateway Internals

These docs describe components that are in or directly support the live path.
Some may still contain older wording, but the components are reachable.

- [Context Builder](context-builder.md)
- [Context Package](context-package.md)
- [Context Planning](context-planning.md)
- [Planner Rules](planner-rules.md)
- [Scoring Rules](scoring-rules.md)
- [Serialization](serialization.md)
- [Symbol Graph](symbol-graph.md)
- [Relationship Ranking](relationship-ranking.md)
- [Relationship Extraction](relationship-extraction.md)

## Dormant Or Future Architecture Docs

These documents describe design ideas that are not wired into the live gateway
path. They are useful background, not runtime truth. The docs for the July 2026
agent framework were removed with its code (see [Retired Code](RETIRED_CODE.md)).

- [Architecture](architecture.md)
- [Planning v2](planning-v2.md)
- [Ranking v2](ranking-v2.md)

## Archive Policy

Dormant docs do not need to be deleted. Before reviving one, first answer:

- Is the corresponding code reachable from `apps/gateway/main.py`?
- Is behavior visible in session logs or API responses?
- Is there a focused test for the live path?
- Does `docs/STATUS.md` list it as live?

If not, keep it marked dormant or move it under `docs/archive/`.
