# AI Agent - Safe Automation Tools Guide

## Overview
Your AI Agent now has 4 powerful safe automation tools for productive tasks without security risks.

---

## 📊 1. DISK ANALYSIS & REPORTS

### `analyze_disk_usage` - Find Largest Files
**Purpose:** Identify what's taking up space on your disk.

**Example:**
```json
{
  "thought": "User wants to know what's using disk space",
  "tool": "analyze_disk_usage",
  "args": {
    "path": "C:",
    "top_n": 10
  }
}
```

**Output:** Lists top 10 largest files with:
- Full path
- Size in MB
- Last modified date

---

### `disk_health_report` - Drive Status Check
**Purpose:** Monitor disk health and available space.

**Example:**
```json
{
  "thought": "Check if C: drive is running out of space",
  "tool": "disk_health_report",
  "args": {
    "path": "C:"
  }
}
```

**Output:**
- Total capacity
- Used space
- Free space
- Health status (HEALTHY / WARNING / CRITICAL)

---

## 📧 2. EMAIL ORGANIZATION (READ-ONLY)

### `scan_email_folder` - Categorize Emails
**Purpose:** Analyze emails and categorize them without modifying anything.

**Example:**
```json
{
  "thought": "Scan my emails to find all receipts",
  "tool": "scan_email_folder",
  "args": {
    "folder_path": "C:\\Users\\YourName\\AppData\\Local\\Microsoft\\Outlook",
    "file_pattern": "*.eml"
  }
}
```

**Auto-detects:**
- 💰 Receipts (invoice, order, payment, transaction)
- 📅 Meeting requests (calendar, invite, appointment)
- 📰 Newsletters (promotional, unsubscribe, marketing)
- 📬 Everything else

**Output:** Organized list of emails by category with file paths.

---

## 📁 3. FILE BACKUP AUTOMATION

### `backup_files` - Safe File Copying
**Purpose:** Copy files with detailed reporting and verification.

**Example 1: Backup a folder**
```json
{
  "thought": "Backup my Documents folder to external drive",
  "tool": "backup_files",
  "args": {
    "source": "C:\\Users\\YourName\\Documents",
    "destination": "D:\\Backups\\Documents",
    "file_pattern": "*",
    "exclude_patterns": ["node_modules", ".git", "__pycache__"]
  }
}
```

**Example 2: Backup receipts to Tax folder**
```json
{
  "thought": "Back up receipts for tax filing",
  "tool": "backup_files",
  "args": {
    "source": "C:\\Downloads\\Receipts",
    "destination": "C:\\Tax_2026",
    "file_pattern": "*.pdf"
  }
}
```

**Output:**
- Number of files copied
- Total size backed up
- Detailed list of each file
- Any errors encountered

---

## 🔍 4. CODE ANALYSIS FOR DOCUMENTATION

### `analyze_code_structure` - Scan Code
**Purpose:** Map out functions, classes, and imports in your code.

**Example:**
```json
{
  "thought": "Analyze my Python project structure",
  "tool": "analyze_code_structure",
  "args": {
    "folder_path": "C:\\my_project",
    "language": "python"
  }
}
```

**Supported languages:**
- `python` (.py files)
- `javascript` (.js files)
- `typescript` (.ts files)
- `csharp` (.cs files)

**Output:**
- Total functions and classes found
- List of imports
- Functions/classes per file

---

### `generate_documentation_report` - Create Docs
**Purpose:** Generate markdown documentation from code analysis.

**Example:**
```json
{
  "thought": "Create documentation for my project",
  "tool": "generate_documentation_report",
  "args": {
    "code_analysis": {
      "success": true,
      "file_count": 5,
      "analysis": {
        "total_functions": 42,
        "total_classes": 8,
        "files": [...]
      }
    },
    "output_path": "C:\\my_project\\DOCUMENTATION.md"
  }
}
```

**Output:** Markdown file with:
- Summary of all files
- List of functions per file
- List of classes per file
- Organized for easy reading

---

## 🎯 Common Use Cases

### "Organize my Downloads folder"
```json
{
  "tool": "backup_files",
  "args": {
    "source": "C:\\Users\\YourName\\Downloads",
    "destination": "C:\\Organized_Downloads",
    "file_pattern": "*.pdf"
  }
}
```

### "Is my C: drive full?"
```json
{
  "tool": "disk_health_report",
  "args": {"path": "C:"}
}
```

### "Find my 10 largest files"
```json
{
  "tool": "analyze_disk_usage",
  "args": {"path": "C:", "top_n": 10}
}
```

### "Extract all receipts from emails"
```json
{
  "tool": "scan_email_folder",
  "args": {
    "folder_path": "C:\\Users\\YourName\\AppData\\Local\\Microsoft\\Outlook",
    "file_pattern": "*.eml"
  }
}
```

### "Document my code project"
```json
{
  "tool": "analyze_code_structure",
  "args": {"folder_path": "C:\\my_project", "language": "python"}
}
```

---

## ⚠️ Safety Notes

✅ **All tools are safe:**
- No file deletion
- No system modifications
- No automatic actions without your approval
- All operations are read-only or verified copying

---

## 📝 Next Steps

Try any of these commands with your agent:
- `Analyze my C: drive and tell me what's using the most space`
- `Create a backup of my Documents folder to D: drive`
- `Document my Python project in a markdown file`
- `Scan my emails and categorize receipts vs meetings`
- `Check if my disk is healthy`

The agent will use these tools intelligently to help you!

---

## 🤖 5. INPUT CONTROL (GUI Automation) ⚠️

**Purpose:** Allow the agent to control mouse and keyboard to interact with GUI applications (e.g., open browser, type, click).

**Very Important Safety Requirements:**
- You must set `"allow_input_control": true` in `permissions.json` to enable **execution**.
- You must type `CONFIRM INPUT CONTROL` in the agent REPL to confirm for the current session.
- By default, actions run in `dry_run` mode (no real input) until you explicitly set `dry_run: false`.
- Emergency abort: move your mouse cursor to the top-left corner (0,0) to trigger `pyautogui` failsafe.

**Supported actions:**
- `open_url`: open a web page in the default browser
- `move`, `click`, `double_click`, `type`, `hotkey`, `wait`, `sequence`
- `google_search`: high-level action that opens the browser, types the query and presses Enter, then returns search results via DuckDuckGo HTML scraping (no Google API required)

**Example (dry run, safe):**
```json
{"tool": "input_control", "args": {"action": "google_search", "query": "first president of the United States", "dry_run": true}}
```

**Example (execute):**
1. Edit `permissions.json` and set `"allow_input_control": true`.
2. Start the agent: `python agent.py`
3. In the REPL, type: `CONFIRM INPUT CONTROL` and press Enter.
4. Run the tool (non-dry run):
```json
{"tool": "input_control", "args": {"action": "google_search", "query": "first president of the United States", "dry_run": false}}
```

**Note:** The agent will both perform the GUI actions and return a parsed list of search results (title, link, snippet).

