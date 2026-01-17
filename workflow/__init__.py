"""
Workflow module for the Adaptive Workflow Synthesizer.

Contains workflow models, normalizer, and synthesizer.
"""

from workflow.models import (
    ActionType,
    Condition,
    ConditionalBranch,
    FallbackAction,
    GeneralizedWorkflow,
    NormalizedElement,
    NormalizedStep,
    NormalizedTrace,
    SelectorConfig,
    SelectorStrategy,
    StepConfidence,
    WorkflowStep,
    WorkflowVariable,
)
from workflow.normalizer import (
    load_and_normalize_traces,
    load_trace_from_file,
    normalize_step,
    normalize_trace,
    get_trace_statistics,
)
from workflow.synthesizer import (
    WorkflowSynthesizer,
    synthesize_workflow,
    save_workflow,
    load_workflow,
)

__all__ = [
    # Models
    "ActionType",
    "Condition",
    "ConditionalBranch",
    "FallbackAction",
    "GeneralizedWorkflow",
    "NormalizedElement",
    "NormalizedStep",
    "NormalizedTrace",
    "SelectorConfig",
    "SelectorStrategy",
    "StepConfidence",
    "WorkflowStep",
    "WorkflowVariable",
    # Normalizer
    "load_and_normalize_traces",
    "load_trace_from_file",
    "normalize_step",
    "normalize_trace",
    "get_trace_statistics",
    # Synthesizer
    "WorkflowSynthesizer",
    "synthesize_workflow",
    "save_workflow",
    "load_workflow",
]
