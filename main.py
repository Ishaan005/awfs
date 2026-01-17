"""
Adaptive Workflow Synthesizer

A system that learns browser workflows from multiple examples 
and generates reusable, adaptive automation agents.
"""

import argparse
import asyncio
import json
import sys
from pathlib import Path
from typing import Optional

from config import config


def show_status():
    """Display current configuration status."""
    print("🧠 Adaptive Workflow Synthesizer")
    print(f"Browser Type: {config.browser_type}")
    print(f"Headless Mode: {config.headless}")
    print(f"LLM Model: {config.llm_model}")
    print(f"LLM API Key configured: {'Yes' if config.has_llm_key else 'No'}")
    print(f"Traces Directory: {config.traces_dir}")
    print(f"Workflows Directory: {config.workflows_dir}")


async def record_workflow(
    task_name: str,
    start_url: Optional[str] = None,
    description: Optional[str] = None,
    mode: str = "interactive",
    use_real_browser: bool = False,
) -> None:
    """
    Record a workflow demonstration.
    
    Args:
        task_name: Name for this workflow
        start_url: URL to start from
        description: What the workflow does
        mode: 'interactive' for manual recording, 'agent' for AI-driven recording
        use_real_browser: If True, uses your real Chrome profile (preserves logins)
    """
    if mode == "agent":
        await record_workflow_agent(task_name, start_url, description, use_real_browser)
    else:
        await record_workflow_interactive(task_name, start_url, description)


async def record_workflow_interactive(
    task_name: str,
    start_url: Optional[str] = None,
    description: Optional[str] = None,
) -> None:
    """
    Record a workflow demonstration interactively.
    
    Opens a browser and lets the user perform the task manually
    while recording the full trace.
    """
    from traces.recorder import InteractiveRecorder
    
    print("\n" + "="*60)
    print("🎬 INTERACTIVE WORKFLOW RECORDER")
    print("="*60)
    
    # Create recorder
    recorder = InteractiveRecorder(
        task_name=task_name,
        traces_dir="./traces",
        capture_screenshots=True,
    )
    
    # Run interactive session
    trace = await recorder.run_interactive_session(
        start_url=start_url,
        description=description,
    )
    
    if trace and trace.status == "completed":
        print(f"\n✅ Workflow recorded successfully!")
        print(f"   Task: {trace.task_name}")
        print(f"   Run: {trace.run_number}")
        print(f"   Steps: {len(trace.steps)}")
        print(f"   File: ./traces/{trace.task_name}_run{trace.run_number}.json")
    else:
        print(f"\n⚠️ Recording ended with status: {trace.status if trace else 'unknown'}")


async def record_workflow_agent(
    task_name: str,
    start_url: Optional[str] = None,
    description: Optional[str] = None,
    use_real_browser: bool = False,
) -> None:
    """
    Record a workflow using browser-use Agent.
    
    Uses ChatBrowserUse to perform the task automatically
    and records the execution as a trace.
    """
    from traces.recorder import AgentRecorder
    
    print("\n" + "="*60)
    print("🤖 AGENT WORKFLOW RECORDER")
    print("="*60)
    
    if not description:
        print("Enter the task for the agent to perform:")
        description = input("> ").strip()
        if not description:
            print("❌ Task description is required for agent mode")
            return
    
    # Create recorder
    recorder = AgentRecorder(
        task_name=task_name,
        traces_dir="./traces",
        capture_screenshots=True,
    )
    
    # Run agent session
    trace = await recorder.run_agent_session(
        task=description,
        start_url=start_url,
        use_real_browser=use_real_browser,
    )
    
    if trace and trace.status == "completed":
        print(f"\n✅ Agent workflow recorded successfully!")
        print(f"   Task: {trace.task_name}")
        print(f"   Run: {trace.run_number}")
        print(f"   Steps: {len(trace.steps)}")
        print(f"   File: ./traces/{trace.task_name}_run{trace.run_number}.json")
    else:
        print(f"\n⚠️ Recording ended with status: {trace.status if trace else 'unknown'}")


