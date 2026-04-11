#!/usr/bin/env python3
"""
Main AI Agent REPL - UNIVERSAL EDIT EDITION
Features:
- Memory (Chat History)
- Smart JSON Editing (No more broken configs)
- Surgical Text Editing (Find & Replace for code)
- Full Git Workflow (Init, Add, Commit, Push)
"""
import os
import json
import logging
import requests
from datetime import datetime
from pathlib import Path
from typing import Dict, Any, List
from dotenv import load_dotenv
from google import genai

# Import Tools
from tools.filesystem import FilesystemTool
from tools.git_tools import GitTool
from tools.web_tools import WebTool
from tools.system_tools import SystemTool
from tools.safe_automation import SafeAutomationTool
from tools.email_tools import EmailTool
from tools.db_tool import DBTool
from tools.input_control import InputControlTool

# Configure logging
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(LOG_DIR / "actions.log"),
        logging.StreamHandler()
    ]
)
logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Permissions schema validation
# ---------------------------------------------------------------------------
_PERMISSIONS_ALLOWED_KEYS = {
    "allow_input_control",
    "email_enabled",
    "allowed_email_recipients",
    "allowed_paths",
    "allowed_git_repos",
    "allow_shell",
    "allow_web",
    "allow_db",
    "allow_safe_automation",
}

_TASK_DESCRIPTION_MAX_LEN = 4096


def _validate_permissions(raw: Any) -> Dict[str, Any]:
    """Validate and sanitize the permissions dict loaded from permissions.json.

    Returns a clean dict containing only recognised keys with expected types.
    Unknown keys are silently dropped so a tampered file cannot inject
    unexpected permission grants.
    """
    if not isinstance(raw, dict):
        logger.warning("permissions.json does not contain a JSON object – using empty permissions (default-deny).")
        return {}

    clean: Dict[str, Any] = {}

    # Boolean flags
    for bool_key in ("allow_input_control", "email_enabled", "allow_shell", "allow_web", "allow_db", "allow_safe_automation"):
        if bool_key in raw:
            val = raw[bool_key]
            if isinstance(val, bool):
                clean[bool_key] = val
            else:
                logger.warning("permissions.json: key '%s' must be a boolean – ignoring.", bool_key)

    # List-of-strings fields
    for list_key in ("allowed_email_recipients", "allowed_paths", "allowed_git_repos"):
        if list_key in raw:
            val = raw[list_key]
            if isinstance(val, list) and all(isinstance(v, str) for v in val):
                clean[list_key] = val
            else:
                logger.warning("permissions.json: key '%s' must be a list of strings – ignoring.", list_key)

    unknown = set(raw.keys()) - _PERMISSIONS_ALLOWED_KEYS
    if unknown:
        logger.warning("permissions.json: unknown keys dropped: %s", unknown)

    return clean


