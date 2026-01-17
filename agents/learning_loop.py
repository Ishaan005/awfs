"""
Learning Loop for the Adaptive Workflow Synthesizer.

Implements an iterative self-improvement loop that:
1. Runs the agent
2. If failure, triggers FailureAnalyzer
3. Updates the workflow
4. Regenerates agent
5. Repeats until success or max retries
"""

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from agents.analyzer import FailureAnalyzer
from agents.compiler import WorkflowToAgentCompiler
from agents.runner import AgentRunner, ExecutionResult

logger = logging.getLogger(__name__)


@dataclass
class LoopIteration:
    """Record of a single iteration in the learning loop."""
    iteration: int
    agent_path: str
    workflow_path: str
    execution_result: Optional[ExecutionResult] = None
    analysis_id: Optional[str] = None
    updated_workflow_path: Optional[str] = None
    new_agent_path: Optional[str] = None
    success: bool = False
    error: Optional[str] = None
    started_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    duration_seconds: float = 0.0
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "iteration": self.iteration,
            "agent_path": self.agent_path,
            "workflow_path": self.workflow_path,
            "execution_result": self.execution_result.to_dict() if self.execution_result else None,
            "analysis_id": self.analysis_id,
            "updated_workflow_path": self.updated_workflow_path,
            "new_agent_path": self.new_agent_path,
            "success": self.success,
            "error": self.error,
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "duration_seconds": self.duration_seconds,
        }


@dataclass
class LoopResult:
    """Final result of the learning loop."""
    success: bool
    total_iterations: int
    final_agent_path: str
    final_workflow_path: str
    iterations: list[LoopIteration] = field(default_factory=list)
    started_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    total_duration_seconds: float = 0.0
    failure_reason: Optional[str] = None
    
    def to_dict(self) -> dict:
        """Convert to dictionary for serialization."""
        return {
            "success": self.success,
            "total_iterations": self.total_iterations,
            "final_agent_path": self.final_agent_path,
            "final_workflow_path": self.final_workflow_path,
            "iterations": [it.to_dict() for it in self.iterations],
            "started_at": self.started_at.isoformat() if self.started_at else None,
            "completed_at": self.completed_at.isoformat() if self.completed_at else None,
            "total_duration_seconds": self.total_duration_seconds,
            "failure_reason": self.failure_reason,
        }


