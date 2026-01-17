"""
Workflow Synthesizer for the Adaptive Workflow Synthesizer.

Uses LLM to analyze multiple normalized traces and synthesize
a generalized workflow that captures common patterns, optional steps,
and conditional branches.
"""

import json
import uuid
from datetime import datetime
from typing import Any, Optional

from config import config
from workflow.models import (
    ActionType,
    Condition,
    ConditionalBranch,
    FallbackAction,
    GeneralizedWorkflow,
    NormalizedStep,
    NormalizedTrace,
    SelectorConfig,
    SelectorStrategy,
    StepConfidence,
    WorkflowStep,
    WorkflowVariable,
)
from workflow.normalizer import get_trace_statistics, load_and_normalize_traces


# =============================================================================
# Prompts for LLM
# =============================================================================

SYNTHESIS_SYSTEM_PROMPT = """You are an expert workflow analyst. Your task is to analyze multiple 
recorded browser interaction traces and synthesize them into a single, generalized workflow.

You must identify:
1. **Shared steps** - Steps that appear in all or most traces
2. **Optional steps** - Steps that only appear in some traces
3. **Conditional branches** - Alternative paths based on page state or conditions
4. **Robust selectors** - Prefer semantic selectors (aria-label, role, text content) over brittle CSS selectors
5. **Variables** - Values that change between runs (e.g., email, password, search query)

Output your analysis as valid JSON matching the provided schema."""


SYNTHESIS_USER_PROMPT = """Analyze the following {trace_count} recorded workflow traces for the task "{task_name}":

{traces_json}

## Trace Statistics:
{statistics}

## Your Task:
Synthesize these traces into a single GeneralizedWorkflow that:

1. Captures the common workflow pattern
2. Identifies which steps are required vs optional
3. Specifies robust element selectors (prefer semantic over CSS)
4. Defines any variables that should be parameterized
5. Includes fallback actions for error handling

## Output Schema:
Return a JSON object with this structure:
{{
  "workflow_id": "unique-id",
  "name": "Human-readable workflow name",
  "description": "What this workflow accomplishes",
  "start_url": "Starting URL or null",
  "variables": [
    {{
      "name": "variable_name",
      "description": "What this variable is for",
      "variable_type": "string|number|boolean",
      "required": true|false,
      "default_value": null,
      "example_value": "example"
    }}
  ],
  "steps": [
    {{
      "step_id": "step-1",
      "step_number": 1,
      "action_type": "click|input|navigate|scroll|select|hover|wait",
      "semantic_intent": "What this step accomplishes",
      "description": "Human-readable description",
      "selector_strategy": {{
        "primary_strategy": "semantic|css|xpath|text_content|aria_label|role",
        "fallback_strategies": ["css", "xpath"],
        "semantic_name": "accessible name if available",
        "css_selector": "CSS selector as fallback",
        "text_match": "text to match if applicable",
        "aria_label": "aria-label if available"
      }},
      "input_value": "static value or null",
      "input_variable": "variable name for dynamic input or null",
      "is_optional": false,
      "optional_condition": null,
      "fallback_actions": [],
      "confidence": "high|medium|low|inferred",
      "source_traces": ["trace1", "trace2"],
      "variations": ["noted variations across traces"]
    }}
  ],
  "conditional_branches": [
    {{
      "branch_id": "branch-1",
      "condition": {{
        "condition_type": "element_exists|element_visible|url_matches|text_contains|variable_is_set",
        "target": "selector or URL pattern",
        "value": "value to match"
      }},
      "steps": [],
      "description": "When this branch is taken"
    }}
  ],
  "synthesis_confidence": 0.0-1.0,
  "source_traces": ["list of trace identifiers used"]
}}

Return ONLY the JSON object, no additional text."""


# =============================================================================
# Workflow Synthesizer Class
# =============================================================================

