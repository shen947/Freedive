<p align="center">
  <img src="assets/logo.svg" width="112" alt="Freedive logo">
</p>

<h1 align="center">Freedive</h1>

<p align="center">
  <b>Talk to your PC in English or Hinglish. No gear needed.</b><br>
  Everyday commands run offline, with no API key and no subscription. AI only when you want it.
</p>

<p align="center">
  <a href="https://github.com/shen947/freedive/actions"><img alt="CI" src="https://github.com/shen947/freedive/actions/workflows/ci.yml/badge.svg"></a>
  <img alt="License: MIT" src="https://img.shields.io/badge/license-MIT-teal">
  <img alt="Windows first" src="https://img.shields.io/badge/platform-Windows-0078D4">
  <img alt="English + Hinglish" src="https://img.shields.io/badge/speaks-English%20%2B%20Hinglish-orange">
</p>

---

<p align="center">
  <img src="assets/demo.gif" width="760" alt="Terminal demo: chrome kholo, youtube pe arijit singh chalao, volume thoda kam karo, a two-step command, and a shutdown that asks first">
</p>

Freediving is diving with no gear. Freedive is voice control with no gear: no cloud, no key, no monthly plan for the things you do fifty times a day.

## Why

OpenAI's Skydive lets ChatGPT drive your computer by voice. It's impressive, and it's also:

- **Expensive.** On the $100 plan it's about 5 hours a week, and listening counts against your limit.
- **All-seeing.** It streams your whole desktop, every window and every monitor, with no way to hide one.
- **Selective about asking.** It pauses before sending messages or deleting files, but not before submitting a form or approving a purchase.

Most of what people ask a computer to do doesn't need a frontier model. "Open Chrome", "volume down", "lock my PC" just need a good list of phrases. Freedive does those offline, instantly, and saves AI for the rest.

## How Freedive compares

| | Freedive | OpenAI Skydive |
| --- | --- | --- |
| Price | Free. AI fallback uses your own key, or none | ChatGPT Pro or Business plans |
| Everyday commands | Offline phrase rules, instant | Cloud model for everything |
| What the AI sees | Your words and the list of allowed actions. No screenshots | Live video of your screen |
| Hide private apps | Blackout list (banks, password managers) | Not available |
| Asks before | Send, pay, submit, delete, buy, close, shut down | Sending messages, deleting files |
| Languages | English + Hinglish (Roman or Devanagari input) | Many, via the model |
| Open source | Yes, MIT | No |

## Install

Python 3.10+ on Windows 10 or 11.

```powershell
pip install "freedive[windows] @ git+https://github.com/shen947/freedive"          # app control
pip install "freedive[windows,voice] @ git+https://github.com/shen947/freedive"    # + push-to-talk with local Whisper
```

A PyPI release (`pip install freedive`) is coming with v0.1.

From source:

```powershell
git clone https://github.com/shen947/freedive
cd freedive
pip install -e ".[windows,voice,dev]"
```

## Use it

```powershell
freedive doctor                  # check your setup first; it says exactly what to fix
freedive                         # type commands in a prompt
freedive "chrome kholo"          # one command
freedive --voice                 # press Enter, talk, press Enter
freedive --voice --hotkey        # hold Ctrl+Alt+Space anywhere in Windows and talk
freedive --voice --speak         # ...and hear the reply
freedive --dry-run "pc band karo"   # show what would happen, do nothing
freedive --explain "awaaz badhao"   # show which rule matched
freedive phrases                 # everything it understands
freedive history                 # what it did recently (stored only on your PC)
freedive key set openai          # save an AI key in Windows Credential Manager
freedive doctor --ping           # make one real AI request to test the key
freedive init                    # create ~/.freedive/config.yaml
```

Don't know the exact words? Freedive suggests the closest phrases it knows.

### Things you can say

| Do this | English | Hinglish |
| --- | --- | --- |
| Open an app, folder or site | open chrome, open my downloads, open github.com | chrome kholo, downloads folder kholo |
| Close an app | close spotify | spotify band karo |
| Volume | volume up, turn the volume down, mute | awaaz badhao, volume kam karo, awaaz band karo |
| Brightness | brightness up, dim the screen | brightness badhao, roshni kam karo |
| Music and video | pause, next song, previous track | gaana roko, agla gaana |
| YouTube | play lo-fi beats on youtube | youtube pe arijit chalao |
| Google | search for weather in mumbai | google pe weather search karo |
| Typing | type Hello, how are you? | kal milte hain likho |
| Windows | minimize, maximize, switch window, show desktop | window chhota karo, desktop dikhao |
| PC | lock my pc, take a screenshot, restart | lock karo, screenshot lo, pc band karo |
| Time | what time is it, what's the date | time kya hai, aaj ki date |
| Several steps | open spotify and then next song | notepad kholo aur usme shopping list likho |

