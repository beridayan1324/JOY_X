import os
import json
import re
import hmac
import time
import datetime
import threading
from pathlib import Path

# ── permission helpers ──────────────────────────────────────────────────────
_AGENT_BASE = Path(__file__).resolve().parent

def _safe_open_permissions():
    """Open permissions.json only from the known base directory."""
    target = (_AGENT_BASE / "permissions.json").resolve()
    if not str(target).startswith(str(_AGENT_BASE)):
        raise ValueError("permissions.json path escapes base directory")
    return open(target, "r")
