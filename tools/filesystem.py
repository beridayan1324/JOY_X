"""
Filesystem Tool with strict permission enforcement - UPGRADED
"""
import os
import shutil
from pathlib import Path
from typing import Dict, Any, List

class FilesystemTool:
    """Secure filesystem operations with whitelisted directories"""
    
    def __init__(self, permissions: Dict[str, Any]):
        self.allowed_base_dirs = [
            Path(d).resolve() for d in permissions.get("allowed_base_dirs", [])
        ]
        self.max_file_size_kb = permissions.get("max_file_size_kb", 1024)
    
    def _validate_path(self, path: str) -> Path:
        """Validate that path is within allowed directories"""
        try:
            resolved_path = Path(path).resolve()
            # Allow non-existent paths if parent is valid (for creation)
            if not resolved_path.exists():
                check_path = resolved_path.parent
            else:
                check_path = resolved_path

            for base_dir in self.allowed_base_dirs:
                try:
                    # Check if check_path is subpath of base_dir
                    if str(check_path).startswith(str(base_dir)):
                        return resolved_path
                except ValueError:
                    continue
            
            raise PermissionError(f"Access denied: {path}")
            
        except Exception as e:
            raise PermissionError(f"Invalid path structure: {str(e)}")

    def read_file(self, path: str) -> Dict[str, Any]:
        try:
            valid_path = self._validate_path(path)
            if not valid_path.exists():
                return {"success": False, "error": "File not found"}
            
            # Size check
            if valid_path.stat().st_size > self.max_file_size_kb * 1024:
                return {"success": False, "error": "File too large"}

            with open(valid_path, 'r', encoding='utf-8', errors='ignore') as f:
                content = f.read()
                
            return {"success": True, "content": content, "path": str(valid_path)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def create_file(self, path: str, content: str, overwrite: bool = False) -> Dict[str, Any]:
        try:
            valid_path = self._validate_path(path)
            if valid_path.exists() and not overwrite:
                return {"success": False, "error": "File exists and overwrite=False"}
            
            with open(valid_path, 'w', encoding='utf-8') as f:
                f.write(content)
                
            return {"success": True, "path": str(valid_path), "status": "created"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def make_directory(self, path: str) -> Dict[str, Any]:
        """Create a new directory (recursive)"""
        try:
            valid_path = self._validate_path(path)
            valid_path.mkdir(parents=True, exist_ok=True)
            return {"success": True, "path": str(valid_path), "status": "created_dir"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def move_item(self, source: str, destination: str) -> Dict[str, Any]:
        """Move or rename a file/folder"""
        try:
            src = self._validate_path(source)
            dst = self._validate_path(destination)
            
            if not src.exists():
                return {"success": False, "error": "Source does not exist"}
                
            shutil.move(str(src), str(dst))
            return {"success": True, "from": str(src), "to": str(dst)}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def delete_item(self, path: str) -> Dict[str, Any]:
        """Delete a file or empty directory"""
        try:
            p = self._validate_path(path)
            if not p.exists():
                return {"success": False, "error": "Path not found"}
            
            if p.is_dir():
                p.rmdir() # Only removes empty dirs for safety
            else:
                p.unlink()
                
            return {"success": True, "path": str(p), "status": "deleted"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def list_dir(self, path: str = ".") -> Dict[str, Any]:
        try:
            # Handle default dot
            if path == ".":
                # Find the first allowed base dir to default to, or use cwd if allowed
                path = str(self.allowed_base_dirs[0])
                
            validated_path = self._validate_path(path)
            
            if not validated_path.exists() or not validated_path.is_dir():
                return {"success": False, "error": f"Invalid directory: {path}"}
            
            entries = []
            for item in sorted(validated_path.iterdir()):
                entries.append({
                    "name": item.name,
                    "type": "dir" if item.is_dir() else "file",
                    "path": str(item)
                })
            
            return {"success": True, "path": str(validated_path), "entries": entries}
        except Exception as e:
            return {"success": False, "error": str(e)}