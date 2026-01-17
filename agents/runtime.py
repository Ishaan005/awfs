"""
Agent Runtime for the Adaptive Workflow Synthesizer.

Provides runtime support for generated agents including:
- Retry logic with exponential backoff
- Fallback selector handling
- Conditional execution
- Error logging with DOM snapshot capture
- Element finding with multiple strategies
"""

import asyncio
import json
import logging
import os
import time
import traceback
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional

from browser_use import Agent, Browser
from pydantic import BaseModel

# Configure logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("awfs.agent.runtime")


# =============================================================================
# Data Classes
# =============================================================================

class StepStatus(str, Enum):
    """Status of a workflow step execution."""
    PENDING = "pending"
    RUNNING = "running"
    SUCCESS = "success"
    FAILED = "failed"
    SKIPPED = "skipped"
    RETRYING = "retrying"


@dataclass
class StepResult:
    """Result of executing a single workflow step."""
    step_id: str
    step_number: int
    status: StepStatus
    action_type: str
    semantic_intent: str
    started_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    duration_ms: Optional[float] = None
    retries: int = 0
    error_message: Optional[str] = None
    selector_used: Optional[str] = None
    fallback_used: bool = False
    dom_snapshot_path: Optional[str] = None
    screenshot_path: Optional[str] = None
    extracted_data: Optional[Any] = None
    
    def complete(self, status: StepStatus, error: Optional[str] = None):
        """Mark step as completed."""
        self.completed_at = datetime.now()
        self.status = status
        self.error_message = error
        if self.started_at:
            delta = self.completed_at - self.started_at
            self.duration_ms = delta.total_seconds() * 1000


@dataclass
class ExecutionContext:
    """Context for workflow execution."""
    workflow_id: str
    workflow_name: str
    variables: dict[str, Any] = field(default_factory=dict)
    step_results: list[StepResult] = field(default_factory=list)
    current_step: int = 0
    started_at: datetime = field(default_factory=datetime.now)
    completed_at: Optional[datetime] = None
    status: str = "running"
    error_log_dir: str = "./logs/errors"
    
    def get_variable(self, name: str, default: Any = None) -> Any:
        """Get a variable value."""
        return self.variables.get(name, default)
    
    def set_variable(self, name: str, value: Any) -> None:
        """Set a variable value."""
        self.variables[name] = value


# =============================================================================
# Retry and Recovery Logic
# =============================================================================

class RetryConfig:
    """Configuration for retry behavior."""
    
    def __init__(
        self,
        max_retries: int = 3,
        initial_delay_ms: int = 1000,
        max_delay_ms: int = 10000,
        backoff_multiplier: float = 2.0,
        retry_on_exceptions: tuple = (Exception,),
    ):
        self.max_retries = max_retries
        self.initial_delay_ms = initial_delay_ms
        self.max_delay_ms = max_delay_ms
        self.backoff_multiplier = backoff_multiplier
        self.retry_on_exceptions = retry_on_exceptions
    
    def get_delay(self, attempt: int) -> float:
        """Calculate delay for given attempt (in seconds)."""
        delay_ms = min(
            self.initial_delay_ms * (self.backoff_multiplier ** attempt),
            self.max_delay_ms
        )
        return delay_ms / 1000


async def retry_with_backoff(
    func: Callable,
    config: RetryConfig,
    step_result: StepResult,
    *args,
    **kwargs
) -> Any:
    """
    Execute a function with retry logic and exponential backoff.
    
    Args:
        func: Async function to execute
        config: Retry configuration
        step_result: StepResult to update with retry info
        *args, **kwargs: Arguments to pass to func
        
    Returns:
        Result of the function
        
    Raises:
        Last exception if all retries exhausted
    """
    last_exception: Optional[Exception] = None
    
    for attempt in range(config.max_retries + 1):
        try:
            step_result.retries = attempt
            if attempt > 0:
                step_result.status = StepStatus.RETRYING
                logger.info(f"Retry attempt {attempt}/{config.max_retries}")
            
            result = await func(*args, **kwargs)
            return result
            
        except config.retry_on_exceptions as e:
            last_exception = e
            logger.warning(f"Attempt {attempt + 1} failed: {e}")
            
            if attempt < config.max_retries:
                delay = config.get_delay(attempt)
                logger.info(f"Waiting {delay:.1f}s before retry...")
                await asyncio.sleep(delay)
            else:
                logger.error(f"All {config.max_retries + 1} attempts failed")
    
    # If we get here, we exhausted all retries and have an exception
    if last_exception is not None:
        raise last_exception
    
    # This should never happen, but if it does, raise a runtime error
    raise RuntimeError("Retry loop completed without success or exception")


