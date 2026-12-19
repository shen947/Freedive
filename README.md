<p align="center">
  <img src="assets/hero.jpg" width="100%" alt="Freedive: talk to your PC, no gear needed. Commands like open chrome, chrome kholo and shut down hang on a freediver's depth line; hold Ctrl Alt Space to talk.">
</p>

<p align="center">
  <b>Free, open source voice control for Windows.</b><br>
  Everyday commands run on your PC with no API key, no GPU and no subscription.<br>
  An AI with your own key steps in only when you want it, and shows you its plan first.<br>
  <a href="https://shen947.github.io/Freedive/">Try a command in your browser</a>
</p>

<p align="center">
  <a href="https://github.com/shen947/freedive/actions"><img alt="CI" src="https://github.com/shen947/freedive/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-0b0d14?labelColor=11141c">
  <img alt="Windows 10 and 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0b0d14?labelColor=11141c">
  <img alt="Offline by default" src="https://img.shields.io/badge/offline-by%20default-0b0d14?labelColor=11141c">
</p>

<p align="center">
  <img src="assets/demo.gif" width="760" alt="Terminal session: open notepad and type meeting notes, play lo-fi beats on youtube, turn the volume down, chrome kholo, and shut down, which asks first and is declined">
  <br><sub>The replies are the exact text Freedive printed on Windows in CI. With <code>--voice --hotkey</code>, hold <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>Space</kbd> and say them instead.</sub>
</p>

If Freedive saves you a few clicks, a star helps other people find it.

## Install

Python 3.10+ on Windows 10 or 11.

```powershell
pip install "freedive[windows,voice] @ git+https://github.com/shen947/freedive"
freedive doctor            # checks your setup and says exactly what to fix
freedive --voice --hotkey  # hold Ctrl+Alt+Space anywhere and talk
```

Prefer typing? Run `freedive` and type commands, or `freedive "open chrome"` for just one.

## What leaves your PC

| | Stays on your PC | Leaves your PC |
| --- | --- | --- |
| Your voice | Transcribed locally by Whisper, then discarded | Never |
| Everyday commands | Matched by local phrase rules | Never |
| Screenshots, window titles, files | Never collected | Never |
| A command no rule knows | | Only if you turn on the AI: the words of that command go to the provider you chose, with your key |
| Passwords, OTPs, PINs, card or ID numbers | | Never, even with the AI on |

No servers, no accounts, no telemetry. Details in [PRIVACY.md](PRIVACY.md).

## Things you can say

| Do this | Say |
| --- | --- |
| Open an app, folder or site | open chrome · open my downloads · open github.com |
| Close an app | close spotify |
| Volume and brightness | turn the volume down · mute · dim the screen |
| Music and video | pause · next song · play lo-fi beats on youtube |
| Search | search for flights to lisbon |
| Type for you | type See you at 10, thanks |
| Windows | minimize · switch window · show desktop |
| Several steps at once | open notepad and type meeting notes |
| Your PC | lock my pc · take a screenshot · what time is it · shut down |

Small typos are fine, and Freedive suggests the closest phrase when it doesn't know one.

### Speak your language

Phrase packs are plain YAML, so any language can be added. Freedive ships with English and Hinglish, which is Hindi written the way people text it. You can type or say it in Roman or Hindi script:

| English | Hinglish |
| --- | --- |
| open chrome | chrome kholo · क्रोम खोलो |
| turn the volume down | volume thoda kam karo |
| play arijit singh on youtube | youtube pe arijit singh chalao |
| open notepad and type a list | notepad kholo aur usme list likho |

Want your language? [Teach Freedive a phrase](https://github.com/shen947/freedive/issues/new?template=phrase_request.yml) or add a pack ([CONTRIBUTING.md](CONTRIBUTING.md)).

## You stay in charge

Freedive presses keys on your computer, so it asks before anything that matters. You answer by typing, never by voice, so a video playing nearby can't say yes for you.

```text
freedive> shut down
  ? Shut down the PC in 30 seconds
    Go ahead? [y/N]: n
  – Okay, not doing that.
```

- **Asks first** before sending, paying, submitting, deleting, buying, closing apps or shutting down, and before typing into a terminal.
- **Push-to-talk only.** It never listens unless you hold the keys or press Enter.
- **Blackout list.** Banking sites and password managers are never opened, typed into or sent keys.
- **Hold Esc** to stop a multi-step command between steps.
- **The AI is boxed in.** It picks from 25 fixed actions, sees only your words, and its whole plan is shown before anything runs:

```text
freedive> open notepad and write a shopping list for the weekend
  AI plan (Opening Notepad and typing your list):
    1. open_app(app="notepad")
    2. type_text(text="Shopping list")
    Run this plan? [y/N]: y
```

The threat model, and the independent review it passed, are in [SECURITY.md](SECURITY.md).

## AI fallback

Off by default. Turn it on with your own key from OpenAI, OpenRouter, Gemini or Anthropic, or run a model on your own PC with Ollama and keep everything offline:

```powershell
freedive init                 # creates ~/.freedive/config.yaml; set ai_provider there
freedive key set openai       # stored in Windows Credential Manager, never in a file
freedive doctor --ping        # one real request to check the key
```

## How Freedive compares

| | Freedive | OpenAI Skydive |
| --- | --- | --- |
| Price | Free; optional AI with your own key | ChatGPT Pro or Business plans; listening counts against usage |
| Works without internet | Yes, for everyday commands | No |
| What the AI sees | Your words and the list of allowed actions | Live video of your screen |
| Hide private apps | Blackout list | Not offered at launch |
| Asks before | Send, pay, submit, delete, buy, close, shut down, typing into terminals | Sending messages, deleting files |
| Understands the screen | Not yet (planned, without screenshots) | Yes |
| Open source | Yes, MIT | No |

Freedive is an independent project and is not affiliated with OpenAI.

## Limitations

- **It doesn't see your screen yet,** so it can't click a button by name. That's next, using Windows UI Automation and no screenshots.
- **Windows only** for real actions. Elsewhere it runs as a dry run.
- **Early.** The safety rules and phrase matching are covered by 130+ tests and run on Windows in CI, but more real machines will find more edge cases. An [issue](https://github.com/shen947/freedive/issues) with your `freedive doctor` output helps a lot.
- **Approved means done.** A confirmation is only as good as the read before the yes.

## Commands

```powershell
freedive                         # type commands in a prompt
freedive "chrome kholo"          # one command
freedive --voice [--hotkey] [--speak]
freedive --dry-run --explain "pc band karo"   # show the matched rule, do nothing
freedive phrases | history | doctor | init
freedive key set|remove <provider>
```

Your own phrases go in `~/.freedive/packs/*.yaml`. They can add phrases but can't override built-in ones:

```yaml
name: my-phrases
intents:
  start_work:
    action: open_app
    args: {app: vs code}
    en: [start my work day]
```

## Contributing

The most useful help is teaching Freedive how people actually talk, in any language. See [CONTRIBUTING.md](CONTRIBUTING.md). To check it on your PC, run `scripts\windows-smoke-test.ps1` and share the report.

## License

MIT. Built by [Shubham Singh](https://github.com/shen947), with Claude as co-author.
