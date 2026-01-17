"""Test the synthesis step in isolation."""

import asyncio
import traceback
from workflow.synthesizer import WorkflowSynthesizer
from workflow.normalizer import normalize_trace
from traces.models import WorkflowTrace, TraceStep, PageContext, ElementContext
from datetime import datetime


def create_test_trace():
    """Create a simple test trace."""
    steps = [
        TraceStep(
            step_number=1,
            action_type="navigate",
            action_data={"url": "https://example.com/apply"},
            input_value=None,
            page_context=PageContext(url="https://example.com", title="Job Application"),
            element_context=None,
        ),
        TraceStep(
            step_number=2,
            action_type="input",
            action_data={"value": "John"},
            input_value="John",
            page_context=PageContext(url="https://example.com/apply", title="Job Application"),
            element_context=ElementContext(
                tag_name="input",
                css_selector="#first-name",
                text_content=None,
                attributes={"name": "first_name", "placeholder": "First Name"}
            ),
        ),
        TraceStep(
            step_number=3,
            action_type="click",
            action_data={},
            input_value=None,
            page_context=PageContext(url="https://example.com/apply", title="Job Application"),
            element_context=ElementContext(
                tag_name="button",
                css_selector="#submit",
                text_content="Submit Application",
                attributes={"type": "submit"}
            ),
        ),
    ]
    
    return WorkflowTrace(
        task_name="test_job_application",
        run_number=1,
        description="Test job application workflow",
        start_url="https://example.com/apply",
        steps=steps,
        status="completed"
    )


async def main():
    print("Creating test trace...")
    trace = create_test_trace()
    print(f"  Created trace with {len(trace.steps)} steps")
    
    print("\nNormalizing trace...")
    normalized = normalize_trace(trace)
    print(f"  Normalized trace with {len(normalized.steps)} steps")
    
    print("\nInitializing synthesizer...")
    synth = WorkflowSynthesizer()
    
    print("\nCalling synthesize...")
    try:
        result = await synth.synthesize([normalized], "test_job_application")
        print(f"\nSUCCESS! Workflow created:")
        print(f"  Name: {result.name}")
        print(f"  Steps: {len(result.steps)}")
        print(f"  Variables: {len(result.variables)}")
    except Exception as e:
        print(f"\nERROR: {e}")
        traceback.print_exc()


if __name__ == "__main__":
    asyncio.run(main())
