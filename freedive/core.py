"""The main loop: rules first, AI only on a miss, safety gate always."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable

from freedive import llm
from freedive.actions import Action, validate
from freedive.config import Config
from freedive.executor import ActionError, Executor, default_executor
from freedive.rules import Match, RuleBook
from freedive.safety import SafetyGate

ConfirmFn = Callable[[Action, str], bool]


@dataclass
class Step:
    action: Action
    status: str  # "done", "skipped", "blocked", "failed"
    message: str


@dataclass
class Outcome:
    utterance: str
    route: str  # "rule", "ai" or "none"
    match: Match | None = None
    steps: list[Step] = field(default_factory=list)
    say: str = ""

    @property
    def ok(self) -> bool:
        return bool(self.steps) and all(s.status == "done" for s in self.steps)


class Freedive:
    def __init__(self, cfg: Config | None = None, executor: Executor | None = None,
                 rules: RuleBook | None = None, dry_run: bool = False):
        self.cfg = cfg or Config()
        self.executor = executor or default_executor(dry_run)
        self.rules = rules or RuleBook.load([self.cfg.packs_dir])
        self.gate = SafetyGate(self.cfg.blackout, self.cfg.confirm_risky)

    def handle(self, utterance: str, confirm: ConfirmFn | None = None) -> Outcome:
        confirm = confirm or (lambda action, reason: False)
        match = self.rules.match(utterance)
        if match:
            out = Outcome(utterance, "rule", match)
            out.steps.append(self._run(match.action, utterance, confirm))
            return out

        if not self.cfg.ai_enabled:
            return Outcome(utterance, "none",
                           say="I don't know that one yet. Try 'freedive phrases', add it to a pack, or turn on the AI fallback.")
        try:
            plan = llm.ask(utterance, self.cfg)
        except llm.AIError as exc:
            return Outcome(utterance, "ai", say=str(exc))
        out = Outcome(utterance, "ai", say=plan.say)
        if plan.rejected:
            out.say = (out.say + " " if out.say else "") + f"(ignored {len(plan.rejected)} invalid step(s))"
        for action in plan.actions:
            step = self._run(action, utterance, confirm)
            out.steps.append(step)
            if step.status != "done":
                break  # don't continue a plan after a step was refused or failed
        return out

    def _run(self, action: Action, utterance: str, confirm: ConfirmFn) -> Step:
        problem = validate(action)
        if problem:
            return Step(action, "blocked", problem)
        verdict = self.gate.check(action, utterance, self.executor.active_window_title())
        if not verdict.allowed:
            return Step(action, "blocked", f"Blocked: {verdict.reason}")
        if verdict.needs_confirm and not confirm(action, verdict.reason):
            return Step(action, "skipped", "Okay, not doing that.")
        try:
            return Step(action, "done", self.executor.run(action))
        except ActionError as exc:
            return Step(action, "failed", str(exc))
        except Exception as exc:  # noqa: BLE001 - surface anything else as a message
            return Step(action, "failed", f"Something went wrong: {exc}")
