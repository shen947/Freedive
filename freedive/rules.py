"""Match an utterance to an action using phrase packs. No AI, no network."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from importlib import resources
from pathlib import Path

import yaml
from rapidfuzz import fuzz

from freedive.actions import CATALOG, Action
from freedive.normalize import normalize

_SLOT = re.compile(r"\{(\w+)\}")
FUZZY_THRESHOLD = 88


@dataclass
class Template:
    intent: str
    action: str
    raw: str  # as written in the pack
    norm: str  # normalized, slots kept as {name}
    slots: tuple[str, ...]
    regex: re.Pattern | None = None
    fixed: dict[str, str] = field(default_factory=dict)  # args set in the pack

    @property
    def literal_len(self) -> int:
        return len(_SLOT.sub("", self.norm).replace(" ", ""))


@dataclass
class Match:
    action: Action
    intent: str
    template: str
    score: float  # 100 = exact
    how: str  # "exact", "slots" or "fuzzy"


@dataclass
class RuleBook:
    templates: list[Template] = field(default_factory=list)
    packs: list[str] = field(default_factory=list)

    # -- loading ------------------------------------------------------------

    @classmethod
    def load(cls, extra_dirs: list[Path] | None = None) -> "RuleBook":
        book = cls()
        for entry in sorted(resources.files("freedive.packs").iterdir(), key=lambda p: p.name):
            if entry.name.endswith(".yaml"):
                book.add_pack(yaml.safe_load(entry.read_text(encoding="utf-8")), entry.name)
        for folder in extra_dirs or []:
            folder = Path(folder).expanduser()
            if folder.is_dir():
                for path in sorted(folder.glob("*.yaml")):
                    book.add_pack(yaml.safe_load(path.read_text(encoding="utf-8")), str(path))
        book._sort()
        return book

    def add_pack(self, data: dict, origin: str = "<pack>") -> None:
        if not isinstance(data, dict) or "intents" not in data:
            raise ValueError(f"{origin}: a pack needs an 'intents' section")
        seen = {(t.action, t.norm) for t in self.templates}
        for intent, body in data["intents"].items():
            action = body.get("action", intent)
            if action not in CATALOG:
                raise ValueError(f"{origin}: intent '{intent}' uses unknown action '{action}'")
            fixed = {str(k): str(v) for k, v in (body.get("args") or {}).items()}
            bad = [k for k in fixed if k not in CATALOG[action].args]
            if bad:
                raise ValueError(f"{origin}: intent '{intent}': '{action}' does not take {', '.join(bad)}")
            phrases: list[str] = []
            for key, value in body.items():
                if key not in ("action", "args") and isinstance(value, list):
                    phrases.extend(str(p) for p in value)
            for phrase in phrases:
                tpl = _compile(intent, action, phrase)
                if tpl:
                    tpl.fixed = fixed
                if tpl and (tpl.action, tpl.norm) not in seen:
                    self.templates.append(tpl)
                    seen.add((tpl.action, tpl.norm))
        self.packs.append(data.get("name", origin))

    def _sort(self) -> None:
        # Slot-free phrases first, then slot phrases with the most fixed words.
        self.templates.sort(key=lambda t: (bool(t.slots), -t.literal_len))

    # -- matching -----------------------------------------------------------

    def match(self, utterance: str) -> Match | None:
        text = normalize(utterance)
        if not text:
            return None

        for tpl in self.templates:
            if not tpl.slots and tpl.norm == text:
                return Match(Action(tpl.action, dict(tpl.fixed)), tpl.intent, tpl.raw, 100.0, "exact")

        for tpl in self.templates:
            if tpl.slots and tpl.regex is not None:
                m = tpl.regex.fullmatch(text)
                if m:
                    args = {k: v.strip() for k, v in m.groupdict().items()}
                    if "text" in args:
                        args["text"] = _recover_text(utterance, args["text"])
                    if all(args.values()):
                        return Match(Action(tpl.action, {**tpl.fixed, **args}), tpl.intent, tpl.raw, 100.0, "slots")

        best: tuple[float, Template] | None = None
        for tpl in self.templates:
            if tpl.slots:
                continue
            score = fuzz.ratio(tpl.norm, text)
            if score >= FUZZY_THRESHOLD and (best is None or score > best[0]):
                best = (score, tpl)
        if best:
            score, tpl = best
            return Match(Action(tpl.action, dict(tpl.fixed)), tpl.intent, tpl.raw, score, "fuzzy")
        return None

    def examples(self) -> dict[str, list[str]]:
        out: dict[str, list[str]] = {}
        for tpl in self.templates:
            out.setdefault(tpl.intent, []).append(tpl.raw)
        return out


def _compile(intent: str, action: str, phrase: str) -> Template | None:
    slots = tuple(_SLOT.findall(phrase))
    placeholder = {s: f"zzslot{i}zz" for i, s in enumerate(slots)}
    masked = _SLOT.sub(lambda m: f" {placeholder[m.group(1)]} ", phrase)
    norm = normalize(masked)
    for slot, ph in placeholder.items():
        norm = norm.replace(ph, "{" + slot + "}")
    if not norm:
        return None
    regex = None
    if slots:
        pattern = ""
        for part in re.split(r"(\{\w+\})", norm):
            if not part:
                continue
            sm = _SLOT.fullmatch(part)
            if sm:
                pattern += f"(?P<{sm.group(1)}>.+?)"
            else:
                pattern += re.escape(part)
        regex = re.compile(pattern)
    return Template(intent, action, phrase, norm, slots, regex)


_TEXT_PREFIX = re.compile(r"^\s*(?:please\s+)?(?:type|write|likho|likh do|likh)\s*[:\-]?\s+", re.I)
_TEXT_SUFFIX = re.compile(r"\s+(?:likho|likh do|type karo|type kar do)\s*[.!]?\s*$", re.I)


def _recover_text(raw: str, fallback: str) -> str:
    """Keep the original capitals and punctuation for text the user dictates."""
    stripped = _TEXT_PREFIX.sub("", raw, count=1)
    if stripped != raw:
        return stripped.strip()
    stripped = _TEXT_SUFFIX.sub("", raw, count=1)
    if stripped != raw:
        return stripped.strip()
    return fallback