class WorkflowSynthesizer:
    """
    Synthesizes generalized workflows from multiple traces using LLM.
    
    Takes normalized traces, sends them to an LLM, and produces
    a GeneralizedWorkflow that captures common patterns.
    """
    
    def __init__(
        self,
        llm_model: Optional[str] = None,
        api_key: Optional[str] = None,
    ):
        """
        Initialize the synthesizer.
        
        Args:
            llm_model: LLM model to use (defaults to config)
            api_key: API key for LLM (defaults to config)
        """
        self.llm_model = llm_model or config.llm_model
        self.api_key = api_key or config.llm_api_key
        
        # Initialize LLM client (we'll use browser-use's LLM integration)
        self._llm = None
        self._llm_type = None  # Track which LLM type is in use
    
    async def _get_llm(self):
        """Get or create LLM instance."""
        if self._llm is None:
            # Import here to avoid circular imports
            try:
                from browser_use import ChatOpenAI, ChatGoogle, ChatBrowserUse
                
                # For synthesis tasks, we can use any LLM:
                # - ChatBrowserUse: uses browser-use API (fast, optimized for browser tasks)
                # - ChatGoogle: uses Gemini (fast, affordable)
                # - ChatOpenAI: uses OpenAI GPT models
                
                import os
                google_api_key = os.getenv("GOOGLE_API_KEY")
                
                if google_api_key:
                    # Prefer Gemini if available (fast and affordable)
                    self._llm = ChatGoogle(model="gemini-flash-latest")
                    self._llm_type = "google"
                elif config.browser_use_api_key:
                    # Use ChatBrowserUse as fallback
                    self._llm = ChatBrowserUse()
                    self._llm_type = "browser_use"
                elif self.api_key:
                    self._llm = ChatOpenAI(
                        model=self.llm_model,
                        api_key=self.api_key,
                    )
                    self._llm_type = "openai"
                else:
                    raise ValueError(
                        "No LLM API key configured. "
                        "Set GOOGLE_API_KEY, BROWSER_USE_API_KEY, or OPENAI_API_KEY in .env"
                    )
            except ImportError:
                raise ImportError(
                    "browser-use is required for LLM synthesis. "
                    "Install with: pip install browser-use"
                )
        
        return self._llm
    
    def _traces_to_json(self, traces: list[NormalizedTrace]) -> str:
        """Convert normalized traces to JSON for the prompt."""
        traces_data = []
        
        for trace in traces:
            trace_dict = {
                "task_name": trace.task_name,
                "run_number": trace.run_number,
                "total_steps": trace.total_steps,
                "steps": [
                    {
                        "step_number": step.step_number,
                        "action_type": step.action_type.value,
                        "semantic_goal": step.semantic_goal,
                        "element_description": step.element_description,
                        "input_value": step.input_value,
                        "target_url": step.target_url,
                        "page_url": step.page_url,
                        "element": step.element.model_dump() if step.element else None,
                    }
                    for step in trace.steps
                ],
            }
            traces_data.append(trace_dict)
        
        return json.dumps(traces_data, indent=2)
    
    def _parse_llm_response(self, response: str, source_traces: list[str]) -> GeneralizedWorkflow:
        """
        Parse LLM response into GeneralizedWorkflow.
        
        Args:
            response: Raw LLM response text
            source_traces: List of source trace identifiers
            
        Returns:
            GeneralizedWorkflow instance
        """
        # Clean up response - extract JSON if wrapped in markdown
        response = response.strip()
        if response.startswith("```json"):
            response = response[7:]
        if response.startswith("```"):
            response = response[3:]
        if response.endswith("```"):
            response = response[:-3]
        response = response.strip()
        
        # Parse JSON
        try:
            data = json.loads(response)
        except json.JSONDecodeError as e:
            raise ValueError(f"Failed to parse LLM response as JSON: {e}")
        
        # Build workflow from parsed data
        return self._build_workflow_from_dict(data, source_traces)
    
    def _build_workflow_from_dict(
        self, 
        data: dict[str, Any],
        source_traces: list[str],
    ) -> GeneralizedWorkflow:
        """Build GeneralizedWorkflow from parsed dictionary."""
        
        # Helper to safely convert to SelectorStrategy
        def safe_selector_strategy(value: str) -> SelectorStrategy:
            """Convert string to SelectorStrategy, defaulting to SEMANTIC for invalid values."""
            try:
                return SelectorStrategy(value)
            except ValueError:
                # Map common invalid values to valid strategies
                mappings = {
                    "url": SelectorStrategy.SEMANTIC,
                    "id": SelectorStrategy.CSS,
                    "name": SelectorStrategy.SEMANTIC,
                    "class": SelectorStrategy.CSS,
                    "tag": SelectorStrategy.CSS,
                }
                return mappings.get(value.lower(), SelectorStrategy.SEMANTIC)
        
        # Helper to safely convert to ActionType
        def safe_action_type(value: str) -> ActionType:
            """Convert string to ActionType, defaulting to CLICK for invalid values."""
            try:
                return ActionType(value)
            except ValueError:
                # Map common invalid values to valid action types
                mappings = {
                    "input": ActionType.INPUT,
                    "type": ActionType.INPUT,
                    "fill": ActionType.INPUT,
                    "submit": ActionType.CLICK,
                    "press": ActionType.CLICK,
                    "tap": ActionType.CLICK,
                    "go_to": ActionType.NAVIGATE,
                    "goto": ActionType.NAVIGATE,
                    "visit": ActionType.NAVIGATE,
                    "open": ActionType.NAVIGATE,
                    "wait_for": ActionType.WAIT,
                    "delay": ActionType.WAIT,
                    "extract": ActionType.EXTRACT,
                    "get": ActionType.EXTRACT,
                }
                return mappings.get(value.lower(), ActionType.CLICK)
        
        # Parse variables
        variables = []
        for var_data in data.get("variables", []):
            variables.append(WorkflowVariable(
                name=var_data["name"],
                description=var_data.get("description", ""),
                variable_type=var_data.get("variable_type", "string"),
                required=var_data.get("required", True),
                default_value=var_data.get("default_value"),
                example_value=var_data.get("example_value"),
            ))
        
        # Parse steps
        steps = []
        for step_data in data.get("steps", []):
            # Parse selector strategy (handle null/None case)
            selector_data = step_data.get("selector_strategy") or {}
            selector = SelectorConfig(
                primary_strategy=safe_selector_strategy(
                    selector_data.get("primary_strategy", "semantic") if selector_data else "semantic"
                ),
                fallback_strategies=[
                    safe_selector_strategy(s) for s in (selector_data.get("fallback_strategies") or [])
                ],
                semantic_name=selector_data.get("semantic_name") if selector_data else None,
                css_selector=selector_data.get("css_selector") if selector_data else None,
                xpath=selector_data.get("xpath") if selector_data else None,
                text_match=selector_data.get("text_match") if selector_data else None,
                aria_label=selector_data.get("aria_label") if selector_data else None,
                role=selector_data.get("role") if selector_data else None,
            )
            
            # Parse optional condition (with validation)
            optional_condition = None
            cond_data = step_data.get("optional_condition")
            if cond_data and isinstance(cond_data, dict) and "condition_type" in cond_data:
                # Validate condition_type - map unknown types to 'custom'
                valid_condition_types = {"element_exists", "element_visible", "url_matches", 
                                        "text_contains", "variable_is_set", "custom"}
                condition_type = cond_data["condition_type"]
                if condition_type not in valid_condition_types:
                    logger.warning(f"Unknown condition_type '{condition_type}', mapping to 'custom'")
                    condition_type = "custom"
                
                optional_condition = Condition(
                    condition_type=condition_type,
                    target=cond_data.get("target", ""),
                    value=cond_data.get("value"),
                    negate=cond_data.get("negate", False),
                )
            
            # Parse fallback actions (with validation)
            fallback_actions = []
            for fb_data in step_data.get("fallback_actions", []):
                if isinstance(fb_data, dict) and "action_type" in fb_data:
                    try:
                        fallback_actions.append(FallbackAction(
                            action_type=ActionType(fb_data["action_type"]),
                            description=fb_data.get("description", "Fallback action"),
                        ))
                    except ValueError:
                        pass  # Skip invalid action types
            
            # Map confidence
            confidence_map = {
                "high": StepConfidence.HIGH,
                "medium": StepConfidence.MEDIUM,
                "low": StepConfidence.LOW,
                "inferred": StepConfidence.INFERRED,
            }
            confidence = confidence_map.get(
                step_data.get("confidence", "high").lower(),
                StepConfidence.HIGH
            )
            
            # Get action type (required field, use safe helper)
            action_type_str = step_data.get("action_type", "click")
            
            steps.append(WorkflowStep(
                step_id=step_data.get("step_id", f"step-{len(steps)+1}"),
                step_number=step_data.get("step_number", len(steps) + 1),
                action_type=safe_action_type(action_type_str),
                semantic_intent=step_data.get("semantic_intent", ""),
                description=step_data.get("description", ""),
                selector_strategy=selector,
                input_value=step_data.get("input_value"),
                input_variable=step_data.get("input_variable"),
                is_optional=step_data.get("is_optional", False),
                optional_condition=optional_condition,
                fallback_actions=fallback_actions,
                confidence=confidence,
                source_traces=step_data.get("source_traces", source_traces),
                variations=step_data.get("variations", []),
            ))
        
        # Parse conditional branches (with validation)
        branches = []
        for branch_data in data.get("conditional_branches", []):
            if not isinstance(branch_data, dict):
                continue
            
            cond_data = branch_data.get("condition")
            if not isinstance(cond_data, dict) or "condition_type" not in cond_data:
                continue
                
            condition = Condition(
                condition_type=cond_data["condition_type"],
                target=cond_data.get("target", ""),
                value=cond_data.get("value"),
            )
            
            # Recursively parse branch steps (simplified)
            branch_steps = []
            for bs_data in branch_data.get("steps", []):
                if not isinstance(bs_data, dict):
                    continue
                branch_steps.append(WorkflowStep(
                    step_id=bs_data.get("step_id", f"branch-step-{len(branch_steps)+1}"),
                    step_number=bs_data.get("step_number", len(branch_steps) + 1),
                    action_type=safe_action_type(bs_data.get("action_type", "click")),
                    semantic_intent=bs_data.get("semantic_intent", ""),
                    description=bs_data.get("description", ""),
                    selector_strategy=SelectorConfig(),
                ))
            
            branches.append(ConditionalBranch(
                branch_id=branch_data.get("branch_id", f"branch-{len(branches)+1}"),
                condition=condition,
                steps=branch_steps,
                description=branch_data.get("description", ""),
            ))
        
        return GeneralizedWorkflow(
            workflow_id=data.get("workflow_id", str(uuid.uuid4())),
            name=data.get("name", "Synthesized Workflow"),
            description=data.get("description", ""),
            start_url=data.get("start_url"),
            variables=variables,
            steps=steps,
            conditional_branches=branches,
            source_traces=data.get("source_traces", source_traces),
            synthesis_confidence=data.get("synthesis_confidence", 0.8),
            llm_model=self.llm_model,
        )
    
    async def synthesize(
        self,
        traces: list[NormalizedTrace],
        task_name: Optional[str] = None,
    ) -> GeneralizedWorkflow:
        """
        Synthesize a generalized workflow from multiple traces.
        
        Args:
            traces: List of normalized traces to analyze
            task_name: Name for the synthesized workflow
            
        Returns:
            GeneralizedWorkflow instance
        """
        if not traces:
            raise ValueError("No traces provided for synthesis")
        
        # Determine task name
        if not task_name:
            task_name = traces[0].task_name
        
        # Get statistics
        statistics = get_trace_statistics(traces)
        
        # Convert traces to JSON
        traces_json = self._traces_to_json(traces)
        
        # Build the prompt
        user_prompt = SYNTHESIS_USER_PROMPT.format(
            trace_count=len(traces),
            task_name=task_name,
            traces_json=traces_json,
            statistics=json.dumps(statistics, indent=2),
        )
        
        # Get LLM response
        llm = await self._get_llm()
        
        # Call LLM using browser-use message format
        from browser_use.llm.messages import SystemMessage, UserMessage
        
        messages = [
            SystemMessage(content=SYNTHESIS_SYSTEM_PROMPT),
            UserMessage(content=user_prompt),
        ]
        
        # Invoke LLM
        response = await llm.ainvoke(messages)
        
        # Extract content from response - different LLMs return different formats
        # ChatBrowserUse: response.completion
        # ChatGoogle/ChatOpenAI: response.content
        if hasattr(response, 'completion') and response.completion:
            response_text = response.completion
        elif hasattr(response, 'content') and response.content:
            response_text = response.content
        else:
            response_text = str(response)
        
        # Parse response
        source_traces = [f"{t.task_name}_run{t.run_number}" for t in traces]
        workflow = self._parse_llm_response(response_text, source_traces)
        
        return workflow
    
    async def synthesize_from_files(
        self,
        traces_dir: str = "./traces",
        task_name: Optional[str] = None,
    ) -> GeneralizedWorkflow:
        """
        Load traces from files and synthesize a workflow.
        
        Args:
            traces_dir: Directory containing trace JSON files
            task_name: Filter by task name (optional)
            
        Returns:
            GeneralizedWorkflow instance
        """
        # Load and normalize traces
        traces = load_and_normalize_traces(
            traces_dir=traces_dir,
            task_name=task_name,
        )
        
        if not traces:
            raise ValueError(f"No traces found in {traces_dir}")
        
        return await self.synthesize(traces, task_name=task_name)
    
    def synthesize_heuristic(
        self,
        traces: list[NormalizedTrace],
        task_name: Optional[str] = None,
    ) -> GeneralizedWorkflow:
        """
        Synthesize a workflow using heuristics (no LLM required).
        
        This is a simpler fallback when LLM is not available.
        It identifies common steps across traces.
        
        Args:
            traces: List of normalized traces
            task_name: Name for the workflow
            
        Returns:
            GeneralizedWorkflow instance
        """
        if not traces:
            raise ValueError("No traces provided for synthesis")
        
        if not task_name:
            task_name = traces[0].task_name
        
        # Find common patterns by semantic goal
        step_occurrences: dict[str, list[NormalizedStep]] = {}
        
        for trace in traces:
            for step in trace.steps:
                key = f"{step.action_type.value}:{step.semantic_goal}"
                if key not in step_occurrences:
                    step_occurrences[key] = []
                step_occurrences[key].append(step)
        
        # Build workflow steps
        workflow_steps = []
        step_num = 0
        
        for key, occurrences in step_occurrences.items():
            step_num += 1
            sample = occurrences[0]  # Use first occurrence as template
            
            # Determine confidence based on occurrence frequency
            occurrence_rate = len(occurrences) / len(traces)
            if occurrence_rate >= 0.9:
                confidence = StepConfidence.HIGH
            elif occurrence_rate >= 0.5:
                confidence = StepConfidence.MEDIUM
            else:
                confidence = StepConfidence.LOW
            
            # Build selector from element info
            selector = SelectorConfig(
                primary_strategy=SelectorStrategy.SEMANTIC,
                semantic_name=sample.element.aria_label if sample.element else None,
                text_match=sample.element.text_content if sample.element else None,
                css_selector=sample.element.css_selector if sample.element else None,
            )
            
            workflow_steps.append(WorkflowStep(
                step_id=f"step-{step_num}",
                step_number=step_num,
                action_type=sample.action_type,
                semantic_intent=sample.semantic_goal,
                description=sample.element_description,
                selector_strategy=selector,
                input_value=sample.input_value,
                is_optional=occurrence_rate < 0.9,
                confidence=confidence,
                source_traces=[f"{t.task_name}_run{t.run_number}" for t in traces],
            ))
        
        return GeneralizedWorkflow(
            workflow_id=str(uuid.uuid4()),
            name=f"{task_name.replace('_', ' ').title()} Workflow",
            description=f"Workflow synthesized from {len(traces)} traces",
            steps=workflow_steps,
            source_traces=[f"{t.task_name}_run{t.run_number}" for t in traces],
            synthesis_confidence=0.7,  # Lower confidence for heuristic
        )


