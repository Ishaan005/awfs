"""
Trace Normalizer for the Adaptive Workflow Synthesizer.

Loads multiple trace JSON files and normalizes them into a common schema
for pattern extraction and workflow synthesis.
"""

import json
import os
import re
from pathlib import Path
from typing import Optional

from traces.models import TraceStep, WorkflowTrace
from workflow.models import (
    ActionType,
    NormalizedElement,
    NormalizedStep,
    NormalizedTrace,
)


# =============================================================================
# Semantic Goal Inference
# =============================================================================

# Mapping of patterns to semantic goals
SEMANTIC_PATTERNS = {
    # Form inputs
    r"email|e-mail": "enter_email",
    r"password|passwd": "enter_password",
    r"username|user.?name|login": "enter_username",
    r"first.?name|fname": "enter_first_name",
    r"last.?name|lname|surname": "enter_last_name",
    r"full.?name|name": "enter_name",
    r"phone|mobile|tel": "enter_phone",
    r"address|street": "enter_address",
    r"city": "enter_city",
    r"state|province": "enter_state",
    r"zip|postal": "enter_zip_code",
    r"country": "select_country",
    r"company|organization": "enter_company",
    r"job.?title|position": "enter_job_title",
    r"resume|cv": "upload_resume",
    r"cover.?letter": "upload_cover_letter",
    r"message|comment|note": "enter_message",
    r"search": "enter_search_query",
    
    # Buttons and actions
    r"submit|send|apply": "submit_form",
    r"login|sign.?in": "click_login",
    r"logout|sign.?out": "click_logout",
    r"register|sign.?up|create.?account": "click_register",
    r"next|continue|proceed": "click_next",
    r"back|previous": "click_back",
    r"cancel|close": "click_cancel",
    r"save|update": "click_save",
    r"delete|remove": "click_delete",
    r"edit|modify": "click_edit",
    r"add|create|new": "click_add",
    r"upload": "click_upload",
    r"download": "click_download",
    r"accept|agree": "accept_terms",
    r"confirm|ok|yes": "click_confirm",
    r"deny|reject|no": "click_deny",
    
    # Navigation
    r"menu|nav": "open_menu",
    r"home": "go_home",
    r"profile|account": "go_to_profile",
    r"settings|preferences": "go_to_settings",
    r"help|support": "go_to_help",
    r"cart|basket": "go_to_cart",
    r"checkout": "go_to_checkout",
}


def infer_semantic_goal(
    action_type: str,
    element_context: Optional[dict] = None,
    action_data: Optional[dict] = None,
    input_value: Optional[str] = None,
    page_url: Optional[str] = None,
) -> str:
    """
    Infer a semantic goal from action and element context.
    
    Uses heuristics to determine the high-level intent of an action,
    such as "enter_email", "submit_form", "click_login", etc.
    
    Args:
        action_type: Type of action (click, input, navigate, etc.)
        element_context: Element information dictionary
        action_data: Additional action data
        input_value: The input value if applicable
        page_url: Current page URL
        
    Returns:
        A semantic goal string
    """
    # Collect text to analyze
    texts_to_check = []
    
    if element_context:
        if element_context.get("text_content"):
            texts_to_check.append(element_context["text_content"])
        if element_context.get("attributes"):
            attrs = element_context["attributes"]
            for key in ["placeholder", "name", "id", "aria-label", "title", "alt"]:
                if key in attrs and attrs[key]:
                    texts_to_check.append(attrs[key])
    
    if action_data:
        if action_data.get("user_description"):
            texts_to_check.append(action_data["user_description"])
    
    # Check patterns against collected text
    combined_text = " ".join(texts_to_check).lower()
    
    for pattern, goal in SEMANTIC_PATTERNS.items():
        if re.search(pattern, combined_text, re.IGNORECASE):
            return goal
    
    # Fallback based on action type
    if action_type == "navigate":
        return "navigate_to_page"
    elif action_type == "click":
        return "click_element"
    elif action_type == "input":
        return "enter_text"
    elif action_type == "scroll":
        return "scroll_page"
    elif action_type == "select":
        return "select_option"
    elif action_type == "hover":
        return "hover_element"
    elif action_type == "wait":
        return "wait_for_condition"
    elif action_type == "extract":
        return "extract_data"
    
    return "perform_action"