# =============================================================================
# Element Finding with Fallback Selectors
# =============================================================================

class SelectorType(str, Enum):
    """Types of element selectors."""
    SEMANTIC = "semantic"
    CSS = "css"
    XPATH = "xpath"
    TEXT = "text"
    ARIA_LABEL = "aria_label"
    ROLE = "role"
    INDEX = "index"


@dataclass
class Selector:
    """A selector for finding elements."""
    selector_type: SelectorType
    value: str
    exact_match: bool = False


class ElementFinder:
    """
    Finds elements using multiple selector strategies with fallback.
    """
    
    def __init__(self, browser: Browser, page=None):
        self.browser = browser
        self.page = page
    
    async def find_element(
        self,
        selectors: list[Selector],
        timeout_ms: int = 5000,
    ) -> tuple[Any, Selector]:
        """
        Find an element using multiple selectors with fallback.
        
        Args:
            selectors: List of selectors to try in order
            timeout_ms: Timeout for each selector attempt
            
        Returns:
            Tuple of (element, selector_used)
            
        Raises:
            ElementNotFoundError if no selector finds the element
        """
        errors = []
        
        for selector in selectors:
            try:
                element = await self._find_with_selector(selector, timeout_ms)
                if element:
                    logger.debug(f"Found element with {selector.selector_type}: {selector.value}")
                    return element, selector
            except Exception as e:
                errors.append(f"{selector.selector_type}:{selector.value} -> {e}")
                continue
        
        error_msg = f"Element not found with any selector. Tried: {errors}"
        raise ElementNotFoundError(error_msg)
    
    async def _find_with_selector(
        self, 
        selector: Selector, 
        timeout_ms: int
    ) -> Optional[Any]:
        """Find element with a single selector."""
        page = self.page or await self.browser.get_current_page()
        
        if selector.selector_type == SelectorType.CSS:
            elements = await page.get_elements_by_css_selector(selector.value) # type: ignore
            return elements[0] if elements else None
            
        elif selector.selector_type == SelectorType.XPATH:
            # Use evaluate to find by XPath
            result = await page.evaluate(f''' 
                () => {{
                    const result = document.evaluate(
                        "{selector.value}",
                        document,
                        null,
                        XPathResult.FIRST_ORDERED_NODE_TYPE,
                        null
                    );
                    return result.singleNodeValue ? true : false;
                }}
            ''')
            if result:
                # Return a reference we can use
                return {"xpath": selector.value}
            return None
            
        elif selector.selector_type == SelectorType.TEXT:
            # Find by text content
            text = selector.value.replace('"', '\\"')
            if selector.exact_match:
                css = f'//*[text()="{text}"]'
            else:
                css = f'//*[contains(text(), "{text}")]'
            return await self._find_with_selector(
                Selector(SelectorType.XPATH, css), 
                timeout_ms
            )
            
        elif selector.selector_type == SelectorType.ARIA_LABEL:
            css = f'[aria-label="{selector.value}"]'
            return await self._find_with_selector(
                Selector(SelectorType.CSS, css),
                timeout_ms
            )
            
        elif selector.selector_type == SelectorType.ROLE:
            css = f'[role="{selector.value}"]'
            return await self._find_with_selector(
                Selector(SelectorType.CSS, css),
                timeout_ms
            )
            
        elif selector.selector_type == SelectorType.SEMANTIC:
            # Try multiple semantic approaches
            approaches = [
                Selector(SelectorType.ARIA_LABEL, selector.value),
                Selector(SelectorType.TEXT, selector.value),
                Selector(SelectorType.CSS, f'[name="{selector.value}"]'),
                Selector(SelectorType.CSS, f'[placeholder="{selector.value}"]'),
            ]
            for approach in approaches:
                try:
                    result = await self._find_with_selector(approach, timeout_ms // len(approaches))
                    if result:
                        return result
                except:
                    continue
            return None
            
        return None


class ElementNotFoundError(Exception):
    """Raised when an element cannot be found with any selector."""
    pass


# =============================================================================
# Conditional Execution
# =============================================================================

class ConditionEvaluator:
    """Evaluates conditions for conditional step execution."""
    
    def __init__(self, browser: Browser, page=None):
        self.browser = browser
        self.page = page
    
    async def evaluate(
        self,
        condition_type: str,
        target: str,
        value: Optional[str] = None,
        negate: bool = False,
    ) -> bool:
        """
        Evaluate a condition.
        
        Args:
            condition_type: Type of condition (element_exists, url_matches, etc.)
            target: Target of the condition
            value: Value to match against
            negate: Whether to negate the result
            
        Returns:
            Boolean result of the condition
        """
        result = False
        
        try:
            if condition_type == "element_exists":
                result = await self._element_exists(target)
            elif condition_type == "element_visible":
                result = await self._element_visible(target)
            elif condition_type == "url_matches":
                result = await self._url_matches(target)
            elif condition_type == "url_contains":
                result = await self._url_contains(target)
            elif condition_type == "text_contains":
                result = await self._text_contains(target, value or "")
            elif condition_type == "custom":
                result = await self._custom_condition(target)
            else:
                logger.warning(f"Unknown condition type: {condition_type}")
                result = True  # Default to true for unknown conditions
                
        except Exception as e:
            logger.error(f"Error evaluating condition: {e}")
            result = False
        
        return not result if negate else result
    
    async def _element_exists(self, selector: str) -> bool:
        """Check if element exists."""
        page = self.page or await self.browser.get_current_page()
        try:
            elements = await page.get_elements_by_css_selector(selector) # type: ignore
            return len(elements) > 0
        except:
            return False
    
    async def _element_visible(self, selector: str) -> bool:
        """Check if element is visible."""
        page = self.page or await self.browser.get_current_page()
        try:
            result = await page.evaluate(f'''
                () => {{
                    const el = document.querySelector("{selector}");
                    if (!el) return false;
                    const style = window.getComputedStyle(el);
                    return style.display !== 'none' && 
                           style.visibility !== 'hidden' && 
                           style.opacity !== '0';
                }}
            ''')
            return result
        except:
            return False
    
    async def _url_matches(self, pattern: str) -> bool:
        """Check if current URL matches pattern."""
        page = self.page or await self.browser.get_current_page()
        url = await page.get_url()
        import re
        return bool(re.match(pattern, url))
    
    async def _url_contains(self, substring: str) -> bool:
        """Check if current URL contains substring."""
        page = self.page or await self.browser.get_current_page()
        url = await page.get_url()
        return substring in url
    
    async def _text_contains(self, selector: str, text: str) -> bool:
        """Check if element text contains value."""
        page = self.page or await self.browser.get_current_page()
        try:
            result = await page.evaluate(f'''
                () => {{
                    const el = document.querySelector("{selector}");
                    if (!el) return false;
                    return el.textContent.includes("{text}");
                }}
            ''')
            return result
        except:
            return False
    
    async def _custom_condition(self, js_code: str) -> bool:
        """Evaluate custom JavaScript condition."""
        page = self.page or await self.browser.get_current_page()
        try:
            result = await page.evaluate(f'() => {{ return {js_code}; }}')
            return bool(result)
        except:
            return False


# =============================================================================
# Error Logging with DOM Snapshot
# =============================================================================

class ErrorLogger:
    """
    Logs errors with DOM snapshots and screenshots for debugging.
    """
    
    def __init__(
        self,
        log_dir: str = "./logs/errors",
        capture_screenshots: bool = True,
        capture_dom: bool = True,
    ):
        self.log_dir = Path(log_dir)
        self.capture_screenshots = capture_screenshots
        self.capture_dom = capture_dom
        self.log_dir.mkdir(parents=True, exist_ok=True)
    
    async def log_error(
        self,
        browser: Browser,
        step_result: StepResult,
        error: Exception,
        context: ExecutionContext,
    ) -> dict[str, str]:
        """
        Log an error with full context.
        
        Args:
            browser: Browser instance
            step_result: Current step result
            error: The exception that occurred
            context: Execution context
            
        Returns:
            Dict with paths to captured files
        """
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        prefix = f"{context.workflow_id}_{step_result.step_id}_{timestamp}"
        
        paths = {}
        
        # Capture DOM snapshot
        if self.capture_dom:
            dom_path = await self._capture_dom_snapshot(browser, prefix)
            if dom_path:
                paths["dom_snapshot"] = dom_path
                step_result.dom_snapshot_path = dom_path
        
        # Capture screenshot
        if self.capture_screenshots:
            screenshot_path = await self._capture_screenshot(browser, prefix)
            if screenshot_path:
                paths["screenshot"] = screenshot_path
                step_result.screenshot_path = screenshot_path
        
        # Write error log
        error_log_path = self.log_dir / f"{prefix}_error.json"
        error_data = {
            "timestamp": timestamp,
            "workflow_id": context.workflow_id,
            "workflow_name": context.workflow_name,
            "step_id": step_result.step_id,
            "step_number": step_result.step_number,
            "action_type": step_result.action_type,
            "semantic_intent": step_result.semantic_intent,
            "error_type": type(error).__name__,
            "error_message": str(error),
            "traceback": traceback.format_exc(),
            "retries": step_result.retries,
            "variables": context.variables,
            "paths": paths,
        }
        
        with open(error_log_path, "w") as f:
            json.dump(error_data, f, indent=2, default=str)
        
        paths["error_log"] = str(error_log_path)
        logger.error(f"Error logged to: {error_log_path}")
        
        return paths
    
    async def _capture_dom_snapshot(self, browser: Browser, prefix: str) -> Optional[str]:
        """Capture current DOM state."""
        try:
            page = await browser.get_current_page()
            
            # Get full HTML
            html = await page.evaluate('() => document.documentElement.outerHTML')
            
            # Get page info
            url = await page.get_url()
            title = await page.get_title()
            
            snapshot = {
                "url": url,
                "title": title,
                "html": html,
                "timestamp": datetime.now().isoformat(),
            }
            
            dom_path = self.log_dir / f"{prefix}_dom.json"
            with open(dom_path, "w") as f:
                json.dump(snapshot, f, indent=2)
            
            return str(dom_path)
            
        except Exception as e:
            logger.warning(f"Failed to capture DOM snapshot: {e}")
            return None
    
    async def _capture_screenshot(self, browser: Browser, prefix: str) -> Optional[str]:
        """Capture screenshot of current page."""
        try:
            page = await browser.get_current_page()
            
            screenshot_path = self.log_dir / f"{prefix}_screenshot.png"
            screenshot_data = await page.screenshot()
            
            # screenshot_data is base64 encoded
            import base64
            with open(screenshot_path, "wb") as f:
                f.write(base64.b64decode(screenshot_data))
            
            return str(screenshot_path)
            
        except Exception as e:
            logger.warning(f"Failed to capture screenshot: {e}")
            return None


# =============================================================================
# Workflow Executor
# =============================================================================

class WorkflowExecutor:
    """
    Executes a generated workflow with full guardrails and recovery.
    """
    
    def __init__(
        self,
        browser: Browser,
        retry_config: Optional[RetryConfig] = None,
        error_logger: Optional[ErrorLogger] = None,
    ):
        self.browser = browser
        self.retry_config = retry_config or RetryConfig()
        self.error_logger = error_logger or ErrorLogger()
        self.element_finder = ElementFinder(browser)
        self.condition_evaluator = ConditionEvaluator(browser)
    
    async def execute_step(
        self,
        step: dict[str, Any],
        context: ExecutionContext,
    ) -> StepResult:
        """
        Execute a single workflow step with retry and fallback.
        
        Args:
            step: Step definition dictionary
            context: Execution context
            
        Returns:
            StepResult with execution outcome
        """
        step_result = StepResult(
            step_id=step.get("step_id", f"step-{context.current_step}"),
            step_number=step.get("step_number", context.current_step),
            status=StepStatus.RUNNING,
            action_type=step.get("action_type", "unknown"),
            semantic_intent=step.get("semantic_intent", ""),
        )
        
        try:
            # Check if step should be skipped (optional with condition)
            if step.get("is_optional") and step.get("optional_condition"):
                cond = step["optional_condition"]
                should_run = await self.condition_evaluator.evaluate(
                    condition_type=cond.get("condition_type", "element_exists"),
                    target=cond.get("target", ""),
                    value=cond.get("value"),
                    negate=cond.get("negate", False),
                )
                if not should_run:
                    logger.info(f"Skipping optional step {step_result.step_id}: condition not met")
                    step_result.complete(StepStatus.SKIPPED)
                    return step_result
            
            # Execute with retry
            await retry_with_backoff(
                self._execute_action,
                self.retry_config,
                step_result,
                step,
                context,
                step_result,
            )
            
            step_result.complete(StepStatus.SUCCESS)
            
        except Exception as e:
            logger.error(f"Step {step_result.step_id} failed: {e}")
            
            # Try fallback actions
            fallbacks = step.get("fallback_actions", [])
            for fallback in fallbacks:
                try:
                    logger.info(f"Trying fallback: {fallback.get('description', 'unknown')}")
                    await self._execute_fallback(fallback, context)
                    step_result.fallback_used = True
                    step_result.complete(StepStatus.SUCCESS)
                    return step_result
                except Exception as fb_error:
                    logger.warning(f"Fallback failed: {fb_error}")
                    continue
            
            # Log error with snapshot
            await self.error_logger.log_error(
                self.browser,
                step_result,
                e,
                context,
            )
            
            step_result.complete(StepStatus.FAILED, str(e))
        
        return step_result
    
    async def _execute_action(
        self,
        step: dict[str, Any],
        context: ExecutionContext,
        step_result: StepResult,
    ) -> None:
        """Execute the actual action for a step."""
        action_type = step.get("action_type", "")
        page = await self.browser.get_current_page()
        
        # Build selectors from selector_strategy
        selector_config = step.get("selector_strategy", {})
        selectors = self._build_selectors(selector_config)
        
        if action_type == "navigate":
            url = step.get("target_url") or step.get("input_value")
            if url:
                # Substitute variables
                url = self._substitute_variables(url, context)
                await page.goto(url)
                
        elif action_type == "click":
            if selectors:
                element, selector_used = await self.element_finder.find_element(selectors)
                step_result.selector_used = f"{selector_used.selector_type}:{selector_used.value}"
                await element.click()
            else:
                raise ValueError("No selector provided for click action")
                
        elif action_type == "input":
            if selectors:
                element, selector_used = await self.element_finder.find_element(selectors)
                step_result.selector_used = f"{selector_used.selector_type}:{selector_used.value}"
                
                # Get input value (from variable or static)
                value = step.get("input_value", "")
                if step.get("input_variable"):
                    value = context.get_variable(step["input_variable"], value)
                value = self._substitute_variables(value, context)
                
                await element.fill(value)
            else:
                raise ValueError("No selector provided for input action")
                
        elif action_type == "select":
            if selectors:
                element, selector_used = await self.element_finder.find_element(selectors)
                step_result.selector_used = f"{selector_used.selector_type}:{selector_used.value}"
                
                value = step.get("input_value", "")
                if step.get("input_variable"):
                    value = context.get_variable(step["input_variable"], value)
                    
                await element.select_option(value)
                
        elif action_type == "scroll":
            direction = step.get("input_value", "down")
            if direction == "down":
                await page.evaluate('() => window.scrollBy(0, 500)')
            elif direction == "up":
                await page.evaluate('() => window.scrollBy(0, -500)')
                
        elif action_type == "wait":
            wait_time = float(step.get("input_value", "1"))
            await asyncio.sleep(wait_time)
            
        elif action_type == "extract":
            if selectors:
                element, selector_used = await self.element_finder.find_element(selectors)
                step_result.selector_used = f"{selector_used.selector_type}:{selector_used.value}"
                
                # Extract text content
                text = await element.text_content()
                step_result.extracted_data = text
                
                # Store in variable if specified
                if step.get("input_variable"):
                    context.set_variable(step["input_variable"], text)
                    
        elif action_type == "hover":
            if selectors:
                element, selector_used = await self.element_finder.find_element(selectors)
                step_result.selector_used = f"{selector_used.selector_type}:{selector_used.value}"
                await element.hover()
                
        else:
            logger.warning(f"Unknown action type: {action_type}")
    
    async def _execute_fallback(
        self,
        fallback: dict[str, Any],
        context: ExecutionContext,
    ) -> None:
        """Execute a fallback action."""
        action_type = fallback.get("action_type", "")
        page = await self.browser.get_current_page()
        
        if action_type == "click":
            selector = fallback.get("selector", {})
            css = selector.get("css_selector")
            if css:
                elements = await page.get_elements_by_css_selector(css)
                if elements:
                    await elements[0].click()
                    return
            raise ElementNotFoundError("Fallback selector not found")
            
        elif action_type == "wait":
            await asyncio.sleep(2)
            
        elif action_type == "navigate":
            url = fallback.get("input_value")
            if url:
                await page.goto(url)
    
    def _build_selectors(self, selector_config: dict) -> list[Selector]:
        """Build list of selectors from configuration."""
        selectors = []
        
        # Primary selector
        primary = selector_config.get("primary_strategy", "semantic")
        
        if primary == "semantic" and selector_config.get("semantic_name"):
            selectors.append(Selector(SelectorType.SEMANTIC, selector_config["semantic_name"]))
        elif primary == "css" and selector_config.get("css_selector"):
            selectors.append(Selector(SelectorType.CSS, selector_config["css_selector"]))
        elif primary == "xpath" and selector_config.get("xpath"):
            selectors.append(Selector(SelectorType.XPATH, selector_config["xpath"]))
        elif primary == "text_content" and selector_config.get("text_match"):
            selectors.append(Selector(SelectorType.TEXT, selector_config["text_match"]))
        elif primary == "aria_label" and selector_config.get("aria_label"):
            selectors.append(Selector(SelectorType.ARIA_LABEL, selector_config["aria_label"]))
        elif primary == "role" and selector_config.get("role"):
            selectors.append(Selector(SelectorType.ROLE, selector_config["role"]))
        
        # Fallback selectors
        for fallback_strategy in selector_config.get("fallback_strategies", []):
            if fallback_strategy == "css" and selector_config.get("css_selector"):
                selectors.append(Selector(SelectorType.CSS, selector_config["css_selector"]))
            elif fallback_strategy == "xpath" and selector_config.get("xpath"):
                selectors.append(Selector(SelectorType.XPATH, selector_config["xpath"]))
            elif fallback_strategy == "text_content" and selector_config.get("text_match"):
                selectors.append(Selector(SelectorType.TEXT, selector_config["text_match"]))
            elif fallback_strategy == "aria_label" and selector_config.get("aria_label"):
                selectors.append(Selector(SelectorType.ARIA_LABEL, selector_config["aria_label"]))
        
        return selectors
    
    def _substitute_variables(self, text: str, context: ExecutionContext) -> str:
        """Substitute ${variable} placeholders in text."""
        if not text or "${" not in text:
            return text
        
        import re
        pattern = r'\$\{(\w+)\}'
        
        def replacer(match):
            var_name = match.group(1)
            return str(context.get_variable(var_name, match.group(0)))
        
        return re.sub(pattern, replacer, text)
