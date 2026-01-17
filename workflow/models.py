"""
Workflow Models for the Adaptive Workflow Synthesizer.

Defines Pydantic models for generalized workflows, including:
- Normalized trace steps
- Generalized workflow steps
- Selector strategies
- Conditional branches
"""

from datetime import datetime
from enum import Enum
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


# =============================================================================
# Enums
# =============================================================================

class ActionType(str, Enum):
    """Types of actions that can be performed in a workflow."""
    CLICK = "click"
    INPUT = "input"
    NAVIGATE = "navigate"
    SCROLL = "scroll"
    SELECT = "select"
    HOVER = "hover"
    WAIT = "wait"
    EXTRACT = "extract"
    ASSERT = "assert"
    CONDITIONAL = "conditional"
    CUSTOM = "custom"


class SelectorStrategy(str, Enum):
    """Strategies for selecting elements."""
    SEMANTIC = "semantic"          # Use semantic/accessible name
    CSS = "css"                    # CSS selector
    XPATH = "xpath"                # XPath selector
    TEXT_CONTENT = "text_content"  # Match by text content
    ARIA_LABEL = "aria_label"      # Match by aria-label
    ROLE = "role"                  # Match by ARIA role
    INDEX = "index"                # Match by element index
    COMBINED = "combined"          # Multiple strategies


class StepConfidence(str, Enum):
    """Confidence level for a generalized step."""
    HIGH = "high"        # Step appears in all traces
    MEDIUM = "medium"    # Step appears in most traces
    LOW = "low"          # Step appears in few traces
    INFERRED = "inferred"  # Step was inferred by LLM


# =============================================================================
# Normalized Trace Models (Step 5)
# =============================================================================

class NormalizedElement(BaseModel):
    """Normalized element description."""
    
    tag_name: Optional[str] = Field(default=None, description="HTML tag name")
    text_content: Optional[str] = Field(default=None, description="Visible text content")
    role: Optional[str] = Field(default=None, description="ARIA role or semantic role")
    aria_label: Optional[str] = Field(default=None, description="Accessible label")
    placeholder: Optional[str] = Field(default=None, description="Input placeholder")
    name: Optional[str] = Field(default=None, description="Element name attribute")
    element_type: Optional[str] = Field(default=None, description="Input type or element type")
    css_selector: Optional[str] = Field(default=None, description="CSS selector")
    xpath: Optional[str] = Field(default=None, description="XPath selector")


class NormalizedStep(BaseModel):
    """
    A normalized step from a trace.
    
    This is the common schema that all traces are converted to,
    making it easier to compare and synthesize patterns.
    """
    
    # Core fields
    action_type: ActionType = Field(description="Type of action performed")
    semantic_goal: str = Field(description="High-level semantic goal (e.g., 'submit_form', 'enter_email')")
    element_description: str = Field(description="Human-readable description of target element")
    
    # Action data
    input_value: Optional[str] = Field(default=None, description="Input value if applicable")
    target_url: Optional[str] = Field(default=None, description="Target URL for navigation")
    
    # Element details
    element: Optional[NormalizedElement] = Field(default=None, description="Normalized element info")
    
    # Context
    page_url: Optional[str] = Field(default=None, description="URL where action occurred")
    page_title: Optional[str] = Field(default=None, description="Page title where action occurred")
    
    # Metadata
    step_number: int = Field(description="Original step number in trace")
    source_trace: Optional[str] = Field(default=None, description="Which trace this came from")
    confidence: float = Field(default=1.0, ge=0.0, le=1.0, description="Confidence score")


class NormalizedTrace(BaseModel):
    """A fully normalized trace."""
    
    task_name: str = Field(description="Name of the task")
    run_number: int = Field(description="Run number")
    steps: list[NormalizedStep] = Field(default_factory=list, description="Normalized steps")
    
    # Metadata
    original_file: Optional[str] = Field(default=None, description="Original trace file path")
    normalized_at: datetime = Field(default_factory=datetime.now, description="When normalization occurred")
    total_steps: int = Field(default=0, description="Total number of steps")
    
    def model_post_init(self, __context: Any) -> None:
        """Update total_steps after initialization."""
        self.total_steps = len(self.steps)


# =============================================================================
# Generalized Workflow Models (Step 7)
# =============================================================================

class SelectorConfig(BaseModel):
    """Configuration for element selection."""
    
    primary_strategy: SelectorStrategy = Field(
        default=SelectorStrategy.SEMANTIC,
        description="Primary selector strategy"
    )
    fallback_strategies: list[SelectorStrategy] = Field(
        default_factory=list,
        description="Fallback strategies if primary fails"
    )
    
    # Selector values
    semantic_name: Optional[str] = Field(default=None, description="Semantic/accessible name")
    css_selector: Optional[str] = Field(default=None, description="CSS selector")
    xpath: Optional[str] = Field(default=None, description="XPath selector")
    text_match: Optional[str] = Field(default=None, description="Text to match")
    aria_label: Optional[str] = Field(default=None, description="ARIA label to match")
    role: Optional[str] = Field(default=None, description="ARIA role to match")
    
    # Match options
    exact_match: bool = Field(default=False, description="Require exact text match")
    case_sensitive: bool = Field(default=False, description="Case-sensitive matching")


class Condition(BaseModel):
    """A condition for conditional steps."""
    
    condition_type: Literal["element_exists", "element_visible", "url_matches", 
                            "text_contains", "variable_is_set", "custom"] = Field(
        description="Type of condition"
    )
    target: str = Field(description="Target of the condition (selector, URL pattern, etc.)")
    value: Optional[str] = Field(default=None, description="Value to match against")
    negate: bool = Field(default=False, description="Negate the condition")


