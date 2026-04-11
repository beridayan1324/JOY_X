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
        """
        Load permissions from permissions.json.
        If the file is not found, return a secure-by-default configuration
        that denies all sensitive operations rather than an empty dict which
        could be interpreted as "no restrictions".
        """
        # Secure-by-default permissions: all sensitive capabilities disabled.
        secure_defaults: Dict[str, Any] = {
            "allow_input_control": False,
            "email_enabled": False,
            "allowed_email_recipients": [],
            "allow_shell_execution": False,
            "allow_git_push": False,
            "allow_web_fetch": False,
        }
        try:
            with open("permissions.json", "r") as f:
                loaded: Dict[str, Any] = json.load(f)
            # Merge: loaded values override defaults, but defaults fill any gaps.
            merged = {**secure_defaults, **loaded}
            return merged
        except FileNotFoundError:
            logger.warning(
                "permissions.json not found. Using secure-by-default permissions "
                "(all sensitive operations disabled). Create permissions.json to "
                "explicitly grant capabilities."
            )
            return secure_defaults
        except json.JSONDecodeError as e:
            logger.error(
                f"permissions.json is malformed ({e}). Using secure-by-default "
                "permissions to prevent unintended access."
            )
            return secure_defaults

    def _switch_model(self):
        """Switch to the next available model"""
        self.current_model_index = (self.current_model_index + 1) % len(self.AVAILABLE_MODELS)
        self.current_model = self.AVAILABLE_MODELS[self.current_model_index]
        logger.warning(f"[MODEL SWITCH] Switched to {self.current_model}")
        print(f"\n[⚠️  RATE LIMIT DETECTED] Switching to model: {self.current_model}")
        return self.current_model

    def _slice_task(self, task_description: str) -> Dict[str, Any]:
        """Break down a complex task into subtasks with model cycling on rate limit"""
        from google.genai import types

        api_key = os.environ.get("GOOGLE_API_KEY")
        if not api_key:
            raise ValueError(
                "GOOGLE_API_KEY environment variable is not set. "
                "Please set it in your .env file or environment."
            )
        client = genai.Client(api_key=api_key)
        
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

Task: {task_description}"""
                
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
        
        return {"error": "Task slicing failed: all models exhausted due to rate limiting"}