def generate_element_description(
    element_context: Optional[dict] = None,
    action_data: Optional[dict] = None,
) -> str:
    """
    Generate a human-readable description of an element.
    
    Args:
        element_context: Element information dictionary
        action_data: Additional action data
        
    Returns:
        A human-readable element description
    """
    if not element_context and not action_data:
        return "unknown element"
    
    parts = []
    
    if element_context:
        tag = element_context.get("tag_name", "").lower()
        text = element_context.get("text_content", "")
        attrs = element_context.get("attributes", {})
        
        # Determine element type
        if tag == "button" or (tag == "input" and attrs.get("type") == "submit"):
            parts.append("button")
        elif tag == "input":
            input_type = attrs.get("type", "text")
            parts.append(f"{input_type} input")
        elif tag == "select":
            parts.append("dropdown")
        elif tag == "a":
            parts.append("link")
        elif tag == "textarea":
            parts.append("text area")
        elif tag:
            parts.append(tag)
        
        # Add identifying information
        if text and len(text) < 50:
            parts.append(f'"{text.strip()}"')
        elif attrs.get("placeholder"):
            parts.append(f'with placeholder "{attrs["placeholder"]}"')
        elif attrs.get("aria-label"):
            parts.append(f'labeled "{attrs["aria-label"]}"')
        elif attrs.get("name"):
            parts.append(f'named "{attrs["name"]}"')
        elif attrs.get("id"):
            parts.append(f'with id "{attrs["id"]}"')
    
    # Use action data description as fallback
    if action_data and action_data.get("user_description"):
        if not parts:
            return action_data["user_description"]
        parts.append(f"({action_data['user_description']})")
    
    return " ".join(parts) if parts else "element"


def normalize_element(element_context: Optional[dict]) -> Optional[NormalizedElement]:
    """
    Normalize element context into NormalizedElement.
    
    Args:
        element_context: Raw element context dictionary
        
    Returns:
        NormalizedElement or None
    """
    if not element_context:
        return None
    
    attrs = element_context.get("attributes", {})
    
    return NormalizedElement(
        tag_name=element_context.get("tag_name"),
        text_content=element_context.get("text_content"),
        role=attrs.get("role"),
        aria_label=attrs.get("aria-label"),
        placeholder=attrs.get("placeholder"),
        name=attrs.get("name"),
        element_type=attrs.get("type"),
        css_selector=element_context.get("css_selector"),
        xpath=element_context.get("xpath"),
    )


def map_action_type(raw_type: str) -> ActionType:
    """Map raw action type string to ActionType enum."""
    mapping = {
        "click": ActionType.CLICK,
        "input": ActionType.INPUT,
        "navigate": ActionType.NAVIGATE,
        "scroll": ActionType.SCROLL,
        "select": ActionType.SELECT,
        "hover": ActionType.HOVER,
        "wait": ActionType.WAIT,
        "extract": ActionType.EXTRACT,
        "screenshot": ActionType.CUSTOM,
        "custom": ActionType.CUSTOM,
    }
    return mapping.get(raw_type.lower(), ActionType.CUSTOM)


# =============================================================================
# Main Normalizer Functions
# =============================================================================

def normalize_step(
    step: TraceStep,
    source_trace: Optional[str] = None,
) -> NormalizedStep:
    """
    Normalize a single trace step.
    
    Args:
        step: The TraceStep to normalize
        source_trace: Identifier of the source trace
        
    Returns:
        NormalizedStep instance
    """
    # Extract element context as dict
    element_dict = step.element_context.model_dump() if step.element_context else None
    page_dict = step.page_context.model_dump() if step.page_context else {}
    action_dict = step.action_data or {}
    
    # Infer semantic goal
    semantic_goal = infer_semantic_goal(
        action_type=step.action_type,
        element_context=element_dict,
        action_data=action_dict,
        input_value=step.input_value,
        page_url=page_dict.get("url"),
    )
    
    # Generate element description
    element_description = generate_element_description(
        element_context=element_dict,
        action_data=action_dict,
    )
    
    # Normalize element
    normalized_element = normalize_element(element_dict)
    
    return NormalizedStep(
        action_type=map_action_type(step.action_type),
        semantic_goal=semantic_goal,
        element_description=element_description,
        input_value=step.input_value,
        target_url=action_dict.get("url") if step.action_type == "navigate" else None,
        element=normalized_element,
        page_url=page_dict.get("url"),
        page_title=page_dict.get("title"),
        step_number=step.step_number,
        source_trace=source_trace,
        confidence=1.0 if step.success else 0.5,
    )


