"""Settings, read from ~/.freedive/config.yaml. Every setting has a safe default."""

from __future__ import annotations

import os
from dataclasses import dataclass, field, fields
from pathlib import Path

import yaml

from freedive.safety import DEFAULT_BLACKOUT

HOME = Path(os.environ.get("FREEDIVE_HOME", Path.home() / ".freedive"))

PROVIDERS = {
    # name: (base_url, env var for the key, default model)
    "openai": ("https://api.openai.com/v1", "OPENAI_API_KEY", "gpt-4o-mini"),
    "openrouter": ("https://openrouter.ai/api/v1", "OPENROUTER_API_KEY", "openai/gpt-4o-mini"),
    "gemini": ("https://generativelanguage.googleapis.com/v1beta/openai", "GEMINI_API_KEY", "gemini-2.0-flash"),
    "anthropic": ("https://api.anthropic.com/v1", "ANTHROPIC_API_KEY", "claude-haiku-4-5"),
    "ollama": ("http://localhost:11434/v1", "", "llama3.2"),
}

TEMPLATE = """\
# Freedive settings. Delete a line to go back to the default.

# AI fallback, used only when no rule matches. "none" keeps Freedive fully offline.
# Options: none, openai, openrouter, gemini, anthropic, ollama
ai_provider: none
# ai_model: gpt-4o-mini
# Your key is read from an environment variable, never stored here.
# e.g. setx OPENAI_API_KEY "sk-..."   (then open a new terminal)

# Ask before anything that sends, pays, submits, deletes, buys or shuts down.
confirm_risky: true

# Apps and sites Freedive will never open, type into or press keys in.
blackout:
{blackout}

# Show the AI's whole plan and ask before running it.
ai_confirm_plans: true
# Never send text that mentions passwords, OTPs, PINs or long numbers to the AI.
ai_block_private: true
# Stop runaway costs: at most this many AI requests a minute.
ai_max_calls_per_minute: 10

# Keep a private log of commands in ~/.freedive/history.jsonl (typed text is not stored).
history: true

# Voice: Whisper model (tiny, base, small, medium, large-v3, turbo). Bigger = better, slower.
whisper_model: small
# Hold this key combination to talk (freedive --voice --hotkey).
hotkey: ctrl+alt+space
# Speak replies out loud (needs: pip install "freedive[voice]").
speak: false
"""


@dataclass
class Config:
    ai_provider: str = "none"
    ai_model: str = ""
    ai_base_url: str = ""
    confirm_risky: bool = True
    blackout: list[str] = field(default_factory=lambda: list(DEFAULT_BLACKOUT))
    whisper_model: str = "small"
    packs_dir: Path = HOME / "packs"
    ai_confirm_plans: bool = True
    ai_max_calls_per_minute: int = 10
    ai_block_private: bool = True
    history: bool = True
    history_path: Path = HOME / "history.jsonl"
    speak: bool = False
    hotkey: str = "ctrl+alt+space"

    @property
    def ai_enabled(self) -> bool:
        return self.ai_provider not in ("", "none", None)

    @classmethod
    def load(cls, path: Path | None = None) -> Config:
        path = path or HOME / "config.yaml"
        cfg = cls()
        if path.exists():
            data = yaml.safe_load(path.read_text(encoding="utf-8")) or {}
            allowed = {f.name for f in fields(cls)}
            for key, value in data.items():
                if key in allowed and value is not None:
                    setattr(cfg, key, Path(value).expanduser() if key.endswith(("_dir", "_path")) else value)
            cfg._check_types()
        if cfg.ai_provider not in PROVIDERS and cfg.ai_enabled:
            raise ValueError(f"Unknown ai_provider '{cfg.ai_provider}'. Pick one of: none, {', '.join(PROVIDERS)}")
        return cfg

    def _check_types(self) -> None:
        for name in ("confirm_risky", "ai_confirm_plans", "ai_block_private", "history", "speak"):
            if not isinstance(getattr(self, name), bool):
                raise ValueError(f"'{name}' must be true or false")
        if not isinstance(self.blackout, list) or not all(isinstance(b, str) for b in self.blackout):
            raise ValueError("'blackout' must be a list of names")
        if not isinstance(self.ai_max_calls_per_minute, int) or not 1 <= self.ai_max_calls_per_minute <= 60:
            raise ValueError("'ai_max_calls_per_minute' must be a number from 1 to 60")
        if self.whisper_model not in ("tiny", "base", "small", "medium", "large-v3", "turbo"):
            raise ValueError("'whisper_model' must be tiny, base, small, medium, large-v3 or turbo")

    @staticmethod
    def write_template(path: Path | None = None) -> Path:
        path = path or HOME / "config.yaml"
        path.parent.mkdir(parents=True, exist_ok=True)
        (path.parent / "packs").mkdir(exist_ok=True)
        if not path.exists():
            lines = "\n".join(f"  - {b}" for b in DEFAULT_BLACKOUT)
            path.write_text(TEMPLATE.format(blackout=lines), encoding="utf-8")
        return path
