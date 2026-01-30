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
        Execute a shell command with some OS-aware helpers.
        WARNING: This gives the AI high-level control.
        """
        # Security: Basic dangerous command protection
        blocked_keywords = ["rm -rf /", ":(){ :|:& };:"]  # Basic fork bomb/wipe protection

        if any(b in command for b in blocked_keywords):
            return {"success": False, "error": "Command blocked by safety filter"}

        # OS-aware short-circuits for known commands to avoid timeouts
        os_name = platform.system()

        # Handle date request like 'date +%M %H' quickly and reliably
        if command.strip() == 'date +%M %H':
            from datetime import datetime
            now = datetime.now()
            # Return minute and hour (MM HH)
            return {
                "success": True,
                "return_code": 0,
                "stdout": now.strftime('%M %H'),
                "stderr": ""
            }

        # Handle attempts to use sudo/apt on Windows with a friendly message
        if os_name == 'Windows' and ('sudo ' in command or 'apt ' in command):
            return {
                "success": False,
                "return_code": 1,
                "stdout": "",
                "stderr": "'sudo' is not recognized as an internal or external command,\noperable program or batch file. On Windows use pip for Python packages (e.g., 'python -m pip install yt-dlp') and Task Scheduler (schtasks) for scheduling."
            }

        # Handle crontab on Windows
        if os_name == 'Windows' and 'crontab' in command:
            return {
                "success": False,
                "return_code": 1,
                "stdout": "",
                "stderr": "'crontab' is not available on Windows. Use 'schtasks' to schedule tasks in Task Scheduler."
            }

        # Playable YouTube pipeline on Windows: open URL in browser instead of piping to mpv
        if os_name == 'Windows' and 'yt-dlp' in command and 'mpv' in command:
            import re
            m = re.search(r"https?://\S+", command)
            if m:
                url = m.group(0)
                try:
                    # Open URL in default browser
                    os.startfile(url)
                    return {"success": True, "return_code": 0, "stdout": f"Opened URL in default browser: {url}", "stderr": ""}
                except Exception as e:
                    return {"success": False, "error": str(e)}

        # Fall back to executing the shell command normally
        try:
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

    def create_schtask(self, task_name: str, time: str, command: str, schedule: str = "ONCE", start_date: str = None, run_as_highest: bool = False, force: bool = False) -> Dict[str, Any]:
        """
        Create a Windows scheduled task using `schtasks`.
        - `time` should be HH:MM (24-hour)
        - `schedule` example: ONCE, DAILY, WEEKLY
        - `start_date` (optional) format: YYYY/MM/DD
        - `run_as_highest` adds `/RL HIGHEST`
        - `force` adds `/F` to overwrite existing task
        """
        if platform.system() != 'Windows':
            return {"success": False, "error": "schtasks is only available on Windows; use crontab on Unix."}

        import re
        if not re.match(r'^\d{2}:\d{2}$', time):
            return {"success": False, "error": "Invalid time format. Use 'HH:MM' 24-hour format."}

        parts = [
            'schtasks', '/Create', '/SC', schedule, '/ST', time, '/TN', f'"{task_name}"', '/TR', f'"{command}"'
        ]
        if start_date:
            parts.extend(['/SD', start_date])
        if run_as_highest:
            parts.extend(['/RL', 'HIGHEST'])
        if force:
            parts.append('/F')

        cmd = ' '.join(parts)
        try:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
            success = result.returncode == 0
            return {
                "success": success,
                "return_code": result.returncode,
                "stdout": result.stdout.strip(),
                "stderr": result.stderr.strip(),
                "command": cmd
            }
        except Exception as e:
            return {"success": False, "error": str(e)}