class LearningLoop:
    """
    Self-improvement loop for browser automation agents.
    
    Automatically runs agents, analyzes failures, improves workflows,
    and regenerates agents until success or max retries.
    """
    
    def __init__(
        self,
        max_iterations: int = 5,
        headless: bool = True,
        timeout_seconds: int = 300,
        logs_dir: str = "./logs/learning_loop",
        verbose: bool = True,
    ):
        """
        Initialize the learning loop.
        
        Args:
            max_iterations: Maximum number of retry iterations
            headless: Run browser in headless mode
            timeout_seconds: Timeout for each agent execution
            logs_dir: Directory for loop logs
            verbose: Print progress messages
        """
        self.max_iterations = max_iterations
        self.headless = headless
        self.timeout_seconds = timeout_seconds
        self.logs_dir = Path(logs_dir)
        self.verbose = verbose
        
        # Create logs directory
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize components
        self.runner = AgentRunner(headless=headless)
        self.analyzer = FailureAnalyzer()
        self.compiler = WorkflowToAgentCompiler()
        
        # Setup logging
        self._setup_logging()
    
    def _setup_logging(self):
        """Configure logging for the learning loop."""
        log_file = self.logs_dir / f"learning_loop_{datetime.now().strftime('%Y%m%d_%H%M%S')}.log"
        
        file_handler = logging.FileHandler(log_file)
        file_handler.setLevel(logging.DEBUG)
        file_handler.setFormatter(
            logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
        )
        
        logger.addHandler(file_handler)
        logger.setLevel(logging.DEBUG)
    
    def _log(self, message: str, level: str = "info"):
        """Log and optionally print a message."""
        if level == "info":
            logger.info(message)
        elif level == "warning":
            logger.warning(message)
        elif level == "error":
            logger.error(message)
        elif level == "debug":
            logger.debug(message)
        
        if self.verbose:
            prefix = {
                "info": "ℹ️ ",
                "warning": "⚠️ ",
                "error": "❌",
                "debug": "🔍",
                "success": "✅",
            }.get(level, "")
            print(f"{prefix} {message}")
    
    async def run(
        self,
        agent_path: str,
        workflow_path: str,
        variables: Optional[dict[str, Any]] = None,
    ) -> LoopResult:
        """
        Run the learning loop until success or max iterations.
        
        Args:
            agent_path: Path to the initial agent Python file
            workflow_path: Path to the workflow JSON file
            variables: Runtime variables for the agent
            
        Returns:
            LoopResult with details of all iterations
        """
        loop_start = datetime.now()
        iterations: list[LoopIteration] = []
        
        current_agent_path = agent_path
        current_workflow_path = workflow_path
        
        self._log(f"🔁 Starting Learning Loop", "info")
        self._log(f"   Agent: {agent_path}", "info")
        self._log(f"   Workflow: {workflow_path}", "info")
        self._log(f"   Max iterations: {self.max_iterations}", "info")
        print()
        
        for iteration_num in range(1, self.max_iterations + 1):
            iteration_start = datetime.now()
            
            self._log(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "info")
            self._log(f"🔄 Iteration {iteration_num}/{self.max_iterations}", "info")
            self._log(f"━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━", "info")
            
            iteration = LoopIteration(
                iteration=iteration_num,
                agent_path=current_agent_path,
                workflow_path=current_workflow_path,
                started_at=iteration_start,
            )
            
            try:
                # Step 1: Run the agent
                self._log(f"▶️  Running agent: {Path(current_agent_path).name}", "info")
                
                result = await self.runner.run_agent(
                    agent_path=current_agent_path,
                    variables=variables,
                    timeout_seconds=self.timeout_seconds,
                )
                
                iteration.execution_result = result
                
                if result.success:
                    # Success! We're done
                    self._log(f"✅ Agent succeeded on iteration {iteration_num}!", "success")
                    iteration.success = True
                    iteration.completed_at = datetime.now()
                    iteration.duration_seconds = (iteration.completed_at - iteration_start).total_seconds()
                    iterations.append(iteration)
                    
                    return LoopResult(
                        success=True,
                        total_iterations=iteration_num,
                        final_agent_path=current_agent_path,
                        final_workflow_path=current_workflow_path,
                        iterations=iterations,
                        started_at=loop_start,
                        completed_at=datetime.now(),
                        total_duration_seconds=(datetime.now() - loop_start).total_seconds(),
                    )
                
                # Step 2: Agent failed, analyze the failure
                self._log(f"❌ Agent failed: {result.error or 'Unknown error'}", "warning")
                self._log(f"🔍 Analyzing failure...", "info")
                
                analysis = await self.analyzer.analyze_failure(
                    result,
                    auto_compile=False,  # We'll compile manually to control paths
                )
                
                iteration.analysis_id = analysis.analysis_id
                
                if not analysis.updated_workflow_path:
                    self._log(f"⚠️  Analyzer could not generate fixes", "warning")
                    iteration.error = "Analyzer could not generate workflow fixes"
                    iteration.completed_at = datetime.now()
                    iteration.duration_seconds = (iteration.completed_at - iteration_start).total_seconds()
                    iterations.append(iteration)
                    continue
                
                # Step 3: Update workflow path
                iteration.updated_workflow_path = analysis.updated_workflow_path
                current_workflow_path = analysis.updated_workflow_path
                
                self._log(f"📝 Updated workflow: {Path(current_workflow_path).name}", "info")
                
                # Step 4: Regenerate the agent
                self._log(f"⚙️  Regenerating agent...", "info")
                
                # Generate new agent with iteration suffix
                agent_stem = Path(agent_path).stem
                new_agent_name = f"{agent_stem}_v{iteration_num + 1}.py"
                new_agent_path = str(Path(agent_path).parent / new_agent_name)
                
                compiled_path = await asyncio.to_thread(
                    self.compiler.compile,
                    current_workflow_path,
                    new_agent_path,
                )
                
                iteration.new_agent_path = compiled_path
                current_agent_path = compiled_path
                
                self._log(f"🔧 New agent: {Path(compiled_path).name}", "info")
                
                # Mark iteration complete
                iteration.completed_at = datetime.now()
                iteration.duration_seconds = (iteration.completed_at - iteration_start).total_seconds()
                iterations.append(iteration)
                
                self._log(f"⏱️  Iteration {iteration_num} took {iteration.duration_seconds:.1f}s", "debug")
                print()
                
            except Exception as e:
                self._log(f"❌ Iteration {iteration_num} failed with error: {e}", "error")
                iteration.error = str(e)
                iteration.completed_at = datetime.now()
                iteration.duration_seconds = (iteration.completed_at - iteration_start).total_seconds()
                iterations.append(iteration)
                
                # Continue to next iteration if possible
                continue
        
        # Max iterations reached without success
        self._log(f"", "info")
        self._log(f"❌ Learning loop exhausted after {self.max_iterations} iterations", "error")
        
        return LoopResult(
            success=False,
            total_iterations=self.max_iterations,
            final_agent_path=current_agent_path,
            final_workflow_path=current_workflow_path,
            iterations=iterations,
            started_at=loop_start,
            completed_at=datetime.now(),
            total_duration_seconds=(datetime.now() - loop_start).total_seconds(),
            failure_reason=f"Max iterations ({self.max_iterations}) reached without success",
        )
    
    def save_result(self, result: LoopResult, output_path: Optional[str] = None) -> str:
        """
        Save the loop result to a JSON file.
        
        Args:
            result: LoopResult to save
            output_path: Optional custom path (default: logs_dir)
            
        Returns:
            Path to the saved file
        """
        import json
        
        if output_path is None:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            output_path = str(self.logs_dir / f"loop_result_{timestamp}.json")
        
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        
        with open(output_path, 'w') as f:
            json.dump(result.to_dict(), f, indent=2, default=str)
        
        self._log(f"💾 Results saved to: {output_path}", "info")
        return output_path