def normalize_trace(trace: WorkflowTrace, source_file: Optional[str] = None) -> NormalizedTrace:
    """
    Normalize a complete workflow trace.
    
    Args:
        trace: The WorkflowTrace to normalize
        source_file: Path to the source JSON file
        
    Returns:
        NormalizedTrace instance
    """
    trace_id = f"{trace.task_name}_run{trace.run_number}"
    
    normalized_steps = [
        normalize_step(step, source_trace=trace_id)
        for step in trace.steps
    ]
    
    return NormalizedTrace(
        task_name=trace.task_name,
        run_number=trace.run_number,
        steps=normalized_steps,
        original_file=source_file,
    )


def load_trace_from_file(file_path: str | Path) -> WorkflowTrace:
    """
    Load a trace from a JSON file.
    
    Args:
        file_path: Path to the JSON trace file
        
    Returns:
        WorkflowTrace instance
    """
    file_path = Path(file_path)
    
    if not file_path.exists():
        raise FileNotFoundError(f"Trace file not found: {file_path}")
    
    with open(file_path, "r") as f:
        data = json.load(f)
    
    return WorkflowTrace.model_validate(data)


def load_and_normalize_traces(
    traces_dir: str | Path = "./traces",
    task_name: Optional[str] = None,
    file_pattern: str = "*.json",
) -> list[NormalizedTrace]:
    """
    Load and normalize multiple trace files.
    
    Args:
        traces_dir: Directory containing trace files
        task_name: Optional filter by task name
        file_pattern: Glob pattern for trace files
        
    Returns:
        List of NormalizedTrace instances
    """
    traces_dir = Path(traces_dir)
    
    if not traces_dir.exists():
        raise FileNotFoundError(f"Traces directory not found: {traces_dir}")
    
    # Find all matching files
    trace_files = list(traces_dir.glob(file_pattern))
    
    # Filter out non-trace files (like models.py, __init__.py)
    trace_files = [f for f in trace_files if f.suffix == ".json"]
    
    normalized_traces = []
    
    for file_path in trace_files:
        try:
            # Load trace
            trace = load_trace_from_file(file_path)
            
            # Filter by task name if specified
            if task_name and trace.task_name != task_name:
                continue
            
            # Normalize
            normalized = normalize_trace(trace, source_file=str(file_path))
            normalized_traces.append(normalized)
            
        except Exception as e:
            print(f"Warning: Failed to load/normalize {file_path}: {e}")
            continue
    
    return normalized_traces


def get_trace_statistics(traces: list[NormalizedTrace]) -> dict:
    """
    Get statistics about a collection of normalized traces.
    
    Args:
        traces: List of normalized traces
        
    Returns:
        Dictionary of statistics
    """
    if not traces:
        return {"total_traces": 0}
    
    all_steps = [step for trace in traces for step in trace.steps]
    
    # Count action types
    action_counts = {}
    for step in all_steps:
        action_type = step.action_type.value
        action_counts[action_type] = action_counts.get(action_type, 0) + 1
    
    # Count semantic goals
    goal_counts = {}
    for step in all_steps:
        goal = step.semantic_goal
        goal_counts[goal] = goal_counts.get(goal, 0) + 1
    
    return {
        "total_traces": len(traces),
        "total_steps": len(all_steps),
        "avg_steps_per_trace": len(all_steps) / len(traces),
        "action_type_distribution": action_counts,
        "semantic_goal_distribution": goal_counts,
        "task_names": list(set(t.task_name for t in traces)),
    }
