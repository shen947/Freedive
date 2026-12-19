# Privacy

**Short version:** Freedive has no servers, no accounts and no telemetry. Unless you turn on the AI fallback, nothing you say or type leaves your computer.

## What stays on your PC

| Data | Where | Notes |
| --- | --- | --- |
| Your voice | Memory only | Transcribed by Whisper on your PC, then discarded. Never saved |
| Settings | `~/.freedive/config.yaml` | Plain text you can read and edit. No API keys |
| Your phrase packs | `~/.freedive/packs/` | Yours |
| Command history | `~/.freedive/history.jsonl` | What you asked and what happened. Commands that type text or mention private things are stored only as a length; every digit is masked. Turn off with `history: false`, delete the file any time |
| Whisper model | Hugging Face cache folder | Downloaded once on first voice use |

## What can leave your PC

Only if you set `ai_provider` to an online service (OpenAI, OpenRouter, Gemini, Anthropic):

- **Sent:** the words of a command that no phrase matched, plus Freedive's list of allowed actions.
- **Never sent:** audio, screenshots, window titles, file contents, your history, or anything that mentions passwords, OTPs, PINs, Aadhaar, or long numbers.
- **Who gets it:** the provider you chose, with your own API key, under their privacy terms. Freedive's maintainers never see it.

Want no data to leave at all? Keep `ai_provider: none` (the default), or use `ollama`, which runs the model on your own computer.

## Downloads

Installing Freedive downloads packages from PyPI. Voice mode downloads the Whisper model from Hugging Face the first time you use it.

## Questions

Open an issue, or for anything sensitive use GitHub's private security reporting (see [SECURITY.md](SECURITY.md)).
