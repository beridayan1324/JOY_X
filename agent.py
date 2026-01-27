#!/usr/bin/env python3
"""
Main AI Agent REPL
Loads permissions, dispatches tool calls, logs actions, and handles LLM communication.
"""
import os
import json
import logging
import requests
from datetime import datetime
from pathlib import Path
from typing import Dict, Any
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
    """Secure AI Agent with explicit tool dispatching"""
    
    # --- SYSTEM PROMPT ---
    # Defines the persona and strictly enforces the JSON format and tool names.
    SYSTEM_PROMPT = """You are a helpful AI assistant with FULL CONTROL over this system via tools.

You MUST respond ONLY with valid JSON in this exact format:
{
  "tool": "tool_name",
  "args": { "arg1": "value1" }
}

Available tools:
# FILESYSTEM
- list_dir: {path} (Lists files. If path is unknown, use ".")
- read_file: {path}
- create_file: {path, content, overwrite}
- make_directory: {path} (Creates folders recursively)
- move_item: {source, destination} (Rename or move)
- delete_item: {path} (Files or empty dirs)

# GIT
- git_status: {repo_path}
- git_diff: {repo_path}
- git_pull: {repo_path}
- git_commit: {repo_path, message}
- git_push: {repo_path, confirmed}

# WEB
- web_search: {query}
- fetch_url: {url} (Get raw HTML)
- scrape_text: {url} (Get clean text)
- download_file: {url, path}

# SYSTEM
- get_system_info: {} 
- execute_shell: {command} (Run terminal commands. Use caution.)

Rules:
1. You may ONLY use these specific tool names. Do NOT use "create_dir", use "make_directory".
2. If the user asks to "save" web content to a file, add a "path" argument to fetch_url or scrape_text.
3. Use list_dir to find paths if you are unsure.
4. Output ONLY JSON.
"""

    def __init__(self):
        load_dotenv()
        self.permissions = self._load_permissions()
        
        # Initialize Tools
        self.fs_tool = FilesystemTool(self.permissions)
        self.git_tool = GitTool(self.permissions)
        self.web_tool = WebTool(self.permissions)
        self.system_tool = SystemTool()
        
    def _load_permissions(self) -> Dict[str, Any]:
        """Load permissions from JSON file"""
        try:
            with open("permissions.json", "r") as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning("permissions.json not found, using defaults")
            return {}

    def _call_llm(self, user_input: str) -> Dict[str, Any]:
        """Call the local LLM with robust JSON parsing."""
        # UPDATE THIS IP IF YOUR LOCAL SERVER IP CHANGES
        url = "http://10.0.0.14:54321/v1/chat/completions"
        model_name = "Meta-Llama-3-8B-Instruct.Q4_0.gguf" 
        
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_input}
            ],
            "temperature": 0.1,
            "max_tokens": 1024
        }

        try:
            response = requests.post(url, json=payload, timeout=180)
            response.raise_for_status()

            data = response.json()
            llm_text = data['choices'][0]['message']['content'].strip()

            # --- ROBUST JSON PARSING ---
            # Finds the first '{' to ignore any preamble text
            start_index = llm_text.find('{')
            if start_index != -1:
                try:
                    decoder = json.JSONDecoder()
                    parsed_json, _ = decoder.raw_decode(llm_text[start_index:])
                    if "tool" in parsed_json:
                        return parsed_json
                    else:
                        return {"tool": "error", "args": {"message": "JSON output missing 'tool' key"}}
                except json.JSONDecodeError:
                    pass
            
            # If JSON fails, return as chat message
            return {"tool": "chat", "args": {"message": llm_text}}

        except Exception as e:
            logger.error(f"LLM Call failed: {e}")
            return {"tool": "error", "args": {"message": f"API Error: {str(e)}"}}

    def execute_tool(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Dispatch tool calls to appropriate handlers"""
        try:
            # --- FILESYSTEM ---
            if tool_name == "read_file":
                return self.fs_tool.read_file(**args)
            elif tool_name == "create_file":
                return self.fs_tool.create_file(**args)
            elif tool_name == "list_dir":
                if "path" not in args: args["path"] = "."
                return self.fs_tool.list_dir(**args)
            elif tool_name == "make_directory":
                return self.fs_tool.make_directory(**args)
            elif tool_name == "move_item":
                return self.fs_tool.move_item(**args)
            elif tool_name == "delete_item":
                return self.fs_tool.delete_item(**args)
            
            # --- GIT ---
            elif tool_name == "git_status":
                if "repo_path" not in args: args["repo_path"] = "."
                return self.git_tool.git_status(**args)
            elif tool_name == "git_diff":
                return self.git_tool.git_diff(**args)
            elif tool_name == "git_pull":
                return self.git_tool.git_pull(**args)
            elif tool_name == "git_commit":
                return self.git_tool.git_commit(**args)
            elif tool_name == "git_push":
                return self.git_tool.git_push(**args)

            # --- WEB (With Scrape & Save Fix) ---
            elif tool_name == "web_search":
                return self.web_tool.web_search(**args)
                
            elif tool_name == "fetch_url" or tool_name == "scrape_text":
                # 1. Extract 'path' if the LLM provided it (it's not valid for the web tool itself)
                save_path = args.pop("path", None)
                
                # 2. Run the actual web tool
                if tool_name == "fetch_url":
                    result = self.web_tool.fetch_url(**args)
                else:
                    result = self.web_tool.scrape_text(**args)
                
                # 3. If we have a path and the fetch succeeded, save the file
                if save_path and result.get("success"):
                    # 'scrape_text' returns 'text', 'fetch_url' usually returns raw content.
                    # We check for 'text' first, then fallback to 'content' or stringify the whole result.
                    content = result.get("text") or result.get("content")
                    
                    if content:
                        save_result = self.fs_tool.create_file(save_path, str(content), overwrite=True)
                        result["saved_to_file"] = save_result
                    else:
                        result["saved_to_file"] = {"success": False, "error": "No content retrieved to save"}

                return result

            elif tool_name == "download_file":
                return self.web_tool.download_file(**args)

            # --- SYSTEM ---
            elif tool_name == "get_system_info":
                return self.system_tool.get_system_info()
            elif tool_name == "execute_shell":
                return self.system_tool.execute_shell(**args)

            # --- CHAT / ERROR ---
            elif tool_name == "chat":
                return {"success": True, "response": args.get("message")}
            elif tool_name == "error":
                return {"success": False, "error": args.get("message")}
            
            else:
                return {"success": False, "error": f"Unknown tool: {tool_name}"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def log_action(self, user_input: str, tool: str, args: Dict, result: Dict):
        """Log action to JSONL file"""
        entry = {
            "timestamp": datetime.now().isoformat(),
            "user_input": user_input,
            "tool": tool,
            "args": args,
            "result": result
        }
        with open(LOG_DIR / "history.jsonl", "a") as f:
            f.write(json.dumps(entry) + "\n")

    def run(self):
        """Main Loop"""
        print("AI Agent Started (Secure Mode)")
        print(f"Permissions loaded: {len(self.permissions)} rules")
        print("Type 'quit' or 'exit' to stop")
        print("=" * 60)
        
        while True:
            try:
                user_input = input("ai> ").strip()
                if user_input.lower() in ['quit', 'exit']:
                    break
                if not user_input:
                    continue
                
                print("\n[LLM Processing...]")
                llm_response = self._call_llm(user_input)
                
                tool_name = llm_response.get("tool")
                args = llm_response.get("args", {})
                
                print(f"[Tool Selected]: {tool_name}")
                if tool_name != "chat":
                    print(f"[Arguments]: {json.dumps(args, indent=2)}")
                
                result = self.execute_tool(tool_name, args)
                
                print(f"\n[Result]:")
                if isinstance(result, dict) and result.get("success", False):
                    # Pretty print successful JSON results
                    print(json.dumps(result, indent=2))
                else:
                    # Print errors or simple strings directly
                    print(result)
                print()
                
                self.log_action(user_input, tool_name, args, result)
                
            except KeyboardInterrupt:
                print("\nStopping...")
                break
            except Exception as e:
                logger.error(f"REPL error: {e}")
                print(f"Error: {e}")

if __name__ == "__main__":
    agent = AIAgent()
    agent.run()