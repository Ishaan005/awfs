"""
Failure Analyzer for the Adaptive Workflow Synthesizer.

Analyzes failed agent executions and automatically improves workflows using LLM feedback.
"""

import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from agents.compiler import WorkflowToAgentCompiler
from agents.runner import ExecutionResult
from agents.runtime import StepStatus
from config import config
from workflow.models import GeneralizedWorkflow
from workflow.synthesizer import load_workflow, save_workflow

logger = logging.getLogger(__name__)


class FailureAnalysis:
    """Analysis of a failed agent execution."""
    
    def __init__(
        self,
        execution_result: ExecutionResult,
        failure_reason: str,
        failed_steps: list[dict[str, Any]],
        dom_snapshots: list[dict[str, Any]],
        suggested_fixes: Optional[str] = None,
        updated_workflow: Optional[GeneralizedWorkflow] = None,
    ):
        self.execution_result = execution_result
        self.failure_reason = failure_reason
        self.failed_steps = failed_steps
        self.dom_snapshots = dom_snapshots
        self.suggested_fixes = suggested_fixes
        self.updated_workflow = updated_workflow
        self.analyzed_at = datetime.now()
    
    def to_dict(self) -> dict[str, Any]:
        """Convert to dictionary for JSON serialization."""
        return {
            "workflow_id": self.execution_result.workflow_id,
            "workflow_name": self.execution_result.workflow_name,
            "failure_reason": self.failure_reason,
            "failed_steps": self.failed_steps,
            "dom_snapshots_count": len(self.dom_snapshots),
            "suggested_fixes": self.suggested_fixes,
            "has_updated_workflow": self.updated_workflow is not None,
            "analyzed_at": self.analyzed_at.isoformat(),
        }


