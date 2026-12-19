"""Write docs/data.js for the landing page's "try a command" box.

Everything comes from the real engine: the phrase pack, the action catalog,
the risky words, and the outcome of each example run through Freedive with the
dry-run executor. Re-run after changing phrases:  python scripts/site/build_data.py
"""

import json
import os
import sys
import tempfile
from pathlib import Path

os.environ.setdefault("FREEDIVE_HOME", tempfile.mkdtemp(prefix="freedive-site-"))
ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from freedive.actions import CATALOG  # noqa: E402
from freedive.config import Config  # noqa: E402
from freedive.core import Freedive  # noqa: E402
from freedive.executor import DryRunExecutor  # noqa: E402
from freedive.rules import RuleBook  # noqa: E402
from freedive.safety import RISKY_WORDS  # noqa: E402

EXAMPLES = [
    "open chrome",
    "chrome kholo",
    "क्रोम खोलो",
    "volume thoda kam karo",
    "open notepad and type meeting notes",
    "take a screenshot",
    "search the weather in Mumbai",
    "shut down",
    "pc band karo",
    "rename every photo by date",
]


def run_examples() -> list[dict]:
    asked: list[str] = []

    def confirm(action, reason):
        asked.append(action.name)
        return True

    app = Freedive(Config(history=False), executor=DryRunExecutor(), rules=RuleBook.load([]))
    rows = []
    for said in EXAMPLES:
        asked.clear()
        out = app.handle(said, confirm=confirm)
        steps = [{"action": s.action.human(), "asks": s.action.name in asked} for s in out.steps]
        rows.append({"said": said, "route": out.route, "steps": steps})
    return rows


def templates() -> list[dict]:
    book = RuleBook.load([])
    seen, out = set(), []
    for t in book.templates:
        if t.raw in seen or not t.raw.isascii():
            continue
        seen.add(t.raw)
        spec = CATALOG[t.action]
        out.append({"p": t.raw.lower(), "a": t.action, "d": spec.description, "r": spec.risky,
                    "f": t.fixed})
    return out


def render() -> str:
    data = {"examples": run_examples(), "templates": templates(), "risky": sorted(RISKY_WORDS)}
    return "window.FREEDIVE = " + json.dumps(data, ensure_ascii=False, separators=(",", ":")) + ";\n"


def main() -> None:
    target = ROOT / "docs" / "data.js"
    target.write_text(render(), encoding="utf-8")
    data = json.loads(target.read_text(encoding="utf-8")[len("window.FREEDIVE = "):-2])
    print(f"wrote {target} ({len(data['templates'])} phrases, {len(data['examples'])} examples)")


if __name__ == "__main__":
    main()
