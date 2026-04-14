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
from agent import AIAgent, _resolve_permissions_secrets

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


class JoyRemote:
    """Telegram-based remote interface for AIAgent"""

    def __init__(self):
        load_dotenv()
        self.permissions = self._load_permissions()
        self.agent = AIAgent()
        self.last_sent_files: Dict[int, str] = {}
        self.last_screenshot_files: Dict[int, str] = {}
        
        # Telegram config
        self.telegram_token = self.permissions.get("telegram_token", "")
        self.allowed_user_ids = set(self.permissions.get("allowed_user_ids", []))
        self.downloads_path = Path(self.permissions.get("downloads_path", "Downloads"))
        self.downloads_path.mkdir(exist_ok=True)
        
        if not self.telegram_token:
            logger.error("❌ No telegram_token in permissions.json. Bot cannot start.")
            raise ValueError("Missing telegram_token in permissions.json")
        
        if not self.allowed_user_ids:
            logger.warning("⚠️  No allowed_user_ids in permissions.json. No users can access the bot.")
        
        logger.info(f"[OK] JoyRemote initialized with {len(self.allowed_user_ids)} authorized users")

    def _load_permissions(self) -> Dict[str, Any]:
        try:
            with open("permissions.json", "r") as f:
                raw = json.load(f)
            return _resolve_permissions_secrets(raw)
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
                    with open(screenshot_path, 'rb') as photo:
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
                # Save to temp file and send
                temp_path = self.downloads_path / Path(file_path).name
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
                await update.message.reply_t
