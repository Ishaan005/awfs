"""
Traces module for the Adaptive Workflow Synthesizer.

Contains browser interaction traces and recording functionality.
"""

from traces.models import (
    ElementContext,
    PageContext,
    TraceStep,
    WorkflowTrace,
)
from traces.recorder import (
    TraceRecorder,
    InteractiveRecorder,
    load_trace,
    list_traces,
)

__all__ = [
    "ElementContext",
    "PageContext", 
    "TraceStep",
    "WorkflowTrace",
    "TraceRecorder",
    "InteractiveRecorder",
    "load_trace",
    "list_traces",
]
