"""
Trace Recorder for the Adaptive Workflow Synthesizer.

Records browser interactions and saves them as structured traces.
"""

import asyncio
import json
import os
import time
from datetime import datetime
from pathlib import Path
from typing import Any, Optional

from browser_use import Agent, Browser
from browser_use.agent.views import AgentHistoryList

from config import config
from traces.models import (
    ElementContext,
    PageContext,
    TraceStep,
    WorkflowTrace,
)


class TraceRecorder:
    """
    Records browser workflow demonstrations.
    
    Captures user actions, DOM context, and element selectors
    to create reusable workflow traces.
    """
    
    def __init__(
        self,
        task_name: str,
        traces_dir: str = "./traces",
        capture_screenshots: bool = True,
    ):
        self.task_name = task_name
        self.traces_dir = Path(traces_dir)
        self.capture_screenshots = capture_screenshots
        
        # Ensure traces directory exists
        self.traces_dir.mkdir(parents=True, exist_ok=True)
        
        # Initialize state
        self.browser: Optional[Browser] = None
        self.current_trace: Optional[WorkflowTrace] = None
        self.step_counter = 0
        self.recording = False
        
        # Determine run number
        self.run_number = self._get_next_run_number()
    
    def _get_next_run_number(self) -> int:
        """Get the next available run number for this task."""
        existing_files = list(self.traces_dir.glob(f"{self.task_name}_run*.json"))
        if not existing_files:
            return 1
        
        run_numbers = []
        for f in existing_files:
            try:
                # Extract run number from filename like "task_name_run3.json"
                name = f.stem  # Remove .json
                run_part = name.split("_run")[-1]
                run_numbers.append(int(run_part))
            except (ValueError, IndexError):
                continue
        
        return max(run_numbers, default=0) + 1
    
    def _get_trace_filepath(self) -> Path:
        """Get the filepath for the current trace."""
        filename = f"{self.task_name}_run{self.run_number}.json"
        return self.traces_dir / filename
    
    def _get_screenshot_dir(self) -> Path:
        """Get the directory for screenshots."""
        screenshot_dir = self.traces_dir / f"{self.task_name}_run{self.run_number}_screenshots"
        screenshot_dir.mkdir(parents=True, exist_ok=True)
        return screenshot_dir
    
    async def _capture_page_context(self) -> PageContext:
        """Capture current page context."""
        if not self.browser:
            return PageContext(url="about:blank", title="")
        
        try:
            url = await self.browser.get_current_page_url() or "about:blank"
            title = await self.browser.get_current_page_title() or ""
            
            return PageContext(
                url=url,
                title=title,
                timestamp=datetime.now(),
            )
        except Exception as e:
            print(f"Warning: Could not capture page context: {e}")
            return PageContext(url="unknown", title="")
    
    async def _capture_element_context(
        self, 
        element_index: Optional[int] = None,
        selector: Optional[str] = None,
    ) -> Optional[ElementContext]:
        """Capture context about an element."""
        if element_index is None and selector is None:
            return None
        
        try:
            # Basic element context
            return ElementContext(
                tag_name="unknown",
                element_index=element_index,
                css_selector=selector,
            )
        except Exception as e:
            print(f"Warning: Could not capture element context: {e}")
            return None
    
    async def record_step(
        self,
        action_type: str,
        action_data: dict[str, Any],
        element_index: Optional[int] = None,
        input_value: Optional[str] = None,
        success: bool = True,
        error_message: Optional[str] = None,
    ) -> TraceStep:
        """Record a single step in the workflow."""
        self.step_counter += 1
        start_time = time.time()
        
        # Capture contexts
        page_context = await self._capture_page_context()
        element_context = await self._capture_element_context(element_index=element_index)
        
        # Create step
        step = TraceStep(
            step_number=self.step_counter,
            action_type=action_type, # type: ignore
            action_data=action_data,
            input_value=input_value,
            page_context=page_context,
            element_context=element_context,
            timestamp=datetime.now(),
            duration_ms=(time.time() - start_time) * 1000,
            success=success,
            error_message=error_message,
        )
        
        # Add to trace
        if self.current_trace:
            self.current_trace.add_step(step)
            # Auto-save after each step
            self._save_trace()
        
        return step
    
    def _save_trace(self) -> None:
        """Save the current trace to disk."""
        if not self.current_trace:
            return
        
        filepath = self._get_trace_filepath()
        
        # Convert to JSON-serializable dict
        trace_dict = self.current_trace.model_dump(mode="json")
        
        with open(filepath, "w", encoding="utf-8") as f:
            json.dump(trace_dict, f, indent=2, default=str)
    
    async def start_recording(
        self, 
        start_url: Optional[str] = None,
        description: Optional[str] = None,
    ) -> None:
        """Start recording a new trace."""
        print(f"\n🎬 Starting trace recording: {self.task_name} (Run {self.run_number})")
        
        # Initialize trace
        self.current_trace = WorkflowTrace(
            task_name=self.task_name,
            run_number=self.run_number,
            description=description,
            start_url=start_url,
            started_at=datetime.now(),
            status="recording",
        )
        
        # Initialize browser
        self.browser = Browser(
            headless=config.HEADLESS,
        )
        await self.browser.start()
        
        self.recording = True
        self.step_counter = 0
        
        # Navigate to start URL if provided
        if start_url:
            await self.record_step(
                action_type="navigate",
                action_data={"url": start_url},
            )
        
        print(f"📁 Trace will be saved to: {self._get_trace_filepath()}")
    
    async def stop_recording(self) -> WorkflowTrace:
        """Stop recording and finalize the trace."""
        print("\n🛑 Stopping trace recording...")
        
        self.recording = False
        
        if self.current_trace:
            self.current_trace.complete()
            self._save_trace()
        
        # Close browser
        if self.browser:
            await self.browser.stop()
            self.browser = None
        
        trace = self.current_trace
        self.current_trace = None
        
        if trace:
            print(f"✅ Trace saved: {self._get_trace_filepath()}")
            print(f"   Total steps: {len(trace.steps)}")
            print(f"   Duration: {trace.total_duration_ms:.0f}ms")
        
        return trace # type: ignore
    
    async def record_from_agent_history(
        self, 
        history: AgentHistoryList,
    ) -> None:
        """
        Record steps from an agent's execution history.
        
        This extracts actions from browser-use agent history
        and converts them to trace steps.
        """
        for i, action in enumerate(history.model_actions()):
            action_name = action.__class__.__name__ if action else "unknown"
            action_dict = action.model_dump() if hasattr(action, "model_dump") else {} # type: ignore
            
            # Map browser-use actions to trace action types
            action_type_map = {
                "ClickElementAction": "click",
                "InputTextAction": "input",
                "GoToUrlAction": "navigate",
                "ScrollAction": "scroll",
                "SelectOptionAction": "select",
                "ExtractAction": "extract",
                "WaitAction": "wait",
                "ScreenshotAction": "screenshot",
            }
            
            action_type = action_type_map.get(action_name, "custom")
            
            # Extract relevant data
            element_index = action_dict.get("index")
            input_value = action_dict.get("text") or action_dict.get("value")
            
            await self.record_step(
                action_type=action_type,
                action_data=action_dict,
                element_index=element_index,
                input_value=input_value,
            )


