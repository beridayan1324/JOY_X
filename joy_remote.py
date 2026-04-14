#!/usr/bin/env python3
"""
Joy Remote - Telegram-Based Remote PC Management Assistant
Features:
- Always-on Telegram bot interface for remote PC control
- Secure whitelist-based user authentication
- File upload/download support
- Screenshot and system monitoring
- Hardware and process management
- Keep-alive (caffeine) functionality
"""

import os
import json
import asyncio
import logging
import sys
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime
from dotenv import load_dotenv

from telegram import Update, Document, File
from telegram.ext import (
    Application,
    CommandHandler,
    MessageHandler,
    filters,
    ContextTypes,
)

# Import the AIAgent
from agent import AIAgent

# Configure logging with UTF-8 support (avoids Windows console encoding issues)
LOG_DIR = Path("logs")
LOG_DIR.mkdir(exist_ok=True)

# Set up logger manually with UTF-8 encoding
logger = logging.getLogger(__name__)
logger.setLevel(logging.INFO)

# Remove any existing handlers
logger.handlers.clear()

# File handler with UTF-8 encoding (server-side logging only)
file_handler = logging.FileHandler(LOG_DIR / "telegram_bot.log", encoding='utf-8')
file_handler.setLevel(logging.INFO)

# Formatter
formatter = logging.Formatter('%(asctime)s - %(name)s - %(levelname)s - %(message)s')
file_handler.setFormatter(formatter)

# Add handlers (file only)
logger.addHandler(file_handler)


def _safe_path(base_dir: Path, user_path: str) -> Path:
    """Resolve user_path relative to base_dir and raise ValueError if it escapes."""
    resolved = (base_dir / Path(user_path).name).resolve()
    base_resolved = base_dir.resolve()
    if not str(resolved).startswith(str(base_resolved)):
        raise ValueError(f"Path traversal detected: {user_path!r} escapes {base_resolved}")
    return resolved


def _safe_absolute_path(allowed_base_dirs, user_path: str) -> Path:
    """Resolve an absolute or relative user_path and verify it is under one of the allowed base dirs."""
    resolved = Path(os.path.realpath(user_path))
    for base in allowed_base_dirs:
        base_resolved = Path(os.path.realpath(str(base)))
        if str(resolved).startswith(str(base_resolved)):
            return resolved
    raise ValueError(f"Path traversal detected: {user_path!r} is not under any allowed directory")


