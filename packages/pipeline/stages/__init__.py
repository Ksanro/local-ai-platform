"""Pipeline stages.

Contains concrete stage implementations.

Live gateway stages registered by ``apps.gateway.main``:

- ``ModelResolutionStage`` - resolves model and provider before context
  assembly, because ``context_window`` is needed for token budgeting.
- ``PlanningStage`` - runs context planning and intent detection.
- ``RepositoryContextStage`` - assembles repository context before provider
  execution.
- ``ProviderStage`` - resolves a provider and calls its ``chat()`` method.

Live gateway execution order:

    Request
      -> ModelResolutionStage
      -> PlanningStage
      -> RepositoryContextStage
      -> ProviderStage

The dormant workflow/execution/verification/evaluation stages were removed in
the dormant-code retirement (see ``docs/RETIRED_CODE.md``).
"""

from __future__ import annotations

from importlib import import_module

from packages.pipeline.stages.planning_stage import PlanningStage
from packages.pipeline.stages.repository_context import RepositoryContextStage
from packages.pipeline.stages.stages import ProviderStage

_LAZY_STAGE_EXPORTS = {
    "ModelResolutionStage": (
        "packages.pipeline.stages.model_resolution",
        "ModelResolutionStage",
    ),
}


# Lazy import stages that have circular dependencies. Live gateway startup
# imports the other active stages eagerly above.
def __getattr__(name: str) -> object:
    """Lazy-load stage exports that are not eagerly imported."""
    export = _LAZY_STAGE_EXPORTS.get(name)
    if export is not None:
        module_name, attribute = export
        return getattr(import_module(module_name), attribute)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


__all__ = [
    # Live gateway stages
    "ModelResolutionStage",
    "PlanningStage",
    "ProviderStage",
    "RepositoryContextStage",
]