class FallbackAction(BaseModel):
    """A fallback action if the primary action fails."""
    
    action_type: ActionType = Field(description="Type of fallback action")
    selector: Optional[SelectorConfig] = Field(default=None, description="Selector for fallback")
    input_value: Optional[str] = Field(default=None, description="Input value for fallback")
    description: str = Field(description="Description of what this fallback does")


class WorkflowStep(BaseModel):
    """
    A single step in a generalized workflow.
    
    This represents a synthesized step that captures patterns
    from multiple trace demonstrations.
    """
    
    # Identity
    step_id: str = Field(description="Unique identifier for this step")
    step_number: int = Field(description="Order in the workflow")
    
    # Core action
    action_type: ActionType = Field(description="Type of action to perform")
    semantic_intent: str = Field(description="What this step is trying to accomplish")
    description: str = Field(description="Human-readable description")
    
    # Element selection
    selector_strategy: SelectorConfig = Field(
        default_factory=SelectorConfig,
        description="How to find the target element"
    )
    
    # Action parameters
    input_value: Optional[str] = Field(default=None, description="Input value (can include variables)")
    input_variable: Optional[str] = Field(default=None, description="Variable name for dynamic input")
    target_url: Optional[str] = Field(default=None, description="Target URL for navigation")
    
    # Conditional execution
    is_optional: bool = Field(default=False, description="Whether this step is optional")
    optional_condition: Optional[Condition] = Field(
        default=None, 
        description="Condition for executing optional step"
    )
    
    # Error handling
    fallback_actions: list[FallbackAction] = Field(
        default_factory=list,
        description="Actions to try if primary action fails"
    )
    max_retries: int = Field(default=3, description="Maximum retry attempts")
    timeout_ms: int = Field(default=30000, description="Timeout in milliseconds")
    
    # Metadata
    confidence: StepConfidence = Field(
        default=StepConfidence.HIGH,
        description="Confidence level for this step"
    )
    source_traces: list[str] = Field(
        default_factory=list,
        description="Which traces contributed to this step"
    )
    variations: list[str] = Field(
        default_factory=list,
        description="Known variations of this step across traces"
    )


class ConditionalBranch(BaseModel):
    """A conditional branch in the workflow."""
    
    branch_id: str = Field(description="Unique identifier for this branch")
    condition: Condition = Field(description="Condition that triggers this branch")
    steps: list[WorkflowStep] = Field(description="Steps to execute if condition is met")
    description: str = Field(description="What this branch handles")


class WorkflowVariable(BaseModel):
    """A variable that can be passed to the workflow."""
    
    name: str = Field(description="Variable name")
    description: str = Field(description="What this variable is for")
    variable_type: Literal["string", "number", "boolean", "list", "object"] = Field(
        default="string",
        description="Type of the variable"
    )
    required: bool = Field(default=True, description="Whether this variable is required")
    default_value: Optional[Any] = Field(default=None, description="Default value if not provided")
    example_value: Optional[Any] = Field(default=None, description="Example value")


class GeneralizedWorkflow(BaseModel):
    """
    A generalized workflow synthesized from multiple traces.
    
    This is the main output of the pattern synthesizer - a reusable
    workflow definition that captures the common patterns and handles
    variations found across multiple demonstrations.
    """
    
    # Identity
    workflow_id: str = Field(description="Unique identifier for this workflow")
    name: str = Field(description="Human-readable workflow name")
    description: str = Field(description="What this workflow accomplishes")
    
    # Version info
    version: str = Field(default="1.0.0", description="Workflow version")
    created_at: datetime = Field(default_factory=datetime.now, description="When workflow was created")
    updated_at: Optional[datetime] = Field(default=None, description="When workflow was last updated")
    
    # Entry point
    start_url: Optional[str] = Field(default=None, description="URL to start the workflow")
    
    # Variables
    variables: list[WorkflowVariable] = Field(
        default_factory=list,
        description="Variables that can be passed to the workflow"
    )
    
    # Steps
    steps: list[WorkflowStep] = Field(
        default_factory=list,
        description="Ordered list of workflow steps"
    )
    
    # Conditional branches
    conditional_branches: list[ConditionalBranch] = Field(
        default_factory=list,
        description="Conditional branches that may be taken"
    )
    
    # Synthesis metadata
    source_traces: list[str] = Field(
        default_factory=list,
        description="Traces used to synthesize this workflow"
    )
    synthesis_confidence: float = Field(
        default=1.0, 
        ge=0.0, 
        le=1.0,
        description="Overall confidence in the synthesized workflow"
    )
    llm_model: Optional[str] = Field(default=None, description="LLM model used for synthesis")
    
    # Statistics
    total_steps: int = Field(default=0, description="Total number of steps")
    optional_steps: int = Field(default=0, description="Number of optional steps")
    
    def model_post_init(self, __context: Any) -> None:
        """Update statistics after initialization."""
        self.total_steps = len(self.steps)
        self.optional_steps = sum(1 for step in self.steps if step.is_optional)
    
    def get_required_variables(self) -> list[WorkflowVariable]:
        """Get all required variables."""
        return [v for v in self.variables if v.required]
    
    def get_step_by_id(self, step_id: str) -> Optional[WorkflowStep]:
        """Get a step by its ID."""
        for step in self.steps:
            if step.step_id == step_id:
                return step
        return None
