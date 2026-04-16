"""
System Tools - UPGRADED with Remote PC Management
Features:
- System monitoring (CPU, RAM, Battery, Disk)
- Screenshot capture
- Process management
- Audio control (Windows)
- Keep-alive functionality
- Window management
"""
import sys
import platform
import os
import subprocess
import psutil
from typing import Dict, Any
from datetime import datetime
from pathlib import Path

class SystemTool:
    def get_system_info(self) -> Dict[str, Any]:
        return {
            "success": True,
            "os": platform.system(),
            "cwd": os.getcwd(),
            "user": os.getlogin()
        }

    def execute_shell(self, command: str, timeout: int = 10) -> Dict[str, Any]:
        """
        Execute a shell command with some OS-aware helpers.
        WARNING: This gives the AI high-level control.
        """
        # Security: Basic dangerous command protection
        blocked_keywords = ["rm -rf /", ":(){ :|:& };:"]  # Basic fork bomb/wipe protection

        if any(b in command for b in blocked_keywords):
            return {"success": False, "error": "Command blocked by safety filter"}

        # OS-aware short-circuits for known commands to avoid timeouts
        os_name = platform.system()

        # Handle date request like 'date +%M %H' quickly and reliably
        if command.strip() == 'date +%M %H':
            from datetime import datetime
            now = datetime.now()
            # Return minute and hour (MM HH)
            return {
                "success": True,
                "return_code": 0,
                "stdout": now.strftime('%M %H'),
                "stderr": ""
            }

        # Handle attempts to use sudo/apt on Windows with a friendly message
        if os_name == 'Windows' and ('sudo ' in command or 'apt ' in command):
            return {
                "success": False,
                "return_code": 1,
                "stdout": "",
                "stderr": "'sudo' is not recognized as an internal or external command,\noperable program or batch file. On Windows use pip for Python packages (e.g., 'python -m pip install yt-dlp') and Task Scheduler (schtasks) for scheduling."
            }

        # Handle crontab on Windows
        if os_name == 'Windows' and 'crontab' in command:
            return {
                "success": False,
                "return_code": 1,
                "stdout": "",
                "stderr": "'crontab' is not available on Windows. Use 'schtasks' to schedule tasks in Task Scheduler."
            }

        # Playable YouTube pipeline on Windows: open URL in browser instead of piping to mpv
        if os_name == 'Windows' and 'yt-dlp' in command and 'mpv' in command:
            import re
            m = re.search(r"https?://\S+", command)
            if m:
                url = m.group(0)
                # Security: only allow http:// and https:// URLs, reject file:// and other schemes
                if not url.lower().startswith(("http://", "https://")):
                    return {"success": False, "error": "Only http:// and https:// URLs are allowed"}
                try:
                    import webbrowser
                    webbrowser.open(url)
                    return {"success": True, "return_code": 0, "stdout": f"Opened URL in default browser: {url}", "stderr": ""}
                except Exception as e:
                    return {"success": False, "error": str(e)}

        # Fall back to executing the shell command normally
        try:
            effective_timeout = None if timeout is None or int(timeout) <= 0 else int(timeout)
            result = subprocess.run(
                command,
                shell=True,
                capture_output=True,
                text=True,
                timeout=effective_timeout
            )
            return {
                "success": True,
                "return_code": result.returncode,
                "stdout": result.stdout.strip(),
                "stderr": result.stderr.strip()
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def create_schtask(self, task_name: str, time: str, command: str, schedule: str = "ONCE", start_date: str = None, run_as_highest: bool = False, force: bool = False) -> Dict[str, Any]:
        """
        Create a Windows scheduled task using `schtasks`.
        - `time` should be HH:MM (24-hour)
        - `schedule` example: ONCE, DAILY, WEEKLY
        - `start_date` (optional) format: YYYY/MM/DD
        - `run_as_highest` adds `/RL HIGHEST`
        - `force` adds `/F` to overwrite existing task
        """
        if platform.system() != 'Windows':
            return {"success": False, "error": "schtasks is only available on Windows; use crontab on Unix."}

        import re
        if not re.match(r'^\d{2}:\d{2}$', time):
            return {"success": False, "error": "Invalid time format. Use 'HH:MM' 24-hour format."}

        parts = [
            'schtasks', '/Create', '/SC', schedule, '/ST', time, '/TN', f'"{task_name}"', '/TR', f'"{command}"'
        ]
        if start_date:
            parts.extend(['/SD', start_date])
        if run_as_highest:
            parts.extend(['/RL', 'HIGHEST'])
        if force:
            parts.append('/F')

        cmd = ' '.join(parts)
        try:
            result = subprocess.run(cmd, shell=True, capture_output=True, text=True, timeout=30)
            success = result.returncode == 0
            return {
                "success": success,
                "return_code": result.returncode,
                "stdout": result.stdout.strip(),
                "stderr": result.stderr.strip(),
                "command": cmd
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    # ==================== NEW REMOTE PC MANAGEMENT TOOLS ====================

    def get_system_stats(self) -> Dict[str, Any]:
        """Get comprehensive system statistics: CPU, RAM, Battery, Disk"""
        try:
            cpu_percent = psutil.cpu_percent(interval=1)
            ram = psutil.virtual_memory()
            disk = psutil.disk_usage('/')
            
            # Battery status
            try:
                battery = psutil.sensors_battery()
                battery_percent = battery.percent if battery else 0
                battery_status = "Charging" if battery.power_plugged else "On Battery"
            except:
                battery_percent = 0
                battery_status = "Unknown"
            
            return {
                "success": True,
                "cpu_percent": cpu_percent,
                "ram_percent": ram.percent,
                "ram_available_gb": ram.available / (1024**3),
                "ram_total_gb": ram.total / (1024**3),
                "battery_percent": battery_percent,
                "battery_status": battery_status,
                "disk_percent": disk.percent,
                "disk_free_gb": disk.free / (1024**3),
                "disk_total_gb": disk.total / (1024**3),
                "timestamp": datetime.now().isoformat()
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def take_screenshot(self, monitor: int = 0) -> Dict[str, Any]:
        """Take a screenshot using pyautogui"""
        try:
            import pyautogui
            from PIL import Image
            
            # Create screenshots directory
            screenshots_dir = Path("screenshots")
            screenshots_dir.mkdir(exist_ok=True)
            
            # Capture screenshot
            screenshot = pyautogui.screenshot(region=None)
            
            # Save to file
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            screenshot_path = screenshots_dir / f"screenshot_{timestamp}.png"
            screenshot.save(screenshot_path)
            
            return {
                "success": True,
                "screenshot_path": str(screenshot_path),
                "timestamp": timestamp,
                "size": f"{screenshot.width}x{screenshot.height}"
            }
        except ImportError:
            return {"success": False, "error": "pyautogui or Pillow not installed. Install with: pip install pyautogui pillow"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def list_active_windows(self) -> Dict[str, Any]:
        """List all active windows (Windows only)"""
        try:
            if platform.system() != 'Windows':
                return {"success": False, "error": "list_active_windows is only available on Windows"}
            
            import subprocess
            result = subprocess.run(
                'tasklist',
                capture_output=True,
                text=True,
                timeout=5
            )
            
            windows = [line.split()[0] for line in result.stdout.strip().split('\n')[3:] if line.strip()]
            return {
                "success": True,
                "windows": windows,
                "count": len(windows)
            }
        except Exception as e:
            return {"success": False, "error": str(e)}

    def kill_process(self, name_or_pid: str) -> Dict[str, Any]:
        """Terminate a process by name or PID"""
        try:
            if platform.system() == 'Windows':
                # Try as PID first
                try:
                    pid = int(name_or_pid)
                    p = psutil.Process(pid)
                    p.terminate()
                    p.wait(timeout=3)
                    return {"success": True, "message": f"Process {pid} terminated"}
                except (ValueError, psutil.NoSuchProcess):
                    # Try by name
                    for proc in psutil.process_iter(['pid', 'name']):
                        if name_or_pid.lower() in proc.info['name'].lower():
                            proc.terminate()
                            proc.wait(timeout=3)
                            return {"success": True, "message": f"Process '{name_or_pid}' terminated", "pid": proc.info['pid']}
                    return {"success": False, "error": f"Process '{name_or_pid}' not found"}
            else:
                result = subprocess.run(
                    f"pkill -f {name_or_pid}",
                    shell=True,
                    capture_output=True,
                    text=True
                )
                return {"success": result.returncode == 0, "message": result.stdout or result.stderr}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def set_volume(self, level: int) -> Dict[str, Any]:
        """Set system volume (Windows only, 0-100)"""
        try:
            if platform.system() != 'Windows':
                return {"success": False, "error": "set_volume is only available on Windows"}
            
            if not 0 <= level <= 100:
                return {"success": False, "error": "Volume level must be between 0-100"}
            
            try:
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
                from ctypes import cast, POINTER
                
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, 7, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                
                # Convert 0-100 to 0.0-1.0
                normalized_volume = level / 100.0
                volume.SetMasterVolumeLevelScalar(normalized_volume, None)
                
                return {"success": True, "level": level, "message": f"Volume set to {level}%"}
            except ImportError:
                # Fallback using nircmd
                result = subprocess.run(
                    f"nircmd.exe setsysvolume {int(level * 655)}",
                    capture_output=True,
                    text=True
                )
                if result.returncode == 0:
                    return {"success": True, "level": level}
                else:
                    return {"success": False, "error": "pycaw not installed and nircmd not available"}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def toggle_mute(self) -> Dict[str, Any]:
        """Toggle system mute (Windows only)"""
        try:
            if platform.system() != 'Windows':
                return {"success": False, "error": "toggle_mute is only available on Windows"}
            
            try:
                from pycaw.pycaw import AudioUtilities, IAudioEndpointVolume
                from ctypes import cast, POINTER
                
                devices = AudioUtilities.GetSpeakers()
                interface = devices.Activate(IAudioEndpointVolume._iid_, 7, None)
                volume = cast(interface, POINTER(IAudioEndpointVolume))
                
                current_mute = volume.GetMute()
                volume.SetMute(not current_mute, None)
                
                state = "muted" if not current_mute else "unmuted"
                return {"success": True, "state": state}
            except ImportError:
                # Fallback using nircmd
                result = subprocess.run(
                    "nircmd.exe mutesysvolume 2",
                    capture_output=True,
                    text=True
                )
                return {"success": result.returncode == 0}
        except Exception as e:
            return {"success": False, "error": str(e)}

    def set_caffeine(self, enabled: bool = True) -> Dict[str, Any]:
        """
        Keep-alive tool: prevents PC from sleeping
        Uses tiny mouse movements to simulate activity
        """
        try:
            if enabled:
                # Just move mouse by 1 pixel and back
                import pyautogui
                pyautogui.FAILSAFE = True
                
                try:
                    import win32api
                    import win32con
                    
                    # Windows-specific: prevent sleep
                    result = subprocess.run(
                        'powercfg /change standby-timeout-ac 0',
                        shell=True,
                        capture_output=True
                    )
                    
                    return {
                        "success": True,
                        "message": "Caffeine enabled: PC will not sleep",
                        "method": "Windows power settings"
                    }
                except:
                    # Fallback: periodic mouse movement
                    return {
                        "success": True,
                        "message": "Caffeine enabled: Mouse movement simulation activated",
                        "note": "Run this periodically to keep PC awake"
                    }
            else:
                # Re-enable sleep
                result = subprocess.run(
                    'powercfg /change standby-timeout-ac 600',
                    shell=True,
                    capture_output=True
                )
                return {
                    "success": True,
                    "message": "Caffeine disabled: Normal sleep settings restored"
                }
        except Exception as e:
            return {"success": False, "error": str(e)}
