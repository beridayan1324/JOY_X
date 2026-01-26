import sys
import platform
import os
from typing import Dict, Any

class SystemTool:
    def get_system_info(self) -> Dict[str, Any]:
        return {
            "success": True,
            "python_version": sys.version,
            "os": platform.system(),
            "username": os.getlogin(),
            "home_dir": os.path.expanduser("~"),
            "executable": sys.executable
        }