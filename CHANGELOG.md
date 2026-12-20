# Changelog

## 0.2.0 (2026-12-19)

First public release. Includes everything in 0.1.0 below, plus:

- Click by name: "show controls", "click send", "click 3", "focus search", in English and Hinglish. Reads control names through Windows UI Automation; never takes screenshots. Clicking anything named like send, pay, delete or order asks first. Spec: docs/specs/0.2-click-by-name.md
- Confirmations describe the action in plain words and say why they ask
- The Freedive bar (`--bar`): a small always-on-top window that shows listening, what was heard and what happened, takes typed commands, and turns into an amber card that needs a typed yes for risky steps (only the whole word, ignored for the first 0.6 s, so stray keystrokes can't approve)
- Safety review fixes: clicking Close, Don't Save, Discard, Post, Share, Sign out, Run anyway, Yes or OK asks first; more terminals detected (WSL/SSH prompts, Python, Node, VS Code); passphrases, MPIN, CVC, verification codes and split numbers stay local; history hides private arguments and declined AI plans; pack phrases can no longer take over built-in ones
- Website with a live command box (docs/, GitHub Pages)
- 207 tests, including the Windows executor with faked Win32 calls; CI fails below 80% coverage, and a real-Windows job runs the smoke test on every push

## 0.1.0 (not published)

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
