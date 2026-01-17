#!/usr/bin/env python3
"""
Demo Script - Adaptive Workflow Synthesizer
============================================

This script demonstrates the complete pipeline:
1. Load example traces (recorded browser sessions)
2. Synthesize a generalized workflow
3. Generate an executable agent
4. Run the agent on an unseen instance
5. Display results

Usage:
    python demo.py                    # Full demo with all steps
    python demo.py --skip-run         # Skip actual browser execution
    python demo.py --headless         # Run browser in headless mode
    python demo.py --use-existing     # Use existing traces if available
"""

import asyncio
import argparse
import json
import sys
import os
from pathlib import Path
from datetime import datetime
from typing import Optional

# Add project root to path
sys.path.insert(0, str(Path(__file__).parent))

from config import config

# Directory paths
TRACES_DIR = Path(config.traces_dir)
WORKFLOWS_DIR = Path(config.workflows_dir)
AGENTS_DIR = Path("./agents/generated")

from traces.models import WorkflowTrace, TraceStep, PageContext, ElementContext
from traces.recorder import TraceRecorder
from workflow.normalizer import normalize_trace, get_trace_statistics
from workflow.synthesizer import WorkflowSynthesizer
from workflow.models import GeneralizedWorkflow, NormalizedTrace
from agents.compiler import WorkflowToAgentCompiler
from agents.runner import AgentRunner, ExecutionResult


# ============================================================================
# Demo Configuration
# ============================================================================

DEMO_TASK_NAME = "demo_job_application"

# Example trace data simulating recorded browser sessions
# Supported action types: click, input, navigate, scroll, select, hover, wait, screenshot, extract, custom
EXAMPLE_TRACES = [
    {
        "name": "Job Application - Software Engineer at TechCorp",
        "url": "https://careers.example.com/apply/software-engineer",
        "steps": [
            {"action": "navigate", "url": "https://careers.example.com/apply/software-engineer"},
            {"action": "click", "selector": "#start-application-btn", "description": "Click start application"},
            {"action": "input", "selector": "#first-name", "value": "John", "description": "Enter first name"},
            {"action": "input", "selector": "#last-name", "value": "Doe", "description": "Enter last name"},
            {"action": "input", "selector": "#email", "value": "john.doe@email.com", "description": "Enter email"},
            {"action": "input", "selector": "#phone", "value": "555-123-4567", "description": "Enter phone"},
            {"action": "click", "selector": "#next-step-btn", "description": "Click next step"},
            {"action": "input", "selector": "#linkedin-url", "value": "https://linkedin.com/in/johndoe", "description": "Enter LinkedIn"},
            {"action": "click", "selector": "#resume-upload", "description": "Click resume upload button"},
            {"action": "click", "selector": "#submit-application", "description": "Submit application"},
            {"action": "wait", "duration": 2000, "description": "Wait for confirmation"},
        ]
    },
    {
        "name": "Job Application - Data Scientist at DataCo",
        "url": "https://jobs.example.com/apply/data-scientist",
        "steps": [
            {"action": "navigate", "url": "https://jobs.example.com/apply/data-scientist"},
            {"action": "click", "selector": ".apply-now-button", "description": "Click apply now"},
            {"action": "input", "selector": "input[name='firstName']", "value": "Jane", "description": "Enter first name"},
            {"action": "input", "selector": "input[name='lastName']", "value": "Smith", "description": "Enter last name"},
            {"action": "input", "selector": "input[name='email']", "value": "jane.smith@gmail.com", "description": "Enter email"},
            {"action": "input", "selector": "input[name='phone']", "value": "555-987-6543", "description": "Enter phone"},
            {"action": "click", "selector": "#continue-btn", "description": "Continue to next section"},
            {"action": "input", "selector": "#portfolio-url", "value": "https://github.com/janesmith", "description": "Enter portfolio"},
            {"action": "click", "selector": ".resume-dropzone input", "description": "Click to upload resume"},
            {"action": "click", "selector": "button[type='submit']", "description": "Submit application"},
            {"action": "wait", "duration": 3000, "description": "Wait for success message"},
        ]
    },
    {
        "name": "Job Application - Product Manager at StartupXYZ",
        "url": "https://apply.example.com/pm-role",
        "steps": [
            {"action": "navigate", "url": "https://apply.example.com/pm-role"},
            {"action": "click", "selector": "[data-testid='start-btn']", "description": "Start application"},
            {"action": "input", "selector": "#applicant-first-name", "value": "Alex", "description": "First name"},
            {"action": "input", "selector": "#applicant-last-name", "value": "Johnson", "description": "Last name"},
            {"action": "input", "selector": "#applicant-email", "value": "alex.j@company.com", "description": "Email address"},
            {"action": "input", "selector": "#applicant-phone", "value": "555-456-7890", "description": "Phone number"},
            {"action": "click", "selector": ".next-section", "description": "Go to next section"},
            {"action": "input", "selector": "#website-url", "value": "https://alexjohnson.io", "description": "Personal website"},
            {"action": "click", "selector": "#cv-upload", "description": "Click CV upload"},
            {"action": "click", "selector": "#final-submit", "description": "Final submit"},
            {"action": "wait", "duration": 2500, "description": "Wait for response"},
        ]
    }
]

