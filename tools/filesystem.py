"""
Filesystem Tool with strict permission enforcement
"""
import os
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
        resolved_path = Path(path).resolve()
        
        # Check if path is within any allowed directory
        for base_dir in self.allowed_base_dirs:
            try:
                resolved_path.relative_to(base_dir)
                return resolved_path
            except ValueError:
                continue
        
        raise PermissionError(
            f"Access denied: {path} is not within allowed directories. "
            f"Allowed: {[str(d) for d in self.allowed_base_dirs]}"
        )
    
    def _check_file_size(self, path: Path) -> None:
        """Check if file size is within limits"""
        if not path.exists():
            return
        
        size_kb = path.stat().st_size / 1024
        if size_kb > self.max_file_size_kb:
            raise PermissionError(
                f"File too large: {size_kb:.2f}KB exceeds limit of {self.max_file_size_kb}KB"
            )
    
    def read_file(self, path: str) -> Dict[str, Any]:
        """
        Read file contents
        
        Args:
            path: File path to read
            
        Returns:
            dict with success, path, content
        """
        try:
            validated_path = self._validate_path(path)
            self._check_file_size(validated_path)
            
            if not validated_path.exists():
                return {
                    "success": False,
                    "error": f"File not found: {path}"
                }
            
            if not validated_path.is_file():
                return {
                    "success": False,
                    "error": f"Not a file: {path}"
                }
            
            # Try to read as text
            try:
                content = validated_path.read_text(encoding='utf-8')
            except UnicodeDecodeError:
                return {
                    "success": False,
                    "error": "File is not a text file (binary content detected)"
                }
            
            return {
                "success": True,
                "path": str(validated_path),
                "content": content,
                "size_bytes": validated_path.stat().st_size
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def create_file(self, path: str, content: str, overwrite: bool = False) -> Dict[str, Any]:
        """
        Create or overwrite a file
        
        Args:
            path: File path to create
            content: File content
            overwrite: Allow overwriting existing file
            
        Returns:
            dict with success, path, bytes_written
        """
        try:
            validated_path = self._validate_path(path)
            
            # Check if file exists and overwrite is not allowed
            if validated_path.exists() and not overwrite:
                return {
                    "success": False,
                    "error": f"File exists and overwrite=False: {path}"
                }
            
            # Create parent directories if needed
            validated_path.parent.mkdir(parents=True, exist_ok=True)
            
            # Check content size
            content_size_kb = len(content.encode('utf-8')) / 1024
            if content_size_kb > self.max_file_size_kb:
                return {
                    "success": False,
                    "error": f"Content too large: {content_size_kb:.2f}KB exceeds limit of {self.max_file_size_kb}KB"
                }
            
            # Write file
            bytes_written = validated_path.write_text(content, encoding='utf-8')
            
            return {
                "success": True,
                "path": str(validated_path),
                "bytes_written": bytes_written,
                "overwritten": validated_path.exists()
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }
    
    def list_dir(self, path: str) -> Dict[str, Any]:
        """
        List directory contents
        
        Args:
            path: Directory path to list
            
        Returns:
            dict with success, path, entries
        """
        try:
            validated_path = self._validate_path(path)
            
            if not validated_path.exists():
                return {
                    "success": False,
                    "error": f"Directory not found: {path}"
                }
            
            if not validated_path.is_dir():
                return {
                    "success": False,
                    "error": f"Not a directory: {path}"
                }
            
            # List directory contents
            entries = []
            for item in sorted(validated_path.iterdir()):
                entry = {
                    "name": item.name,
                    "type": "directory" if item.is_dir() else "file",
                    "path": str(item)
                }
                
                if item.is_file():
                    entry["size_bytes"] = item.stat().st_size
                
                entries.append(entry)
            
            return {
                "success": True,
                "path": str(validated_path),
                "entries": entries,
                "count": len(entries)
            }
            
        except Exception as e:
            return {
                "success": False,
                "error": str(e)
            }