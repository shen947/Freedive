<p align="center">
  <img src="assets/wordmark.png" width="300" alt="Freedive">
</p>

<p align="center">
  <a href="https://github.com/shen947/freedive/actions"><img alt="CI" src="https://github.com/shen947/freedive/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-0b0d14?labelColor=11141c">
  <img alt="Windows 10 and 11" src="https://img.shields.io/badge/Windows-10%20%7C%2011-0b0d14?labelColor=11141c">
  <img alt="Offline by default" src="https://img.shields.io/badge/offline-by%20default-0b0d14?labelColor=11141c">
</p>

<p align="center"><b>The open-source alternative to OpenAI Skydive that runs offline on Windows.</b><br>You say it, it's done. Risky things ask first.</p>

<p align="center">
  <img src="assets/freedive-hook.gif" width="480" alt="Freedive in motion: you hold Ctrl Alt Space and say open notepad and type meeting notes, and Notepad opens with the text typed. Volume badhao turns the volume up. Shut down asks for a typed yes, and stops when told no.">
</p>

Freedive turns plain words into actions on Windows: open apps, type, control music and volume, click buttons by name, and run several steps in one sentence. Over 200 everyday commands run on your own PC with no API key, no account and no GPU, and it never sends your screen anywhere. For anything it doesn't know, you can add an AI with your own key, and you approve its plan before anything runs.

<p align="center"><a href="https://shen947.github.io/Freedive/">Try a command in your browser</a>, no install needed.</p>

If Freedive saves you a few clicks, a star helps other people find it.

## Install

Python 3.10+ on Windows 10 or 11.

```powershell
pip install "freedive[windows,voice] @ git+https://github.com/shen947/freedive"
freedive doctor                  # checks your setup and says exactly what to fix
freedive --bar --voice --hotkey  # hold Ctrl+Alt+Space anywhere and talk; the Freedive bar shows what happened
```

Prefer typing? `freedive --bar` opens the bar with a box to type in. `freedive` works in the terminal, and `freedive "open chrome"` runs just one command.

## Features

- **Offline by default.** Over 200 phrases match on your PC in milliseconds. No key, no account, no GPU, no internet.
- **The Freedive bar.** A small strip at the bottom of your screen shows that it's listening, what it heard and what it did. Risky steps turn it into an amber card that waits for you to type yes. Drag it anywhere.
- **Push to talk.** Hold <kbd>Ctrl</kbd> <kbd>Alt</kbd> <kbd>Space</kbd> anywhere and speak. Whisper turns your voice into text on your PC, then the audio is thrown away. Or just type.
- **Several steps in one sentence.** "open notepad and type meeting notes" runs as two steps, in order. Hold <kbd>Esc</kbd> to stop between steps.
- **Click by name.** "show controls" lists the buttons in the window in front, and "click save" presses one. It reads names through Windows UI Automation, never screenshots.
- **Asks before anything risky.** Sending, paying, deleting, buying, closing apps, shutting down, typing into a terminal, and clicking buttons like Don't Save or Run anyway need a typed yes. A voice can't say yes for you.
- **Your language.** English first, with Hinglish built in, in Roman or Devanagari script. Any language is a plain YAML file away.
- **Any AI, only if you want one.** OpenAI, Anthropic, Gemini, OpenRouter, or Ollama running on your own PC. The AI sees only your words and the list of 28 allowed actions, and shows its plan first.
- **Blackout list.** Banking sites and password managers are never opened, typed into or clicked.
- **Private history.** A local log of what ran, with typed text, secrets and numbers hidden. Nothing is uploaded, ever.
- **Checks itself.** `freedive doctor` says what's missing in plain words, and `--dry-run --explain` shows what a command would do without doing it.

## The Freedive bar

<p align="center">
  <img src="assets/freedive-bar.png" width="640" alt="The Freedive bar on Windows, in three states: Listening while you hold Ctrl Alt Space; Opening Notepad, Typed 13 characters after a command; and an amber card, Shut down the PC in 30 seconds, with a box to type yes to go ahead.">
  <br><sub>Screenshots of the real bar, taken on Windows by the CI job on every push.</sub>
</p>

Run `freedive --bar --voice --hotkey`. The bar stays out of the way until you hold the keys, then shows what it heard and what it did. Risky steps turn it into an amber card that waits for you to type yes. `freedive --bar` alone gives you a box to type commands into.

## How it works

```mermaid
flowchart LR
    V[Your voice<br/>Whisper, on your PC] --> R
    T[Your typing] --> R
    R{Phrase rules<br/>200+ phrases, offline} -->|matched| G
    R -->|unknown, and you added an AI| A[AI with your key<br/>sees only your words]
    A -->|plan you approve| G
    G[Safety gate<br/>blackout list, typed yes] --> E[Windows<br/>apps, keys, UI Automation]
    U[Hold Esc] -.->|stop| E
```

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
| Buttons in the window in front | show controls · click save · click 3 |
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

- **Asks first** before sending, paying, submitting, deleting, buying, closing apps or shutting down, before typing into a terminal, and before clicking buttons like Close, Don't Save or Run anyway.
- **Push-to-talk only.** It never listens unless you hold the keys or press Enter.
- **Blackout list.** Banking sites and password managers are never opened, typed into or sent keys.
- **Hold Esc** to stop a multi-step command between steps.
- **The AI is boxed in.** It picks from 28 fixed actions, sees only your words, and its whole plan is shown before anything runs:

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

<p align="center">
  <img src="assets/freedive-compare.png" alt="Freedive compared with Freefall and OpenAI Skydive. With no AI key: Freedive runs 200+ everyday commands, Freefall a handful of instant commands, Skydive none. Your screen: never sent by Freedive, streamed to the chosen model by Freefall, sent to OpenAI by Skydive. Windows: Freedive is built and tested for it, Freefall is in preview, Skydive supports it. Hinglish with no AI: only Freedive. What it can do: Freedive has 28 fixed actions and click by name; Freefall and Skydive can act on anything on screen. Price: Freedive is free, Freefall is free and you pay for the model, Skydive needs ChatGPT Pro from $100 a month.">
</p>

Freefall and Skydive watch your screen, so they can do more open-ended tasks. Freedive trades that for speed, privacy and predictability: it never looks at your screen, and it only does things from a fixed list. Freedive is an independent project and is not affiliated with OpenAI or Freefall.

## Limitations

- **It doesn't look at your screen.** It clicks buttons by their names, so tasks that need to see pictures or layouts are out of reach. That's on purpose.
- **Windows only** for real actions. Elsewhere it runs as a dry run.
- **Early.** Over 230 tests cover the safety rules and phrase matching, and a CI job runs real commands on Windows. More real machines will find more edge cases. An [issue](https://github.com/shen947/freedive/issues) with your `freedive doctor` output helps a lot.
- **Approved means done.** A confirmation is only as good as the read before the yes.

## Commands

```powershell
freedive                         # type commands in a prompt
freedive "chrome kholo"          # one command
freedive --bar                   # the Freedive bar, with a box to type commands
freedive --bar --voice --hotkey  # the bar, plus hold Ctrl+Alt+Space to talk
freedive --voice [--hotkey] [--speak]   # voice in the terminal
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
