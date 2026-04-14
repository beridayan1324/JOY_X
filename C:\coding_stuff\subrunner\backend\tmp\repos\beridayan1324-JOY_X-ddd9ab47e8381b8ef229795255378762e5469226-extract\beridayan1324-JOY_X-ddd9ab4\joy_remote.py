import os
import re
import json
import hmac
import asyncio
import logging
from datetime import datetime
from telegram import Update
from telegram.ext import Application, CommandHandler, MessageHandler, filters, ContextTypes

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PERMISSIONS_FILE = os.path.join(BASE_DIR, "permissions.json")

MAX_MSG_LEN_FOR_REGEX = 500

def load_permissions():
    safe_path = os.path.realpath(PERMISSIONS_FILE)
    base_real = os.path.realpath(BASE_DIR)
    if not safe_path.startswith(base_real + os.sep) and safe_path != os.path.realpath(os.path.join(BASE_DIR, "permissions.json")):
        raise ValueError("Path traversal detected")
    with open(safe_path, "r") as f:
        return json.load(f)

perms = load_permissions()
TELEGRAM_TOKEN = os.environ.get("TELEGRAM_TOKEN", perms.get("telegram_token", ""))
ALLOWED_USERS = perms.get("allowed_users", [])
SYSTEM_PROMPT = perms.get("system_prompt", "")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


async def start(update: Update, context: ContextTypes.DEFAULT_TYPE):
    await update.message.reply_text("Hello! I'm JOY. How can I help you?")


async def handle_message(update: Update, context: ContextTypes.DEFAULT_TYPE):
    user_id = update.effective_user.id
    user_message = update.message.text
    msg_lower = (user_message or "").lower()

    if ALLOWED_USERS and user_id not in ALLOWED_USERS:
        await update.message.reply_text("You are not authorized to use this bot.")
        return

    if hmac.compare_digest((user_message or "").strip(), "CONFIRM INPUT CONTROL"):
        await update.message.reply_text("Input control confirmed.")
        return

    if len(msg_lower) <= MAX_MSG_LEN_FOR_REGEX:
        m = re.search(r"first\s+[^\n]{0,100}\.txt[^\n]{0,100}\s+in\s+(.+)$", msg_lower)
        if m:
            directory = m.group(1).strip()
            await update.message.reply_text(f"Searching in: {directory}")
            return

    await update.message.reply_text("Message received.")


def main():
    application = Application.builder().token(TELEGRAM_TOKEN).build()
    application.add_handler(CommandHandler("start", start))
    application.add_handler(MessageHandler(filters.TEXT & ~filters.COMMAND, handle_message))
    application.run_polling()


if __name__ == "__main__":
    main()
