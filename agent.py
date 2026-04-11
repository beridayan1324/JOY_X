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
# Shell command allowlist
# ---------------------------------------------------------------------------
# Only commands whose base executable appears in this set will be executed.
# Extend this list carefully — every entry is a deliberate security decision.
SHELL_COMMAND_ALLOWLIST = {
    # File / directory inspection (read-only)
    "ls", "dir", "pwd", "find", "stat", "file", "du", "df",
    "cat", "head", "tail", "less", "more", "wc", "diff",
    # Text processing
    "grep", "awk", "sed", "sort", "uniq", "cut", "tr",
    # Archive / compression (read)
    "tar", "unzip", "zip", "gzip", "gunzip",
    # Network diagnostics (non-destructive)
    "ping", "nslookup", "dig", "curl", "wget",
    # Process inspection
    "ps", "top", "htop", "lsof", "netstat", "ss",
    # Python / pip (needed for project tasks)
    "python", "python3", "pip", "pip3",
    # Git (git_tool wraps these, but shell fallback is allowed)
    "git",
    # Node / npm
    "node", "npm", "npx",
    # Misc build tools
    "make", "cmake",
    # System info
    "uname", "hostname", "whoami", "id", "env", "printenv",
    "date", "uptime", "free", "lscpu",
}


def _get_command_base(command: str) -> str:
    """Return the base executable name from a shell command string."""
    import shlex
    try:
        tokens = shlex.split(command)
    except ValueError:
        tokens = command.split()
    if not tokens:
        return ""
    # Strip any leading path components (e.g. /usr/bin/python -> python)
    return Path(tokens[0]).name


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

    # -----------------------------------------------------------------------
    # Filesystem sandbox root — all file operations are confined here.
    # Set AGENT_WORKSPACE env var to override (must be an absolute path).
    # -----------------------------------------------------------------------
    WORKSPACE_ROOT: Path = Path(
        os.environ.get("AGENT_WORKSPACE", str(Path.cwd() / "workspace"))
    ).resolve()

    def __init__(self):
        load_dotenv()
        self.permissions = self._load_permissions()
        
        # Ensure workspace directory exists
        self.WORKSPACE_ROOT.mkdir(parents=True, exist_ok=True)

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

    # -----------------------------------------------------------------------
    # Security helpers
    # -----------------------------------------------------------------------

    def _resolve_safe_path(self, raw_path: str) -> Path:
        """
        Resolve *raw_path* relative to WORKSPACE_ROOT and verify it does not
        escape the sandbox via path-traversal sequences.

        Raises ValueError if the resolved path is outside the workspace.
        """
        resolved = (self.WORKSPACE_ROOT / raw_path).resolve()
        if not str(resolved).startswith(str(self.WORKSPACE_ROOT)):
            raise ValueError(
                f"Path traversal detected: '{raw_path}' resolves outside the "
                f"workspace root '{self.WORKSPACE_ROOT}'."
            )
        return resolved

    def _validate_shell_command(self, command: str) -> None:
        """
        Raise ValueError if the base executable of *command* is not in the
        allowlist.  This is a defence-in-depth measure; the LLM output is
        still the primary source of the command string, so this guard prevents
        the most obvious injection / privilege-escalation attempts.
        """
        base = _get_command_base(command)
        if not base:
            raise ValueError("Empty or unparseable shell command.")
        if base not in SHELL_COMMAND_ALLOWLIST:
            raise ValueError(
                f"Shell command '{base}' is not in the allowed command list. "
                f"If this command is needed, add it to SHELL_COMMAND_ALLOWLIST "
                f"after a security review."
            )

    def _validate_input_control_action(self, action_args: Dict[str, Any]) -> None:
        """
        Enforce that input_control calls:
        1. Require explicit permission in permissions.json.
        2. Require the user to have typed the confirmation phrase in the
           current session (self.input_control_confirmed).
        3. Always run with dry_run=True unless the user has confirmed AND
           the action is in the supported action allowlist.
        """
        ALLOWED_ACTIONS = {
            "open_url", "move", "click", "type", "hotkey", "wait",
            "sequence", "scroll", "press", "key_down", "key_up",
            "drag", "macro", "google_search",
        }

        if not self.permissions.get("allow_input_control", False):
            raise PermissionError(
                "input_control is disabled. Set 'allow_input_control': true "
                "in permissions.json to enable it."
            )

        if not self.input_control_confirmed:
            raise PermissionError(
                "input_control requires runtime confirmation. "
                "Type 'CONFIRM INPUT CONTROL' to enable for this session."
            )

        action_name = action_args.get("action", "")
        if action_name not in ALLOWED_ACTIONS:
            raise ValueError(
                f"input_control action '{action_name}' is not in the "
                f"supported action list."
            )

    # -----------------------------------------------------------------------
    # Task slicing
    # -----------------------------------------------------------------------

    def _slice_task(self, task_description: str) -> Dict[str, Any]:
        """Break down a complex task into subtasks with model cycling on rate limit"""
        from google.genai import types

        # API key is read from the environment — never hardcoded.
        api_key = os.environ.get("GOOGLE_GENAI_API_KEY", "")
        if not api_key:
            raise RuntimeError(
                "GOOGLE_GENAI_API_KEY environment variable is not set. "
                "Please add it to your .env file."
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
        
        return {"error": "All models exhausted during task slicing."}

    # -----------------------------------------------------------------------
    # Tool dispatch — security-hardened wrappers
    # -----------------------------------------------------------------------

    def _dispatch_tool(self, tool: str, args: Dict[str, Any]) -> Any:
        """
        Central tool dispatcher.  Security checks are applied here before
        delegating to the underlying tool implementations.
        """
        # --- Filesystem tools: enforce path sandbox ---
        if tool in ("list_dir", "read_file", "create_file", "edit_file", "edit_json"):
            raw_path = args.get("path", "")
            try:
                safe_path = self._resolve_safe_path(raw_path)
            except ValueError as exc:
                logger.error(f"[SECURITY] Path traversal blocked: {exc}")
                return {"error": str(exc)}
            # Replace the raw path with the resolved, sandboxed path
            args = dict(args)
            args["path"] = str(safe_path)

        # --- Shell execution: allowlist check ---
        if tool == "execute_shell":
            command = args.get("command", "")
            try:
                self._validate_shell_command(command)
            except ValueError as exc:
                logger.error(f"[SECURITY] Shell command blocked: {exc}")
                return {"error": str(exc)}

        # --- Input control: permission + confirmation + action allowlist ---
        if tool == "input_control":
            try:
                self._validate_input_control_action(args)
            except (PermissionError, ValueError) as exc:
                logger.error(f"[SECURITY] input_control blocked: {exc}")
                return {"error": str(exc)}

        # Delegate to the actual tool implementations (unchanged from original)
        return self._call_tool_impl(tool, args)

    def _call_tool_impl(self, tool: str, args: Dict[str, Any]) -> Any:
        """Delegate to the concrete tool implementations."""
        # Filesystem
        if tool == "list_dir":
            return self.fs_tool.list_dir(args.get("path", "."))
        if tool == "read_file":
            return self.fs_tool.read_file(args.get("path"))
        if tool == "create_file":
            return self.fs_tool.create_file(
                args.get("path"), args.get("content", ""),
                args.get("overwrite", False)
            )
        if tool == "edit_file":
            return self.fs_tool.edit_file(
                args.get("path"), args.get("operation"),
                args.get("content", ""), args.get("target", "")
            )
        if tool == "edit_json":
            return self.fs_tool.edit_json(
                args.get("path"), args.get("key"),
                args.get("value"), args.get("action")
            )
        # Git
        if tool == "git_init":
            return self.git_tool.git_init(args.get("repo_path", "."))
        if tool == "git_status":
            return self.git_tool.git_status(args.get("repo_path", "."))
        if tool == "git_add":
            return self.git_tool.git_add(
                args.get("repo_path", "."), args.get("files", ".")
            )
        if tool == "git_commit":
            return self.git_tool.git_commit(
                args.get("repo_path", "."), args.get("message", "update")
            )
        if tool == "git_pull":
            return self.git_tool.git_pull(args.get("repo_path", "."))
        if tool == "git_push":
            return self.git_tool.git_push(
                args.get("repo_path", "."), args.get("confirmed", False)
            )
        # Web
        if tool == "web_search":
            return self.web_tool.web_search(args.get("query", ""))
        if tool == "fetch_url":
            return self.web_tool.fetch_url(args.get("url", ""))
        if tool == "scrape_text":
            return self.web_tool.scrape_text(args.get("url", ""))
        if tool == "dynamic_scrape":
            return self.web_tool.dynamic_scrape(
                args.get("url", ""), args.get("wait_for"),
                args.get("timeout", 10000), args.get("selector"),
                args.get("scroll", False)
            )
        # System
        if tool == "get_system_info":
            return self.system_tool.get_system_info()
        if tool == "get_system_stats":
            return self.system_tool.get_system_stats()
        if tool == "execute_shell":
            return self.system_tool.execute_shell(
                args.get("command", ""), args.get("timeout", 10)
            )
        if tool == "create_schtask":
            return self.system_tool.create_schtask(
                args.get("task_name"), args.get("time"),
                args.get("command"), args.get("schedule", "ONCE"),
                args.get("start_date"), args.get("run_as_highest", False),
                args.get("force", False)
            )
        if tool == "take_screenshot":
            return self.system_tool.take_screenshot()
        if tool == "list_active_windows":
            return self.system_tool.list_active_windows()
        if tool == "kill_process":
            return self.system_tool.kill_process(args.get("name_or_pid"))
        if tool == "set_volume":
            return self.system_tool.set_volume(args.get("level", 50))
        if tool == "toggle_mute":
            return self.system_tool.toggle_mute()
        if tool == "set_caffeine":
            return self.system_tool.set_caffeine(args.get("enabled", True))
        if tool == "input_control":
            return self.input_control_tool.input_control(args)
        # Safe automation
        if tool == "analyze_disk_usage":
            return self.safe_auto_tool.analyze_disk_usage(
                args.get("path", "."), args.get("top_n", 20)
            )
        if tool == "disk_health_report":
            return self.safe_auto_tool.disk_health_report(args.get("path", "."))
        if tool == "scan_email_folder":
            return self.safe_auto_tool.scan_email_folder(
                args.get("folder_path", ""), args.get("file_pattern", "*.eml")
            )
        if tool == "backup_files":
            return self.safe_auto_tool.backup_files(
                args.get("source", ""), args.get("destination", ""),
                args.get("file_pattern", "*"), args.get("exclude_patterns", [])
            )
        if tool == "analyze_code_structure":
            return self.safe_auto_tool.analyze_code_structure(
                args.get("folder_path", ""), args.get("language", "python")
            )
        if tool == "generate_documentation_report":
            return self.safe_auto_tool.generate_documentation_report(
                args.get("code_analysis", {}), args.get("output_path", "")
            )
        # Email
        if tool == "send_email":
            return self.email_tool.send_email(
                args.get("recipient"), args.get("subject"),
                args.get("body", ""), args.get("html_body", "")
            )
        if tool == "send_bulk_email":
            return self.email_tool.send_bulk_email(
                args.get("recipients", []), args.get("subject"),
                args.get("body", ""), args.get("html_body", "")
            )
        # Task management
        if tool == "slice_task":
            return self._slice_task(args.get("task_description", ""))
        # Chat / fallback
        if tool == "chat":
            msg = args.get("message", args.get("question", ""))
            print(f"\n[Agent]: {msg}")
            return {"response": msg}

        return {"error": f"Unknown tool: {tool}"}
