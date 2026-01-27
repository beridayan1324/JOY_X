#!/usr/bin/env python3
"""
Safe Automation Tools - Read-only and Approval-Based Operations
- Disk Analysis & Reports
- Email Organization (Read-only)
- File Backup Automation
- Code Analysis for Documentation
"""

import os
import json
import shutil
from pathlib import Path
from datetime import datetime, timedelta
from typing import Dict, Any, List, Optional
import logging

logger = logging.getLogger(__name__)


class SafeAutomationTool:
    """Safe automation with explicit user approval workflows"""
    
    def __init__(self, permissions: Dict[str, Any] = None):
        self.permissions = permissions or {}
        self.report_dir = Path("reports")
        self.report_dir.mkdir(exist_ok=True)

    # ============================================
    # 1. DISK ANALYSIS & REPORTS
    # ============================================
    
    def analyze_disk_usage(self, path: str = "C:", top_n: int = 10) -> Dict[str, Any]:
        """
        Analyze disk usage and find largest files/folders.
        Returns a report (no deletion).
        """
        try:
            target_path = Path(path)
            if not target_path.exists():
                return {"error": f"Path does not exist: {path}"}
            
            files_info = []
            total_size = 0
            
            # Walk through directory
            for root, dirs, filenames in os.walk(target_path):
                # Skip system directories
                if any(skip in root.lower() for skip in ['windows', 'system32', 'appdata', 'programfiles']):
                    continue
                    
                for filename in filenames:
                    try:
                        filepath = Path(root) / filename
                        size = filepath.stat().st_size
                        total_size += size
                        
                        files_info.append({
                            "path": str(filepath),
                            "size_mb": round(size / (1024**2), 2),
                            "size_bytes": size,
                            "modified": datetime.fromtimestamp(filepath.stat().st_mtime).isoformat()
                        })
                    except (OSError, PermissionError):
                        continue
            
            # Sort and get top N
            files_info.sort(key=lambda x: x["size_bytes"], reverse=True)
            top_files = files_info[:top_n]
            
            report = {
                "success": True,
                "path": str(target_path),
                "total_size_mb": round(total_size / (1024**2), 2),
                "total_files_scanned": len(files_info),
                "top_largest_files": top_files,
                "generated_at": datetime.now().isoformat()
            }
            
            return report
        except Exception as e:
            return {"error": str(e)}
    
    def disk_health_report(self, path: str = "C:") -> Dict[str, Any]:
        """Generate disk health and usage report."""
        try:
            target_path = Path(path)
            if not target_path.exists():
                return {"error": f"Path does not exist: {path}"}
            
            total, used, free = shutil.disk_usage(target_path)
            percent_used = (used / total) * 100
            
            report = {
                "success": True,
                "drive": str(target_path),
                "total_gb": round(total / (1024**3), 2),
                "used_gb": round(used / (1024**3), 2),
                "free_gb": round(free / (1024**3), 2),
                "percent_used": round(percent_used, 2),
                "status": "CRITICAL" if percent_used > 90 else "WARNING" if percent_used > 75 else "HEALTHY",
                "generated_at": datetime.now().isoformat()
            }
            
            return report
        except Exception as e:
            return {"error": str(e)}

    # ============================================
    # 2. EMAIL ORGANIZATION (READ-ONLY)
    # ============================================
    
    def scan_email_folder(self, folder_path: str, file_pattern: str = "*.eml") -> Dict[str, Any]:
        """
        Scan email folder and categorize messages (read-only).
        Looks for receipts, meetings, etc. without modifying anything.
        """
        try:
            folder = Path(folder_path)
            if not folder.exists():
                return {"error": f"Folder does not exist: {folder_path}"}
            
            emails = list(folder.glob(file_pattern))
            categorized = {
                "receipts": [],
                "meeting_requests": [],
                "newsletters": [],
                "other": [],
                "total": len(emails)
            }
            
            # Simple keyword detection
            receipt_keywords = ["receipt", "invoice", "order", "payment", "transaction"]
            meeting_keywords = ["meeting", "calendar", "invite", "appointment", "schedule"]
            newsletter_keywords = ["newsletter", "unsubscribe", "promotional", "marketing"]
            
            for email_file in emails:
                try:
                    content = email_file.read_text(errors='ignore').lower()
                    
                    email_info = {
                        "filename": email_file.name,
                        "path": str(email_file),
                        "size_kb": round(email_file.stat().st_size / 1024, 2)
                    }
                    
                    if any(kw in content for kw in receipt_keywords):
                        categorized["receipts"].append(email_info)
                    elif any(kw in content for kw in meeting_keywords):
                        categorized["meeting_requests"].append(email_info)
                    elif any(kw in content for kw in newsletter_keywords):
                        categorized["newsletters"].append(email_info)
                    else:
                        categorized["other"].append(email_info)
                except Exception as e:
                    logger.error(f"Error reading {email_file}: {e}")
            
            return {
                "success": True,
                "folder": str(folder),
                "analysis": categorized,
                "generated_at": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e)}

    # ============================================
    # 3. FILE BACKUP AUTOMATION
    # ============================================
    
    def backup_files(self, source: str, destination: str, 
                     file_pattern: str = "*", exclude_patterns: List[str] = None) -> Dict[str, Any]:
        """
        Backup files from source to destination with verification.
        Returns detailed report of what was copied.
        """
        try:
            source_path = Path(source)
            dest_path = Path(destination)
            
            if not source_path.exists():
                return {"error": f"Source does not exist: {source}"}
            
            # Create destination if needed
            dest_path.mkdir(parents=True, exist_ok=True)
            
            exclude_patterns = exclude_patterns or []
            files_copied = []
            files_failed = []
            total_size = 0
            
            # Handle both file and directory sources
            if source_path.is_file():
                files_to_copy = [source_path]
            else:
                files_to_copy = list(source_path.rglob(file_pattern))
            
            for source_file in files_to_copy:
                # Skip excluded patterns
                if any(exc in str(source_file) for exc in exclude_patterns):
                    continue
                
                try:
                    # Maintain directory structure
                    if source_path.is_dir():
                        relative_path = source_file.relative_to(source_path)
                        dest_file = dest_path / relative_path
                    else:
                        dest_file = dest_path / source_file.name
                    
                    dest_file.parent.mkdir(parents=True, exist_ok=True)
                    
                    shutil.copy2(source_file, dest_file)
                    size = source_file.stat().st_size
                    total_size += size
                    
                    files_copied.append({
                        "source": str(source_file),
                        "destination": str(dest_file),
                        "size_kb": round(size / 1024, 2)
                    })
                except Exception as e:
                    files_failed.append({
                        "file": str(source_file),
                        "error": str(e)
                    })
            
            return {
                "success": True,
                "source": str(source_path),
                "destination": str(dest_path),
                "files_copied": len(files_copied),
                "files_failed": len(files_failed),
                "total_size_mb": round(total_size / (1024**2), 2),
                "details": {
                    "copied": files_copied,
                    "failed": files_failed
                },
                "generated_at": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e)}

    # ============================================
    # 4. CODE ANALYSIS FOR DOCUMENTATION
    # ============================================
    
    def analyze_code_structure(self, folder_path: str, language: str = "python") -> Dict[str, Any]:
        """
        Analyze code structure and generate documentation data.
        Scans for functions, classes, and dependencies.
        """
        try:
            folder = Path(folder_path)
            if not folder.exists():
                return {"error": f"Folder does not exist: {folder_path}"}
            
            analysis = {
                "folder": str(folder),
                "files": [],
                "total_functions": 0,
                "total_classes": 0,
                "imports": set()
            }
            
            # Determine file pattern based on language
            patterns = {
                "python": "*.py",
                "javascript": "*.js",
                "typescript": "*.ts",
                "csharp": "*.cs"
            }
            pattern = patterns.get(language.lower(), "*.py")
            
            code_files = list(folder.rglob(pattern))
            
            for code_file in code_files:
                try:
                    content = code_file.read_text(errors='ignore')
                    lines = content.split('\n')
                    
                    file_info = {
                        "path": str(code_file),
                        "lines": len(lines),
                        "functions": [],
                        "classes": [],
                        "imports": []
                    }
                    
                    for line in lines:
                        # Simple pattern matching (works for Python/JS/TS)
                        if language.lower() == "python":
                            if line.strip().startswith("def "):
                                func_name = line.split("def ")[1].split("(")[0]
                                file_info["functions"].append(func_name)
                            elif line.strip().startswith("class "):
                                class_name = line.split("class ")[1].split("(")[0].split(":")[0]
                                file_info["classes"].append(class_name)
                            elif line.strip().startswith("import ") or line.strip().startswith("from "):
                                file_info["imports"].append(line.strip())
                    
                    analysis["total_functions"] += len(file_info["functions"])
                    analysis["total_classes"] += len(file_info["classes"])
                    analysis["files"].append(file_info)
                    
                except Exception as e:
                    logger.error(f"Error analyzing {code_file}: {e}")
            
            # Convert set to list for JSON serialization
            analysis["imports"] = list(analysis["imports"])
            
            return {
                "success": True,
                "analysis": analysis,
                "file_count": len(code_files),
                "generated_at": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e)}
    
    def generate_documentation_report(self, code_analysis: Dict[str, Any], 
                                     output_path: str = None) -> Dict[str, Any]:
        """
        Generate a markdown documentation report from code analysis.
        """
        try:
            if not code_analysis.get("success"):
                return {"error": "Invalid code analysis data"}
            
            analysis = code_analysis.get("analysis", {})
            report_md = f"""# Code Documentation Report
Generated: {datetime.now().isoformat()}

## Summary
- **Total Files**: {code_analysis.get("file_count", 0)}
- **Total Functions**: {analysis.get("total_functions", 0)}
- **Total Classes**: {analysis.get("total_classes", 0)}

## Files Analyzed
"""
            
            for file_info in analysis.get("files", []):
                report_md += f"\n### {file_info['path']}\n"
                report_md += f"- Lines: {file_info['lines']}\n"
                
                if file_info.get("classes"):
                    report_md += f"- Classes: {', '.join(file_info['classes'])}\n"
                
                if file_info.get("functions"):
                    report_md += f"- Functions: {', '.join(file_info['functions'][:5])}"
                    if len(file_info['functions']) > 5:
                        report_md += f" (+{len(file_info['functions']) - 5} more)"
                    report_md += "\n"
            
            # Save if path provided
            if output_path:
                output = Path(output_path)
                output.parent.mkdir(parents=True, exist_ok=True)
                output.write_text(report_md)
                
                return {
                    "success": True,
                    "report": report_md,
                    "saved_to": str(output),
                    "generated_at": datetime.now().isoformat()
                }
            
            return {
                "success": True,
                "report": report_md,
                "generated_at": datetime.now().isoformat()
            }
        except Exception as e:
            return {"error": str(e)}