# Variables for running on unseen instance
# Note: Variable names should match what the LLM generates (typically UPPER_CASE)
# We provide multiple naming variations to maximize compatibility with LLM output
UNSEEN_INSTANCE_VARIABLES = {
    # URL variations
    "JOB_APPLICATION_URL": "https://httpbin.org/forms/post",
    "APPLICATION_URL": "https://httpbin.org/forms/post",
    "TARGET_URL": "https://httpbin.org/forms/post",
    "URL": "https://httpbin.org/forms/post",
    "job_application_url": "https://httpbin.org/forms/post",
    "application_url": "https://httpbin.org/forms/post",
    "target_url": "https://httpbin.org/forms/post",
    "url": "https://httpbin.org/forms/post",
    
    # Name variations
    "FIRST_NAME": "Demo",
    "LAST_NAME": "User",
    "FULL_NAME": "Demo User",
    "NAME": "Demo User",
    "first_name": "Demo",
    "last_name": "User",
    "full_name": "Demo User",
    "name": "Demo User",
    
    # Email variations
    "EMAIL": "demo.user@example.com",
    "EMAIL_ADDRESS": "demo.user@example.com",
    "email": "demo.user@example.com",
    "email_address": "demo.user@example.com",
    
    # Phone variations
    "PHONE": "555-000-1234",
    "PHONE_NUMBER": "555-000-1234",
    "phone": "555-000-1234",
    "phone_number": "555-000-1234",
    
    # Supplementary link variations
    "LINKEDIN_URL": "https://linkedin.com/in/demouser",
    "SUPPLEMENTARY_URL": "https://linkedin.com/in/demouser",
    "SUPPLEMENTARY_LINK": "https://linkedin.com/in/demouser",
    "PORTFOLIO_URL": "https://linkedin.com/in/demouser",
    "WEBSITE_URL": "https://linkedin.com/in/demouser",
    "linkedin_url": "https://linkedin.com/in/demouser",
    "supplementary_url": "https://linkedin.com/in/demouser",
    "supplementary_link": "https://linkedin.com/in/demouser",
    "portfolio_url": "https://linkedin.com/in/demouser",
    "website_url": "https://linkedin.com/in/demouser",
    
    # Resume variations
    "RESUME_PATH": "./demo_resume.pdf",
    "RESUME_FILE_PATH": "./demo_resume.pdf",
    "RESUME_FILE": "./demo_resume.pdf",
    "RESUME": "./demo_resume.pdf",
    "resume_path": "./demo_resume.pdf",
    "resume_file_path": "./demo_resume.pdf",
    "resume_file": "./demo_resume.pdf",
    "resume": "./demo_resume.pdf",
}


# ============================================================================
# Helper Functions
# ============================================================================