class FailureAnalyzer:
    """
    Analyzes failed agent executions and generates improved workflows.
    
    Features:
    - Extracts failure context (DOM state, error messages, screenshots)
    - Sends context to LLM for analysis and suggestions
    - Generates updated workflow with fixes
    - Automatically recompiles the agent
    """
    
    def __init__(
        self,
        llm = None,
        analysis_dir: str = "./logs/analysis",
        auto_compile: bool = True,
    ):
        """
        Initialize the failure analyzer.
        
        Args:
            llm: LLM instance for analysis (uses config if not provided)
            analysis_dir: Directory to save analysis results
            auto_compile: Whether to automatically compile fixed workflows
        """
        self.llm = llm
        self.analysis_dir = Path(analysis_dir)
        self.auto_compile = auto_compile
        
        self.analysis_dir.mkdir(parents=True, exist_ok=True)
    
    async def analyze_failure(
        self,
        execution_result: ExecutionResult,
        original_workflow: Optional[GeneralizedWorkflow] = None,
    ) -> FailureAnalysis:
        """
        Analyze a failed execution and generate fixes.
        
        Args:
            execution_result: The failed execution result
            original_workflow: Original workflow (loaded from workflow_id if not provided)
            
        Returns:
            FailureAnalysis with suggested fixes and updated workflow
        """
        logger.info("="*60)
        logger.info(f"Analyzing failure: {execution_result.workflow_name}")
        logger.info("="*60)
        
        # Load original workflow if not provided
        if original_workflow is None:
            workflow_path = f"./workflows/{execution_result.workflow_id}.json"
            if not Path(workflow_path).exists():
                raise FileNotFoundError(f"Workflow not found: {workflow_path}")
            original_workflow = load_workflow(workflow_path)
        
        # Extract failure context
        failure_context = self._extract_failure_context(execution_result)
        
        # Get LLM analysis and fixes
        suggested_fixes = None
        updated_workflow = None
        
        if self.llm or config.has_llm_key:
            logger.info("Requesting LLM analysis...")
            suggested_fixes, updated_workflow = await self._get_llm_fixes(
                original_workflow=original_workflow,
                failure_context=failure_context,
            )
        else:
            logger.warning("No LLM configured - skipping automatic fix generation")
            suggested_fixes = "No LLM configured for analysis"
        
        # Create analysis
        analysis = FailureAnalysis(
            execution_result=execution_result,
            failure_reason=failure_context["failure_reason"],
            failed_steps=failure_context["failed_steps"],
            dom_snapshots=failure_context["dom_snapshots"],
            suggested_fixes=suggested_fixes,
            updated_workflow=updated_workflow,
        )
        
        # Save analysis
        await self._save_analysis(analysis, original_workflow)
        
        # Auto-compile if requested and we have an updated workflow
        if self.auto_compile and updated_workflow:
            logger.info("Auto-compiling updated workflow...")
            compiler = WorkflowToAgentCompiler()
            new_agent_path = compiler.compile(updated_workflow)
            logger.info(f"✅ Updated agent generated: {new_agent_path}")
        
        logger.info("="*60)
        logger.info("Analysis complete")
        logger.info("="*60)
        
        return analysis
    
    def _extract_failure_context(self, result: ExecutionResult) -> dict[str, Any]:
        """Extract detailed failure context from execution result."""
        context = result.context
        
        # Determine failure reason
        failure_reason = result.error or result.status
        if context and context.step_results:
            failed_steps = [r for r in context.step_results if r.status == StepStatus.FAILED]
            if failed_steps:
                last_failed = failed_steps[-1]
                failure_reason = f"Step {last_failed.step_number} failed: {last_failed.error_message or 'Unknown error'}"
        
        # Extract failed step details
        failed_steps_data = []
        dom_snapshots = []
        
        if context and context.step_results:
            for step_result in context.step_results:
                if step_result.status == StepStatus.FAILED:
                    step_data = {
                        "step_number": step_result.step_number,
                        "semantic_intent": step_result.semantic_intent,
                        "error_message": step_result.error_message,
                        "retries_attempted": step_result.retries_attempted,
                        "browser_url": step_result.browser_url,
                        "screenshot_path": step_result.screenshot_path,
                    }
                    failed_steps_data.append(step_data)
                    
                    # Load DOM snapshot if available
                    if step_result.dom_snapshot_path:
                        try:
                            with open(step_result.dom_snapshot_path) as f:
                                dom_data = json.load(f)
                                dom_snapshots.append({
                                    "step_number": step_result.step_number,
                                    "dom": dom_data,
                                })
                        except Exception as e:
                            logger.error(f"Failed to load DOM snapshot: {e}")
        
        return {
            "failure_reason": failure_reason,
            "failed_steps": failed_steps_data,
            "dom_snapshots": dom_snapshots,
            "error_traceback": result.error_traceback,
            "execution_time": result.execution_time_seconds,
        }
    
    async def _get_llm_fixes(
        self,
        original_workflow: GeneralizedWorkflow,
        failure_context: dict[str, Any],
    ) -> tuple[str, Optional[GeneralizedWorkflow]]:
        """
        Use LLM to analyze failure and suggest fixes.
        
        Returns:
            Tuple of (suggested_fixes_text, updated_workflow)
        """
        # Get LLM instance
        if self.llm is None:
            from browser_use import ChatOpenAI
            self.llm = ChatOpenAI(model=config.llm_model)
        
        # Build analysis prompt
        prompt = self._build_analysis_prompt(original_workflow, failure_context)
        
        try:
            # Get LLM response
            messages = [
                {"role": "system", "content": "You are an expert at debugging browser automation workflows. Analyze failures and suggest specific, actionable fixes."},
                {"role": "user", "content": prompt}
            ]
            
            response = await self.llm.ainvoke(messages)
            suggested_fixes = response.content
            
            # Try to extract updated workflow from response
            updated_workflow = self._parse_workflow_from_response(
                suggested_fixes,
                original_workflow
            )
            
            return suggested_fixes, updated_workflow
            
        except Exception as e:
            logger.error(f"LLM analysis failed: {e}")
            return f"LLM analysis failed: {e}", None
    
    def _build_analysis_prompt(
        self,
        workflow: GeneralizedWorkflow,
        failure_context: dict[str, Any],
    ) -> str:
        """Build a detailed prompt for LLM analysis."""
        failed_steps_summary = "\n".join([
            f"- Step {s['step_number']}: {s['semantic_intent']}\n"
            f"  Error: {s['error_message']}\n"
            f"  URL: {s['browser_url']}\n"
            f"  Retries: {s['retries_attempted']}"
            for s in failure_context["failed_steps"]
        ])
        
        # Include DOM context for first failed step
        dom_context = ""
        if failure_context["dom_snapshots"]:
            first_dom = failure_context["dom_snapshots"][0]
            dom_data = first_dom.get("dom", {})
            # Limit DOM size in prompt
            dom_str = json.dumps(dom_data, indent=2)[:2000]
            dom_context = f"\n\nDOM Snapshot (truncated):\n```json\n{dom_str}\n...\n```"
        
        prompt = f"""# Workflow Failure Analysis

## Workflow Information
- Name: {workflow.name}
- Description: {workflow.description}
- Total Steps: {workflow.total_steps}

## Failure Summary
**Reason:** {failure_context['failure_reason']}

## Failed Steps
{failed_steps_summary}
{dom_context}

## Original Workflow Steps
{self._format_workflow_steps(workflow)}

## Analysis Required

Please analyze this failure and provide:

1. **Root Cause**: What is the most likely cause of the failure?

2. **Specific Issues**: Identify issues with:
   - Selector strategies (CSS, XPath, text matching)
   - Element timing or visibility
   - Action sequences or dependencies
   - Input values or variables

3. **Recommended Fixes**: Provide specific changes to:
   - Update selector configurations
   - Add wait conditions
   - Adjust retry strategies
   - Modify step ordering
   - Add conditional logic

4. **Updated Workflow**: Provide a complete updated workflow JSON with fixes applied.
   Format as:
   ```json
   {{
     "workflow_id": "{workflow.workflow_id}",
     "name": "{workflow.name}",
     "steps": [
       // Updated steps here
     ],
     // Other workflow properties
   }}
   ```

Focus on actionable, specific fixes that address the observed failures.
"""
        return prompt
    
    def _format_workflow_steps(self, workflow: GeneralizedWorkflow) -> str:
        """Format workflow steps for prompt."""
        if not workflow.steps:
            return "No steps in workflow"
        
        steps_text = []
        for step in workflow.steps[:10]:  # Limit to first 10 steps
            steps_text.append(
                f"Step {step.step_number}: {step.semantic_intent}\n"
                f"  Action: {step.action_type.value}\n"
                f"  Selector: {step.selector_strategy.primary_strategy.value} - {step.selector_strategy.semantic_name or 'N/A'}\n"
                f"  Optional: {step.is_optional}"
            )
        
        if len(workflow.steps) > 10:
            steps_text.append(f"... and {len(workflow.steps) - 10} more steps")
        
        return "\n\n".join(steps_text)
    
    def _parse_workflow_from_response(
        self,
        response: str,
        original_workflow: GeneralizedWorkflow,
    ) -> Optional[GeneralizedWorkflow]:
        """
        Try to extract and parse updated workflow JSON from LLM response.
        
        Args:
            response: LLM response text
            original_workflow: Original workflow to use as fallback
            
        Returns:
            Updated GeneralizedWorkflow or None if parsing fails
        """
        try:
            # Look for JSON code block
            import re
            json_match = re.search(r'```json\s*(\{.*?\})\s*```', response, re.DOTALL)
            
            if json_match:
                json_str = json_match.group(1)
                workflow_data = json.loads(json_str)
                
                # Validate it has required fields
                if "workflow_id" in workflow_data and "steps" in workflow_data:
                    # Update version
                    workflow_data["version"] = f"{original_workflow.version}_fixed_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                    
                    # Parse as GeneralizedWorkflow
                    updated_workflow = GeneralizedWorkflow(**workflow_data)
                    logger.info(f"✅ Parsed updated workflow with {len(updated_workflow.steps)} steps")
                    return updated_workflow
            
            logger.warning("No valid workflow JSON found in LLM response")
            return None
            
        except Exception as e:
            logger.error(f"Failed to parse workflow from response: {e}")
            return None
    
    async def _save_analysis(
        self,
        analysis: FailureAnalysis,
        original_workflow: GeneralizedWorkflow,
    ) -> None:
        """Save analysis results to disk."""
        timestamp = analysis.analyzed_at.strftime("%Y%m%d_%H%M%S")
        analysis_file = self.analysis_dir / f"{original_workflow.workflow_id}_{timestamp}.json"
        
        analysis_data = analysis.to_dict()
        analysis_data["original_workflow_id"] = original_workflow.workflow_id
        
        with open(analysis_file, "w") as f:
            json.dump(analysis_data, f, indent=2)
        
        logger.info(f"Analysis saved: {analysis_file}")
        
        # Save updated workflow if available
        if analysis.updated_workflow:
            workflow_file = self.analysis_dir / f"{original_workflow.workflow_id}_{timestamp}_fixed.json"
            save_workflow(analysis.updated_workflow, str(workflow_file))
            logger.info(f"Updated workflow saved: {workflow_file}")


