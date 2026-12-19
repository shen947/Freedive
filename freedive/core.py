"""The main loop: rules first, AI only on a miss, safety gate always."""

from __future__ import annotations

import time
from collections import deque
from collections.abc import Callable
from dataclasses import dataclass, field

from freedive import history, llm
from freedive.actions import Action, validate
from freedive.config import Config
from freedive.executor import ActionError, Executor, default_executor
from freedive.rules import Match, RuleBook, suggest
from freedive.safety import SafetyGate, private_reason

ConfirmFn = Callable[[Action, str], bool]
PlanConfirmFn = Callable[[list[Action], str], bool]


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
    suggestions: list[str] = field(default_factory=list)
    planned: list[Action] = field(default_factory=list)  # the AI's whole plan, run or not

    @property
    def ok(self) -> bool:
        return bool(self.steps) and all(s.status == "done" for s in self.steps)


class RateLimiter:
    def __init__(self, per_minute: int):
        self.per_minute = per_minute
        self.calls: deque[float] = deque()

    def allow(self, now: float | None = None) -> bool:
        now = time.monotonic() if now is None else now
        while self.calls and now - self.calls[0] > 60:
            self.calls.popleft()
        if len(self.calls) >= self.per_minute:
            return False
        self.calls.append(now)
        return True


def _deny(*_args) -> bool:
    return False


class Freedive:
    def __init__(self, cfg: Config | None = None, executor: Executor | None = None,
                 rules: RuleBook | None = None, dry_run: bool = False):
        self.cfg = cfg or Config()
        self.executor = executor or default_executor(dry_run)
        self.rules = rules or RuleBook.load([self.cfg.packs_dir])
        self.gate = SafetyGate(self.cfg.blackout, self.cfg.confirm_risky)
        self.limiter = RateLimiter(self.cfg.ai_max_calls_per_minute)

    def handle(self, utterance: str, confirm: ConfirmFn | None = None,
               confirm_plan: PlanConfirmFn | None = None) -> Outcome:
        out = self._handle(utterance, confirm or _deny, confirm_plan or _deny)
        if self.cfg.history and (out.steps or out.route != "none"):
            history.record(self.cfg.history_path, out)
        return out

    def _handle(self, utterance: str, confirm: ConfirmFn, confirm_plan: PlanConfirmFn) -> Outcome:
        utterance = utterance.strip()[:500]
        steps = self.rules.match_steps(utterance)
        if steps:
            out = Outcome(utterance, "rule", steps[0])
            for m in steps:
                if self._stopped(out, m.action):
                    break
                step = self._run(m.action, utterance, confirm)
                out.steps.append(step)
                if step.status != "done":
                    break
            return out
        match = self.rules.match(utterance)
        if match:
            out = Outcome(utterance, "rule", match)
            out.steps.append(self._run(match.action, utterance, confirm))
            return out

        if not self.cfg.ai_enabled:
            return Outcome(utterance, "none", say="Freedive doesn't know that command yet.",
                           suggestions=suggest(self.rules.templates, utterance))

        if self.cfg.ai_block_private:
            reason = private_reason(utterance)
            if reason:
                return Outcome(utterance, "none",
                               say=f"Not sending that to the AI: {reason}. Add a phrase for it instead.")
        if not self.limiter.allow():
            return Outcome(utterance, "ai", say="Too many AI requests this minute. Wait a moment and try again.")

        try:
            plan = llm.ask(utterance, self.cfg)
        except llm.AIError as exc:
            return Outcome(utterance, "ai", say=str(exc))
        out = Outcome(utterance, "ai", say=plan.say, planned=list(plan.actions))
        if plan.rejected:
            out.say = (out.say + " " if out.say else "") + f"(ignored {len(plan.rejected)} invalid step(s))"
        if not plan.actions:
            return out
        if self.cfg.ai_confirm_plans and not confirm_plan(plan.actions, plan.say):
            out.steps.append(Step(plan.actions[0], "skipped", "Okay, not running the AI's plan."))
            return out
        for action in plan.actions:
            if self._stopped(out, action):
                break
            step = self._run(action, utterance, confirm)
            out.steps.append(step)
            if step.status != "done":
                break  # don't continue a plan after a step was refused or failed
        return out

    def _stopped(self, out: Outcome, action: Action) -> bool:
        if out.steps and self.executor.stop_requested():
            out.steps.append(Step(action, "skipped", "Stopped: you pressed Esc."))
            return True
        return False

    def _run(self, action: Action, utterance: str, confirm: ConfirmFn) -> Step:
        problem = validate(action)
        if problem:
            return Step(action, "blocked", problem)
        try:
            window = self.executor.active_window_title()
        except Exception:  # noqa: BLE001 - if we can't tell, assume the worst below
            window = None
        try:
            label = self.executor.resolve_target(action)
        except Exception:  # noqa: BLE001 - the action itself will report the problem
            label = None
        verdict = self.gate.check(action, utterance, window, label)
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
