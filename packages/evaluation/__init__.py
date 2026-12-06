"""Quality-harness evaluation.

Scores quality-harness probe results and comparisons
(``quality_harness_report``) and builds run records from them (``quality_run``).
Used by ``scripts/evaluate_quality_harness.py`` and
``packages.engineering_memory.quality_harness_records``.

The July 2026 workflow-evaluation framework that used to live here was removed
in the dormant-code retirement (see ``docs/RETIRED_CODE.md``).
"""

from __future__ import annotations

from packages.evaluation.quality_harness_report import (
    ComparisonReport,
    ContextDelta,
    ProbeEvaluation,
    QualityHarnessReport,
    evaluate_comparison,
    evaluate_results,
)
from packages.evaluation.quality_run import (
    ProbeRun,
    QualityRun,
    build_quality_run,
    build_quality_run_from_comparison,
)

__all__ = [
    "ComparisonReport",
    "ContextDelta",
    "ProbeEvaluation",
    "ProbeRun",
    "QualityHarnessReport",
    "QualityRun",
    "build_quality_run",
    "build_quality_run_from_comparison",
    "evaluate_comparison",
    "evaluate_results",
]
