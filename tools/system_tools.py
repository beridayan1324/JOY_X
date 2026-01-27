"""
System Tools - UPGRADED
"""
import sys
import platform
import os
import subprocess
from typing import Dict, Any

class SystemTool:
    def get_system_info(self) -> Dict[str, Any]:
        return {
            "success": True,
            "os": platform.system(),
            "cwd": os.getcwd(),
            "user": os.getlogin()
        }

    def execute_shell(self, command: str) -> Dict[str, Any]:
        """
        Execute a shell command. 
        WARNING: This gives the AI high-level control.
        """
        # Security: You might want to block 'rm -rf /' or similar here.
        blocked_keywords = ["rm -rf /", ":(){ :|:& };:"] # Basic fork bomb/wipe protection
        
        if any(b in command for b in blocked_keywords):
            return {"success": False, "error": "Command blocked by safety filter"}

        try:
            # shell=True is dangerous but required for "full control"
            result = subprocess.run(
                command, 
                shell=True, 
                capture_output=True, 
                text=True, 
                timeout=10
            )
            return {
                "success": True,
                "return_code": result.returncode,
                "stdout": result.stdout.strip(),
                "stderr": result.stderr.strip()
            }
        except Exception as e:
            return {"success": False, "error": str(e)}