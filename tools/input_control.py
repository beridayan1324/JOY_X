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
        Supported actions: move, click, double_click, type, hotkey, open_url, wait, sequence,
        scroll, press, key_down, key_up, drag, macro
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
            if act == "macro":
                name = str(action.get("name", "")).lower()
                params = action.get("params", {}) or {}
                seq = self._macro_sequence(name, params)
                if not seq:
                    return {"success": False, "error": f"Unknown macro: {name}"}
                return self.execute({"action": "sequence", "sequence": seq, "dry_run": False})

            if act == "open_url":
                url = action.get("url")
                if not url:
                    return {"success": False, "error": "Missing 'url' for open_url"}
                webbrowser.open_new_tab(url)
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

            if act == "scroll":
                clicks = int(action.get("clicks", -500))
                pyautogui.scroll(clicks)
                return {"success": True, "action": "scroll", "clicks": clicks}

            if act == "press":
                key = action.get("key")
                if not key:
                    return {"success": False, "error": "Missing 'key' for press"}
                pyautogui.press(key)
                return {"success": True, "action": "press", "key": key}

            if act == "key_down":
                key = action.get("key")
                if not key:
                    return {"success": False, "error": "Missing 'key' for key_down"}
                pyautogui.keyDown(key)
                return {"success": True, "action": "key_down", "key": key}

            if act == "key_up":
                key = action.get("key")
                if not key:
                    return {"success": False, "error": "Missing 'key' for key_up"}
                pyautogui.keyUp(key)
                return {"success": True, "action": "key_up", "key": key}

            if act == "drag":
                x = action.get("x")
                y = action.get("y")
                duration = float(action.get("duration", 0.2))
                if x is None or y is None:
                    return {"success": False, "error": "Missing x/y for drag"}
                pyautogui.dragTo(int(x), int(y), duration=duration)
                return {"success": True, "action": "drag", "x": x, "y": y}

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

    def _macro_sequence(self, name: str, params: Dict[str, Any]) -> List[Dict[str, Any]]:
        """High-level reusable UI macros."""
        wait = float(params.get("wait", 1.5))
        if name == "open_drive_recents":
            return [
                {"action": "open_url", "url": "https://drive.google.com/drive/recent"},
                {"action": "wait", "seconds": max(wait, 2)},
            ]
        if name == "open_url_and_wait":
            url = params.get("url")
            if not url:
                return []
            return [
                {"action": "open_url", "url": url},
                {"action": "wait", "seconds": max(wait, 1)},
            ]
        if name == "focus_address_bar":
            return [
                {"action": "hotkey", "keys": ["ctrl", "l"]},
                {"action": "wait", "seconds": 0.2},
            ]
        if name == "type_and_enter":
            text = params.get("text", "")
            return [
                {"action": "type", "text": text},
                {"action": "hotkey", "keys": ["enter"]},
            ]
        if name == "search_google":
            query = params.get("query", "")
            return [
                {"action": "open_url", "url": "https://www.google.com"},
                {"action": "wait", "seconds": max(wait, 2)},
                {"action": "hotkey", "keys": ["ctrl", "l"]},
                {"action": "type", "text": query},
                {"action": "hotkey", "keys": ["enter"]},
                {"action": "wait", "seconds": max(wait, 2)},
            ]
        return []