async def list_traces_cmd() -> None:
    """List all recorded traces."""
    from traces.recorder import list_traces
    
    print("\n📋 Recorded Traces")
    print("="*60)
    
    traces = list_traces("./traces")
    
    if not traces:
        print("No traces found. Use 'record' command to create one.")
        return
    
    for trace in traces:
        status_icon = "✅" if trace["status"] == "completed" else "⚠️"
        print(f"\n{status_icon} {trace['task_name']} (Run {trace['run_number']})")
        print(f"   Steps: {trace['steps']}")
        print(f"   Status: {trace['status']}")
        print(f"   File: {trace['filename']}")


async def normalize_traces_cmd(
    task_name: Optional[str] = None,
    output: Optional[str] = None,
) -> None:
    """Normalize traces and show statistics."""
    from workflow.normalizer import load_and_normalize_traces, get_trace_statistics
    
    print("\n🔄 Normalizing Traces")
    print("="*60)
    
    try:
        traces = load_and_normalize_traces(
            traces_dir="./traces",
            task_name=task_name,
        )
        
        if not traces:
            print("No traces found to normalize.")
            return
        
        # Get statistics
        stats = get_trace_statistics(traces)
        
        print(f"\n📊 Statistics:")
        print(f"   Total traces: {stats['total_traces']}")
        print(f"   Total steps: {stats['total_steps']}")
        print(f"   Avg steps/trace: {stats['avg_steps_per_trace']:.1f}")
        print(f"   Task names: {', '.join(stats['task_names'])}")
        
        print(f"\n📈 Action Distribution:")
        for action, count in stats.get('action_type_distribution', {}).items():
            print(f"   {action}: {count}")
        
        print(f"\n🎯 Semantic Goals:")
        for goal, count in list(stats.get('semantic_goal_distribution', {}).items())[:10]:
            print(f"   {goal}: {count}")
        
        # Output normalized traces if requested
        if output:
            output_data = [t.model_dump() for t in traces]
            with open(output, "w") as f:
                json.dump(output_data, f, indent=2, default=str)
            print(f"\n✅ Normalized traces saved to: {output}")
            
    except Exception as e:
        print(f"❌ Error: {e}")


async def synthesize_cmd(
    task_name: Optional[str] = None,
    output: Optional[str] = None,
    use_llm: bool = True,
) -> None:
    """Synthesize a workflow from traces."""
    from workflow.synthesizer import synthesize_workflow, save_workflow
    
    print("\n🧬 Synthesizing Workflow")
    print("="*60)
    
    if use_llm and not config.has_llm_key:
        print("⚠️  No LLM API key configured. Using heuristic synthesis.")
        use_llm = False
    
    try:
        workflow = await synthesize_workflow(
            traces_dir="./traces",
            task_name=task_name,
            use_llm=use_llm,
        )
        
        print(f"\n✅ Workflow synthesized!")
        print(f"   Name: {workflow.name}")
        print(f"   Description: {workflow.description}")
        print(f"   Total steps: {workflow.total_steps}")
        print(f"   Optional steps: {workflow.optional_steps}")
        print(f"   Variables: {len(workflow.variables)}")
        print(f"   Confidence: {workflow.synthesis_confidence:.0%}")
        print(f"   Source traces: {len(workflow.source_traces)}")
        
        # Show variables
        if workflow.variables:
            print(f"\n📝 Variables:")
            for var in workflow.variables:
                req = "required" if var.required else "optional"
                print(f"   ${{{var.name}}} ({var.variable_type}, {req})")
        
        # Show steps summary
        print(f"\n📋 Steps:")
        for step in workflow.steps[:10]:  # Show first 10 steps
            opt = " [optional]" if step.is_optional else ""
            print(f"   {step.step_number}. {step.semantic_intent}{opt}")
        if len(workflow.steps) > 10:
            print(f"   ... and {len(workflow.steps) - 10} more steps")
        
        # Save workflow
        if output:
            save_workflow(workflow, output)
        else:
            # Default output path
            Path("./workflows").mkdir(exist_ok=True)
            default_output = f"./workflows/{workflow.workflow_id}.json"
            save_workflow(workflow, default_output)
            
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