def print_header(title: str, char: str = "="):
    """Print a formatted header."""
    width = 70
    print(f"\n{char * width}")
    print(f" {title}")
    print(f"{char * width}\n")


def print_step(step_num: int, title: str):
    """Print a step indicator."""
    print(f"\n{'─' * 60}")
    print(f"  Step {step_num}: {title}")
    print(f"{'─' * 60}\n")


def print_success(message: str):
    """Print a success message."""
    print(f"  ✅ {message}")


def print_info(message: str):
    """Print an info message."""
    print(f"  ℹ️  {message}")


def print_warning(message: str):
    """Print a warning message."""
    print(f"  ⚠️  {message}")


def print_error(message: str):
    """Print an error message."""
    print(f"  ❌ {message}")


def print_json(data: dict, indent: int = 2, max_lines: int = 20):
    """Print formatted JSON with optional truncation."""
    formatted = json.dumps(data, indent=indent, default=str)
    lines = formatted.split('\n')
    if len(lines) > max_lines:
        print('\n'.join(lines[:max_lines]))
        print(f"    ... ({len(lines) - max_lines} more lines)")
    else:
        print(formatted)


def create_trace_from_example(example: dict, task_name: str, run_number: int) -> WorkflowTrace:
    """Convert example data to a WorkflowTrace object."""
    steps = []
    
    for i, step_data in enumerate(example["steps"]):
        action_type = step_data["action"]
        
        # Create page context
        page_context = PageContext(
            url=step_data.get("url", example["url"]),
            title=example["name"]
        )
        
        # Create element context if there's a selector
        element_context = None
        if step_data.get("selector"):
            element_context = ElementContext(
                tag_name="element",
                css_selector=step_data.get("selector"),
                text_content=step_data.get("description")
            )
        
        # Build action data
        action_data = {}
        if step_data.get("url"):
            action_data["url"] = step_data["url"]
        if step_data.get("value"):
            action_data["value"] = step_data["value"]
        if step_data.get("file"):
            action_data["file"] = step_data["file"]
        if step_data.get("duration"):
            action_data["duration"] = step_data["duration"]
        
        step = TraceStep(
            step_number=i + 1,
            action_type=action_type,
            action_data=action_data,
            input_value=step_data.get("value"),
            page_context=page_context,
            element_context=element_context,
            screenshot_path=None
        )
        steps.append(step)
    
    return WorkflowTrace(
        task_name=task_name,
        run_number=run_number,
        description=example["name"],
        start_url=example["url"],
        steps=steps,
        status="completed"
    )


# ============================================================================
# Demo Steps
# ============================================================================

def step1_load_traces(use_existing: bool = False) -> list[WorkflowTrace]:
    """Step 1: Load or create example traces."""
    print_step(1, "Loading Example Traces")
    
    traces = []
    
    # Check for existing traces
    if use_existing:
        existing_traces = list(TRACES_DIR.glob(f"{DEMO_TASK_NAME}_*.json"))
        if existing_traces:
            print_info(f"Found {len(existing_traces)} existing traces")
            for trace_path in existing_traces[:3]:
                with open(trace_path) as f:
                    trace_data = json.load(f)
                    traces.append(WorkflowTrace(**trace_data))
                print_success(f"Loaded: {trace_path.name}")
            return traces
    
    # Create traces from examples
    print_info("Creating traces from example data...")
    
    for i, example in enumerate(EXAMPLE_TRACES, 1):
        trace = create_trace_from_example(example, DEMO_TASK_NAME, run_number=i)
        traces.append(trace)
        
        # Save to disk
        import uuid
        trace_id = str(uuid.uuid4())[:8]
        trace_path = TRACES_DIR / f"{DEMO_TASK_NAME}_{trace_id}.json"
        with open(trace_path, 'w') as f:
            json.dump(trace.model_dump(), f, indent=2, default=str)
        
        print_success(f"Trace {i}: {example['name']}")
        print(f"      URL: {example['url']}")
        print(f"      Steps: {len(example['steps'])}")
        print(f"      Saved: {trace_path.name}")
    
    print(f"\n  📊 Total traces loaded: {len(traces)}")
    return traces


