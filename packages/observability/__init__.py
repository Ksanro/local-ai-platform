"""Read-only summaries of recorded gateway activity.

``quality_history`` summarizes persisted quality-harness runs and
``session_log_history`` summarizes gateway session logs. Both are read by
``GET /debug/runtime-context`` and by ``scripts/quality_history.py`` and
``scripts/session_log_history.py``.

The July 2026 telemetry/tracing framework that used to live here was removed
in the dormant-code retirement (see ``docs/RETIRED_CODE.md``).
"""

from __future__ import annotations

from packages.observability.quality_history import (
    QualityHistorySummary,
    RecentMissingFacts,
    WorkflowQualitySummary,
    load_quality_history,
    summarize_quality_history,
)

__all__ = [
    "QualityHistorySummary",
    "RecentMissingFacts",
    "WorkflowQualitySummary",
    "load_quality_history",
    "summarize_quality_history",
]
