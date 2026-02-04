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

    def _slice_task(self, task_description: str) -> Dict[str, Any]:
        """Break down a complex task into subtasks with model cycling on rate limit"""
        from google.genai  import types
        client = genai.Client(api_key="AIzaSyBWtjDW4tu0cwV1FWquuC0dmzz_YdCNRNw")
        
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


    def _call_llm(self) -> Dict[str, Any]:
        from google.genai import types
        """Call LLM with system instructions and formatted history, with model cycling on rate limit"""
        client = genai.Client(api_key="AIzaSyBWtjDW4tu0cwV1FWquuC0dmzz_YdCNRNw")
        
        max_retries = len(self.AVAILABLE_MODELS)
        attempt = 0
        
        while attempt < max_retries:
            try:
                # 1. Format history for Gemini (Roles: user / model)
                contents = []
                for msg in self.messages[1:]:
                    role = "model" if msg["role"] == "assistant" else "user"
                    contents.append({"role": role, "parts": [{"text": msg["content"]}]})

                # 2. Use system_instruction and enforce JSON output
                response = client.models.generate_content(
                    model=self.current_model,
                    contents=contents,
                    config=types.GenerateContentConfig(
                        system_instruction=self.SYSTEM_PROMPT,
                        response_mime_type="application/json",
                        temperature=0.1
                    )
                )

                # 3. Defensive check for empty text
                if not response.text:
                    raise ValueError("Model returned an empty response (check safety/token limits).")

                llm_text = response.text.strip()
                
                # Clean potential markdown wrapping
                if llm_text.startswith("```"):
                    llm_text = llm_text.split("\n", 1)[1].rsplit("\n", 1)[0].strip()

                self.messages.append({"role": "assistant", "content": llm_text})
                # Persist assistant reply
                try:
                    self.db_tool.save_message("assistant", llm_text)
                except Exception as e:
                    logger.error(f"Failed to persist assistant message: {e}")
                logger.info(f"[OK] Model '{self.current_model}' responded successfully")
                return json.loads(llm_text)

            except Exception as e:
                error_str = str(e)
                logger.error(f"Model '{self.current_model}' error: {error_str}")
                
                # Check if it's a rate limit error (429)
                if "429" in error_str or "too many" in error_str.lower() or "rate" in error_str.lower():
                    logger.warning(f"Rate limit hit on {self.current_model}. Cycling to next model...")
                    self._switch_model()
                    attempt += 1
                    continue
                else:
                    # Non-rate-limit error
                    return {
                        "thought": "Internal API error or JSON parsing failed.",
                        "tool": "chat",
                        "args": {"response": f"I hit a snag: {error_str}"}
                    }
        
        # All models exhausted
        return {
            "thought": "All available models are rate limited.",
            "tool": "chat",
            "args": {"response": "All models are currently rate limited. Please try again later."}
        }

    def execute_tool(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Execute tool and return result"""
        try:
            # --- FILESYSTEM TOOLS ---
            if tool_name == "read_file": return self.fs_tool.read_file(**args)
            elif tool_name == "create_file": return self.fs_tool.create_file(**args)
            elif tool_name == "edit_file": return self.fs_tool.edit_file(**args)
            elif tool_name == "edit_json": return self.fs_tool.edit_json(**args)
            elif tool_name == "list_dir": 
                if "path" not in args: args["path"] = "."
                return self.fs_tool.list_dir(**args)
            elif tool_name == "make_directory": return self.fs_tool.make_directory(**args)
            elif tool_name == "move_item": return self.fs_tool.move_item(**args)
            elif tool_name == "delete_item": return self.fs_tool.delete_item(**args)
            
            # --- GIT TOOLS ---
            elif tool_name == "git_init": return self.git_tool.git_init(**args)
            elif tool_name == "git_status": 
                if "repo_path" not in args: args["repo_path"] = "."
                return self.git_tool.git_status(**args)
            elif tool_name == "git_add": return self.git_tool.git_add(**args) # Added mapping
            elif tool_name == "git_pull": return self.git_tool.git_pull(**args)
            elif tool_name == "git_commit": return self.git_tool.git_commit(**args)
            elif tool_name == "git_push": return self.git_tool.git_push(**args)
            
            # --- WEB TOOLS ---
            elif tool_name in ["fetch_url", "scrape_text", "dynamic_scrape"]:
                save_path = args.pop("path", None)
                if tool_name == "fetch_url": result = self.web_tool.fetch_url(**args)
                elif tool_name == "scrape_text": result = self.web_tool.scrape_text(**args)
                else: result = self.web_tool.dynamic_scrape(**args)
                
                if save_path and result.get("success"):
                    content = result.get("text") or result.get("content")
                    if content:
                        self.fs_tool.create_file(save_path, str(content), overwrite=True)
                        result["saved_to_file"] = save_path
                return result
            elif tool_name == "web_search": return self.web_tool.web_search(**args)

            # --- SYSTEM TOOLS ---
            elif tool_name == "get_system_info": return self.system_tool.get_system_info()
            elif tool_name == "get_system_stats": return self.system_tool.get_system_stats()
            elif tool_name == "execute_shell": return self.system_tool.execute_shell(**args)
            elif tool_name == "create_schtask": return self.system_tool.create_schtask(**args)
            elif tool_name == "take_screenshot": return self.system_tool.take_screenshot(**args)
            elif tool_name == "list_active_windows": return self.system_tool.list_active_windows()
            elif tool_name == "kill_process": return self.system_tool.kill_process(**args)
            elif tool_name == "set_volume": return self.system_tool.set_volume(**args)
            elif tool_name == "toggle_mute": return self.system_tool.toggle_mute()
            elif tool_name == "set_caffeine": return self.system_tool.set_caffeine(**args)
            elif tool_name == "input_control":
                # Expect args to be a dict representing the action
                if not isinstance(args, dict):
                    return {"success": False, "error": "Args must be a dict for input_control"}

                # High-level helper: google_search -> perform GUI actions then fetch search results
                if args.get('action') == 'google_search':
                    query = args.get('query')
                    if not query:
                        return {"success": False, "error": "Missing 'query' for google_search"}
                    dry_run = bool(args.get('dry_run', True))

                    # More reliable sequence: open, wait longer, focus address bar (Ctrl+L), type query, press Enter
                    seq = [
                        {"action": "open_url", "url": "https://www.google.com", "dry_run": dry_run},
                        {"action": "wait", "seconds": 2, "dry_run": dry_run},
                        {"action": "hotkey", "keys": ["ctrl", "l"], "dry_run": dry_run},
                        {"action": "wait", "seconds": 0.2, "dry_run": dry_run},
                        {"action": "type", "text": query, "dry_run": dry_run},
                        {"action": "hotkey", "keys": ["enter"], "dry_run": dry_run}
                    ]

                    if dry_run:
                        planned = [self.input_control_tool._describe(a) for a in seq]
                        return {"success": True, "dry_run": True, "planned_sequence": planned}

                    # For real execution, require permission + confirmation
                    if not self.permissions.get('allow_input_control', False):
                        return {"success": False, "error": "Input control is disabled in permissions.json. Add 'allow_input_control': true to enable."}
                    if not self.input_control_confirmed:
                        return {"success": False, "error": "Input control not confirmed. Type 'CONFIRM INPUT CONTROL' in the REPL to enable for this session."}

                    # Execute sequence via input control
                    seq_action = {"action": "sequence", "sequence": seq, "dry_run": False}
                    seq_result = self.input_control_tool.execute(seq_action)

                    # After performing GUI actions, fetch search results via WebTool (DuckDuckGo HTML)
                    search_result = self.web_tool.web_search(query)
                    return {"success": True, "input_result": seq_result, "search_result": search_result}

                # For low-level actions, require permission & confirmation
                if not self.permissions.get('allow_input_control', False):
                    return {"success": False, "error": "Input control is disabled in permissions.json. Add 'allow_input_control': true to enable."}
                if not self.input_control_confirmed:
                    return {"success": False, "error": "Input control not confirmed. Type 'CONFIRM INPUT CONTROL' in the REPL to enable for this session."}

                return self.input_control_tool.execute(args)
            
            # --- SAFE AUTOMATION TOOLS ---
            elif tool_name == "analyze_disk_usage": return self.safe_auto_tool.analyze_disk_usage(**args)
            elif tool_name == "disk_health_report": return self.safe_auto_tool.disk_health_report(**args)
            elif tool_name == "scan_email_folder": return self.safe_auto_tool.scan_email_folder(**args)
            elif tool_name == "backup_files": return self.safe_auto_tool.backup_files(**args)
            elif tool_name == "analyze_code_structure": return self.safe_auto_tool.analyze_code_structure(**args)
            elif tool_name == "generate_documentation_report": return self.safe_auto_tool.generate_documentation_report(**args)
            
            # --- EMAIL TOOLS ---
            elif tool_name == "send_email": return self.email_tool.send_email(**args)
            elif tool_name == "send_bulk_email": return self.email_tool.send_bulk_email(**args)
            
            # --- TASK MANAGEMENT ---
            elif tool_name == "slice_task": return self._slice_task(**args)
            
            elif tool_name == "chat":
                if isinstance(args, dict):
                    return {"response": args.get("message") or args.get("question") or ""}
                return {"response": str(args) if args is not None else ""}
            elif tool_name == "error": return {"error": args.get("message")}
            else: return {"error": f"Unknown tool: {tool_name}"}

        except Exception as e:
            return {"error": str(e)}

    def run(self):
        print("AI Agent Started (Universal Edit Mode)")
        print(f"Current Model: {self.current_model}")
        print("Type 'reset' to clear memory, 'quit' to exit.")
        print("=" * 60)
        
        while True:
            try:
                user_input = input("ai> ").strip()
                if user_input.lower() in ['quit', 'exit']: break
                if user_input.lower() == 'reset':
                    # Clear both in-memory and persistent DB memory
                    self._clear_persistent_memory()
                    print("[Memory Cleared]")
                    continue

                # Confirmation for enabling input control
                if user_input.strip() == 'CONFIRM INPUT CONTROL':
                    if not self.permissions.get('allow_input_control', False):
                        print("Input control is disabled in permissions.json. Set 'allow_input_control': true to enable.")
                    else:
                        self.input_control_confirmed = True
                        print("[Input Control Confirmed] Input control is now enabled for this session.")
                    continue
                if not user_input: continue

                # Quick REPL helper: direct tool invocation with 'tool:' prefix
                if user_input.strip().lower().startswith('tool:'):
                    payload = user_input.strip()[5:].strip()
                    try:
                        parsed = None
                        try:
                            parsed = json.loads(payload)
                        except Exception:
                            # Try form: "tool_name {json_args}"
                            parts = payload.split(None, 1)
                            if len(parts) == 2:
                                tool_name = parts[0]
                                args = json.loads(parts[1])
                                parsed = {"tool": tool_name, "args": args}
                        if not parsed:
                            print("Could not parse tool payload. Use: tool: {\"tool\": \"name\", \"args\": {}} or tool: tool_name {json_args}")
                        else:
                            tool_name = parsed.get('tool')
                            args = parsed.get('args', {})
                            print(f"[Direct Tool] Executing {tool_name} with args {args}")
                            result = self.execute_tool(tool_name, args)
                            print(json.dumps(result, indent=2))
                    except Exception as e:
                        print(f"Tool invocation failed: {e}")
                    continue

                self.messages.append({"role": "user", "content": user_input})
                # Persist user message
                try:
                    self.db_tool.save_message("user", user_input)
                except Exception as e:
                    logger.error(f"Failed to persist user message: {e}")
                print("\n[Thinking...]")
                llm_response = self._call_llm()
                
                thought = llm_response.get("thought", "Executing...")
                tool_name = llm_response.get("tool")
                args = llm_response.get("args", {})
                
                print(f"[Thought]: {thought}")
                print(f"[Tool]: {tool_name}")
                if tool_name != "chat":
                    print(f"[Args]: {json.dumps(args, indent=2)}")
                
                result = self.execute_tool(tool_name, args)
                
                # Handle task slicing results
                if tool_name == "slice_task" and "subtasks" in result:
                    print(f"\n[Task Decomposed]:")
                    print(json.dumps(result, indent=2))
                    
                    subtasks = result.get("subtasks", [])
                    print(f"\n[Executing {len(subtasks)} Subtasks...]")
                    print("=" * 60)
                    
                    for i, subtask in enumerate(subtasks, 1):
                        print(f"\n>>> Subtask {i}/{len(subtasks)}: {subtask.get('task')}")
                        
                        # Build context with previous subtask summaries
                        context = f"Execute subtask {i}/{len(subtasks)}: {subtask.get('task')}\n"
                        context += f"Context so far:\n"
                        context += f"- Original task: {result.get('original_task')}\n"
                        context += f"- You have completed {i-1} of {len(subtasks)} subtasks.\n"
                        
                        self.messages.append({
                            "role": "user",
                            "content": context
                        })
                        
                        sub_response = self._call_llm()
                        sub_tool = sub_response.get("tool")
                        sub_args = sub_response.get("args", {})
                        
                        print(f"    [Tool]: {sub_tool}")
                        if sub_tool != "chat":
                            print(f"    [Args]: {json.dumps(sub_args, indent=2)}")
                        
                        # Handle chat interactions (asking for user input)
                        if sub_tool == "chat":
                            # Handle both dict and potential edge cases
                            if isinstance(sub_args, dict):
                                question = sub_args.get("question") or sub_args.get("message")
                            else:
                                question = str(sub_args)
                            print(f"    [Question]: {question}")
                            user_response = input("    ai> ").strip()
                            sub_result = {"user_provided": user_response}
                            print(f"    [Response]: {user_response}")
                            # Store both the question and answer in memory for context
                            self.messages.append({
                                "role": "assistant",
                                "content": f"Asked user: {question}"
                            })
                            try:
                                self.db_tool.save_message("assistant", f"Asked user: {question}")
                            except Exception as e:
                                logger.error(f"Failed to persist assistant question: {e}")

                            self.messages.append({
                                "role": "user",
                                "content": f"User response for subtask {i}: {user_response}\nPlease use this information for subsequent subtasks that may need it."
                            })
                            try:
                                self.db_tool.save_message("user", f"User response for subtask {i}: {user_response}")
                            except Exception as e:
                                logger.error(f"Failed to persist subtask user response: {e}")
                        else:
                            # Ensure sub_args is a dict
                            if not isinstance(sub_args, dict):
                                print(f"    [Warning]: Expected dict args, got {type(sub_args).__name__}")
                                sub_args = {}
                            sub_result = self.execute_tool(sub_tool, sub_args)
                            print(f"    [Result]: {json.dumps(sub_result, indent=2)}")
                            self.messages.append({
                                "role": "assistant",
                                "content": f"Executed tool '{sub_tool}' for subtask {i}"
                            })
                            try:
                                self.db_tool.save_message("assistant", f"Executed tool '{sub_tool}' for subtask {i}")
                            except Exception as e:
                                logger.error(f"Failed to persist executed tool message: {e}")

                            self.messages.append({
                                "role": "user",
                                "content": f"Subtask {i} completed. Result: {json.dumps(sub_result)}"
                            })
                            try:
                                self.db_tool.save_message("user", f"Subtask {i} completed. Result: {json.dumps(sub_result)}")
                            except Exception as e:
                                logger.error(f"Failed to persist subtask result: {e}")
                    
                    print("\n" + "=" * 60)
                    print("[All Subtasks Complete]")
                else:
                    print(f"\n[Result]:")
                    print(json.dumps(result, indent=2))
                    
                    self.messages.append({
                        "role": "user", 
                        "content": f"Tool '{tool_name}' output: {json.dumps(result)}"
                    })
                    try:
                        self.db_tool.save_message("user", f"Tool '{tool_name}' output: {json.dumps(result)}")
                    except Exception as e:
                        logger.error(f"Failed to persist tool output: {e}")
                print()
                
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")

if __name__ == "__main__":
    AIAgent().run()