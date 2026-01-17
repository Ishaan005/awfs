"""
Agent generation and management module.

This module provides:
- Runtime support for adaptive agents (retry, fallback, error logging)
- Workflow-to-agent compiler for code generation
- Agent runner for execution and validation
- Failure analyzer for automatic improvement
"""

from agents.runtime import (
    ConditionEvaluator,
    ElementFinder,
    ErrorLogger,
    ExecutionContext,
    RetryConfig,
    Selector,
    SelectorType,
    StepResult,
    StepStatus,
    WorkflowExecutor,
    retry_with_backoff,
)

from agents.compiler import (
    WorkflowToAgentCompiler,
    compile_workflow,
    compile_all_workflows,
)

from agents.runner import (
    AgentRunner,
    ExecutionResult,
    run_agent,
    load_execution_results,
)

from agents.analyzer import (
    FailureAnalyzer,
    FailureAnalysis,
    analyze_and_fix,
    load_analysis_history,
)

from agents.learning_loop import (
    LearningLoop,
    LoopResult,
    LoopIteration,
    run_learning_loop,
    print_loop_summary,
)

__all__ = [
    # Runtime
    "ConditionEvaluator",
    "ElementFinder",
    "ErrorLogger",
    "ExecutionContext",
    "RetryConfig",
    "Selector",
    "SelectorType",
    "StepResult",
    "StepStatus",
    "WorkflowExecutor",
    "retry_with_backoff",
    # Compiler
    "WorkflowToAgentCompiler",
    "compile_workflow",
    "compile_all_workflows",
    # Runner
    "AgentRunner",
    "ExecutionResult",
    "run_agent",
    "load_execution_results",
    # Analyzer
    "FailureAnalyzer",
    "FailureAnalysis",
    "analyze_and_fix",
    "load_analysis_history",
    # Learning Loop
    "LearningLoop",
    "LoopResult",
    "LoopIteration",
    "run_learning_loop",
    "print_loop_summary",
]
