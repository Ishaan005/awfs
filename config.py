"""
Configuration loader for the Adaptive Workflow Synthesizer.

Loads environment variables from .env file and provides access 
to configuration settings throughout the application.
"""

import os
from typing import Literal, Optional
from dotenv import load_dotenv

# Load environment variables from .env file
load_dotenv()


class Config:
    """Application configuration loaded from environment variables."""
    
    def __init__(self):
        # LLM Configuration
        self.llm_api_key: str = os.getenv("LLM_API_KEY", "")
        self.llm_model: str = os.getenv("LLM_MODEL", "gpt-4o-mini")
        
        # Browser-Use specific API key (optional, enables ChatBrowserUse)
        self.browser_use_api_key: str = os.getenv("BROWSER_USE_API_KEY", "")
        
        # OpenAI API key (alternative to LLM_API_KEY)
        self.openai_api_key: str = os.getenv("OPENAI_API_KEY", self.llm_api_key)
        
        # Browser Configuration
        browser_type_env = os.getenv("BROWSER_TYPE", "chromium")
        if browser_type_env not in ("chromium", "firefox", "webkit"):
            browser_type_env = "chromium"
        self.browser_type: Literal["chromium", "firefox", "webkit"] = browser_type_env  # type: ignore
        
        # Headless mode (convert string to boolean)
        headless_str = os.getenv("HEADLESS", "false").lower()
        self.headless: bool = headless_str in ("true", "1", "yes")
        
        # Traces directory
        self.traces_dir: str = os.getenv("TRACES_DIR", "./traces")
        
        # Workflows directory  
        self.workflows_dir: str = os.getenv("WORKFLOWS_DIR", "./workflows")
        
        # Legacy uppercase aliases for backward compatibility
        self.LLM_API_KEY = self.llm_api_key
        self.BROWSER_TYPE = self.browser_type
        self.HEADLESS = self.headless
    
    @property
    def has_llm_key(self) -> bool:
        """Check if any LLM API key is configured."""
        return bool(self.llm_api_key or self.browser_use_api_key or self.openai_api_key)
    
    def validate(self) -> bool:
        """Validate that required configuration is present."""
        if not self.has_llm_key:
            print("⚠️  Warning: No LLM API key set (LLM_API_KEY, BROWSER_USE_API_KEY, or OPENAI_API_KEY)")
            return False
        
        if self.browser_type not in ("chromium", "firefox", "webkit"):
            print(f"⚠️  Warning: Invalid BROWSER_TYPE: {self.browser_type}")
            return False
        
        return True
    
    def get_effective_api_key(self) -> Optional[str]:
        """Get the first available API key."""
        return self.browser_use_api_key or self.openai_api_key or self.llm_api_key or None


# Global configuration instance
config = Config()