def step2_normalize_traces(traces: list[WorkflowTrace]) -> list[NormalizedTrace]:
    """Step 2: Normalize traces into common schema."""
    print_step(2, "Normalizing Traces")
    
    normalized = []
    
    for i, trace in enumerate(traces, 1):
        result = normalize_trace(trace)
        normalized.append(result)
        
        print_success(f"Trace {i} normalized:")
        print(f"      Actions: {len(result.steps)}")
        # Extract semantic goals from normalized steps
        goals = set()
        for step in result.steps:
            if step.semantic_goal:
                goals.add(step.semantic_goal)
        print(f"      Semantic goals: {list(goals)[:5]}")
    
    # Show pattern analysis
    if len(normalized) > 1:
        print_info("\nPattern Analysis:")
        
        # Find common selectors
        all_selectors = []
        for n in normalized:
            for step in n.steps:
                if step.element and step.element.css_selector:
                    all_selectors.append(step.element.css_selector)
        
        # Count patterns
        from collections import Counter
        selector_patterns = Counter()
        for sel in all_selectors:
            if '#' in sel:
                selector_patterns['ID selectors (#)'] += 1
            elif '.' in sel:
                selector_patterns['Class selectors (.)'] += 1
            elif '[' in sel:
                selector_patterns['Attribute selectors ([])'] += 1
            else:
                selector_patterns['Other'] += 1
        
        for pattern, count in selector_patterns.most_common():
            print(f"      • {pattern}: {count}")
        
        # Show aggregate statistics
        stats = get_trace_statistics(normalized)
        print_info(f"\nAggregate Statistics:")
        print(f"      Total steps: {stats.get('total_steps', 0)}")
        print(f"      Unique actions: {stats.get('unique_actions', 0)}")
    
    return normalized


async def step3_synthesize_workflow(normalized_traces: list[NormalizedTrace]) -> Optional[GeneralizedWorkflow]:
    """Step 3: Synthesize a generalized workflow."""
    print_step(3, "Synthesizing Workflow")
    
    print_info("Analyzing traces to extract common patterns...")
    print_info("Using LLM to generalize workflow steps...")
    
    try:
        synthesizer = WorkflowSynthesizer()
        workflow = await synthesizer.synthesize(normalized_traces, DEMO_TASK_NAME)
        
        print_success("Workflow synthesized successfully!")
        print(f"\n  📋 Workflow Details:")
        print(f"      ID: {workflow.workflow_id[:16]}...")
        print(f"      Name: {workflow.name}")
        print(f"      Steps: {len(workflow.steps)}")
        print(f"      Variables: {len(workflow.variables)}")
        
        print(f"\n  📝 Variables:")
        for var in workflow.variables[:6]:
            required = "required" if var.required else "optional"
            print(f"      • {var.name} ({var.variable_type}) - {required}")
        if len(workflow.variables) > 6:
            print(f"      ... and {len(workflow.variables) - 6} more")
        
        print(f"\n  🔄 Workflow Steps:")
        for i, step in enumerate(workflow.steps[:8], 1):
            action = step.action_type
            target = ""
            if step.selector_strategy:
                target = step.selector_strategy.css_selector or step.selector_strategy.semantic_name or ""
            if len(target) > 40:
                target = target[:40] + "..."
            print(f"      {i}. [{action}] {target}")
        if len(workflow.steps) > 8:
            print(f"      ... and {len(workflow.steps) - 8} more steps")
        
        # Save workflow
        workflow_path = WORKFLOWS_DIR / f"{workflow.workflow_id}.json"
        with open(workflow_path, 'w') as f:
            json.dump(workflow.model_dump(), f, indent=2, default=str)
        print_info(f"\nWorkflow saved: {workflow_path.name}")
        
        return workflow
        
    except ImportError as e:
        print_error(f"Synthesis failed: {e}")
        print_warning("Missing dependency. Install with: pip install langchain-openai")
        print_info("Creating a mock workflow for demonstration...")
        return create_mock_workflow(normalized_traces)
        
    except Exception as e:
        import traceback
        error_str = str(e)
        print_error(f"Synthesis failed: {error_str}")
        print("  Full traceback:")
        traceback.print_exc()
        if "api_key" in error_str.lower() or "api key" in error_str.lower():
            print_warning("Missing API key. Set OPENAI_API_KEY or BROWSER_USE_API_KEY in .env")
        else:
            print_warning("This may be due to missing API key or network issues")
        print_info("Creating a mock workflow for demonstration...")
        return create_mock_workflow(normalized_traces)


