#!/usr/bin/env python3
"""
Main AI Agent REPL
Loads permissions, dispatches tool calls, logs actions
"""
import os
import json
import logging
from datetime import datetime
from pathlib import Path
from typing import Dict, Any
from dotenv import load_dotenv

from tools.filesystem import FilesystemTool
from tools.git_tools import GitTool
from tools.web_tools import WebTool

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
    
    SYSTEM_PROMPT = """You are a helpful AI assistant with access to specific tools.

You MUST respond ONLY with valid JSON in this exact format:
{
  "tool": "tool_name",
  "args": { "arg1": "value1", "arg2": "value2" }
}

Available tools:
- read_file: args: {path}
- create_file: args: {path, content, overwrite}
- list_dir: args: {path}
- git_status: args: {repo_path}
- git_commit: args: {repo_path, message}
- git_push: args: {repo_path, confirmed}
- web_search: args: {query}
- fetch_url: args: {url}
- scrape_text: args: {url}
- error: args: {message}

Rules:
- You may ONLY use these tools
- You may NOT invent new tools
- You may NOT execute arbitrary commands
- If a request is unsafe or impossible, use the "error" tool
- ALWAYS return valid JSON

Do NOT include any explanation outside the JSON."""

    def __init__(self, permissions_path: str = "permissions.json"):
        load_dotenv()
        
        # Load permissions
        with open(permissions_path, 'r') as f:
            self.permissions = json.load(f)
        
        # Initialize tools
        self.fs_tool = FilesystemTool(self.permissions)
        self.git_tool = GitTool(self.permissions)
        self.web_tool = WebTool(self.permissions)
        
        # Tool registry
        self.tools = {
            'read_file': self.fs_tool.read_file,
            'create_file': self.fs_tool.create_file,
            'list_dir': self.fs_tool.list_dir,
            'git_status': self.git_tool.git_status,
            'git_commit': self.git_tool.git_commit,
            'git_push': self.git_tool.git_push,
            'web_search': self.web_tool.web_search,
            'fetch_url': self.web_tool.fetch_url,
            'scrape_text': self.web_tool.scrape_text,
            'error': self._error_handler
        }
        
        logger.info("AI Agent initialized")
    
    def _error_handler(self, message: str) -> Dict[str, Any]:
        """Handle error tool calls"""
        return {
            "success": False,
            "error": message
        }
    
    def _call_llm(self, user_input: str) -> Dict[str, Any]:
        import requests
        """
        Call the local GPT4All API server with robust error handling.
        """
        # 1. VERIFY THIS NAME: Must match the name at the top of your GPT4All GUI
        model_name = "incomplete-Meta-Llama-3-8B-Instruct.Q4_0.gguf" 

        url = "http://localhost:4891/v1/chat/completions"
        
        payload = {
            "model": model_name,
            "messages": [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": user_input}
            ],
            "temperature": 0.1,
            "max_tokens": 512  # Prevents the truncation you saw
        }

        try:
            response = requests.post(url, json=payload, timeout=120)
            response.raise_for_status()

            data = response.json()
            llm_text = data['choices'][0]['message']['content'].strip()

            # Clean up Markdown (sometimes models wrap JSON in ```json blocks)
            if "```" in llm_text:
                llm_text = llm_text.split("```")[1]
                if llm_text.startswith("json"):
                    llm_text = llm_text[4:].strip()

            # Attempt to parse
            try:
                parsed = json.loads(llm_text)
                # Ensure it has the expected structure
                if "tool" in parsed:
                    return parsed
                else:
                    # If it's valid JSON but wrong format, wrap it as an error
                    return {"tool": "error", "args": {"message": f"Unexpected JSON: {llm_text}"}}
            
            except json.JSONDecodeError:
                # Fallback: If AI just sent plain text, treat it as an error tool call
                return {"tool": "error", "args": {"message": f"AI said: {llm_text}"}}

        except Exception as e:
            return {"tool": "error", "args": {"message": f"API Error: {str(e)}"}}
        

    def execute_tool(self, tool_name: str, args: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a tool with given arguments"""
        if tool_name not in self.tools:
            return {
                "success": False,
                "error": f"Unknown tool: {tool_name}"
            }
        
        try:
            tool_func = self.tools[tool_name]
            result = tool_func(**args)
            return result
        except Exception as e:
            logger.error(f"Tool execution error: {e}")
            return {
                "success": False,
                "error": str(e)
            }
    
    def log_action(self, user_input: str, tool: str, args: Dict, result: Dict):
        """Log action to file"""
        log_entry = {
            "timestamp": datetime.now().isoformat(),
            "user_input": user_input,
            "tool": tool,
            "arguments": args,
            "result": result,
            "success": result.get("success", False)
        }
        
        log_file = LOG_DIR / "actions.log"
        with open(log_file, 'a') as f:
            f.write(json.dumps(log_entry) + "\n")
    
    def run_repl(self):
        """Run the agent REPL"""
        print("=" * 60)
        print("AI Agent REPL - Phase 1")
        print("Type 'quit' or 'exit' to stop")
        print("=" * 60)
        print()
        
        while True:
            try:
                user_input = input("ai> ").strip()
                
                if user_input.lower() in ['quit', 'exit']:
                    print("Goodbye!")
                    break
                
                if not user_input:
                    continue
                
                # Call LLM to get tool selection
                print("\n[LLM Processing...]")
                llm_response = self._call_llm(user_input)
                
                # Parse LLM response
                tool_name = llm_response.get("tool")
                args = llm_response.get("args", {})
                
                print(f"[Tool Selected]: {tool_name}")
                print(f"[Arguments]: {json.dumps(args, indent=2)}")
                
                # Execute tool
                result = self.execute_tool(tool_name, args)
                
                # Display result
                print(f"\n[Result]:")
                print(json.dumps(result, indent=2))
                print()
                
                # Log action
                self.log_action(user_input, tool_name, args, result)
                
            except KeyboardInterrupt:
                print("\n\nInterrupted. Goodbye!")
                break
            except Exception as e:
                logger.error(f"REPL error: {e}")
                print(f"Error: {e}")


def main():
    """Main entry point"""
    agent = AIAgent()
    agent.run_repl()


if __name__ == "__main__":
    main()