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
# Dangerous tools that require explicit human confirmation before execution.
# The LLM cannot bypass this gate — confirmation is enforced in Python, not
# in the prompt.
# ---------------------------------------------------------------------------
DANGEROUS_TOOLS = {
    "execute_shell",
    "create_schtask",
    "kill_process",
    "input_control",
    "send_email",
    "send_bulk_email",
    "git_push",
}


def _require_human_confirmation(tool: str, args: Dict[str, Any]) -> bool:
    """Prompt the operator for explicit confirmation before running a dangerous tool.

    Returns True if the operator approves, False otherwise.
    This function is intentionally NOT callable by the LLM — it is invoked
    by the Python dispatch layer before any dangerous tool is executed.
    """
    print("\n" + "=" * 70)
    print(f"[SECURITY] The AI wants to call a HIGH-RISK tool: '{tool}'")
    print(f"  Arguments: {json.dumps(args, indent=4)}")
    print("=" * 70)
    try:
        answer = input("Do you approve this action? Type YES to confirm: ").strip()
    except (EOFError, KeyboardInterrupt):
        answer = ""
    approved = answer == "YES"
    if not approved:
        logger.warning(f"[BLOCKED] Human denied execution of tool '{tool}' with args {args}")
    else:
        logger.info(f"[APPROVED] Human approved execution of tool '{tool}'")
    return approved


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
        try:
            with open("permissions.json", "r") as f:
                return json.load(f)
        except FileNotFoundError:
            return {}

    def _switch_model(self):
        """Switch to the next available model"""
        self.current_model_index = (self.current_model_index + 1) % len(self.AVAILABLE_MODELS)
        self.current_model = self.AVAILABLE_MODELS[self.current_model_index]
        logger.warning(f"[MODEL SWITCH] Switched to {self.current_model}")
        print(f"\n[⚠️  RATE LIMIT DETECTED] Switching to model: {self.current_model}")
        return self.current_model

    def _get_api_key(self) -> str:
        """Retrieve the Google AI API key from the environment.

        Raises RuntimeError if the key is not configured so that the agent
        fails loudly rather than silently using a missing/empty key.
        """
        api_key = os.environ.get("GOOGLE_AI_API_KEY") or os.environ.get("GEMINI_API_KEY")
        if not api_key:
            raise RuntimeError(
                "Google AI API key not found. "
                "Set the GOOGLE_AI_API_KEY (or GEMINI_API_KEY) environment variable."
            )
        return api_key

    def _slice_task(self, task_description: str) -> Dict[str, Any]:
        """Break down a complex task into subtasks with model cycling on rate limit"""
        from google.genai import types
        client = genai.Client(api_key=self._get_api_key())
        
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
        
        return {"error": "All models exhausted during task slicing"}

    def _call_llm(self) -> Dict[str, Any]:
        """Call the LLM with the current message history, cycling models on rate limit."""
        from google.genai import types
        client = genai.Client(api_key=self._get_api_key())

        contents = []
        for msg in self.messages[1:]:
            role = "model" if msg["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})

        attempt = 0
        max_retries = len(self.AVAILABLE_MODELS)

        while attempt < max_retries:
            try:
                response = client.models.generate_content(
                    model=self.current_model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=self.SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        temperature=0.2,
                    ),
                )

                if not response.text:
                    raise ValueError("Model returned empty response")

                llm_text = response.text.strip()
                if llm_text.startswith("```"):
                    llm_text = llm_text.split("\n", 1)[1].rsplit("\n", 1)[0].strip()

                return json.loads(llm_text)

            except Exception as e:
                error_str = str(e)
                logger.error(f"LLM call failed with {self.current_model}: {error_str}")

                if "429" in error_str or "too many" in error_str.lower() or "rate" in error_str.lower():
                    self._switch_model()
                    attempt += 1
                    continue
                else:
                    raise

        raise RuntimeError("All models exhausted during LLM call")

    def _dispatch_tool(self, tool: str, args: Dict[str, Any]) -> Any:
        """Dispatch a tool call, enforcing human confirmation for dangerous tools.

        This is the single authoritative gate between LLM output and tool
        execution.  Dangerous tools CANNOT be executed without explicit
        operator approval — this check lives in Python and cannot be
        overridden by prompt injection.
        """
        if tool in DANGEROUS_TOOLS:
            if not _require_human_confirmation(tool, args):
                return {"error": f"Tool '{tool}' was denied by the operator."}

        # --- tool routing ---
        if tool == "list_dir":
            return self.fs_tool.list_dir(**args)
        elif tool == "read_file":
            return self.fs_tool.read_file(**args)
        elif tool == "create_file":
            return self.fs_tool.create_file(**args)
        elif tool == "edit_file":
            return self.fs_tool.edit_file(**args)
        elif tool == "edit_json":
            return self.fs_tool.edit_json(**args)
        elif tool == "git_init":
            return self.git_tool.git_init(**args)
        elif tool == "git_status":
            return self.git_tool.git_status(**args)
        elif tool == "git_add":
            return self.git_tool.git_add(**args)
        elif tool == "git_commit":
            return self.git_tool.git_commit(**args)
        elif tool == "git_pull":
            return self.git_tool.git_pull(**args)
        elif tool == "git_push":
            return self.git_tool.git_push(**args)
        elif tool == "web_search":
            return self.web_tool.web_search(**args)
        elif tool == "fetch_url":
            return self.web_tool.fetch_url(**args)
        elif tool == "scrape_text":
            return self.web_tool.scrape_text(**args)
        elif tool == "dynamic_scrape":
            return self.web_tool.dynamic_scrape(**args)
        elif tool == "get_system_info":
            return self.system_tool.get_system_info(**args)
        elif tool == "get_system_stats":
            return self.system_tool.get_system_stats(**args)
        elif tool == "execute_shell":
            return self.system_tool.execute_shell(**args)
        elif tool == "create_schtask":
            return self.system_tool.create_schtask(**args)
        elif tool == "take_screenshot":
            return self.system_tool.take_screenshot(**args)
        elif tool == "list_active_windows":
            return self.system_tool.list_active_windows(**args)
        elif tool == "kill_process":
            return self.system_tool.kill_process(**args)
        elif tool == "set_volume":
            return self.system_tool.set_volume(**args)
        elif tool == "toggle_mute":
            return self.system_tool.toggle_mute(**args)
        elif tool == "set_caffeine":
            return self.system_tool.set_caffeine(**args)
        elif tool == "input_control":
            return self.input_control_tool.input_control(**args)
        elif tool == "analyze_disk_usage":
            return self.safe_auto_tool.analyze_disk_usage(**args)
        elif tool == "disk_health_report":
            return self.safe_auto_tool.disk_health_report(**args)
        elif tool == "scan_email_folder":
            return self.safe_auto_tool.scan_email_folder(**args)
        elif tool == "backup_files":
            return self.safe_auto_tool.backup_files(**args)
        elif tool == "analyze_code_structure":
            return self.safe_auto_tool.analyze_code_structure(**args)
        elif tool == "generate_documentation_report":
            return self.safe_auto_tool.generate_documentation_report(**args)
        elif tool == "send_email":
            return self.email_tool.send_email(**args)
        elif tool == "send_bulk_email":
            return self.email_tool.send_bulk_email(**args)
        elif tool == "slice_task":
            return self._slice_task(**args)
        else:
            return {"error": f"Unknown tool: '{tool}'"}