def create_mock_workflow(normalized_traces: list[NormalizedTrace]) -> GeneralizedWorkflow:
    """Create a mock workflow for demonstration when LLM is unavailable."""
    from workflow.models import (
        WorkflowStep, WorkflowVariable, SelectorConfig, 
        SelectorStrategy, StepConfidence, ActionType
    )
    import uuid
    
    # Extract common steps from traces
    steps = []
    step_num = 1
    
    # Add navigation step
    steps.append(WorkflowStep(
        step_id=f"step-{step_num}",
        step_number=step_num,
        action_type=ActionType.NAVIGATE,
        semantic_intent="Navigate to application page",
        description="Go to the job application page",
        selector_strategy=SelectorConfig(primary_strategy=SelectorStrategy.SEMANTIC),
        input_value=None,
        input_variable="target_url",
        is_optional=False,
        confidence=StepConfidence.HIGH,
    ))
    step_num += 1
    
    # Add input steps
    for field, selector, var_name in [
        ("first name", "#first-name", "first_name"),
        ("last name", "#last-name", "last_name"),
        ("email", "#email", "email"),
        ("phone", "#phone", "phone"),
    ]:
        steps.append(WorkflowStep(
            step_id=f"step-{step_num}",
            step_number=step_num,
            action_type=ActionType.INPUT,
            semantic_intent=f"Enter {field}",
            description=f"Fill in the {field} field",
            selector_strategy=SelectorConfig(
                primary_strategy=SelectorStrategy.CSS,
                css_selector=selector,
            ),
            input_value=None,
            input_variable=var_name,
            is_optional=False,
            confidence=StepConfidence.MEDIUM,
        ))
        step_num += 1
    
    # Add submit step
    steps.append(WorkflowStep(
        step_id=f"step-{step_num}",
        step_number=step_num,
        action_type=ActionType.CLICK,
        semantic_intent="Submit application",
        description="Click the submit button",
        selector_strategy=SelectorConfig(
            primary_strategy=SelectorStrategy.CSS,
            css_selector="button[type='submit']",
        ),
        is_optional=False,
        confidence=StepConfidence.MEDIUM,
    ))
    
    # Create variables
    variables = [
        WorkflowVariable(name="target_url", variable_type="string", required=True, description="Application URL"),
        WorkflowVariable(name="first_name", variable_type="string", required=True, description="First name"),
        WorkflowVariable(name="last_name", variable_type="string", required=True, description="Last name"),
        WorkflowVariable(name="email", variable_type="string", required=True, description="Email address"),
        WorkflowVariable(name="phone", variable_type="string", required=True, description="Phone number"),
    ]
    
    return GeneralizedWorkflow(
        workflow_id=str(uuid.uuid4()),
        name=DEMO_TASK_NAME,
        description="Mock workflow for job application (created without LLM)",
        variables=variables,
        steps=steps,
        synthesis_confidence=0.5,
        source_traces=[t.task_name for t in normalized_traces],
    )