# =============================================================================
# Helper Functions
# =============================================================================

async def synthesize_workflow(
    traces_dir: str = "./traces",
    task_name: Optional[str] = None,
    use_llm: bool = True,
) -> GeneralizedWorkflow:
    """
    High-level function to synthesize a workflow from traces.
    
    Args:
        traces_dir: Directory containing trace files
        task_name: Filter by task name (optional)
        use_llm: Whether to use LLM for synthesis
        
    Returns:
        GeneralizedWorkflow instance
    """
    synthesizer = WorkflowSynthesizer()
    
    if use_llm:
        return await synthesizer.synthesize_from_files(
            traces_dir=traces_dir,
            task_name=task_name,
        )
    else:
        traces = load_and_normalize_traces(
            traces_dir=traces_dir,
            task_name=task_name,
        )
        return synthesizer.synthesize_heuristic(traces, task_name=task_name)


def save_workflow(workflow: GeneralizedWorkflow, output_path: str) -> None:
    """
    Save a workflow to a JSON file.
    
    Args:
        workflow: The workflow to save
        output_path: Path to save the workflow
    """
    with open(output_path, "w") as f:
        f.write(workflow.model_dump_json(indent=2))
    print(f"✅ Workflow saved to: {output_path}")


def load_workflow(file_path: str) -> GeneralizedWorkflow:
    """
    Load a workflow from a JSON file.
    
    Args:
        file_path: Path to the workflow JSON file
        
    Returns:
        GeneralizedWorkflow instance
    """
    with open(file_path, "r") as f:
        data = json.load(f)
    return GeneralizedWorkflow.model_validate(data)