class InteractiveRecorder(TraceRecorder):
    """
    Interactive trace recorder for manual demonstrations.
    
    Provides a user-controlled recording session where
    the user can perform actions and have them recorded.
    """
    
    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self._stop_requested = False
    
    async def run_interactive_session(
        self,
        start_url: Optional[str] = None,
        description: Optional[str] = None,
    ) -> WorkflowTrace:
        """
        Run an interactive recording session.
        
        The user performs actions in the browser while
        we observe and record them.
        """
        await self.start_recording(start_url=start_url, description=description)
        
        print("\n" + "="*60)
        print("🎯 INTERACTIVE RECORDING SESSION")
        print("="*60)
        print(f"Task: {self.task_name}")
        print(f"Run: {self.run_number}")
        if start_url:
            print(f"Start URL: {start_url}")
        print("\nInstructions:")
        print("  1. Perform your workflow in the browser window")
        print("  2. The agent will observe and record your actions")
        print("  3. Type 'done' when finished, or 'cancel' to abort")
        print("="*60 + "\n")
        
        # Create an agent to observe actions
        # We use a simple task that just waits for user input
        try:
            while not self._stop_requested:
                user_input = await asyncio.get_event_loop().run_in_executor(
                    None, 
                    lambda: input("\n📝 Describe your next action (or 'done'/'cancel'): ").strip()
                )
                
                if user_input.lower() == "done":
                    print("\n✅ Recording completed by user")
                    break
                elif user_input.lower() == "cancel":
                    print("\n❌ Recording cancelled by user")
                    if self.current_trace:
                        self.current_trace.status = "cancelled"
                    break
                elif user_input:
                    # Record user-described action
                    page_context = await self._capture_page_context()
                    
                    # Parse user input to determine action type
                    action_type = "custom"
                    action_data = {"user_description": user_input}
                    
                    if "click" in user_input.lower():
                        action_type = "click"
                    elif "type" in user_input.lower() or "enter" in user_input.lower() or "input" in user_input.lower():
                        action_type = "input"
                    elif "scroll" in user_input.lower():
                        action_type = "scroll"
                    elif "go to" in user_input.lower() or "navigate" in user_input.lower():
                        action_type = "navigate"
                    elif "select" in user_input.lower():
                        action_type = "select"
                    
                    await self.record_step(
                        action_type=action_type,
                        action_data=action_data,
                    )
                    
                    print(f"   ✓ Recorded: {action_type} - {user_input[:50]}...")
        
        except KeyboardInterrupt:
            print("\n\n⚠️ Recording interrupted by user")
            if self.current_trace:
                self.current_trace.status = "cancelled"
        
        return await self.stop_recording()
    
    def request_stop(self) -> None:
        """Request to stop the recording session."""
        self._stop_requested = True