def step4_generate_agent(workflow: GeneralizedWorkflow) -> Optional[Path]:
    """Step 4: Generate an executable agent."""
    print_step(4, "Generating Executable Agent")
    
    print_info("Compiling workflow into Python agent...")
    
    compiler = WorkflowToAgentCompiler()
    
    try:
        agent_path_str = compiler.compile(workflow)
        agent_path = Path(agent_path_str)
        
        print_success("Agent generated successfully!")
        print(f"\n  📄 Agent Details:")
        print(f"      Path: {agent_path}")
        print(f"      Size: {agent_path.stat().st_size} bytes")
        
        # Show agent preview
        with open(agent_path) as f:
            content = f.read()
            lines = content.split('\n')
        
        print(f"      Lines: {len(lines)}")
        
        # Find the main task description
        for line in lines[:30]:
            if 'task=' in line or 'Task:' in line:
                task_line = line.strip()
                if len(task_line) > 60:
                    task_line = task_line[:60] + "..."
                print(f"      Task: {task_line}")
                break
        
        print(f"\n  📝 Agent Preview (first 15 lines):")
        print("  " + "-" * 50)
        for line in lines[:15]:
            print(f"    {line}")
        print("  " + "-" * 50)
        print(f"    ... ({len(lines) - 15} more lines)")
        
        return agent_path
        
    except Exception as e:
        print_error(f"Agent generation failed: {e}")
        return None


async def step5_run_agent(agent_path: Path, variables: dict, headless: bool = True) -> Optional[ExecutionResult]:
    """Step 5: Run the agent on an unseen instance."""
    print_step(5, "Running Agent on Unseen Instance")
    
    print_info("Preparing to run agent with new variables...")
    print(f"\n  🎯 Target Variables:")
    for key, value in variables.items():
        display_value = value if len(str(value)) < 40 else str(value)[:40] + "..."
        print(f"      • {key}: {display_value}")
    
    print_info(f"\nBrowser mode: {'headless' if headless else 'visible'}")
    print_info("Starting agent execution...")
    
    runner = AgentRunner()
    
    try:
        result = await runner.run_agent(
            agent_path=agent_path,
            variables=variables,
            headless=headless,
            timeout_seconds=120
        )
        
        if result.success:
            print_success("Agent completed successfully!")
        else:
            print_warning("Agent completed with issues")
        
        print(f"\n  📊 Execution Results:")
        print(f"      Success: {'✅ Yes' if result.success else '❌ No'}")
        print(f"      Status: {result.status}")
        print(f"      Duration: {result.execution_time_seconds:.2f}s")
        
        # Show step count from context
        if result.context:
            step_count = len(result.context.step_results)
            print(f"      Steps Completed: {step_count}")
        
        if result.error:
            print(f"      Error: {result.error[:100]}...")
        
        if result.logs_path:
            print(f"      Logs: {result.logs_path}")
        
        if result.screenshots_dir:
            print(f"      Screenshots Dir: {result.screenshots_dir}")
        
        return result
        
    except Exception as e:
        print_error(f"Execution failed: {e}")
        return None


def print_final_summary(
    traces: list[WorkflowTrace],
    workflow: Optional[GeneralizedWorkflow],
    agent_path: Optional[Path],
    result: Optional[ExecutionResult]
):
    """Print final demo summary."""
    print_header("Demo Summary", "═")
    
    print("  Pipeline Results:")
    print(f"  ─────────────────────────────────────────────────────")
    
    # Step 1: Traces
    status = "✅" if traces else "❌"
    print(f"  {status} Step 1 - Load Traces: {len(traces)} traces loaded")
    
    # Step 2: Normalize (always succeeds if traces exist)
    status = "✅" if traces else "⏭️"
    print(f"  {status} Step 2 - Normalize: Traces normalized")
    
    # Step 3: Synthesize
    if workflow:
        print(f"  ✅ Step 3 - Synthesize: Workflow created ({len(workflow.steps)} steps)")
    else:
        print(f"  ❌ Step 3 - Synthesize: Failed or skipped")
    
    # Step 4: Generate
    if agent_path:
        print(f"  ✅ Step 4 - Generate: Agent created ({agent_path.name})")
    else:
        print(f"  ❌ Step 4 - Generate: Failed or skipped")
    
    # Step 5: Run
    if result:
        status = "✅" if result.success else "⚠️"
        print(f"  {status} Step 5 - Run: {'Completed' if result.success else 'Completed with issues'}")
    else:
        print(f"  ⏭️  Step 5 - Run: Skipped")
    
    print(f"  ─────────────────────────────────────────────────────")
    
    # Overall status
    all_success = traces and workflow and agent_path
    if all_success and result and result.success:
        print("\n  🎉 Demo completed successfully!")
        print("     The Adaptive Workflow Synthesizer is working correctly.")
    elif all_success:
        print("\n  ✨ Demo pipeline completed!")
        print("     Agent was generated. Execution may need real target site.")
    else:
        print("\n  ⚠️  Demo partially completed")
        print("     Some steps failed. Check API keys and dependencies.")
    
    print("\n  Next Steps:")
    print("  • Record real traces: python main.py record --task_name='my_task'")
    print("  • Synthesize workflow: python main.py synthesize")
    print("  • Generate agent: python main.py generate")
    print("  • Run with learning: python main.py auto_learn")
    print()