# =============================================================================
# Helper Functions
# =============================================================================

async def analyze_and_fix(
    execution_result: ExecutionResult,
    auto_compile: bool = True,
) -> FailureAnalysis:
    """
    Convenience function to analyze a failure and generate fixes.
    
    Args:
        execution_result: The failed execution result
        auto_compile: Whether to automatically compile the fixed workflow
        
    Returns:
        FailureAnalysis with suggested fixes
    """
    analyzer = FailureAnalyzer(auto_compile=auto_compile)
    return await analyzer.analyze_failure(execution_result)


def load_analysis_history(
    analysis_dir: str = "./logs/analysis",
    workflow_id: Optional[str] = None,
) -> list[dict[str, Any]]:
    """
    Load analysis history from disk.
    
    Args:
        analysis_dir: Directory containing analysis JSON files
        workflow_id: Optional workflow ID to filter by
        
    Returns:
        List of analysis dictionaries
    """
    analysis_path = Path(analysis_dir)
    if not analysis_path.exists():
        return []
    
    analyses = []
    pattern = f"{workflow_id}_*.json" if workflow_id else "*.json"
    
    for analysis_file in analysis_path.glob(pattern):
        try:
            with open(analysis_file) as f:
                analyses.append(json.load(f))
        except Exception as e:
            logger.error(f"Failed to load analysis {analysis_file}: {e}")
    
    # Sort by analyzed_at timestamp
    analyses.sort(key=lambda a: a.get("analyzed_at", ""))
    return analyses
