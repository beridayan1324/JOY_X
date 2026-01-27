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

# SYSTEM
- get_system_info: {} 
- execute_shell: {command}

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

# TASK MANAGEMENT
- slice_task: {task_description} (Break complex task into numbered subtasks for execution)

RULES:
1. **ALWAYS USE slice_task FIRST for multi-step tasks** - This is the highest priority rule.
2. **Choose the Right Tool**: 
   - Modifying `permissions.json`? Use `edit_json`.
   - Modifying a Python script? Use `edit_file` with `replace`.
3. **Git Workflow**: You MUST use `git_add` before calling `git_commit`.
4. **Safety**: Never use `create_file` to edit an existing file unless you intend to wipe it.
5. **Format**: Output ONLY JSON.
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
        
        # Memory Initialization
        self.messages = []
        self._reset_memory()

    def _reset_memory(self):
        self.messages = [
            {"role": "system", "content": self.SYSTEM_PROMPT}
        ]

    def _load_permissions(self) -> Dict[str, Any]:
        try:
            with open("permissions.json", "r") as f:
                return json.load(f)
        except FileNotFoundError:
            return {}

    def _slice_task(self, task_description: str) -> Dict[str, Any]:
        """Break down a complex task into subtasks"""
        from google.genai import types
        client = genai.Client(api_key="AIzaSyBWtjDW4tu0cwV1FWquuC0dmzz_YdCNRNw")
        model_name = "gemini-2.5-flash-lite"
        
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
        
        try:
            response = client.models.generate_content(
                model=model_name,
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
            logger.info(f"Task decomposed into {len(result.get('subtasks', []))} subtasks")
            return result
            
        except Exception as e:
            return {"error": f"Task slicing failed: {str(e)}"}


    def _call_llm(self) -> Dict[str, Any]:
        from google.genai import types
        """Call LLM with system instructions and formatted history"""
        # Note: Avoid hardcoding API keys in production!
        client = genai.Client(api_key="AIzaSyBWtjDW4tu0cwV1FWquuC0dmzz_YdCNRNw") 
        model_name = "gemini-2.5-flash-lite"

        # 1. Format history for Gemini (Roles: user / model)
        # Skip messages[0] because it's the system prompt
        contents = []
        for msg in self.messages[1:]:
            role = "model" if msg["role"] == "assistant" else "user"
            contents.append({"role": role, "parts": [{"text": msg["content"]}]})

        try:
            # 2. Use system_instruction and enforce JSON output
            response = client.models.generate_content(
                model=model_name,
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
            return json.loads(llm_text)

        except Exception as e:
            return {
                "thought": "Internal API error or JSON parsing failed.",
                "tool": "chat",
                "args": {"response": f"I hit a snag: {str(e)}"}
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
            elif tool_name in ["fetch_url", "scrape_text"]:
                save_path = args.pop("path", None)
                if tool_name == "fetch_url": result = self.web_tool.fetch_url(**args)
                else: result = self.web_tool.scrape_text(**args)
                
                if save_path and result.get("success"):
                    content = result.get("text") or result.get("content")
                    if content:
                        self.fs_tool.create_file(save_path, str(content), overwrite=True)
                        result["saved_to_file"] = save_path
                return result
            elif tool_name == "web_search": return self.web_tool.web_search(**args)

            # --- SYSTEM TOOLS ---
            elif tool_name == "get_system_info": return self.system_tool.get_system_info()
            elif tool_name == "execute_shell": return self.system_tool.execute_shell(**args)
            
            # --- SAFE AUTOMATION TOOLS ---
            elif tool_name == "analyze_disk_usage": return self.safe_auto_tool.analyze_disk_usage(**args)
            elif tool_name == "disk_health_report": return self.safe_auto_tool.disk_health_report(**args)
            elif tool_name == "scan_email_folder": return self.safe_auto_tool.scan_email_folder(**args)
            elif tool_name == "backup_files": return self.safe_auto_tool.backup_files(**args)
            elif tool_name == "analyze_code_structure": return self.safe_auto_tool.analyze_code_structure(**args)
            elif tool_name == "generate_documentation_report": return self.safe_auto_tool.generate_documentation_report(**args)
            
            # --- TASK MANAGEMENT ---
            elif tool_name == "slice_task": return self._slice_task(**args)
            
            elif tool_name == "chat": return {"response": args.get("message")}
            elif tool_name == "error": return {"error": args.get("message")}
            else: return {"error": f"Unknown tool: {tool_name}"}

        except Exception as e:
            return {"error": str(e)}

    def run(self):
        print("AI Agent Started (Universal Edit Mode)")
        print("Type 'reset' to clear memory, 'quit' to exit.")
        print("=" * 60)
        
        while True:
            try:
                user_input = input("ai> ").strip()
                if user_input.lower() in ['quit', 'exit']: break
                if user_input.lower() == 'reset':
                    self._reset_memory()
                    print("[Memory Cleared]")
                    continue
                if not user_input: continue
                
                self.messages.append({"role": "user", "content": user_input})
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
                        self.messages.append({
                            "role": "user",
                            "content": f"Execute subtask {i}: {subtask.get('task')}"
                        })
                        
                        sub_response = self._call_llm()
                        sub_tool = sub_response.get("tool")
                        sub_args = sub_response.get("args", {})
                        
                        print(f"    [Tool]: {sub_tool}")
                        if sub_tool != "chat":
                            print(f"    [Args]: {json.dumps(sub_args, indent=2)}")
                        
                        sub_result = self.execute_tool(sub_tool, sub_args)
                        print(f"    [Result]: {json.dumps(sub_result, indent=2)}")
                        
                        self.messages.append({
                            "role": "user",
                            "content": f"Subtask {i} result: {json.dumps(sub_result)}"
                        })
                    
                    print("\n" + "=" * 60)
                    print("[All Subtasks Complete]")
                else:
                    print(f"\n[Result]:")
                    print(json.dumps(result, indent=2))
                    
                    self.messages.append({
                        "role": "user", 
                        "content": f"Tool '{tool_name}' output: {json.dumps(result)}"
                    })
                print()
                
            except KeyboardInterrupt:
                break
            except Exception as e:
                print(f"Error: {e}")

if __name__ == "__main__":
    AIAgent().run()