Spelling doesn't matter much: *kholo, khol do, open karo, kolo* all work, and so does *क्रोम खोलो*. Small typos are caught by fuzzy matching.

## How it works

```text
 voice / text ─▶ Whisper (local) ─▶ normalize Hinglish ─▶ phrase rules ──match──▶ ┐
                                                            │                    │
                                                         no match                ▼
                                                            └──▶ AI (your key) ─▶ safety gate ─▶ Windows
```

1. **Normalize.** Lowercase, Devanagari to Roman, spelling variants to one form (*khol do → kholo*), drop filler words (*please, zara, yaar*).
2. **Rules.** YAML phrase packs with slots: `"{app} kholo"`, `"youtube pe {query} chalao"`. Fixed phrases win over slot phrases, then fuzzy matching catches typos.
3. **AI fallback (optional).** Only on a miss. The model gets your words and the action catalog, nothing else, and must answer with a plan of at most 5 allowed actions.
4. **Safety gate.** Every action, from a rule or the AI, is checked: the blackout list blocks private apps, and risky actions wait for a yes.

## Safety and privacy

Freedive presses keys on your computer, so it is careful by design:

- **Asks before anything that matters:** sending, paying, submitting, deleting, buying, closing apps, shutting down, or any command where you said one of those words. You answer by typing, never by voice, so a video playing nearby can't say yes for you.
- **Push-to-talk only.** It never listens unless you hold the key or press Enter.
- **Blackout list.** Banking sites and password managers are never opened, typed into or sent keys.
- **The AI is boxed in.** It can only choose from 25 fixed actions, sees only your words (no screenshots, window titles or files), and its whole plan is shown to you before anything runs.
- **Private things stay private.** Anything mentioning passwords, OTPs, PINs, Aadhaar or long numbers is never sent to the AI.
- **Stop any time.** Hold Esc to stop a multi-step command between steps.
- **Web and email links only.** No `file:`, `javascript:` or app links, even if the AI asks.
- **No telemetry.** No servers, no accounts. History stays in a local file you can delete.

Details: [SECURITY.md](SECURITY.md) (threat model, how to report a problem) and [PRIVACY.md](PRIVACY.md).

## AI fallback

Off by default. To turn it on, run `freedive init` and edit `~/.freedive/config.yaml`:

```yaml
ai_provider: openai        # openai, openrouter, gemini, anthropic, ollama, or none
ai_model: gpt-4o-mini      # optional
```

Then save your key. It goes into Windows Credential Manager, never into a file:

```powershell
freedive key set openai
freedive doctor --ping     # checks the key with one real request
```

An environment variable (`setx OPENAI_API_KEY "sk-..."`) works too.

`ollama` runs a model on your own machine, so it needs no key and no internet.

When no phrase matches, Freedive asks the AI for a plan, shows it to you, and runs it only if you say yes:

```text
freedive> open notepad and write a shopping list
  AI plan (Opening Notepad and typing your list):
    1. open_app(app="notepad")
    2. type_text(text="Shopping list")
    Run this plan? [y/N] haan/nahi: haan
  ✓ Opening Notepad
  ? type_text(text="Shopping list") — planned by the AI
    Go ahead? [y/N] haan/nahi: y
  ✓ Typed 13 characters
```

## Add your own phrases

Drop a YAML file in `~/.freedive/packs/`:

```yaml
name: my-phrases
intents:
  open_work:
    action: open_app
    args: {app: vs code}
    hinglish:
      - office ka kaam shuru karo
  open_any:
    action: open_app
    en:
      - fire up {app}
```

Good packs for everyone are welcome as pull requests. See [CONTRIBUTING.md](CONTRIBUTING.md).

## Status

**v0.1, early preview.** The rules engine, safety gate and AI fallback are covered by 90+ tests that run on Windows and Linux in CI. The Windows actions themselves (opening apps, volume, typing) still need testing on more real machines: if something doesn't work on yours, [open an issue](https://github.com/shen947/freedive/issues) with the output of `freedive doctor`.

Next up: spoken replies, clicking buttons by name (Windows UI Automation, still no screenshots), a step-by-step mode with undo, and a tray app with an installer.

## License

MIT. Freedive is an independent project and is not affiliated with, endorsed by or connected to OpenAI. "Skydive" and "ChatGPT" are used only to describe what Freedive is compared with.

Built by [Shubham Singh](https://github.com/shen947), with Claude as co-author.
