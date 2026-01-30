import pytest
from tools.input_control import InputControlTool


def test_input_control_dry_run_sequence():
    perms = {"allow_input_control": True}
    tool = InputControlTool(perms)
    action = {
        "action": "sequence",
        "sequence": [
            {"action": "open_url", "url": "https://www.google.com"},
            {"action": "wait", "seconds": 0.1},
            {"action": "type", "text": "first president of the united states", "interval": 0.01},
        ],
        "dry_run": True
    }

    res = tool.execute(action)
    assert res.get("success") is True
    assert res.get("dry_run") is True
    assert isinstance(res.get("planned"), list) or "planned" in res
