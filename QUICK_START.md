# 🎯 Joy Remote - Quick Reference

## ⚡ 5-Minute Setup

```bash
# 1. Get bot token from @BotFather on Telegram
# 2. Get your user ID from @userinfobot on Telegram

# 3. Update permissions.json
{
  "telegram_token": "YOUR_TOKEN_HERE",
  "allowed_user_ids": [YOUR_USER_ID]
}

# 4. Install dependencies
pip install -r requirements.txt

# 5. Run bot
python joy_remote.py

# 6. Message your bot on Telegram and type: /start
```

---

## 📱 Telegram Commands

### Instant Commands
| Command | What It Does |
|---------|------------|
| `/start` | Welcome message |
| `/help` | Show all commands |
| `/status` | CPU, RAM, Battery, Disk |
| `/screenshot` | Capture screen |
| `/windows` | List processes |
| `/mute` | Toggle mute |
| `/reset` | Clear memory |

### Commands with Arguments
| Command | Usage |
|---------|-------|
| `/volume N` | Set volume (0-100) |
| `/kill NAME` | Kill process |
| `/download PATH` | Download file |

### Just Type!
```
"How much RAM do I have?"
"Take a screenshot"
"What's my CPU usage?"
"List Chrome processes"
"Keep my PC awake"
```

---

## 🔧 New Tools Available

```
✅ get_system_stats()      → CPU, RAM, Battery, Disk
✅ take_screenshot()       → Screen capture
✅ list_active_windows()   → Running processes
✅ kill_process()          → Terminate app
✅ set_volume()            → Volume control
✅ toggle_mute()           → Mute/unmute
✅ set_caffeine()          → Keep PC awake
✅ Direct tool execution   → Any existing tool
```

---

## 📋 Key Files

| File | Purpose |
|------|---------|
| `joy_remote.py` | Telegram bot (NEW) |
| `agent.py` | AI brain (updated) |
| `system_tools.py` | PC tools (expanded) |
| `permissions.json` | Config (updated) |
| `TELEGRAM_SETUP.md` | Full guide |
| `JOY_REMOTE_COMPLETE.md` | Complete docs |

---

## 🔐 Security

Only you (or whoever you add) can control your PC:

```json
"allowed_user_ids": [
  123456789,    ← Your ID
  987654321,    ← Friend's ID (optional)
]
```

---

## 📊 Example: Get System Status

```
You:  /status

Bot:  📊 System Status
      CPU Usage: 35%
      RAM Usage: 58%
      RAM Available: 9.2 GB
      Battery: 92%
      Battery Status: Plugged in
      Disk Usage: 68%
```

---

## 🖼️ Example: Screenshot

```
You:  /screenshot

Bot:  📸 Capturing screenshot...
      [Sends photo to Telegram]
```

---

## 🔊 Example: Volume Control

```
You:  /volume 75

Bot:  ✅ Volume set to 75%
```

---

## 🎯 Example: Natural Language

```
You:  "Can you keep my PC from sleeping?"

Bot:  ✅ Caffeine enabled: PC will not sleep
```

---

## 🚀 Deployment (Optional)

### Windows - Run as Service
```bash
# Install NSSM
choco install nssm

# Install service
nssm install JoyBot python joy_remote.py

# Start service
nssm start JoyBot

# View logs
nssm dump JoyBot
```

### Linux - Systemd
Create `/etc/systemd/system/joybot.service`:
```ini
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

Then:
```bash
sudo systemctl daemon-reload
sudo systemctl enable joybot
sudo systemctl start joybot
```

---

## ❌ Troubleshooting

| Problem | Solution |
|---------|----------|
| Bot won't start | Check `telegram_token` in permissions.json |
| Bot says "Access denied" | Add your user ID to `allowed_user_ids` |
| `/status` fails | `pip install psutil` |
| `/screenshot` fails | `pip install pyautogui pillow` |
| `/volume` fails (Windows) | `pip install pycaw` or run as Admin |

---

## 📞 Logs

Check bot activity:
```bash
tail -f logs/telegram_bot.log
```

---

## ✨ What You Can Now Do

- 📊 Monitor PC from phone (CPU, RAM, Battery, Disk)
- 📸 Take screenshots remotely
- 🔄 See what's running and kill processes
- 🔊 Control volume and mute
- 🚫 Keep PC awake for downloads/updates
- 📁 Upload/download files
- 💬 Use natural language: "What's my system status?"
- 🤖 Leverage full AIAgent power via Telegram

---

## 🎓 Next Steps

1. **[Complete Setup](TELEGRAM_SETUP.md)** - Follow detailed guide
2. **Test All Features** - Try each command
3. **Deploy** - Run 24/7 on your machine
4. **Customize** - Add your own commands
5. **Enjoy** - Remote control your PC! 🚀

---

**Made with ❤️ for remote productivity**