async def compile_cmd(
    workflow_path: Optional[str] = None,
    output: Optional[str] = None,
    all_workflows: bool = False,
) -> None:
    """Compile a workflow into an executable agent."""
    from agents.compiler import (
        WorkflowToAgentCompiler,
        compile_workflow,
        compile_all_workflows,
    )
    
    print("\n🔨 Compiling Workflow to Agent")
    print("="*60)
    
    try:
        if all_workflows:
            # Compile all workflows in the workflows directory
            print("Compiling all workflows...")
            generated = compile_all_workflows(
                workflows_dir="./workflows",
                output_dir="./agents",
            )
            
            if generated:
                print(f"\n✅ Generated {len(generated)} agents:")
                for path in generated:
                    print(f"   📄 {path}")
            else:
                print("No workflows found to compile.")
            return
        
        if not workflow_path:
            # Find most recent workflow
            workflows_dir = Path("./workflows")
            workflow_files = list(workflows_dir.glob("*.json"))
            
            if not workflow_files:
                print("❌ No workflows found. Run 'synthesize' first.")
                return
            
            # Sort by modification time and get most recent
            workflow_path = str(max(workflow_files, key=lambda p: p.stat().st_mtime))
            print(f"Using most recent workflow: {workflow_path}")
        
        # Compile single workflow
        compiler = WorkflowToAgentCompiler(output_dir="./agents")
        
        from workflow.synthesizer import load_workflow
        workflow = load_workflow(workflow_path)
        
        output_path = compiler.compile(
            workflow=workflow,
            output_filename=output,
        )
        
        print(f"\n✅ Agent generated successfully!")
        print(f"   Workflow: {workflow.name}")
        print(f"   Steps: {workflow.total_steps}")
        print(f"   Output: {output_path}")
        
        print(f"\n🚀 Run the generated agent:")
        print(f"   python {output_path}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


async def run_cmd(
    agent_path: Optional[str] = None,
    variables: Optional[str] = None,
    headless: bool = True,
) -> None:
    """Run a generated agent and record results."""
    from agents.runner import AgentRunner
    
    print("\n🚀 Running Agent")
    print("="*60)
    
    try:
        # Find agent if not specified
        if not agent_path:
            agents_dir = Path("./agents")
            agent_files = list(agents_dir.glob("*_agent.py"))
            agent_files = [f for f in agent_files if f.name != "job_application_workflow_agent.py" or f.stat().st_size > 1000]
            
            if not agent_files:
                print("❌ No agents found. Run 'compile' first.")
                return
            
            # Get most recent
            agent_path = str(max(agent_files, key=lambda p: p.stat().st_mtime))
            print(f"Using most recent agent: {agent_path}")
        
        # Parse variables if provided
        vars_dict = {}
        if variables:
            try:
                vars_dict = json.loads(variables)
            except json.JSONDecodeError:
                print(f"⚠️  Invalid JSON for variables, ignoring: {variables}")
        
        # Run agent
        runner = AgentRunner()
        result = await runner.run_agent(
            agent_path=agent_path,
            variables=vars_dict,
            headless=headless,
        )
        
        # Display results
        print(f"\n{'='*60}")
        if result.success:
            print(f"✅ Agent completed successfully!")
        else:
            print(f"❌ Agent failed: {result.status}")
        
        print(f"   Workflow: {result.workflow_name}")
        print(f"   Execution time: {result.execution_time_seconds:.2f}s")
        
        if result.context:
            print(f"   Total steps: {len(result.context.step_results)}")
            print(f"   Failed steps: {sum(1 for r in result.context.step_results if r.status.value == 'failed')}")
        
        print(f"\n📋 Logs: {result.logs_path}")
        print(f"📸 Screenshots: {result.screenshots_dir}")
        
        if not result.success:
            print(f"\n💡 Tip: Run 'python main.py analyze' to get automatic fixes")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


async def analyze_cmd(
    result_file: Optional[str] = None,
    auto_compile: bool = True,
) -> None:
    """Analyze a failed execution and generate fixes."""
    from agents.runner import load_execution_results
    from agents.analyzer import FailureAnalyzer
    
    print("\n🔬 Analyzing Failure")
    print("="*60)
    
    if not config.has_llm_key:
        print("❌ No LLM API key configured. Set LLM_API_KEY in .env")
        return
    
    try:
        # Load execution results
        if result_file:
            with open(result_file) as f:
                result_data = json.load(f)
            results = [result_data]
        else:
            # Get most recent failed execution
            results = load_execution_results()
            results = [r for r in results if not r.get("success", True)]
            
            if not results:
                print("✅ No failed executions found!")
                return
        
        latest_failure = results[-1]
        print(f"Analyzing: {latest_failure['workflow_name']}")
        print(f"Failed at: {latest_failure['started_at']}")
        print(f"Reason: {latest_failure.get('error', latest_failure['status'])}")
        
        # Reconstruct ExecutionResult (simplified version for analysis)
        from agents.runner import ExecutionResult
        exec_result = ExecutionResult(
            agent_path=latest_failure['agent_path'],
            workflow_id=latest_failure['workflow_id'],
            workflow_name=latest_failure['workflow_name'],
            success=latest_failure['success'],
            status=latest_failure['status'],
            error=latest_failure.get('error'),
            error_traceback=latest_failure.get('error_traceback'),
            execution_time_seconds=latest_failure['execution_time_seconds'],
            logs_path=latest_failure.get('logs_path'),
            screenshots_dir=latest_failure.get('screenshots_dir'),
        )
        
        # Analyze
        analyzer = FailureAnalyzer(auto_compile=auto_compile)
        analysis = await analyzer.analyze_failure(exec_result)
        
        # Display results
        print(f"\n{'='*60}")
        print(f"📊 Analysis Complete")
        print(f"{'='*60}")
        
        print(f"\n🔍 Failure Reason:")
        print(f"   {analysis.failure_reason}")
        
        if analysis.failed_steps:
            print(f"\n❌ Failed Steps:")
            for step in analysis.failed_steps:
                print(f"   Step {step['step_number']}: {step['semantic_intent']}")
                print(f"      Error: {step['error_message']}")
        
        if analysis.suggested_fixes:
            print(f"\n💡 Suggested Fixes:")
            # Show first 500 chars of suggestions
            fixes_preview = analysis.suggested_fixes[:500]
            print(f"   {fixes_preview}...")
        
        if analysis.updated_workflow:
            print(f"\n✅ Updated workflow generated!")
            if auto_compile:
                print(f"   🔨 Agent automatically recompiled")
                print(f"\n🚀 Test the fixed agent:")
                print(f"   python main.py run")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


async def learn_cmd(
    agent_path: Optional[str] = None,
    workflow_path: Optional[str] = None,
    variables: Optional[str] = None,
    max_iterations: int = 5,
    headless: bool = True,
) -> None:
    """Run the iterative learning loop until success or max retries."""
    from agents.learning_loop import LearningLoop, print_loop_summary
    
    print("\n🔁 Iterative Learning Loop")
    print("="*60)
    
    if not config.has_llm_key:
        print("❌ No LLM API key configured. Set LLM_API_KEY in .env")
        return
    
    try:
        # Find agent if not specified
        if not agent_path:
            agents_dir = Path("./agents")
            agent_files = list(agents_dir.glob("*_agent.py"))
            agent_files = [f for f in agent_files if f.stat().st_size > 100]
            
            if not agent_files:
                print("❌ No agents found. Run 'compile' first.")
                return
            
            agent_path = str(max(agent_files, key=lambda p: p.stat().st_mtime))
            print(f"Using most recent agent: {agent_path}")
        
        # Find workflow if not specified
        if not workflow_path:
            workflows_dir = Path("./workflows")
            workflow_files = list(workflows_dir.glob("*.json"))
            
            if not workflow_files:
                print("❌ No workflows found. Run 'synthesize' first.")
                return
            
            workflow_path = str(max(workflow_files, key=lambda p: p.stat().st_mtime))
            print(f"Using most recent workflow: {workflow_path}")
        
        # Parse variables if provided
        vars_dict = {}
        if variables:
            try:
                vars_dict = json.loads(variables)
            except json.JSONDecodeError:
                print(f"⚠️  Invalid JSON for variables, ignoring: {variables}")
        
        # Create and run the learning loop
        loop = LearningLoop(
            max_iterations=max_iterations,
            headless=headless,
            verbose=True,
        )
        
        result = await loop.run(
            agent_path=agent_path,
            workflow_path=workflow_path,
            variables=vars_dict,
        )
        
        # Save results
        result_path = loop.save_result(result)
        
        # Print summary
        print_loop_summary(result)
        
        print(f"📄 Full results saved to: {result_path}")
        
    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()


def create_parser() -> argparse.ArgumentParser:
    """Create the argument parser for the CLI."""
    parser = argparse.ArgumentParser(
        description="Adaptive Workflow Synthesizer - Learn and automate browser workflows",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  python main.py                                    # Show status
  python main.py record --task_name="job_application"
  python main.py record --task_name="login" --url="https://example.com"
  python main.py list                               # List all traces
  python main.py synthesize                         # Synthesize workflow from traces
  python main.py synthesize --task_name="job_application" --output="workflow.json"
  python main.py generate                           # Generate agent from workflow (alias: compile)
  python main.py generate --workflow="./workflows/abc123.json"
  python main.py run                                # Run most recent agent
  python main.py run --agent="./agents/my_agent.py" --variables='{"name":"John"}'
  python main.py auto_learn                         # Run iterative learning loop (alias: learn)
  python main.py auto_learn --max-iterations=10    # Try up to 10 times
  python main.py analyze                            # Analyze most recent failure and auto-fix
        """
    )
    
    subparsers = parser.add_subparsers(dest="command", help="Available commands")
    
    # Record command
    record_parser = subparsers.add_parser(
        "record",
        help="Record a new workflow demonstration"
    )
    record_parser.add_argument(
        "--task_name",
        type=str,
        required=True,
        help="Name of the task to record (e.g., 'job_application', 'login')"
    )
    record_parser.add_argument(
        "--url",
        type=str,
        default=None,
        help="Starting URL for the workflow (optional)"
    )
    record_parser.add_argument(
        "--description",
        type=str,
        default=None,
        help="Description of the workflow (optional)"
    )
    record_parser.add_argument(
        "--mode",
        type=str,
        choices=["interactive", "agent"],
        default="interactive",
        help="Recording mode: 'interactive' for manual, 'agent' for AI-driven (default: interactive)"
    )
    record_parser.add_argument(
        "--real-browser",
        action="store_true",
        help="Use your real Chrome profile (preserves logins, cookies). Requires Chrome to be closed."
    )
    
    # List command
    subparsers.add_parser(
        "list",
        help="List all recorded traces"
    )
    
    # Normalize command
    normalize_parser = subparsers.add_parser(
        "normalize",
        help="Normalize traces into common schema and show statistics"
    )
    normalize_parser.add_argument(
        "--task_name",
        type=str,
        default=None,
        help="Filter by task name (optional)"
    )
    normalize_parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output file for normalized traces (optional)"
    )
    
    # Synthesize command
    synthesize_parser = subparsers.add_parser(
        "synthesize",
        help="Synthesize a generalized workflow from traces"
    )
    synthesize_parser.add_argument(
        "--task_name",
        type=str,
        default=None,
        help="Filter by task name (optional)"
    )
    synthesize_parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output file for synthesized workflow (optional)"
    )
    synthesize_parser.add_argument(
        "--no-llm",
        action="store_true",
        help="Use heuristic synthesis instead of LLM"
    )
    
    # Compile command
    compile_parser = subparsers.add_parser(
        "compile",
        help="Compile a workflow into an executable agent"
    )
    compile_parser.add_argument(
        "--workflow",
        type=str,
        default=None,
        help="Path to workflow JSON file (default: most recent)"
    )
    compile_parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output filename for generated agent (optional)"
    )
    compile_parser.add_argument(
        "--all",
        action="store_true",
        help="Compile all workflows in the workflows directory"
    )
    
    # Generate command (alias for compile)
    generate_parser = subparsers.add_parser(
        "generate",
        help="Generate an executable agent from workflow (alias for 'compile')"
    )
    generate_parser.add_argument(
        "--workflow",
        type=str,
        default=None,
        help="Path to workflow JSON file (default: most recent)"
    )
    generate_parser.add_argument(
        "--output",
        type=str,
        default=None,
        help="Output filename for generated agent (optional)"
    )
    generate_parser.add_argument(
        "--all",
        action="store_true",
        help="Generate agents for all workflows"
    )
    
    # Run command
    run_parser = subparsers.add_parser(
        "run",
        help="Run a generated agent"
    )
    run_parser.add_argument(
        "--agent",
        type=str,
        default=None,
        help="Path to agent Python file (default: most recent)"
    )
    run_parser.add_argument(
        "--variables",
        type=str,
        default=None,
        help='Variables as JSON string (e.g., \'{"name": "John"}\')'
    )
    run_parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Show browser window (not headless)"
    )
    
    # Analyze command
    analyze_parser = subparsers.add_parser(
        "analyze",
        help="Analyze a failed execution and generate fixes"
    )
    analyze_parser.add_argument(
        "--result",
        type=str,
        default=None,
        help="Path to execution result JSON (default: most recent failure)"
    )
    analyze_parser.add_argument(
        "--no-compile",
        action="store_true",
        help="Don't automatically compile the fixed workflow"
    )
    
    # Learn command (iterative improvement loop)
    learn_parser = subparsers.add_parser(
        "learn",
        help="Run iterative learning loop until success or max retries"
    )
    learn_parser.add_argument(
        "--agent",
        type=str,
        default=None,
        help="Path to agent Python file (default: most recent)"
    )
    learn_parser.add_argument(
        "--workflow",
        type=str,
        default=None,
        help="Path to workflow JSON file (default: most recent)"
    )
    learn_parser.add_argument(
        "--variables",
        type=str,
        default=None,
        help='Variables as JSON string (e.g., \'{"name": "John"}\')'
    )
    learn_parser.add_argument(
        "--max-iterations",
        type=int,
        default=5,
        help="Maximum retry iterations (default: 5)"
    )
    learn_parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Show browser window (not headless)"
    )
    
    # Auto-learn command (alias for learn)
    auto_learn_parser = subparsers.add_parser(
        "auto_learn",
        help="Automatically learn and improve agent until success (alias for 'learn')"
    )
    auto_learn_parser.add_argument(
        "--agent",
        type=str,
        default=None,
        help="Path to agent Python file (default: most recent)"
    )
    auto_learn_parser.add_argument(
        "--workflow",
        type=str,
        default=None,
        help="Path to workflow JSON file (default: most recent)"
    )
    auto_learn_parser.add_argument(
        "--variables",
        type=str,
        default=None,
        help='Variables as JSON string (e.g., \'{"name": "John"}\')'
    )
    auto_learn_parser.add_argument(
        "--max-iterations",
        type=int,
        default=5,
        help="Maximum retry iterations (default: 5)"
    )
    auto_learn_parser.add_argument(
        "--no-headless",
        action="store_true",
        help="Show browser window (not headless)"
    )
    
    # Status command (default)
    subparsers.add_parser(
        "status",
        help="Show configuration status"
    )
    
    return parser


def main():
    """Main entry point for the Adaptive Workflow Synthesizer."""
    parser = create_parser()
    args = parser.parse_args()
    
    if args.command == "record":
        # Record a new workflow
        asyncio.run(record_workflow(
            task_name=args.task_name,
            start_url=args.url,
            description=args.description,
            mode=args.mode,
            use_real_browser=args.real_browser,
        ))
    
    elif args.command == "list":
        # List all traces
        asyncio.run(list_traces_cmd())
    
    elif args.command == "normalize":
        # Normalize traces
        asyncio.run(normalize_traces_cmd(
            task_name=args.task_name,
            output=args.output,
        ))
    
    elif args.command == "synthesize":
        # Synthesize workflow
        asyncio.run(synthesize_cmd(
            task_name=args.task_name,
            output=args.output,
            use_llm=not args.no_llm,
        ))
    
    elif args.command == "compile" or args.command == "generate":
        # Compile/Generate workflow to agent
        asyncio.run(compile_cmd(
            workflow_path=args.workflow,
            output=args.output,
            all_workflows=args.all,
        ))
    
    elif args.command == "run":
        # Run a generated agent
        asyncio.run(run_cmd(
            agent_path=args.agent,
            variables=args.variables,
            headless=not args.no_headless,
        ))
    
    elif args.command == "analyze":
        # Analyze a failed execution
        asyncio.run(analyze_cmd(
            result_path=args.result, # type: ignore
            auto_compile=not args.no_compile,
        ))
    
    elif args.command == "learn" or args.command == "auto_learn":
        # Run iterative learning loop
        asyncio.run(learn_cmd(
            agent_path=args.agent,
            workflow_path=args.workflow,
            variables=args.variables,
            max_iterations=args.max_iterations,
            headless=not args.no_headless,
        ))
    
    elif args.command == "status" or args.command is None:
        # Show status (default)
        show_status()
    
    else:
        parser.print_help()


if __name__ == "__main__":
    main()