class JoyRemote:
    """Telegram-based remote interface for AIAgent"""

    def __init__(self):
        load_dotenv()
        self.permissions = self._load_permissions()
        self.agent = AIAgent()
        self.last_sent_files: Dict[int, str] = {}
        self.last_screenshot_files: Dict[int, str] = {}
        
        # Telegram config
        self.telegram_token = os.environ.get("TELEGRAM_TOKEN") or self.permissions.get("telegram_token", "")
        self.allowed_user_ids = set(self.permissions.get("allowed_user_ids", []))
        self.downloads_path = Path(self.permissions.get("downloads_path", "Downloads"))
        self.downloads_path.mkdir(exist_ok=True)

        # Allowed base directories for path traversal checks
        raw_bases = self.permissions.get("allowed_base_dirs", [])
        self._allowed_base_dirs = [Path(os.path.realpath(str(p))) for p in raw_bases] if raw_bases else [self.downloads_path.resolve()]
        # Always include downloads_path as an allowed base
        dl_resolved = self.downloads_path.resolve()
        if dl_resolved not in self._allowed_base_dirs:
            self._allowed_base_dirs.append(dl_resolved)
        
        if not self.telegram_token:
            logger.error("❌ No telegram_token in permissions.json or TELEGRAM_TOKEN env var. Bot cannot start.")
            raise ValueError("Missing telegram_token")
        
        if not self.allowed_user_ids:
            logger.warning("⚠️  No allowed_user_ids in permissions.json. No users can access the bot.")
        
        logger.info(f"[OK] JoyRemote initialized with {len(self.allowed_user_ids)} authorized users")

    def _load_permissions(self) -> Dict[str, Any]:
        try:
            with open("permissions.json", "r") as f:
                return json.load(f)
        except FileNotFoundError:
            logger.warning("permissions.json not found, using empty dict")
            return {}

    def _is_authorized(self, user_id: int) -> bool:
        """Check if user is in whitelist"""
        return user_id in self.allowed_user_ids

    def _format_markdown(self, text: str) -> str:
        """Escape special Markdown characters for Telegram"""
        special_chars = ['_', '*', '[', ']', '(', ')', '~', '`', '>', '#', '+', '-', '=', '|', '{', '}', '.', '!']
        for char in special_chars:
            text = text.replace(char, f'\\{char}')
        return text

    async def start(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handler for /start command"""
        user_id = update.effective_user.id
        
        if not self._is_authorized(user_id):
            await update.message.reply_text(
                "❌ Access denied. You are not authorized to use this bot.",
                parse_mode="Markdown"
            )
            logger.warning(f"Unauthorized access attempt from user {user_id}")
            return
        
        welcome_msg = """
🤖 *Joy Remote - AI PC Assistant*

*Available Commands:*
/help - Show all available commands
/status - Get system status
/screenshot - Take a screenshot
/upload - Upload a file
/download {filename} - Download a file
/analyze {code} - Analyze/execute code snippet

*Chat Commands:*
Just type your request in natural language and I'll execute it!

*Examples:*
"What's my system info?"
"Take a screenshot"
"List files in Downloads"
"Create a Python script"
"""
        await update.message.reply_text(welcome_msg, parse_mode="Markdown")
        logger.info(f"User {user_id} started the bot")

    async def help_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handler for /help command"""
        user_id = update.effective_user.id
        
        if not self._is_authorized(user_id):
            await update.message.reply_text("❌ Access denied.")
            return
        
        help_msg = """
*🎯 Joy Remote - Complete Command Reference*

*System Information:*
/status - Get CPU, RAM, Battery, Disk
/screenshot - Capture primary monitor
/windows - List active windows
/kill {process_name} - Terminate a process

*File Operations:*
/download {path} - Download file from PC
/upload - Upload file to Downloads
/files {path} - List directory contents

*Control & Automation:*
/volume {0-100} - Set volume level
/mute - Toggle mute
/caffeine {on|off} - Keep PC awake

*AI Commands:*
/analyze {code} - Run Python code
/execute {command} - Execute shell command

*Utility:*
/reset - Clear AI memory
/help - Show this message

*💬 Natural Language:*
Simply type any request and Joy will process it intelligently!
"""
        await update.message.reply_text(help_msg, parse_mode="Markdown")

    async def status_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handler for /status command"""
        user_id = update.effective_user.id
        
        if not self._is_authorized(user_id):
            await update.message.reply_text("❌ Access denied.")
            return
        
        try:
            # Run in thread pool to prevent blocking
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self.agent.execute_tool,
                "get_system_stats",
                {}
            )
            
            if result.get("success"):
                msg = "📊 *System Status*\n\n"
                msg += f"CPU Usage: {result.get('cpu_percent')}%\n"
                msg += f"RAM Usage: {result.get('ram_percent')}%\n"
                msg += f"RAM Available: {result.get('ram_available_gb'):.2f} GB\n"
                msg += f"Battery: {result.get('battery_percent')}%\n"
                msg += f"Battery Status: {result.get('battery_status')}\n"
                msg += f"Disk Usage: {result.get('disk_percent')}%\n"
            else:
                msg = f"❌ Error: {result.get('error', 'Unknown error')}"
            
            await update.message.reply_text(msg, parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(f"❌ Failed to get status: {str(e)}", parse_mode="Markdown")
            logger.error(f"Status command failed: {e}")

    async def screenshot_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handler for /screenshot command"""
        user_id = update.effective_user.id
        
        if not self._is_authorized(user_id):
            await update.message.reply_text("❌ Access denied.")
            return
        
        try:
            await update.message.reply_text("📸 Capturing screenshot...")
            
            # Run in thread pool
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self.agent.execute_tool,
                "take_screenshot",
                {}
            )
            
            if result.get("success"):
                screenshot_path = result.get("screenshot_path")
                if screenshot_path and os.path.exists(screenshot_path):
                    try:
                        safe_path = _safe_absolute_path(self._allowed_base_dirs, screenshot_path)
                    except ValueError:
                        await update.message.reply_text("❌ Screenshot path is outside allowed directories")
                        logger.warning(f"Path traversal blocked for screenshot_path: {screenshot_path}")
                        return
                    with open(safe_path, 'rb') as photo:
                        await update.message.reply_photo(photo, caption="📸 Screenshot captured")
                    logger.info(f"Screenshot sent to user {user_id}")
                else:
                    await update.message.reply_text("❌ Screenshot file not found")
            else:
                await update.message.reply_text(f"❌ {result.get('error', 'Screenshot failed')}", parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}", parse_mode="Markdown")
            logger.error(f"Screenshot command failed: {e}")

    async def windows_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handler for /windows command"""
        user_id = update.effective_user.id
        
        if not self._is_authorized(user_id):
            await update.message.reply_text("❌ Access denied.")
            return
        
        try:
            loop = asyncio.get_event_loop()
            result = await loop.run_in_executor(
                None,
                self.agent.execute_tool,
                "list_active_windows",
                {}
            )
            
            if result.get("success"):
                windows = result.get("windows", [])
                if windows:
                    msg = f"*🪟 Active Windows ({len(windows)})*\n\n"
                    for i, win in enumerate(windows[:15], 1):  # Limit to 15 to avoid message length issues
                        msg += f"{i}. {win}\n"
                    if len(windows) > 15:
                        msg += f"\n... and {len(windows) - 15} more"
                else:
                    msg = "No active windows found"
            else:
                msg = f"❌ {result.get('error', 'Failed to list windows')}"
            
            await update.message.reply_text(msg, parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}", parse_mode="Markdown")
            logger.error(f"Windows command failed: {e}")

    async def download_file(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handler for /download command"""
        user_id = update.effective_user.id
        
        if not self._is_authorized(user_id):
            await update.message.reply_text("❌ Access denied.")
            return
        
        if not context.args:
            await update.message.reply_text("Usage: /download {filename_or_path}")
            return
        
        file_path = " ".join(context.args)
        
        try:
            result = self.agent.execute_tool("read_file", {"path": file_path})
            
            if result.get("success"):
                # Save to temp file inside downloads_path only (safe_path guards traversal)
                try:
                    temp_path = _safe_path(self.downloads_path, Path(file_path).name)
                except ValueError:
                    await update.message.reply_text("❌ Invalid file path", parse_mode="Markdown")
                    logger.warning(f"Path traversal blocked for download temp_path: {file_path}")
                    return
                with open(temp_path, 'w') as f:
                    f.write(result.get("content", ""))
                
                with open(temp_path, 'rb') as doc:
                    await update.message.reply_document(doc)
                logger.info(f"File {file_path} sent to user {user_id}")
            else:
                await update.message.reply_text(f"❌ {result.get('error', 'File not found')}", parse_mode="Markdown")
        except Exception as e:
            await update.message.reply_text(f"❌ Error: {str(e)}", parse_mode="Markdown")
            logger.error(f"Download command failed: {e}")

    async def handle_file_upload(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handler for file/document uploads"""
        user_id = update.effective_user.id
        
        if not self._is_authorized(user_id):
            await update.message.reply_text("❌ Access denied.")
            return
        
        try:
            if update.message.document:
                file_obj = update.message.document
            elif update.message.photo:
                file_obj = update.message.photo[-1]
            else:
                await update.message.reply_text("❌ Unsupported file type")
                return
            
            # Download file
            file = await context.bot.get_file(file_obj.file_id)
            filename = getattr(file_obj, 'file_name', f"file_{datetime.now().timestamp()}")
            # Guard against traversal in the filename provided by the sender
            try:
                file_path = _safe_path(self.downloads_path, filename)
            except ValueError:
                await update.message.reply_text("❌ Invalid filename", parse_mode="Markdown")
                logger.warning(f"Path traversal blocked for uploaded filename: {filename}")
                return
            
            await file.download_to_drive(file_path)
            
            await update.message.reply_text(
                f"✅ File saved to: {file_path}",
                parse_mode="Markdown"
            )
            logger.info(f"File {filename} uploaded by user {user_id}")
        except Exception as e:
            await update.message.reply_text(f"❌ Upload failed: {str(e)}", parse_mode="Markdown")
            logger.error(f"File upload failed: {e}")

    async def handle_message(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handler for natural language messages"""
        user_id = update.effective_user.id
        
        if not self._is_authorized(user_id):
            await update.message.reply_text("❌ Access denied.")
            return
        
        user_message = update.message.text
        
        try:
            await update.message.reply_text("🤔 Processing your request...")
            
            # Run agent in thread pool
            loop = asyncio.get_event_loop()

            # Allow Telegram confirmation for input control
            if (user_message or "").strip() == "CONFIRM INPUT CONTROL":
                if not self.agent.permissions.get("allow_input_control", False):
                    await update.message.reply_text("❌ Input control is disabled in permissions.json.", parse_mode="Markdown")
                else:
                    self.agent.input_control_confirmed = True
                    await update.message.reply_text("✅ Input control confirmed for this session.", parse_mode="Markdown")
                return

            # Fast-path: open Google Drive recent via input control and send screenshot
            msg_lower = (user_message or "").lower()
            if "open google" in msg_lower and "drive" in msg_lower and "recent" in msg_lower:
                seq = [
                    {"action": "open_url", "url": "https://www.google.com", "dry_run": False},
                    {"action": "wait", "seconds": 2, "dry_run": False},
                    {"action": "hotkey", "keys": ["ctrl", "l"], "dry_run": False},
                    {"action": "type", "text": "https://drive.google.com/drive/recent", "dry_run": False},
                    {"action": "hotkey", "keys": ["enter"], "dry_run": False},
                    {"action": "wait", "seconds": 6, "dry_run": False},
                ]

                def run_input_sequence():
                    return self.agent.execute_tool("input_control", {"action": "sequence", "sequence": seq, "dry_run": False})

                input_result = await loop.run_in_executor(None, run_input_sequence)
                if isinstance(input_result, dict) and input_result.get("success") is False:
                    await update.message.reply_text(f"❌ Input control failed: {input_result.get('error', 'Unknown error')}", parse_mode="Markdown")
                    return

                # Take screenshot after navigation
                def take_shot():
                    return self.agent.execute_tool("take_screenshot", {})

                shot_result = await loop.run_in_executor(None, take_shot)
                if isinstance(shot_result, dict) and shot_result.get("screenshot_path"):
                    shot_path = shot_result.get("screenshot_path")
                    if os.path.exists(shot_path):
                        try:
                            safe_shot_path = _safe_absolute_path(self._allowed_base_dirs, shot_path)
                        except ValueError:
                            await update.message.reply_text("❌ Screenshot path is outside allowed directories", parse_mode="Markdown")
                            logger.warning(f"Path traversal blocked for shot_path: {shot_path}")
                            return
                        with open(safe_shot_path, "rb") as photo:
                            await update.message.reply_photo(photo, caption="📸 Google Drive Recents")
                        self.last_screenshot_files[user_id] = str(safe_shot_path)
                        return
                await update.message.reply_text("❌ Failed to capture screenshot after navigation.", parse_mode="Markdown")
                return

            msg_lower = (user_message or "").lower()
            if "full path" in msg_lower and ("file" in msg_lower or "that" in msg_lower):
                last_path = self.last_sent_files.get(user_id)
                if last_path:
                    await update.message.reply_text(f"✅ {last_path}", parse_mode="Markdown")
                else:
                    await update.message.reply_text("❌ I don't have a recent file path to report.", parse_mode="Markdown")
                return

            if "preview" in msg_lower and ("it" in msg_lower or "screenshot" in msg_lower):
                last_shot = self.last_screenshot_files.get(user_id)
                if last_shot and os.path.exists(last_shot):
                    try:
                        safe_last_shot = _safe_absolute_path(self._allowed_base_dirs, last_shot)
                    except ValueError:
                        await update.message.reply_text("❌ Screenshot path is outside allowed directories", parse_mode="Markdown")
                        logger.warning(f"Path traversal blocked for last_shot: {last_shot}")
                        return
                    with open(safe_last_shot, "rb") as photo:
                        await update.message.reply_photo(photo, caption="📸 Screenshot preview")
                else:
                    await update.message.reply_text("❌ I don't have a recent screenshot to preview.", parse_mode="Markdown")
                return

            # Fast-path: if user asks for first .txt in a specific directory, handle directly
            msg_lower = (user_message or "").lower()
            if "txt" in msg_lower and "first" in msg_lower and " in " in msg_lower:
                import re
                m = re.search(r"first\s+.*?\.txt.*?\s+in\s+(.+)$", msg_lower)
                dir_part = m.group(1).strip(" .\"'") if m else None
                if dir_part:
                    # Normalize downloads keyword
                    if dir_part in ["downloads", "download"]:
                        target_dir = self.downloads_path
                    else:
                        target_dir = Path(dir_part)
                    if not target_dir.is_absolute():
                        # Try to resolve relative path under allowed downloads path
                        target_dir = (self.downloads_path / target_dir).resolve()
                    # Validate target_dir is under an allowed base
                    try:
                        _safe_absolute_path(self._allowed_base_dirs, str(target_dir))
                    except ValueError:
                        await update.message.reply_text("❌ Directory is outside allowed paths.", parse_mode="Markdown")
                        logger.warning(f"Path traversal blocked for target_dir: {target_dir}")
                        return
                    list_result = await loop.run_in_executor(
                        None,
                        self.agent.execute_tool,
                        "list_dir",
                        {"path": str(target_dir)}
                    )
                    items = list_result.get("items", []) if isinstance(list_result, dict) else []
                    txt_item = next(
                        (i for i in items if isinstance(i, dict) and i.get("type") == "file" and str(i.get("name", "")).lower().endswith(".txt")),
                        None
                    )
                    if not txt_item:
                        await update.message.reply_text("❌ No .txt files found in that folder.", parse_mode="Markdown")
                        return
                    file_path = str(Path(list_result.get("path", str(target_dir))) / txt_item["name"])
                    # Validate the resolved file path
                    try:
                        safe_file_path = _safe_absolute_path(self._allowed_base_dirs, file_path)
                    except ValueError:
                        await update.message.reply_text("❌ File path is outside allowed directories.", parse_mode="Markdown")
                        logger.warning(f"Path traversal blocked for file_path: {file_path}")
                        return
                    with open(safe_file_path, "rb") as doc:
                        await update.message.reply_document(doc)
                    self.last_sent_files[user_id] = str(safe_file_path)
                    await update.message.reply_text("✅ File sent.", parse_mode="Markdown")
                    return

            async def send_file_if_requested(file_path: str) -> bool:
                if not file_path:
                    return False
                if not os.path.exists(file_path):
                    return False
                lower_msg = (user_message or "").lower()
                wants_file = any(k in lower_msg for k in ["send", "file", "download", "attach"])
                if not wants_file:
                    return False
                try:
                    safe_fp = _safe_absolute_path(self._allowed_base_dirs, file_path)
                except ValueError:
                    logger.warning(f"Path traversal blocked in send_file_if_requested: {file_path}")
                    return False
                with open(safe_fp, "rb") as doc:
                    await update.message.reply_document(doc)
                self.last_sent_files[user_id] = str(safe_fp)
                return True

            async def execute_and_respond(tool_name: str, args: Dict[str, Any], silent: bool = False) -> Dict[str, Any]:
                # Normalize download paths when user mentions downloads
                if isinstance(args, dict) and tool_name in ["list_dir", "read_file"]:
                    msg_lower = (user_message or "").lower()
                    mentions_downloads = "download" in msg_lower or "downloads" in msg_lower
                    if mentions_downloads:
                        raw_path = args.get("path")
                        if not raw_path or str(raw_path).strip().lower() in ["downloads", "download", ".\\downloads", "./downloads", "downloads/", "downloads\\"]:
                            args["path"] = str(self.downloads_path)
                        else:
                            # If a relative filename was provided, anchor it to downloads
                            if not os.path.isabs(str(raw_path)):
                                args["path"] = str(self.downloads_path / str(raw_path))
                def execute():
                    return self.agent.execute_tool(tool_name, args)

                result = await loop.run_in_executor(None, execute)

                # If a file was requested and we have a file path, send it as a document
                if tool_name == "read_file" and not silent:
                    file_path = args.get("path") if isinstance(args, dict) else None
                    sent = await send_file_if_requested(file_path)
                    if sent:
                        await update.message.reply_text("✅ File sent.", parse_mode="Markdown")
                        return result

                # If a screenshot was taken, send the image
                if tool_name == "take_screenshot" and isinstance(result, dict):
                    shot_path = result.get("screenshot_path")
                    if shot_path and os.path.exists(shot_path):
                        try:
                            safe_shot = _safe_absolute_path(self._allowed_base_dirs, shot_path)
                        except ValueError:
                            logger.warning(f"Path traversal blocked for shot_path in execute_and_respond: {shot_path}")
                            await update.message.reply_text("❌ Screenshot path is outside allowed directories", parse_mode="Markdown")
                            return result
                        with open(safe_shot, "rb") as photo:
                            await update.message.reply_photo(photo, caption="📸 Screenshot")
                        self.last_screenshot_files[user_id] = str(safe_shot)
                        if not silent:
                            await update.message.reply_text("✅ Screenshot sent.", parse_mode="Markdown")
                        return result

                # Format response
                if tool_name == "chat":
                    response_text = result.get("response") if isinstance(result, dict) else None
                    if not response_text:
                        response_text = args.get("message") or args.get("response") or "No response"
                elif isinstance(result, dict) and result.get("success") is False:
                    response_text = f"❌ Error: {result.get('error', 'Command failed')}"
                else:
                    if isinstance(result, dict):
                        response_text = "✅ Command executed successfully\n\n"
                        response_text += "```json\n"
                        response_text += json.dumps(result, indent=2)[:1024]
                        response_text += "\n```"
                    else:
                        response_text = str(result)[:1024]

                if not silent:
                    # Split long messages
                    if len(response_text) > 4096:
                        for chunk in [response_text[i:i+4096] for i in range(0, len(response_text), 4096)]:
                            await update.message.reply_text(chunk, parse_mode="Markdown")
                    else:
                        await update.message.reply_text(response_text, parse_mode="Markdown")

                return result
            
            # Call the agent's LLM
            def process_agent():
                self.agent.messages.append({"role": "user", "content": user_message})
                response = self.agent._call_llm()
                return response
            
            llm_response = await loop.run_in_executor(None, process_agent)
            
            thought = llm_response.get("thought", "Executing...")
            tool_name = llm_response.get("tool", "chat")
            args = llm_response.get("args", {})
            
            logger.info(f"User {user_id} -> Tool: {tool_name}")

            # If the model chose task slicing, execute subtasks sequentially
            if tool_name == "slice_task":
                result = await execute_and_respond(tool_name, args, silent=True)
                subtasks = result.get("subtasks", []) if isinstance(result, dict) else []
                if subtasks:
                    last_result = None
                    last_tool = None
                    last_args = None
                    for i, subtask in enumerate(subtasks, 1):
                        context = (
                            f"Execute subtask {i}/{len(subtasks)}: {subtask.get('task')}\n"
                            f"Context so far:\n"
                            f"- Original task: {result.get('original_task', '')}\n"
                            f"- You have completed {i-1} of {len(subtasks)} subtasks."
                        )
                        self.agent.messages.append({"role": "user", "content": context})

                        def process_subtask():
                            return self.agent._call_llm()

                        sub_response = await loop.run_in_executor(None, process_subtask)
                        sub_tool = sub_response.get("tool", "chat")
                        sub_args = sub_response.get("args", {})

                        if sub_tool == "chat":
                            question = sub_args.get("question") or sub_args.get("message") or "Need more input."
                            await update.message.reply_text(question, parse_mode="Markdown")
                            return

                        last_tool = sub_tool
                        last_args = sub_args
                        last_result = await execute_and_respond(sub_tool, sub_args, silent=True)

                    # After all subtasks, only show the final output
                    if last_tool:
                        if last_tool == "read_file":
                            file_path = last_args.get("path") if isinstance(last_args, dict) else None
                            sent = await send_file_if_requested(file_path)
                            if sent:
                                await update.message.reply_text("✅ File sent.", parse_mode="Markdown")
                                return
                        # Otherwise, send the last result as output
                        if isinstance(last_result, dict):
                            response_text = "✅ Command executed successfully\n\n```json\n"
                            response_text += json.dumps(last_result, indent=2)[:1024]
                            response_text += "\n```"
                        else:
                            response_text = str(last_result)[:1024]
                        await update.message.reply_text(response_text, parse_mode="Markdown")
                    return

            # Default single-step execution
            await execute_and_respond(tool_name, args)
            
        except Exception as e:
            error_msg = f"❌ Error: {str(e)}"
            logger.error(f"Message handling failed for user {user_id}: {e}")
            await update.message.reply_text(error_msg, parse_mode="Markdown")

    async def reset_command(self, update: Update, context: ContextTypes.DEFAULT_TYPE):
        """Handler for /reset command"""
        user_id = update.effective_user.id
        
        if not self._is_authorized(user_id):
            await update.message.reply_text("❌ Access denied.")
            return
        
        try:
            self.agent._clear_persistent_memory()
            await update.message.reply_text("✅ AI memory cleared", parse_mode="Markdown")
            logger.info(f"Memory reset by user {user_id}")
        except Exception as e:
            await update.message.reply_text(f"❌ Reset failed: {str(e)}", parse_mode="Markdown")

    def run(self):
        """Start the Telegram bot"""
        logger.info("[START] Starting Joy Remote Bot...")
        
        # Create application
        application = Application.builder().token(self.telegram_token).build()
        
        # Register handlers
        application.add_handler(CommandHandler("start", self.start))
        application.add_handler(CommandHandler("help", self.help_command))
        application.add_handler(CommandHandler("status", self.status_command))
        application.add_handler(CommandHandler("screenshot", self.screenshot_command))
        application.add_handler(CommandHandler("windows", self.windows_command))
        application.add_handler(CommandHandler("download", self.download_file))
        application.add_handler(CommandHandler("reset", self.reset_command))
        
        # File upload handler
        application.add_handler(MessageHandler(filters.Document.ALL | filters.PHOTO, self.handle_file_upload))
        
        # Message handler (must be last)
        application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, self.handle_message))
        
        # Start the bot
        application.run_polling(allowed_updates=Update.ALL_TYPES)


if __name__ == "__main__":
    try:
        bot = JoyRemote()
        bot.run()
    except KeyboardInterrupt:
        logger.info("Bot shutdown requested")
    except Exception as e:
        logger.error(f"Bot startup failed: {e}")
