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

# Import Tools
from tools.filesystem import FilesystemTool
from tools.git_tools import GitTool
from tools.web_tools import WebTool
from tools.system_tools import SystemTool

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
- git_init: {repo_path} (Use this to start a new repository)
- git_status: {repo_path}
- git_add: {repo_path, files} (Stage files for commit. 'files' can be a list or ["."])
- git_commit: {repo_path, message} (Only works if files are staged first!)
- git_pull: {repo_path}
- git_push: {repo_path, confirmed}

# WEB
- web_search: {query}
- fetch_url: {url}
- scrape_text: {url}

# SYSTEM
- get_system_info: {} 
- execute_shell: {command}

RULES:
1. **Choose the Right Tool**: 
   - Modifying `permissions.json`? Use `edit_json`.
   - Modifying a Python script? Use `edit_file` with `replace`.
2. **Git Workflow**: You MUST use `git_add` before calling `git_commit`.
3. **Safety**: Never use `create_file` to edit an existing file unless you intend to wipe it.
4. **Format**: Output ONLY JSON.
"""

    def __init__(self):
        load_dotenv()
        self.permissions = self._load_permissions()
        
        # Initialize Tools
        self.fs_tool = FilesystemTool(self.permissions)
        self.git_tool = GitTool(self.permissions)
        self.web_tool = WebTool(self.permissions)
        self.system_tool = SystemTool()
        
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

    def _call_llm(self) -> Dict[str, Any]:
        """Call LLM with full history context"""
        url = "http://10.0.0.14:54321/v1/chat/completions"
        model_name = "Meta-Llama-3-8B-Instruct.Q4_0.gguf" 
        
        if len(self.messages) > 12:
            self.messages = [self.messages[0]] + self.messages[-10:]

        payload = {
            "model": model_name,
            "messages": self.messages,
            "temperature": 0.1,
            "max_tokens": 2048
        }

        try:
            response = requests.post(url, json=payload, timeout=180)
            response.raise_for_status()
            
            data = response.json()
            llm_text = data['choices'][0]['message']['content'].strip()
            self.messages.append({"role": "assistant", "content": llm_text})

            start_index = llm_text.find('{')
            if start_index != -1:
                try:
                    decoder = json.JSONDecoder()
                    parsed_json, _ = decoder.raw_decode(llm_text[start_index:])
                    return parsed_json
                except json.JSONDecodeError:
                    pass
            
            return {"tool": "chat", "args": {"message": llm_text}}
        except Exception as e:
            return {"tool": "error", "args": {"message": f"API Error: {str(e)}"}}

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