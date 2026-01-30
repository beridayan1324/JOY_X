"""
Input Control Tool
- Provides controlled mouse and keyboard automation via pyautogui
- Requires explicit permission in permissions.json: "allow_input_control": true
- Requires runtime confirmation in the REPL: type `CONFIRM INPUT CONTROL`
- Defaults to dry_run=True for safety unless explicitly requested
"""
from typing import Dict, Any, List
import time
import webbrowser

try:
    import pyautogui
    pyautogui.FAILSAFE = True  # move mouse to top-left (0,0) to abort
    pyautogui.PAUSE = 0.05
    HAS_PYAUTOGUI = True
except Exception:
    HAS_PYAUTOGUI = False


class InputControlTool:
    def __init__(self, permissions: Dict[str, Any] = None):
        self.permissions = permissions or {}
        self.allowed = bool(self.permissions.get("allow_input_control", False))

    def _describe(self, action: Dict[str, Any]) -> str:
        return f"{action.get('action')} -> { {k:v for k,v in action.items() if k!='action'} }"

    def execute(self, action: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a single action or a sequence of actions.
        action: { action: str, ... }
        Supported actions: move, click, double_click, type, hotkey, open_url, wait, sequence
        If `dry_run` is True (default), no real input is performed.
        """
        if not isinstance(action, dict):
            return {"success": False, "error": "Action must be a dict"}

        dry_run = bool(action.get("dry_run", True))

        if action.get("action") == "sequence":
            seq: List[Dict[str, Any]] = action.get("sequence", [])
            planned = [self._describe(a) for a in seq]
            if dry_run:
                return {"success": True, "dry_run": True, "planned": planned}

            results = []
            for a in seq:
                r = self.execute({**a, "dry_run": False})
                results.append(r)
                if not r.get("success"):
                    return {"success": False, "error": "Sequence aborted", "results": results}
            return {"success": True, "results": results}

        act = action.get("action")
        planned = self._describe(action)
        if dry_run:
            return {"success": True, "dry_run": True, "planned": planned}

        if not self.allowed:
            return {"success": False, "error": "Input control not allowed by permissions.json"}

        if not HAS_PYAUTOGUI:
            return {"success": False, "error": "pyautogui is not installed. Install with 'python -m pip install pyautogui pillow'"}

        try:
            if act == "open_url":
                url = action.get("url")
                if not url:
                    return {"success": False, "error": "Missing 'url' for open_url"}
                webbrowser.open(url)
                return {"success": True, "action": "open_url", "url": url}

            if act == "move":
                x = action.get("x")
                y = action.get("y")
                duration = float(action.get("duration", 0))
                if x is None or y is None:
                    return {"success": False, "error": "Missing x/y for move"}
                pyautogui.moveTo(int(x), int(y), duration=duration)
                return {"success": True, "action": "move", "x": x, "y": y}

            if act == "click":
                x = action.get("x")
                y = action.get("y")
                button = action.get("button", "left")
                clicks = int(action.get("clicks", 1))
                interval = float(action.get("interval", 0.0))
                if x is not None and y is not None:
                    pyautogui.click(x=int(x), y=int(y), clicks=clicks, interval=interval, button=button)
                else:
                    pyautogui.click()
                return {"success": True, "action": "click"}

            if act == "double_click":
                pyautogui.doubleClick()
                return {"success": True, "action": "double_click"}

            if act == "type":
                text = str(action.get("text", ""))
                interval = float(action.get("interval", 0.05))
                pyautogui.write(text, interval=interval)
                return {"success": True, "action": "type", "text": text}

            if act == "hotkey":
                keys = action.get("keys")
                if not isinstance(keys, (list, tuple)):
                    return {"success": False, "error": "'keys' must be a list for hotkey"}
                pyautogui.hotkey(*keys)
                return {"success": True, "action": "hotkey", "keys": keys}

            if act == "wait":
                seconds = float(action.get("seconds", 1))
                time.sleep(seconds)
                return {"success": True, "action": "wait", "seconds": seconds}

            return {"success": False, "error": f"Unknown action: {act}"}

        except Exception as e:
            return {"success": False, "error": str(e)}