# ============================================================================
# Main Demo
# ============================================================================

async def run_demo(
    skip_run: bool = False,
    headless: bool = True,
    use_existing: bool = False
):
    """Run the complete demo."""
    
    print_header("Adaptive Workflow Synthesizer - Demo", "═")
    print("  This demo showcases the complete pipeline:")
    print("  1. Load example traces (recorded browser sessions)")
    print("  2. Normalize traces into common schema")
    print("  3. Synthesize a generalized workflow using LLM")
    print("  4. Generate an executable Python agent")
    print("  5. Run the agent on an unseen instance")
    print()
    
    # Ensure directories exist
    TRACES_DIR.mkdir(parents=True, exist_ok=True)
    WORKFLOWS_DIR.mkdir(parents=True, exist_ok=True)
    AGENTS_DIR.mkdir(parents=True, exist_ok=True)
    
    # Initialize result trackers
    traces = []
    normalized_traces = []
    workflow = None
    agent_path = None
    result = None
    
    try:
        # Step 1: Load traces
        traces = step1_load_traces(use_existing=use_existing)
        
        # Step 2: Normalize
        if traces:
            normalized_traces = step2_normalize_traces(traces)
        
        # Step 3: Synthesize workflow
        if normalized_traces:
            workflow = await step3_synthesize_workflow(normalized_traces)
        
        # Step 4: Generate agent
        if workflow:
            agent_path = step4_generate_agent(workflow)
        
        # Step 5: Run agent (optional)
        if agent_path and not skip_run:
            result = await step5_run_agent(
                agent_path=agent_path,
                variables=UNSEEN_INSTANCE_VARIABLES,
                headless=headless
            )
        elif skip_run:
            print_step(5, "Running Agent (SKIPPED)")
            print_info("Skipped execution (--skip-run flag)")
        
    except KeyboardInterrupt:
        print_warning("\nDemo interrupted by user")
    except Exception as e:
        print_error(f"Demo error: {e}")
        import traceback
        traceback.print_exc()
    
    # Print summary
    print_final_summary(traces, workflow, agent_path, result)


def main():
    """Main entry point."""
    parser = argparse.ArgumentParser(
        description="Demo script for Adaptive Workflow Synthesizer",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python demo.py                    # Full demo
  python demo.py --skip-run         # Skip browser execution
  python demo.py --headless         # Run browser in headless mode
  python demo.py --use-existing     # Use existing traces if available
        """
    )
    
    parser.add_argument(
        '--skip-run',
        action='store_true',
        help='Skip the agent execution step (steps 1-4 only)'
    )
    
    parser.add_argument(
        '--headless',
        action='store_true',
        default=True,
        help='Run browser in headless mode (default: True)'
    )
    
    parser.add_argument(
        '--no-headless',
        action='store_true',
        help='Run browser in visible mode'
    )
    
    parser.add_argument(
        '--use-existing',
        action='store_true',
        help='Use existing traces if available'
    )
    
    args = parser.parse_args()
    
    # Handle headless flag
    headless = not args.no_headless
    
    # Run demo
    asyncio.run(run_demo(
        skip_run=args.skip_run,
        headless=headless,
        use_existing=args.use_existing
    ))


if __name__ == "__main__":
    main()
