"""
Agent Runner for the Adaptive Workflow Synthesizer.

Executes generated agents, records success/failure, and saves execution artifacts.
"""

import asyncio
import importlib.util
import json
import logging
import sys
import traceback
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from agents.runtime import ExecutionContext, StepStatus

logger = logging.getLogger(__name__)


class ExecutionResult:
    """Result of an agent execution."""
    
    def __init__(
        self,
        agent_path: str,
        workflow_id: str,
        workflow_name: str,
        success: bool,
        status: str,
        context: Optional[ExecutionContext] = None,
        error: Optional[str] = None,
        error_traceback: Optional[str] = None,
        execution_time_seconds: float = 0.0,
        logs_path: Optional[str] = None,
        screenshots_dir: Optional[str] = None,
        started_at: Optional[datetime] = None,
        completed_at: Optional[datetime] = None,
    ):
        self.agent_path = agent_path
        self.workflow_id = workflow_id
        self.workflow_name = workflow_name
        self.success = success
        self.status = status
        self.context = context
        self.error = error
        self.error_traceback = error_traceback
        self.execution_time_seconds = execution_time_seconds
        self.logs_path = logs_path
        self.screenshots_dir = screenshots_dir
        self.started_at = started_at or datetime.now()
        self.completed_at = completed_at or datetime.now()
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "agent_path": self.agent_path,
            "workflow_id": self.workflow_id,
            "workflow_name": self.workflow_name,
            "success": self.success,
            "status": self.status,
            "error": self.error,
            "error_traceback": self.error_traceback,
            "execution_time_seconds": self.execution_time_seconds,
            "logs_path": self.logs_path,
            "screenshots_dir": self.screenshots_dir,
            "started_at": self.started_at.isoformat(),
            "completed_at": self.completed_at.isoformat(),
            # Context summary if available
            "context": {
                "total_steps": len(self.context.step_results) if self.context else 0,
                "failed_steps": sum(1 for r in self.context.step_results if r.status == StepStatus.FAILED) if self.context else 0,
                "skipped_steps": sum(1 for r in self.context.step_results if r.status == StepStatus.SKIPPED) if self.context else 0,
                "variables": self.context.variables if self.context else {},
            } if self.context else None,
        }