class AgentRecorder(TraceRecorder):
    """
    Agent-based trace recorder using browser-use Agent.
    
    Uses ChatBrowserUse to perform a task automatically and
    records the execution as a trace for synthesis.
    """
    
    async def run_agent_session(
        self,
        task: str,
        start_url: Optional[str] = None,
        max_steps: int = 50,
        use_real_browser: bool = False,
    ) -> WorkflowTrace:
        """
        Run an agent to perform the task and record its actions.
        
        This uses browser-use's Agent with ChatBrowserUse to
        execute the task and captures the history as a trace.
        
        Args:
            task: Natural language description of what to do
            start_url: Optional URL to start from
            max_steps: Maximum steps the agent can take
            use_real_browser: If True, connects to your real Chrome profile
                              (preserves logins, cookies, etc.)
            
        Returns:
            WorkflowTrace with the recorded steps
        """
        from browser_use import Agent, Browser, ChatBrowserUse
        import platform
        
        print("\n" + "="*60)
        print("🤖 AGENT RECORDING SESSION")
        print("="*60)
        print(f"Task: {self.task_name}")
        print(f"Run: {self.run_number}")
        print(f"Agent Task: {task}")
        if start_url:
            print(f"Start URL: {start_url}")
        if use_real_browser:
            print(f"🔐 Using real Chrome profile (preserves logins)")
        print("="*60 + "\n")
        
        # Initialize trace
        self.current_trace = WorkflowTrace(
            task_name=self.task_name,
            run_number=self.run_number,
            description=task,
            start_url=start_url,
            started_at=datetime.now(),
            status="recording",
        )
        
        # Initialize browser
        if use_real_browser:
            # Connect to real Chrome profile for authenticated sessions
            system = platform.system()
            if system == "Darwin":  # macOS
                executable_path = '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome'
                user_data_dir = '~/Library/Application Support/Google/Chrome'
            elif system == "Windows":
                executable_path = 'C:\\Program Files\\Google\\Chrome\\Application\\chrome.exe'
                user_data_dir = '%LOCALAPPDATA%\\Google\\Chrome\\User Data'
            else:  # Linux
                executable_path = '/usr/bin/google-chrome'
                user_data_dir = '~/.config/google-chrome'
            
            print("⚠️  Please close Chrome completely before continuing...")
            print("   (Press Enter when Chrome is closed)")
            await asyncio.get_event_loop().run_in_executor(None, input)
            
            browser = Browser(
                executable_path=executable_path,
                user_data_dir=user_data_dir,
                profile_directory='Default',
                headless=False,  # Real browser always visible
            )
        else:
            browser = Browser(headless=config.HEADLESS)
        
        try:
            # Create agent with ChatBrowserUse
            llm = ChatBrowserUse()
            
            # Build initial actions to navigate to start URL
            initial_actions = None
            if start_url:
                from browser_use.agent.views import ActionModel
                # Create a navigate action to start at the URL
                initial_actions = [
                    {"navigate": {"url": start_url}}
                ]
            
            agent = Agent(
                task=task,
                llm=llm,
                browser=browser,
                initial_actions=initial_actions,
            )
            
            print("🚀 Starting agent...")
            
            # Run the agent
            history = await agent.run(max_steps=max_steps)
            
            # Record steps from agent history
            print("\n📝 Recording steps from agent history...")
            
            # model_actions() returns a list of dicts, where each dict has the action type as a key
            # e.g., {"send_keys": {"keys": "Tab"}, "interacted_element": null}
            # or {"input_text": {"index": 5, "text": "hello"}, "interacted_element": {...}}
            for action_dict in history.model_actions():
                if action_dict is None:
                    continue
                
                # Debug: print what we're getting
                print(f"   Raw action dict: {action_dict}")
                    
                # Map browser-use action keys to trace action types
                # browser-use uses snake_case keys like "send_keys", "input_text", "click_element"
                action_type_map = {
                    "click_element": "click",
                    "click": "click",
                    "input_text": "input",
                    "input": "input", 
                    "go_to_url": "navigate",
                    "navigate": "navigate",
                    "scroll": "scroll",
                    "select_option": "select",
                    "select_dropdown_option": "select",
                    "extract": "extract",
                    "extract_content": "extract",
                    "wait": "wait",
                    "screenshot": "screenshot",
                    "search": "navigate",
                    "send_keys": "keyboard",  # For keyboard shortcuts like Tab, Enter, etc.
                    "done": "done",
                    "switch_tab": "switch_tab",
                    "close_tab": "close_tab",
                    "upload_file": "upload",
                    "get_dropdown_options": "extract",
                }
                
                # Find the action type by looking for known action keys in the dict
                action_type = "custom"
                action_data = {}
                
                for key in action_dict.keys():
                    if key == "interacted_element":
                        continue  # Skip this metadata key
                    if key in action_type_map:
                        action_type = action_type_map[key]
                        action_data = action_dict.get(key, {})
                        if isinstance(action_data, dict):
                            # Keep as dict
                            pass
                        else:
                            # Wrap primitive values
                            action_data = {"value": action_data}
                        break
                
                # Skip 'done' actions as they're not real workflow steps
                if action_type == "done":
                    continue
                
                # Include interacted_element info if available
                interacted_element = action_dict.get("interacted_element")
                if interacted_element:
                    action_data["interacted_element"] = interacted_element
                
                # Extract relevant data
                element_index = action_data.get("index")
                input_value = action_data.get("text") or action_data.get("keys") or action_data.get("value")
                url = action_data.get("url")
                
                # Build element context if we have an index
                element_context = None
                if element_index is not None:
                    element_context = ElementContext(
                        tag_name="element",
                        element_index=element_index,
                    )
                
                # Build page context
                page_context = PageContext(
                    url=url or start_url or "unknown",
                    title="",
                    timestamp=datetime.now(),
                )
                
                # Create step
                self.step_counter += 1
                step = TraceStep(
                    step_number=self.step_counter,
                    action_type=action_type,  # type: ignore
                    action_data=action_dict,
                    input_value=input_value,
                    page_context=page_context,
                    element_context=element_context,
                    timestamp=datetime.now(),
                    success=True,
                )
                
                self.current_trace.add_step(step)
                print(f"   ✅ Step {self.step_counter}: {action_type}")
            
            # Mark as completed
            if history.is_done():
                self.current_trace.status = "completed"
                print(f"\n✅ Agent completed task successfully!")
            else:
                self.current_trace.status = "incomplete"
                print(f"\n⚠️ Agent did not complete (max_steps reached or error)")
            
            # Get final result if available
            final_result = history.final_result()
            if final_result:
                print(f"📋 Final result: {final_result[:200]}...")
            
        except Exception as e:
            print(f"\n❌ Error during agent execution: {e}")
            if self.current_trace:
                self.current_trace.status = "error"
                self.current_trace.error_message = str(e)
        
        finally:
            # Save trace
            if self.current_trace:
                self.current_trace.complete()
                self._save_trace()
            
            # Close browser
            await browser.stop()
        
        trace = self.current_trace
        self.current_trace = None
        
        if trace:
            print(f"\n💾 Trace saved: {self._get_trace_filepath()}")
            print(f"   Total steps: {len(trace.steps)}")
        
        return trace  # type: ignore


def load_trace(filepath: str) -> WorkflowTrace:
    """Load a trace from a JSON file."""
    with open(filepath, "r", encoding="utf-8") as f:
        data = json.load(f)
    return WorkflowTrace.model_validate(data)


def list_traces(traces_dir: str = "./traces") -> list[dict[str, Any]]:
    """List all available traces in the traces directory."""
    traces_path = Path(traces_dir)
    if not traces_path.exists():
        return []
    
    traces = []
    for filepath in traces_path.glob("*.json"):
        try:
            trace = load_trace(str(filepath))
            traces.append({
                "filename": filepath.name,
                "task_name": trace.task_name,
                "run_number": trace.run_number,
                "status": trace.status,
                "steps": len(trace.steps),
                "started_at": trace.started_at,
            })
        except Exception as e:
            print(f"Warning: Could not load trace {filepath}: {e}")
    
    return sorted(traces, key=lambda x: (x["task_name"], x["run_number"]))
