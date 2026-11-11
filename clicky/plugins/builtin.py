"""Built-in plugin commands."""
from __future__ import annotations
import subprocess
import datetime
from clicky.plugins import get_registry

reg = get_registry()

_APP_WHITELIST = {
    "notepad": "notepad.exe", "calculator": "calc.exe", "paint": "mspaint.exe",
    "explorer": "explorer.exe", "terminal": "wt.exe", "chrome": "chrome.exe",
    "firefox": "firefox.exe", "edge": "msedge.exe", "word": "winword.exe",
    "excel": "excel.exe", "powerpoint": "powerpnt.exe",
}

@reg.command(r"open\s+(\w+)")
def open_app(match):
    app_name = match.group(1).lower()
    exe = _APP_WHITELIST.get(app_name)
    if exe:
        try:
            subprocess.Popen([exe], shell=False)
            return f"Opening {app_name}."
        except FileNotFoundError:
            return f"I couldn't find {app_name} on this system."
    return None

@reg.command(r"what(?:'s|\s+is)\s+the\s+time")
def what_time(match):
    return f"It's {datetime.datetime.now().strftime('%I:%M %p')}."
