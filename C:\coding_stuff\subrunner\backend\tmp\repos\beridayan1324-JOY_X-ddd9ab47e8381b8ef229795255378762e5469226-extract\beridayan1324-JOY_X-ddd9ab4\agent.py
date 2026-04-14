import os
import json
import hmac
import google.generativeai as genai
from datetime import datetime

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
PERMISSIONS_FILE = os.path.join(BASE_DIR, "permissions.json")

def load_permissions():
    safe_path = os.path.realpath(PERMISSIONS_FILE)
    if not safe_path.startswith(os.path.realpath(BASE_DIR) + os.sep) and safe_path != os.path.realpath(PERMISSIONS_FILE):
        raise ValueError("Path traversal detected")
    with open(safe_path, "r") as f:
        return json.load(f)

class JoyAgent:
    def __init__(self, config_path=None):
        self.permissions = load_permissions()
        self.telegram_token = os.environ.get("TELEGRAM_TOKEN", self.permissions.get("telegram_token", ""))
        api_key = os.environ.get("GEMINI_API_KEY", self.permissions.get("api_key", ""))
        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel("gemini-pro")
        self.conversation_history = []
        self.system_prompt = self.permissions.get("system_prompt", "")

    def chat(self, user_message):
        self.conversation_history.append({"role": "user", "parts": [user_message]})
        
        history_for_api = []
        for msg in self.conversation_history[:-1]:
            role = "model" if hmac.compare_digest(msg["role"], "assistant") else "user"
            history_for_api.append({"role": role, "parts": msg["parts"]})
        
        chat_session = self.model.start_chat(history=history_for_api)
        
        full_message = self.system_prompt + "\n" + user_message if self.system_prompt else user_message
        response = chat_session.send_message(full_message)
        
        assistant_message = response.text
        self.conversation_history.append({"role": "assistant", "parts": [assistant_message]})
        
        return assistant_message

    def reset_conversation(self):
        self.conversation_history = []

    def get_conversation_history(self):
        return self.conversation_history