async def run_learning_loop(
    agent_path: str,
    workflow_path: str,
    variables: Optional[dict[str, Any]] = None,
    max_iterations: int = 5,
    headless: bool = True,
    timeout_seconds: int = 300,
    verbose: bool = True,
) -> LoopResult:
    """
    Convenience function to run the learning loop.
    
    Args:
        agent_path: Path to the initial agent Python file
        workflow_path: Path to the workflow JSON file
        variables: Runtime variables for the agent
        max_iterations: Maximum retry iterations
        headless: Run browser headlessly
        timeout_seconds: Timeout per execution
        verbose: Print progress messages
        
    Returns:
        LoopResult with details of all iterations
    """
    loop = LearningLoop(
        max_iterations=max_iterations,
        headless=headless,
        timeout_seconds=timeout_seconds,
        verbose=verbose,
    )
    
    result = await loop.run(
        agent_path=agent_path,
        workflow_path=workflow_path,
        variables=variables,
    )
    
    # Save results
    loop.save_result(result)
    
    return result


def print_loop_summary(result: LoopResult):
    """Print a formatted summary of the learning loop result."""
    print()
    print("╔══════════════════════════════════════════════════════════════╗")
    print("║               LEARNING LOOP SUMMARY                          ║")
    print("╚══════════════════════════════════════════════════════════════╝")
    print()
    
    status = "✅ SUCCESS" if result.success else "❌ FAILED"
    print(f"  Status:           {status}")
    print(f"  Total Iterations: {result.total_iterations}")
    print(f"  Total Duration:   {result.total_duration_seconds:.1f}s")
    print(f"  Final Agent:      {result.final_agent_path}")
    print(f"  Final Workflow:   {result.final_workflow_path}")
    
    if result.failure_reason:
        print(f"  Failure Reason:   {result.failure_reason}")
    
    print()
    print("  Iteration History:")
    print("  ─────────────────────────────────────────────────────────────")
    
    for it in result.iterations:
        status_icon = "✅" if it.success else "❌"
        agent_name = Path(it.agent_path).name
        print(f"    {status_icon} Iteration {it.iteration}: {agent_name} ({it.duration_seconds:.1f}s)")
        
        if it.execution_result and it.execution_result.error:
            error_preview = it.execution_result.error[:60]
            if len(it.execution_result.error) > 60:
                error_preview += "..."
            print(f"       └─ Error: {error_preview}")
        
        if it.new_agent_path:
            print(f"       └─ Generated: {Path(it.new_agent_path).name}")
    
    print()
    
    if result.success:
        print("  🎉 Agent learned and succeeded!")
        print(f"     Use: python main.py run --agent=\"{result.final_agent_path}\"")
    else:
        print("  💡 Suggestions:")
        print("     - Review the failure logs for patterns")
        print("     - Record more training examples")
        print("     - Manually adjust the workflow")
        print("     - Increase max_iterations")
    
    print()
