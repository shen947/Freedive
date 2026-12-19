# Changelog

## 0.2.0 (unreleased)

- Click by name: "show controls", "click send", "click 3", "focus search", in English and Hinglish. Reads control names through Windows UI Automation; never takes screenshots. Clicking anything named like send, pay, delete or order asks first. Spec: docs/specs/0.2-click-by-name.md

## 0.1.0 (unreleased)

First preview.

- English and Hinglish phrase rules that run offline, with fuzzy matching and Devanagari input
- 25 actions: apps, folders, sites, volume, media, brightness, windows, typing, lock, screenshot, time, power
- Safety gate: confirms before send, pay, submit, delete, buy, close and shutdown; blackout list for banking and password apps
- Optional AI fallback with your own key (OpenAI, OpenRouter, Gemini, Anthropic, Ollama), with plan preview, privacy filter and rate limit
- Push-to-talk voice with local Whisper, hold-to-talk hotkey, spoken replies
- Hold Esc to stop a multi-step command; links limited to http, https and mailto
- `freedive key set <provider>` stores keys in Windows Credential Manager; `freedive doctor --ping`
- Multi-step commands: "chrome kholo aur volume badhao"
- Your own phrase packs, `freedive doctor`, `freedive history`, "did you mean" suggestions
