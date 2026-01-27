import os
import shutil
import json
from pathlib import Path
from typing import Dict, Any, List, Union

class FilesystemTool:
    def __init__(self, permissions: Dict[str, Any]):
        self.permissions = permissions
        self.base_dirs = [Path(p) for p in permissions.get("allowed_base_dirs", [])]

    def _validate_path(self, path: str) -> Path:
        """Security check to prevent accessing unauthorized folders."""
        target_path = Path(path).resolve()
        
        # 1. Check if path is within allowed base directories
        is_allowed = any(
            str(target_path).startswith(str(base)) 
            for base in self.base_dirs
        )
        
        # 2. Allow editing of 'permissions.json' explicitly if it's in the current working dir
        if not is_allowed and target_path.name == "permissions.json" and target_path.parent == Path.cwd():
            is_allowed = True

        if not is_allowed:
            raise PermissionError(f"Access denied: {path} is outside allowed directories.")
            
        return target_path

    def list_dir(self, path: str) -> Dict[str, Any]:
        try:
            target = self._validate_path(path)
            if not target.exists():
                return {"error": "Path does not exist"}
            
            items = []
            for item in target.iterdir():
                items.append({
                    "name": item.name,
                    "type": "dir" if item.is_dir() else "file",
                    "size": item.stat().st_size if item.is_file() else 0
                })
            return {"path": str(target), "items": items}
        except Exception as e:
            return {"error": str(e)}

    def read_file(self, path: str) -> Dict[str, Any]:
        try:
            target = self._validate_path(path)
            if not target.exists():
                return {"error": "File not found"}
            
            with open(target, 'r', encoding='utf-8') as f:
                content = f.read()
            return {"path": str(target), "content": content}
        except Exception as e:
            return {"error": str(e)}

    def create_file(self, path: str, content: str, overwrite: bool = False) -> Dict[str, Any]:
        try:
            target = self._validate_path(path)
            if target.exists() and not overwrite:
                return {"error": "File exists. Set overwrite=True to replace."}
            
            with open(target, 'w', encoding='utf-8') as f:
                f.write(content)
            return {"success": True, "path": str(target), "status": "created"}
        except Exception as e:
            return {"error": str(e)}

    def make_directory(self, path: str) -> Dict[str, Any]:
        try:
            target = self._validate_path(path)
            target.mkdir(parents=True, exist_ok=True)
            return {"success": True, "path": str(target), "status": "created"}
        except Exception as e:
            return {"error": str(e)}
            
    # --- UNIVERSAL TEXT EDITOR (For .py, .txt, .html) ---
    def edit_file(self, path: str, operation: str, content: str, target: str = None) -> Dict[str, Any]:
        """
        Surgically edits text files.
        operation: 'append' (add to bottom) or 'replace' (swap text)
        """
        try:
            validated_path = self._validate_path(path)
            
            if not validated_path.exists():
                return {"success": False, "error": "File not found."}

            with open(validated_path, 'r', encoding='utf-8') as f:
                original_data = f.read()

            new_data = original_data

            if operation == "append":
                if not new_data.endswith('\n'):
                    new_data += '\n'
                new_data += content
                
            elif operation == "replace":
                if not target:
                    return {"success": False, "error": "Missing 'target' for replace operation"}
                if target not in new_data:
                    return {"success": False, "error": f"Target text '{target}' not found."}
                new_data = new_data.replace(target, content)
            
            else:
                return {"success": False, "error": f"Unknown operation: {operation}"}

            with open(validated_path, 'w', encoding='utf-8') as f:
                f.write(new_data)

            return {"success": True, "operation": operation, "status": "File updated"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    # --- SMART JSON EDITOR (Robust against AI format errors) ---
    def edit_json(self, path: str, key: str, value: Any, action: str = "set") -> Dict[str, Any]:
        """
        Safely edits JSON files. Handles Lists vs Strings automatically.
        """
        try:
            validated_path = self._validate_path(path)
            
            if not validated_path.exists():
                return {"success": False, "error": "File not found."}

            with open(validated_path, 'r', encoding='utf-8') as f:
                try:
                    data = json.load(f)
                except json.JSONDecodeError:
                    return {"success": False, "error": "Invalid JSON format in file."}

            # --- SMART LOGIC STARTS HERE ---
            if action == "append":
                if key in data and isinstance(data[key], list):
                    # FIX: Check if 'value' is a list. If so, extend. If not, append.
                    if isinstance(value, list):
                        for item in value:
                            if item not in data[key]:
                                data[key].append(item)
                    else:
                        if value not in data[key]:
                            data[key].append(value)
                else:
                    return {"success": False, "error": f"Key '{key}' is not a list."}
            
            elif action == "remove":
                if key in data:
                    del data[key]
            
            elif action == "set":
                data[key] = value
            
            else:
                return {"success": False, "error": f"Unknown action: {action}"}
            # --- SMART LOGIC ENDS HERE ---

            with open(validated_path, 'w', encoding='utf-8') as f:
                json.dump(data, f, indent=2)

            return {"success": True, "path": str(validated_path), "status": "JSON updated"}

        except Exception as e:
            return {"success": False, "error": str(e)}

    def delete_item(self, path: str) -> Dict[str, Any]:
        try:
            target = self._validate_path(path)
            if not target.exists():
                return {"error": "Path not found"}
            
            if target.is_dir():
                shutil.rmtree(target)
            else:
                target.unlink()
            return {"success": True, "path": str(target), "status": "deleted"}
        except Exception as e:
            return {"error": str(e)}
            
    def move_item(self, source: str, destination: str) -> Dict[str, Any]:
        try:
            src = self._validate_path(source)
            dst = self._validate_path(destination)
            if not src.exists():
                return {"error": "Source not found"}
                
            shutil.move(str(src), str(dst))
            return {"success": True, "from": str(src), "to": str(dst)}
        except Exception as e:
            return {"error": str(e)}