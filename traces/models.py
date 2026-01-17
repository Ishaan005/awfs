"""
Trace data models for the Adaptive Workflow Synthesizer.

Defines Pydantic models for capturing browser interaction traces.
"""

from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field


class ElementContext(BaseModel):
    """Context information about a DOM element."""
    
    tag_name: str = Field(description="HTML tag name (e.g., 'button', 'input')")
    text_content: Optional[str] = Field(default=None, description="Text content of the element")
    attributes: dict[str, str] = Field(default_factory=dict, description="Element attributes")
    css_selector: Optional[str] = Field(default=None, description="CSS selector for the element")
    xpath: Optional[str] = Field(default=None, description="XPath selector for the element")
    bounding_box: Optional[dict[str, float]] = Field(default=None, description="Element position and size")
    is_visible: bool = Field(default=True, description="Whether element is visible")
    element_index: Optional[int] = Field(default=None, description="Browser-use element index")


class PageContext(BaseModel):
    """Context information about the current page state."""
    
    url: str = Field(description="Current page URL")
    title: str = Field(default="", description="Page title")
    timestamp: datetime = Field(default_factory=datetime.now, description="When this context was captured")
    viewport_size: Optional[dict[str, int]] = Field(default=None, description="Viewport dimensions")
    scroll_position: Optional[dict[str, int]] = Field(default=None, description="Current scroll position")


class TraceStep(BaseModel):
    """A single step in a workflow trace."""
    
    step_number: int = Field(description="Sequential step number")
    action_type: Literal[
        "click", "input", "navigate", "scroll", "select", 
        "hover", "wait", "screenshot", "extract", "custom"
    ] = Field(description="Type of action performed")
    
    # Action details
    action_data: dict[str, Any] = Field(default_factory=dict, description="Action-specific data")
    input_value: Optional[str] = Field(default=None, description="Input value for input/select actions")
    
    # Context
    page_context: PageContext = Field(description="Page state when action occurred")
    element_context: Optional[ElementContext] = Field(default=None, description="Target element context")
    
    # Metadata
    timestamp: datetime = Field(default_factory=datetime.now, description="When the action occurred")
    duration_ms: Optional[float] = Field(default=None, description="Action duration in milliseconds")
    success: bool = Field(default=True, description="Whether the action succeeded")
    error_message: Optional[str] = Field(default=None, description="Error message if action failed")
    
    # Screenshot reference
    screenshot_path: Optional[str] = Field(default=None, description="Path to screenshot taken after action")


class WorkflowTrace(BaseModel):
    """Complete trace of a workflow demonstration."""
    
    task_name: str = Field(description="Name of the task being demonstrated")
    run_number: int = Field(description="Run number for this task")
    
    # Workflow metadata
    description: Optional[str] = Field(default=None, description="Description of the workflow")
    start_url: Optional[str] = Field(default=None, description="Starting URL for the workflow")
    
    # Trace data
    steps: list[TraceStep] = Field(default_factory=list, description="Sequence of recorded steps")
    
    # Timing
    started_at: datetime = Field(default_factory=datetime.now, description="When recording started")
    completed_at: Optional[datetime] = Field(default=None, description="When recording completed")
    total_duration_ms: Optional[float] = Field(default=None, description="Total duration in milliseconds")
    
    # Status
    status: Literal["recording", "completed", "failed", "cancelled"] = Field(
        default="recording", 
        description="Current status of the trace"
    )
    
    def add_step(self, step: TraceStep) -> None:
        """Add a step to the trace."""
        self.steps.append(step)
    
    def complete(self) -> None:
        """Mark the trace as completed."""
        self.completed_at = datetime.now()
        if self.started_at:
            delta = self.completed_at - self.started_at
            self.total_duration_ms = delta.total_seconds() * 1000
        self.status = "completed"
    
    def fail(self, error: str) -> None:
        """Mark the trace as failed."""
        self.completed_at = datetime.now()
        self.status = "failed"
        if self.steps:
            self.steps[-1].error_message = error
            self.steps[-1].success = False