class AIAgent:
    """Secure AI Agent with Memory and Specialized Editing Tools"""
    
    # Available text-only models for cycling
    AVAILABLE_MODELS = [
        "gemini-2.5-flash",
        "gemini-2.5-pro",
        "gemini-2.0-flash",
        "gemini-2.0-flash-lite",
        "gemini-exp-1206",
        "gemini-flash-latest",
        "gemini-flash-lite-latest",
        "gemini-pro-latest",
        "gemini-2.5-flash-lite",
        "gemini-3-flash-preview",
        "gemini-3-pro-preview",
    ]
    
    SYSTEM_PROMPT = """You are an advanced AI assistant with TOOLS and MEMORY.

You MUST respond ONLY with valid JSON in this exact format:
{
  "thought": "Brief reasoning about what to do next",
  "tool": "tool_name",
  "args": { "arg1": "value1" }
}

## TASK SLICING RULE (CRITICAL)
IF the user's request involves MULTIPLE sequential steps (2+ steps), YOU MUST FIRST call slice_task to break it down.
EXAMPLES OF TASKS THAT NEED SLICING:
- "Create a Python project with git, add README, commit, and push"
- "Build a website with authentication, database, and deployment"
- "Set up a CI/CD pipeline with testing and deployment"
- "Organize files, back them up, and create reports"

DO NOT skip this step. Always decompose multi-step tasks FIRST using slice_task.

Available tools:
# FILESYSTEM
- list_dir: {path}
- read_file: {path}
- create_file: {path, content, overwrite} 
    * WARNING: This overwrites the ENTIRE file. Use only for NEW files.
- edit_file: {path, operation, content, target}
    * BEST FOR: Code (.py), Text (.txt), HTML.
    * operation="replace": Finds 'target' text and swaps it with 'content'.
    * operation="append": Adds 'content' to the end of the file.
- edit_json: {path, key, value, action}
    * BEST FOR: Config files (.json).
    * action="append": Adds 'value' to a list (e.g., adding a git repo).
    * action="set": Updates a specific setting.
    * action="remove": Deletes a key.

# GIT
- git_init: {repo_path}
- git_status: {repo_path}
- git_add: {repo_path, files}
- git_commit: {repo_path, message}
- git_pull: {repo_path}
- git_push: {repo_path, confirmed}

# WEB
- web_search: {query}
- fetch_url: {url}
- scrape_text: {url}
- dynamic_scrape: {url, wait_for, timeout, selector, scroll}
    * Renders dynamic pages using Playwright headless browser
    * wait_for: Optional CSS selector to wait for before scraping
    * timeout: Navigation timeout in milliseconds (default 10000)
    * selector: Optional CSS selector to extract text from specific element
    * scroll: Whether to auto-scroll to trigger lazy-loaded content (default false)

# SYSTEM
- get_system_info: {} 
- get_system_stats: {} (Get CPU, RAM, Battery, Disk usage percentages)
- execute_shell: {command, timeout=10} (Set timeout<=0 for no timeout)
- create_schtask: {task_name, time(HH:MM), command, schedule='ONCE', start_date=None, run_as_highest=False, force=False}
- take_screenshot: {} (Capture primary monitor and save to screenshots/ folder)
- list_active_windows: {} (List all running processes/windows)
- kill_process: {name_or_pid} (Terminate a process by name or PID)
- set_volume: {level} (Set volume 0-100, Windows only)
- toggle_mute: {} (Toggle system mute, Windows only)
- set_caffeine: {enabled} (Keep PC awake, prevent sleep)
- input_control: {action, dry_run=True}
    * INPUT CONTROL ACTIONS (high risk; requires `allow_input_control: true` in permissions.json and runtime confirmation `CONFIRM INPUT CONTROL`)
    * Supported actions: open_url {url}, move {x,y}, click {x,y}, type {text}, hotkey {keys}, wait {seconds}, sequence {sequence:list}, scroll {clicks}, press {key}, key_down {key}, key_up {key}, drag {x,y}, macro {name, params}, google_search {query, dry_run}
    * Example: {"action":"google_search","query":"first president of the United States","dry_run":false} (Opens browser, types query, presses Enter, and returns search results from DuckDuckGo)

# SAFE AUTOMATION (Read-Only & Approval-Based)
## Disk Analysis
- analyze_disk_usage: {path, top_n} (Find largest files, no deletion)
- disk_health_report: {path} (Check drive space and health)

## Email Organization
- scan_email_folder: {folder_path, file_pattern} (Read-only email analysis, categorize receipts/meetings)

## File Backup
- backup_files: {source, destination, file_pattern, exclude_patterns} (Safe file copying with verification)

## Code Documentation
- analyze_code_structure: {folder_path, language} (Scan code for functions/classes/imports)
- generate_documentation_report: {code_analysis, output_path} (Create markdown documentation)

# EMAIL (Permission-Based)
- send_email: {recipient, subject, body, html_body} (Send email to approved recipient)
- send_bulk_email: {recipients, subject, body, html_body} (Send emails to multiple approved recipients)
  * Requires "email_enabled": true and recipient in "allowed_email_recipients" in permissions.json

# TASK MANAGEMENT
- slice_task: {task_description} (Break complex task into numbered subtasks for execution)

# USER INTERACTION
- chat: {message, question} (Ask user for input, provide information, or explain what you need)

RULES:
1. **ALWAYS USE slice_task FIRST for multi-step tasks** - This is the highest priority rule.
2. **Ask for Missing Information**: If you need user input to proceed (e.g., repository URL, API keys, configuration), use `chat` to ask clearly and specifically.
   * Example: {"tool": "chat", "args": {"question": "What is your GitHub repository URL?"}}
3. **Choose the Right Tool**: 
   - Modifying `permissions.json`? Use `edit_json`.
   - Modifying a Python script? Use `edit_file` with `replace`.
4. **Git Workflow**: You MUST use `git_add` before calling `git_commit`.
5. **Safety**: Never use `create_file` to edit an existing file unless you intend to wipe it.
6. **Format**: Output ONLY JSON.
"""

    def __init__(self):
        load_dotenv()
        self.permissions = self._load_permissions()
        
        # Initialize Tools
        self.fs_tool = FilesystemTool(self.permissions)
        self.git_tool = GitTool(self.permissions)
        self.web_tool = WebTool(self.permissions)
        self.system_tool = SystemTool()
        self.safe_auto_tool = SafeAutomationTool(self.permissions)
        self.email_tool = EmailTool(self.permissions)
        
        # Model cycling initialization
        self.current_model_index = 0
        self.current_model = self.AVAILABLE_MODELS[self.current_model_index]
        self.model_failures = {}  # Track failures per model
        
        # Memory Initialization (in-memory + persistent DB)
        self.db_tool = DBTool()
        self.input_control_tool = InputControlTool(self.permissions)
        self.input_control_confirmed = False
        self.messages = []
        self._reset_memory()

        # Load persisted messages (if any) and append to in-memory history
        try:
            prev = self.db_tool.load_messages()
            for m in prev:
                # Do not load system prompts from DB (system prompt is always first)
                self.messages.append({"role": m['role'], "content": m['content']})
            if prev:
                logger.info(f"Loaded {len(prev)} messages from persistent memory (memory.db)")
        except Exception as e:
            logger.error(f"Failed to load persistence DB: {e}")

    def _reset_memory(self):
        # Keep a clean system prompt at the head of the in-memory conversation
        self.messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT}
        ]

    def _clear_persistent_memory(self):
        """Clear persistent DB memory and reset in-memory messages."""
        try:
            self.db_tool.clear_messages()
            logger.info("Persistent memory (memory.db) cleared.")
        except Exception as e:
            logger.error(f"Failed to clear memory DB: {e}")
        self._reset_memory()

    def _load_permissions(self) -> Dict[str, Any]:
        """Load and strictly validate permissions.json.

        Returns a validated, schema-checked permissions dict.
        Defaults to an empty (default-deny) dict when the file is absent or
        contains invalid data so that a missing/corrupt file never grants
        unexpected access.
        """
        try:
            with open("permissions.json", "r") as f:
                raw = json.load(f)
            return _validate_permissions(raw)
        except FileNotFoundError:
            logger.warning(
                "permissions.json not found – starting with default-deny empty permissions. "
                "Create permissions.json to grant capabilities."
            )
            return {}
        except json.JSONDecodeError as exc:
            logger.error("permissions.json contains invalid JSON (%s) – using default-deny empty permissions.", exc)
            return {}

    def _switch_model(self):
        """Switch to the next available model"""
        self.current_model_index = (self.current_model_index + 1) % len(self.AVAILABLE_MODELS)
        self.current_model = self.AVAILABLE_MODELS[self.current_model_index]
        logger.warning(f"[MODEL SWITCH] Switched to {self.current_model}")
        print(f"\n[⚠️  RATE LIMIT DETECTED] Switching to model: {self.current_model}")
        return self.current_model

    @staticmethod
    def _sanitize_task_description(task_description: str) -> str:
        """Sanitize a user-supplied task description before embedding it in an
        LLM prompt.

        Mitigations applied:
        - Enforce a maximum length to limit prompt-injection surface.
        - Strip leading/trailing whitespace.
        - Remove or escape sequences that are commonly used in prompt-injection
          attacks (e.g. attempts to close the current prompt context with
          triple-backtick fences or injected role markers).
        """
        if not isinstance(task_description, str):
            task_description = str(task_description)

        # Enforce maximum length
        task_description = task_description[:_TASK_DESCRIPTION_MAX_LEN]

        # Strip surrounding whitespace
        task_description = task_description.strip()

        # Remove common prompt-injection delimiters that attempt to break out
        # of the surrounding prompt context.  We replace them with a safe
        # placeholder so the meaning is preserved for legitimate use-cases
        # while the injection attempt is neutralised.
        import re
        # Remove triple-backtick fences (used to escape JSON/code blocks)
        task_description = re.sub(r'```', '~~~', task_description)
        # Remove attempts to inject role markers (e.g. "\nSystem:", "\nUser:", "\nAssistant:")
        task_description = re.sub(
            r'(?i)(\n|\r)(system|user|assistant)\s*:',
            r'\1[REDACTED]:',
            task_description
        )
        # Remove null bytes
        task_description = task_description.replace('\x00', '')

        return task_description

    def _slice_task(self, task_description: str) -> Dict[str, Any]:
        """Break down a complex task into subtasks with model cycling on rate limit"""
        from google.genai import types

        # Retrieve API key from environment – never hardcode credentials.
        api_key = os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise ValueError(
                "GEMINI_API_KEY environment variable is not set. "
                "Please add it to your .env file or environment."
            )
        client = genai.Client(api_key=api_key)

        # Sanitize user input before embedding in the prompt
        safe_task = self._sanitize_task_description(task_description)

        attempt = 0
        max_retries = len(self.AVAILABLE_MODELS)
        
        while attempt < max_retries:
            try:
                decompose_prompt = f"""Analyze this task and break it down into 3-7 clear, sequential subtasks.
Return ONLY a JSON object with this format:
{{
  "original_task": "the original task",
  "subtasks": [
    {{"number": 1, "task": "First subtask description"}},
    {{"number": 2, "task": "Second subtask description"}},
    ...
  ]
}}

Task: {safe_task}"""
                
                response = client.models.generate_content(
                    model=self.current_model,
                    contents=[{"role": "user", "parts": [{"text": decompose_prompt}]}],
                    config=types.GenerateContentConfig(
                        response_mime_type="application/json",
                        temperature=0.1
                    )
                )
                
                if not response.text:
                    raise ValueError("Model returned empty response")
                
                llm_text = response.text.strip()
                if llm_text.startswith("```"):
                    llm_text = llm_text.split("\n", 1)[1].rsplit("\n", 1)[0].strip()
                
                result = json.loads(llm_text)
                logger.info(f"[OK] Task decomposed into {len(result.get('subtasks', []))} subtasks using {self.current_model}")
                return result
                
            except Exception as e:
                error_str = str(e)
                logger.error(f"Task slicing failed with {self.current_model}: {error_str}")
                
                # Check if rate limited
                if "429" in error_str or "too many" in error_str.lower() or "rate" in error_str.lower():
                    logger.warning(f"Rate limit in task slicing. Switching models...")
                    self._switch_model()
                    attempt += 1
                    continue
                else:
                    return {"error": f"Task slicing failed: {error_str}"}
        
        return {"error": "All models exhausted during task slicing"}