class AgentRunner:
    """
    Runs generated agents and records execution results.
    
    Features:
    - Dynamically loads and executes generated agent Python files
    - Records success/failure with detailed context
    - Saves logs and screenshots for debugging
    - Provides execution history for analysis
    """
    
    def __init__(
        self,
        logs_dir: str = "./logs/executions",
        screenshots_dir: str = "./logs/screenshots",
        results_dir: str = "./logs/results",
    ):
        """
        Initialize the agent runner.
        
        Args:
            logs_dir: Directory to save execution logs
            screenshots_dir: Directory to save screenshots
            results_dir: Directory to save execution results
        """
        self.logs_dir = Path(logs_dir)
        self.screenshots_dir = Path(screenshots_dir)
        self.results_dir = Path(results_dir)
        
        # Create directories
        self.logs_dir.mkdir(parents=True, exist_ok=True)
        self.screenshots_dir.mkdir(parents=True, exist_ok=True)
        self.results_dir.mkdir(parents=True, exist_ok=True)
        
        # Execution history
        self.history: list[ExecutionResult] = []
    
    async def run_agent(
        self,
        agent_path: str,
        variables: Optional[dict[str, Any]] = None,
        headless: bool = True,
        timeout_seconds: int = 300,
    ) -> ExecutionResult:
        """
        Run a generated agent and record the results.
        
        Args:
            agent_path: Path to the generated agent Python file
            variables: Variables to pass to the agent
            headless: Whether to run in headless mode
            timeout_seconds: Maximum execution time in seconds
            
        Returns:
            ExecutionResult with execution details
        """
        agent_path = Path(agent_path) # type: ignore
        started_at = datetime.now()
        
        logger.info("="*60)
        logger.info(f"Running agent: {agent_path}")
        logger.info(f"Variables: {variables}")
        logger.info(f"Headless: {headless}")
        logger.info("="*60)
        
        # Create execution-specific directories
        execution_id = f"{agent_path.stem}_{started_at.strftime('%Y%m%d_%H%M%S')}" # type: ignore
        execution_logs_dir = self.logs_dir / execution_id
        execution_screenshots_dir = self.screenshots_dir / execution_id
        execution_logs_dir.mkdir(exist_ok=True)
        execution_screenshots_dir.mkdir(exist_ok=True)
        
        # Set up logging for this execution
        log_file = execution_logs_dir / "execution.log"
        file_handler = logging.FileHandler(log_file)
        file_handler.setFormatter(
            logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")
        )
        root_logger = logging.getLogger()
        root_logger.addHandler(file_handler)
        
        try:
            # Load the agent module dynamically
            agent_class = await self._load_agent_class(agent_path) # type: ignore
            
            # Get workflow metadata
            workflow_id = getattr(agent_class, "WORKFLOW_ID", "unknown")
            workflow_name = getattr(agent_class, "WORKFLOW_NAME", "Unknown Workflow")
            
            # Create agent instance
            agent = agent_class(
                variables=variables or {},
                headless=headless,
                error_log_dir=str(execution_logs_dir),
            )
            
            # Run with timeout
            context = await asyncio.wait_for(
                agent.run(),
                timeout=timeout_seconds
            )
            
            completed_at = datetime.now()
            execution_time = (completed_at - started_at).total_seconds()
            
            # Determine success
            success = context.status == "completed"
            
            # Create result
            result = ExecutionResult(
                agent_path=str(agent_path),
                workflow_id=workflow_id,
                workflow_name=workflow_name,
                success=success,
                status=context.status,
                context=context,
                execution_time_seconds=execution_time,
                logs_path=str(log_file),
                screenshots_dir=str(execution_screenshots_dir),
                started_at=started_at,
                completed_at=completed_at,
            )
            
            logger.info("="*60)
            logger.info(f"✅ Agent execution completed: {context.status}")
            logger.info(f"   Success: {success}")
            logger.info(f"   Execution time: {execution_time:.2f}s")
            logger.info(f"   Steps: {len(context.step_results)}")
            logger.info(f"   Failed: {sum(1 for r in context.step_results if r.status == StepStatus.FAILED)}")
            logger.info("="*60)
            
        except asyncio.TimeoutError:
            completed_at = datetime.now()
            execution_time = (completed_at - started_at).total_seconds()
            error_msg = f"Agent execution timed out after {timeout_seconds} seconds"
            
            logger.error(f"❌ {error_msg}")
            
            result = ExecutionResult(
                agent_path=str(agent_path),
                workflow_id="unknown",
                workflow_name="Unknown Workflow",
                success=False,
                status="timeout",
                error=error_msg,
                execution_time_seconds=execution_time,
                logs_path=str(log_file),
                screenshots_dir=str(execution_screenshots_dir),
                started_at=started_at,
                completed_at=completed_at,
            )
            
        except Exception as e:
            completed_at = datetime.now()
            execution_time = (completed_at - started_at).total_seconds()
            error_msg = str(e)
            error_tb = traceback.format_exc()
            
            logger.exception(f"❌ Agent execution failed: {error_msg}")
            
            result = ExecutionResult(
                agent_path=str(agent_path),
                workflow_id="unknown",
                workflow_name="Unknown Workflow",
                success=False,
                status="error",
                error=error_msg,
                error_traceback=error_tb,
                execution_time_seconds=execution_time,
                logs_path=str(log_file),
                screenshots_dir=str(execution_screenshots_dir),
                started_at=started_at,
                completed_at=completed_at,
            )
        
        finally:
            # Clean up logging handler
            root_logger.removeHandler(file_handler)
            file_handler.close()
        
        # Save result
        await self._save_result(result, execution_id)
        
        # Add to history
        self.history.append(result)
        
        return result
    
    async def _load_agent_class(self, agent_path: Path):
        """Dynamically load the agent class from a Python file."""
        if not agent_path.exists():
            raise FileNotFoundError(f"Agent file not found: {agent_path}")
        
        # Import the module
        spec = importlib.util.spec_from_file_location(agent_path.stem, agent_path)
        if spec is None or spec.loader is None:
            raise ImportError(f"Could not load module from {agent_path}")
        
        module = importlib.util.module_from_spec(spec)
        sys.modules[agent_path.stem] = module
        spec.loader.exec_module(module)
        
        # Find the agent class (should end with "Agent")
        agent_class = None
        for attr_name in dir(module):
            attr = getattr(module, attr_name)
            if (
                isinstance(attr, type) and
                attr_name.endswith("Agent") and
                hasattr(attr, "WORKFLOW_ID")
            ):
                agent_class = attr
                break
        
        if agent_class is None:
            raise ValueError(f"No agent class found in {agent_path}")
        
        logger.info(f"Loaded agent class: {agent_class.__name__}")
        return agent_class
    
    async def _save_result(self, result: ExecutionResult, execution_id: str) -> None:
        """Save execution result to disk."""
        result_file = self.results_dir / f"{execution_id}.json"
        
        with open(result_file, "w") as f:
            json.dump(result.to_dict(), f, indent=2)
        
        logger.info(f"Result saved: {result_file}")
    
    def get_history(self, workflow_id: Optional[str] = None) -> list[ExecutionResult]:
        """
        Get execution history, optionally filtered by workflow ID.
        
        Args:
            workflow_id: Optional workflow ID to filter by
            
        Returns:
            List of execution results
        """
        if workflow_id:
            return [r for r in self.history if r.workflow_id == workflow_id]
        return self.history
    
    def get_latest_result(self, workflow_id: Optional[str] = None) -> Optional[ExecutionResult]:
        """
        Get the most recent execution result.
        
        Args:
            workflow_id: Optional workflow ID to filter by
            
        Returns:
            Latest execution result or None
        """
        history = self.get_history(workflow_id)
        return history[-1] if history else None
    
    def get_success_rate(self, workflow_id: Optional[str] = None) -> float:
        """
        Calculate success rate for executions.
        
        Args:
            workflow_id: Optional workflow ID to filter by
            
        Returns:
            Success rate as a float between 0 and 1
        """
        history = self.get_history(workflow_id)
        if not history:
            return 0.0
        
        successful = sum(1 for r in history if r.success)
        return successful / len(history)


# =============================================================================
# Helper Functions
# =============================================================================

async def run_agent(
    agent_path: str,
    variables: Optional[dict[str, Any]] = None,
    headless: bool = True,
) -> ExecutionResult:
    """
    Convenience function to run an agent.
    
    Args:
        agent_path: Path to the generated agent Python file
        variables: Variables to pass to the agent
        headless: Whether to run in headless mode
        
    Returns:
        ExecutionResult with execution details
    """
    runner = AgentRunner()
    return await runner.run_agent(agent_path, variables, headless)


def load_execution_results(results_dir: str = "./logs/results") -> list[dict[str, Any]]:
    """
    Load all execution results from disk.
    
    Args:
        results_dir: Directory containing result JSON files
        
    Returns:
        List of execution result dictionaries
    """
    results_path = Path(results_dir)
    if not results_path.exists():
        return []
    
    results = []
    for result_file in results_path.glob("*.json"):
        try:
            with open(result_file) as f:
                results.append(json.load(f))
        except Exception as e:
            logger.error(f"Failed to load result {result_file}: {e}")
    
    # Sort by started_at timestamp
    results.sort(key=lambda r: r.get("started_at", ""))
    return results
