"""Screenshots of every state of the Freedive bar, for the README and CI.

    python scripts/bar_screens.py out_dir
"""
import sys
import threading
import time
from pathlib import Path

from freedive.actions import Action
from freedive.bar import Bar, State
from freedive.core import Outcome, Step


def main(out: str) -> None:
    out_dir = Path(out)
    out_dir.mkdir(parents=True, exist_ok=True)
    bar = Bar(typing=True)
    shots = []

    def grab(name: str) -> None:
        time.sleep(0.6)
        from PIL import ImageGrab  # noqa: PLC0415

        root = bar.view.root
        root.update()
        x, y, w, h = root.winfo_rootx(), root.winfo_rooty(), root.winfo_width(), root.winfo_height()
        pad = 40
        img = ImageGrab.grab(bbox=(x - pad, y - pad, x + w + pad, y + h + pad), all_screens=True)
        img.save(out_dir / f"bar-{name}.png")
        shots.append(name)

    def script() -> None:
        time.sleep(1.0)
        grab("input")
        bar.listening()
        grab("listening")
        bar.working("open notepad and type meeting notes")
        grab("working")
        o = Outcome("open notepad and type meeting notes", "rule")
        o.steps = [Step(Action("open_app", {"app": "notepad"}), "done", "Opening Notepad"),
                   Step(Action("type_text", {"text": "Meeting notes"}), "done", "Typed 13 characters")]
        bar.outcome(o)
        grab("done")
        answer = {}
        t = threading.Thread(target=lambda: answer.setdefault("v", bar.ask("Shut down the PC in 30 seconds")))
        t.start()
        grab("ask")
        bar.q.put((State("close"), None))
        print("saved", ", ".join(shots))

    threading.Thread(target=script, daemon=True).start()
    bar.run()


if __name__ == "__main__":
    main(sys.argv[1] if len(sys.argv) > 1 else "bar-shots")
