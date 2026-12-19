"""AI fallback with your own key. Used only when no rule matches.

What the model sees: your words and the list of allowed actions. Nothing else.
No screenshots, no window titles, no files. It answers with a JSON plan, and
every step goes through the same safety gate as a rule.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.request
from dataclasses import dataclass, field

from freedive.actions import CATALOG, Action, validate
from freedive.config import PROVIDERS, Config

MAX_STEPS = 5

SYSTEM_PROMPT = """You turn a spoken request into a short plan for a Windows PC.
The user may speak English, Hindi or Hinglish (Hindi in Roman letters).
Use ONLY these actions:
{catalog}

Reply with JSON only, no prose:
{{"actions": [{{"name": "<action>", "args": {{...}}}}], "say": "<one short sentence for the user>"}}
Rules:
- At most {max_steps} actions. Use the fewest that do the job.
- If the request is unclear, unsafe, or not possible with these actions, return "actions": [] and explain in "say".
- Never invent actions or arguments. Arguments are plain text.
- Do not press Enter or close apps unless the user clearly asked for it.
"""


class AIError(Exception):
    pass


@dataclass
class Plan:
    actions: list[Action] = field(default_factory=list)
    say: str = ""
    rejected: list[str] = field(default_factory=list)


def _catalog_text() -> str:
    lines = []
    for spec in CATALOG.values():
        args = ", ".join(spec.args) or "no args"
        lines.append(f"- {spec.name} ({args}): {spec.description}")
    return "\n".join(lines)


def build_messages(utterance: str) -> tuple[str, str]:
    system = SYSTEM_PROMPT.format(catalog=_catalog_text(), max_steps=MAX_STEPS)
    return system, utterance


def parse_plan(raw: str) -> Plan:
    """Parse the model's reply. Anything outside the catalog is dropped."""
    m = re.search(r"\{.*\}", raw, re.S)
    if not m:
        raise AIError("The AI didn't return a plan")
    try:
        data = json.loads(m.group(0))
    except json.JSONDecodeError as exc:
        raise AIError("The AI returned broken JSON") from exc
    plan = Plan(say=str(data.get("say", ""))[:300])
    for step in (data.get("actions") or [])[:MAX_STEPS]:
        if not isinstance(step, dict):
            continue
        args = step.get("args") or {}
        if not isinstance(args, dict):
            args = {}
        action = Action(str(step.get("name", "")), {str(k): str(v) for k, v in args.items()}, source="ai")
        problem = validate(action)
        if problem:
            plan.rejected.append(problem)
        else:
            plan.actions.append(action)
    return plan


def _post(url: str, headers: dict, body: dict, timeout: int = 30) -> dict:
    req = urllib.request.Request(url, data=json.dumps(body).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
            return json.loads(resp.read().decode())
    except urllib.error.HTTPError as exc:
        detail = exc.read().decode(errors="ignore")[:200]
        raise AIError(f"AI request failed ({exc.code}): {detail}") from exc
    except urllib.error.URLError as exc:
        raise AIError(f"Couldn't reach the AI provider: {exc.reason}") from exc


def ask(utterance: str, cfg: Config) -> Plan:
    if not cfg.ai_enabled:
        raise AIError("No AI provider set. Add one in ~/.freedive/config.yaml, or add a phrase to a pack")
    base_url, key_env, default_model = PROVIDERS[cfg.ai_provider]
    base_url = (cfg.ai_base_url or base_url).rstrip("/")
    model = cfg.ai_model or default_model
    key = os.environ.get(key_env, "") if key_env else ""
    if key_env and not key:
        raise AIError(f"Set your key first: setx {key_env} \"your-key\" (then open a new terminal)")

    system, user = build_messages(utterance)
    if cfg.ai_provider == "anthropic":
        data = _post(
            f"{base_url}/messages",
            {"x-api-key": key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
            {"model": model, "max_tokens": 400, "system": system,
             "messages": [{"role": "user", "content": user}]},
        )
        text = "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
    else:
        headers = {"content-type": "application/json"}
        if key:
            headers["authorization"] = f"Bearer {key}"
        data = _post(
            f"{base_url}/chat/completions",
            headers,
            {"model": model, "temperature": 0,
             "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}]},
        )
        try:
            text = data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise AIError("Unexpected reply from the AI provider") from exc
    return parse_plan(text)
