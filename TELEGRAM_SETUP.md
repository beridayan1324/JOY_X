# Joy Remote - Telegram Bot Setup Guide

## 📱 Overview

Joy Remote transforms your AI Agent into an **always-on Telegram bot** that gives you complete remote PC management from your phone. Control your computer from anywhere with natural language commands.

---

## 🚀 Quick Start

### 1. **Get Your Telegram Bot Token**

1. Open Telegram and search for [@BotFather](https://t.me/botfather)
2. Send `/newbot` and follow the prompts
3. Give your bot a name (e.g., "Joy PC Assistant")
4. Copy the **API Token** (looks like: `123456789:ABCdef-GHIjklMNopqrsTUVwxyz1234`)

### 2. **Get Your Telegram User ID**

1. Search for [@userinfobot](https://t.me/userinfobot) on Telegram
2. Send any message
3. It will reply with your User ID (a number like `123456789`)

### 3. **Update permissions.json**

```json
{
  ...existing config...
  "telegram_token": "YOUR_BOT_TOKEN_FROM_BOTFATHER",
  "allowed_user_ids": [YOUR_USER_ID],
  "downloads_path": "Downloads"
}
```

**Example:**
```json
{
  "telegram_token": "123456789:ABCdef-GHIjklMNopqrsTUVwxyz1234",
  "allowed_user_ids": [987654321],
  "downloads_path": "Downloads"
}
```

### 4. **Install Required Dependencies**

```bash
pip install python-telegram-bot psutil pyautogui pillow
```

**Optional (for advanced features):**
```bash
# For audio control (Windows)
pip install pycaw
```

### 5. **Run the Bot**

```bash
python joy_remote.py
```

You should see:
```
✅ JoyRemote initialized with 1 authorized users
🚀 Starting Joy Remote Bot...
```

### 6. **Test the Bot**

Open Telegram and search for your bot (or click the link from BotFather). Send `/start`.

---

## 💬 Available Commands

### **System Information**
- `/status` - CPU, RAM, Battery, Disk usage
- `/screenshot` - Capture and send screenshot
- `/windows` - List all active windows/processes
- `/kill {process_name}` - Terminate a process

### **File Operations**
- `/download {filepath}` - Download file from PC
- Send file/photo to upload to Downloads folder

### **Control & Automation**
- `/volume {0-100}` - Set volume level
- `/mute` - Toggle mute
- `/caffeine {on|off}` - Keep PC awake

### **AI Commands**
- `/reset` - Clear conversation memory
- `/help` - Show all commands

### **Natural Language**
Just type any request:
- "What's my CPU usage?"
- "Take a screenshot"
- "List files in Downloads"
- "Kill the Chrome process"
- "Set volume to 50%"
- "Execute `python script.py`"

---

## 🔒 Security Features

### **User Whitelist**
Only users in `allowed_user_ids` can control your PC. Add multiple users:

```json
"allowed_user_ids": [987654321, 123456789, 555555555]
```

### **Secure File Operations**
- Files are saved to the `downloads_path` directory
- Only authorized users can upload/download files

### **Rate Limiting**
- Bot handles multiple requests without crashing
- Long-running commands execute in background threads

---

## 📊 New System Tools

### **get_system_stats**
Returns real-time system information:
```
CPU Usage: 45%
RAM Usage: 62%
RAM Available: 8.5 GB
Battery: 85%
Battery Status: Charging
Disk Usage: 72%
```

### **take_screenshot**
- Captures primary monitor
- Saves to `screenshots/screenshot_YYYYMMDD_HHMMSS.png`
- Automatically uploaded to Telegram

### **list_active_windows**
- Shows all running processes
- Useful for finding what's consuming resources

### **kill_process**
- Terminate by name: `kill_process("Chrome")`
- Terminate by PID: `kill_process("1234")`

### **set_volume / toggle_mute**
- Control Windows system audio
- `set_volume(50)` - Set to 50%
- `toggle_mute()` - Toggle mute state

### **set_caffeine**
- Keep PC awake and prevent sleep
- `set_caffeine(True)` - Enable
- `set_caffeine(False)` - Restore normal sleep

---

## 📝 Usage Examples

### **Example 1: Remote Status Check**

You: `/status`

Bot:
```
📊 System Status

CPU Usage: 35%
RAM Usage: 58%
RAM Available: 9.2 GB
Battery: 92%
Battery Status: Plugged in
Disk Usage: 68%
```

### **Example 2: Take and Receive Screenshot**

You: `/screenshot`

Bot: 📸 Capturing screenshot...
Then uploads the screenshot image to your phone

### **Example 3: Natural Language Command**

You: "Can you get a list of open windows and tell me if Spotify is running?"

Bot:
```
✅ Command executed successfully

Active Windows:
1. explorer.exe
2. chrome.exe
3. discord.exe
4. spotify.exe
...
```

### **Example 4: Control Volume**

You: `/volume 75`

Bot:
```
✅ Volume set to 75%
```

### **Example 5: Keep PC Awake**

You: "Enable caffeine so my PC doesn't sleep"

Bot:
```
✅ Caffeine enabled: PC will not sleep
```

---

## 🔧 Advanced Configuration

### **Multiple Users**
```json
"allowed_user_ids": [
  987654321,    // You
  123456789,    // Friend
  555555555     // Family
]
```

### **Custom Downloads Path**
```json
"downloads_path": "C:\\Users\\YourName\\MyRemoteFiles"
```

### **Disable Features (if needed)**
Edit `joy_remote.py` and comment out commands you don't want:
```python
# Disable screenshot feature
# application.add_handler(CommandHandler("screenshot", self.screenshot_command))
```

---

## 🐛 Troubleshooting

### **"Access denied" error**
- Check that your user ID is in `allowed_user_ids`
- Verify it matches the ID from @userinfobot

### **Bot doesn't respond**
- Verify `telegram_token` is correct
- Check bot is running: `python joy_remote.py`
- Check firewall isn't blocking bot

### **Screenshot fails**
- Install Pillow: `pip install pillow pyautogui`
- Ensure primary monitor is available

### **"psutil not found"**
- Install: `pip install psutil`

### **Volume control doesn't work**
- Windows only feature
- Install pycaw: `pip install pycaw`
- May need to run as Administrator

### **File upload/download issues**
- Check `downloads_path` exists
- Verify user has write permissions
- Check file size is under 50MB

---

## 📋 File Structure

```
JOY_X/
├── joy_remote.py          # Telegram bot bridge (NEW)
├── agent.py               # Main AI agent
├── permissions.json       # Telegram token & whitelist
├── requirements.txt       # Dependencies
├── tools/
│   ├── system_tools.py    # Updated with new tools
│   ├── filesystem.py
│   ├── git_tools.py
│   └── ...
├── screenshots/           # Screenshots go here (auto-created)
├── Downloads/             # Uploaded files go here
└── logs/
    └── telegram_bot.log   # Bot activity log
```

---

## 🚀 Deployment (Optional)

### **Run as Background Service**

**Windows (using NSSM):**
```bash
nssm install JoyBot python joy_remote.py
nssm start JoyBot
```

**Linux/Mac (using systemd):**
```bash
[Unit]
Description=Joy Remote Telegram Bot
After=network.target

[Service]
Type=simple
User=youruser
WorkingDirectory=/path/to/JOY_X
ExecStart=/usr/bin/python3 joy_remote.py
Restart=on-failure

[Install]
WantedBy=multi-user.target
```

---

## 📚 API Reference

### **Chat Tool (Natural Language)**
Sends message to AIAgent and executes response:
```python
{
  "tool": "chat",
  "args": {"message": "What's my system status?"}
}
```

### **System Stats Tool**
```python
{
  "tool": "get_system_stats",
  "args": {}
}
```

Returns:
```python
{
  "success": True,
  "cpu_percent": 35.2,
  "ram_percent": 58.4,
  "ram_available_gb": 9.2,
  "battery_percent": 92,
  "battery_status": "Charging",
  "disk_percent": 68.5,
  "timestamp": "2025-02-04T14:30:45.123456"
}
```

### **Screenshot Tool**
```python
{
  "tool": "take_screenshot",
  "args": {}
}
```

Returns:
```python
{
  "success": True,
  "screenshot_path": "screenshots/screenshot_20250204_143045.png",
  "timestamp": "20250204_143045",
  "size": "1920x1080"
}
```

### **Process Management**
```python
# List windows
{"tool": "list_active_windows", "args": {}}

# Kill process
{"tool": "kill_process", "args": {"name_or_pid": "chrome.exe"}}
```

### **Audio Control**
```python
# Set volume
{"tool": "set_volume", "args": {"level": 75}}

# Toggle mute
{"tool": "toggle_mute", "args": {}}
```

### **Keep-Alive**
```python
# Enable
{"tool": "set_caffeine", "args": {"enabled": True}}

# Disable
{"tool": "set_caffeine", "args": {"enabled": False}}
```

---

## 🎯 Key Features Summary

| Feature | Status | Platform |
|---------|--------|----------|
| Natural Language Commands | ✅ | All |
| System Monitoring | ✅ | All |
| Screenshots | ✅ | Windows/Mac/Linux |
| Process Management | ✅ | Windows/Mac/Linux |
| File Upload/Download | ✅ | All |
| Volume Control | ✅ | Windows |
| Keep-Alive (Caffeine) | ✅ | Windows |
| User Whitelist | ✅ | All |
| Async Processing | ✅ | All |
| Persistent Memory | ✅ | All |

---

## 📞 Support

If you encounter issues:
1. Check `logs/telegram_bot.log` for detailed errors
2. Verify permissions.json is correct
3. Ensure all dependencies are installed: `pip install -r requirements.txt`
4. Restart the bot: `python joy_remote.py`

---

**Enjoy your remote AI assistant! 🤖📱**
