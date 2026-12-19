"""Map spoken app, folder and site names to something Windows can open."""

from __future__ import annotations

import os
import re
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Target:
    kind: str  # "exe", "uri", "folder", "url"
    value: str  # what to launch
    process: str = ""  # image name for closing, e.g. "chrome.exe"
    label: str = ""  # friendly name for messages


def _home(*parts: str) -> str:
    return str(Path.home().joinpath(*parts))


# Keys are normalized spoken names. Keep them lowercase, no punctuation.
ALIASES: dict[str, Target] = {
    # Browsers
    "chrome": Target("exe", "chrome", "chrome.exe", "Chrome"),
    "google chrome": Target("exe", "chrome", "chrome.exe", "Chrome"),
    "edge": Target("exe", "msedge", "msedge.exe", "Edge"),
    "microsoft edge": Target("exe", "msedge", "msedge.exe", "Edge"),
    "firefox": Target("exe", "firefox", "firefox.exe", "Firefox"),
    "brave": Target("exe", "brave", "brave.exe", "Brave"),
    # Built-in apps
    "notepad": Target("exe", "notepad", "notepad.exe", "Notepad"),
    "calculator": Target("uri", "calculator:", "CalculatorApp.exe", "Calculator"),
    "calc": Target("uri", "calculator:", "CalculatorApp.exe", "Calculator"),
    "settings": Target("uri", "ms-settings:", "SystemSettings.exe", "Settings"),
    "file explorer": Target("exe", "explorer", "", "File Explorer"),
    "explorer": Target("exe", "explorer", "", "File Explorer"),
    "files": Target("exe", "explorer", "", "File Explorer"),
    "task manager": Target("exe", "taskmgr", "Taskmgr.exe", "Task Manager"),
    "paint": Target("exe", "mspaint", "mspaint.exe", "Paint"),
    "camera": Target("uri", "microsoft.windows.camera:", "WindowsCamera.exe", "Camera"),
    "control panel": Target("exe", "control", "", "Control Panel"),
    "command prompt": Target("exe", "cmd", "cmd.exe", "Command Prompt"),
    "terminal": Target("exe", "wt", "WindowsTerminal.exe", "Terminal"),
    "snipping tool": Target("exe", "snippingtool", "SnippingTool.exe", "Snipping Tool"),
    # Common apps
    "vs code": Target("exe", "code", "Code.exe", "VS Code"),
    "vscode": Target("exe", "code", "Code.exe", "VS Code"),
    "visual studio code": Target("exe", "code", "Code.exe", "VS Code"),
    "word": Target("exe", "winword", "WINWORD.EXE", "Word"),
    "excel": Target("exe", "excel", "EXCEL.EXE", "Excel"),
    "powerpoint": Target("exe", "powerpnt", "POWERPNT.EXE", "PowerPoint"),
    "outlook": Target("exe", "outlook", "OUTLOOK.EXE", "Outlook"),
    "teams": Target("uri", "msteams:", "ms-teams.exe", "Teams"),
    "spotify": Target("uri", "spotify:", "Spotify.exe", "Spotify"),
    "whatsapp": Target("uri", "whatsapp:", "WhatsApp.exe", "WhatsApp"),
    "telegram": Target("uri", "tg:", "Telegram.exe", "Telegram"),
    "discord": Target("uri", "discord:", "Discord.exe", "Discord"),
    "zoom": Target("uri", "zoommtg:", "Zoom.exe", "Zoom"),
    "slack": Target("uri", "slack:", "slack.exe", "Slack"),
    # Folders
    "downloads": Target("folder", _home("Downloads"), "", "Downloads"),
    "download": Target("folder", _home("Downloads"), "", "Downloads"),
    "documents": Target("folder", _home("Documents"), "", "Documents"),
    "docs": Target("folder", _home("Documents"), "", "Documents"),
    "desktop": Target("folder", _home("Desktop"), "", "Desktop"),
    "pictures": Target("folder", _home("Pictures"), "", "Pictures"),
    "photos": Target("folder", _home("Pictures"), "", "Pictures"),
    "music": Target("folder", _home("Music"), "", "Music"),
    "videos": Target("folder", _home("Videos"), "", "Videos"),
    "home": Target("folder", _home(), "", "Home"),
    # Websites
    "youtube": Target("url", "https://www.youtube.com", "", "YouTube"),
    "gmail": Target("url", "https://mail.google.com", "", "Gmail"),
    "google": Target("url", "https://www.google.com", "", "Google"),
    "github": Target("url", "https://github.com", "", "GitHub"),
    "linkedin": Target("url", "https://www.linkedin.com", "", "LinkedIn"),
    "chatgpt": Target("url", "https://chatgpt.com", "", "ChatGPT"),
    "claude": Target("url", "https://claude.ai", "", "Claude"),
    "instagram": Target("url", "https://www.instagram.com", "", "Instagram"),
    "twitter": Target("url", "https://x.com", "", "X"),
    "x": Target("url", "https://x.com", "", "X"),
    "netflix": Target("url", "https://www.netflix.com", "", "Netflix"),
    "amazon": Target("url", "https://www.amazon.in", "", "Amazon"),
    "flipkart": Target("url", "https://www.flipkart.com", "", "Flipkart"),
    "whatsapp web": Target("url", "https://web.whatsapp.com", "", "WhatsApp Web"),
    "maps": Target("url", "https://maps.google.com", "", "Google Maps"),
}

_TRAILING = ("folder", "app", "application", "website", "site", "window", "ko")
_DOMAIN = re.compile(r"(?:[a-z0-9-]+\.)+(?P<tld>[a-z]{2,24})(?:/[\w\-./?=&%]*)?")
_NOT_TLDS = {
    "exe", "bat", "cmd", "msi", "lnk", "scr", "hta", "vbs", "vbe", "js", "jse", "wsf", "wsh", "ps", "psm",
    "pif", "cpl", "msc", "reg", "url", "dll", "sys", "inf", "jar", "txt", "pdf", "docx", "xlsx",
}


def is_known_alias(name: str) -> bool:
    """True if the name (minus "folder", "app", "my") is in the built-in table."""
    key = " ".join(name.lower().split())
    if key.startswith("my "):
        key = key[3:]
    for word in _TRAILING:
        if key.endswith(" " + word):
            key = key[: -len(word) - 1].strip()
    return key in ALIASES


def resolve(name: str) -> Target | None:
    """Find a target for a spoken name, or None if unknown."""
    if name.strip().startswith(("\\\\", "//")):
        return None  # never touch network paths: even checking one can leak credentials
    key = " ".join(name.lower().split())
    if key in ALIASES:
        return ALIASES[key]
    for word in _TRAILING:
        if key.endswith(" " + word):
            trimmed = key[: -len(word) - 1].strip()
            if trimmed in ALIASES:
                return ALIASES[trimmed]
            key = trimmed
    if key.startswith("my "):
        return resolve(key[3:])
    # "github.com", "example.in" -> open as a website
    m = _DOMAIN.fullmatch(key)
    if m and m.group("tld") not in _NOT_TLDS:
        return Target("url", f"https://{key}", "", key)
    # A local folder under your home, typed as a full path. Nothing relative, no shares.
    path = os.path.expandvars(os.path.expanduser(name.strip()))
    home = os.path.expanduser("~")
    if os.path.isabs(path) and os.path.normcase(os.path.abspath(path)).startswith(os.path.normcase(home)):
        if os.path.isdir(path):
            return Target("folder", path, "", path)
    return None
