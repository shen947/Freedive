import json

import pytest

from freedive import llm
from freedive.actions import Action, validate
from freedive.config import Config
from freedive.core import Freedive
from freedive.executor import DryRunExecutor
from freedive.normalize import devanagari_to_roman, normalize
from freedive.safety import SafetyGate


# --- normalize -----------------------------------------------------------------

@pytest.mark.parametrize(
    "raw, expected",
    [
        ("Chrome Khol Do!!", "chrome kholo"),
        ("please volume thoda kam kardo yaar", "volume kam karo"),
        ("YouTube par gaana lagao", "youtube pe gaana chalao"),
        ("open github.com", "open github.com"),
    ],
)
def test_normalize(raw, expected):
    assert normalize(raw) == expected


@pytest.mark.parametrize(
    "deva, roman",
    [("क्रोम", "krom"), ("खोलो", "kholo"), ("कमल", "kamal"), ("स्क्रीनशॉट", "skreenshot"), ("नमस्ते", "namaste")],
)
def test_devanagari(deva, roman):
    assert devanagari_to_roman(deva) == roman


# --- safety gate ---------------------------------------------------------------

def test_risky_actions_need_confirmation():
    gate = SafetyGate()
    assert gate.check(Action("press_enter")).needs_confirm
    assert gate.check(Action("shutdown")).needs_confirm
    assert not gate.check(Action("volume_up")).needs_confirm


def test_risky_words_in_text_need_confirmation():
    gate = SafetyGate()
    v = gate.check(Action("type_text", {"text": "please transfer 5000 to Rahul"}))
    assert v.needs_confirm and "transfer" in v.reason
    v = gate.check(Action("search_web", {"query": "x"}), utterance="paise bhejo rahul ko")
    assert v.needs_confirm


def test_blackout_blocks_apps_and_typing():
    gate = SafetyGate(["netbanking", "1password"])
    assert not gate.check(Action("open_app", {"app": "netbanking"})).allowed
    assert not gate.check(Action("type_text", {"text": "hi"}), active_window="1Password - Vault").allowed
    assert gate.check(Action("type_text", {"text": "hi"}), active_window="Notepad").allowed


@pytest.mark.parametrize(
    "name",
    ["notepad & del C:\\", "powershell", "cmd /c calc", "evil.ps1", "..\\..\\windows", "a|b", "rundll32.exe x"],
)
def test_unsafe_app_names_are_blocked(name):
    v = SafetyGate().check(Action("open_app", {"app": name}, source="ai"))
    assert not v.allowed


def test_unknown_but_plain_app_asks_first():
    v = SafetyGate().check(Action("open_app", {"app": "obs studio"}))
    assert v.allowed and v.needs_confirm
    assert not SafetyGate().check(Action("open_app", {"app": "chrome"})).needs_confirm


def test_config_ignores_unknown_keys(tmp_path):
    p = tmp_path / "config.yaml"
    p.write_text("ai_enabled: true\nconfirm_risky: false\nsomething: 1\n", encoding="utf-8")
    cfg = Config.load(p)
    assert cfg.confirm_risky is False and not cfg.ai_enabled


def test_confirmations_can_be_turned_off():
    assert not SafetyGate(confirm_risky=False).check(Action("shutdown")).needs_confirm


def test_validate_rejects_unknown_and_bad_args():
    assert validate(Action("format_disk")) is not None
    assert validate(Action("open_app")) is not None
    assert validate(Action("open_app", {"app": "chrome", "flags": "/x"})) is not None
    assert validate(Action("open_app", {"app": "chrome"})) is None


# --- AI plan parsing -------------------------------------------------------------

def test_parse_plan_drops_invalid_steps():
    raw = "Sure!\n" + json.dumps({
        "actions": [
            {"name": "open_app", "args": {"app": "notepad"}},
            {"name": "rm_rf", "args": {}},
            {"name": "type_text", "args": {"text": "hello"}},
        ],
        "say": "Opening Notepad and typing hello",
    })
    plan = llm.parse_plan(raw)
    assert [a.name for a in plan.actions] == ["open_app", "type_text"]
    assert all(a.source == "ai" for a in plan.actions)
    assert len(plan.rejected) == 1


def test_parse_plan_caps_steps():
    raw = json.dumps({"actions": [{"name": "volume_up"}] * 20})
    assert len(llm.parse_plan(raw).actions) == llm.MAX_STEPS


def test_parse_plan_needs_json():
    with pytest.raises(llm.AIError):
        llm.parse_plan("I can't do that")


# --- end to end in dry-run -------------------------------------------------------

@pytest.fixture
def app(tmp_path):
    return Freedive(Config(packs_dir=tmp_path), executor=DryRunExecutor())


def test_rule_route(app):
    out = app.handle("chrome kholo")
    assert out.route == "rule" and out.ok
    assert "open_app" in out.steps[0].message


def test_confirm_declined(app):
    out = app.handle("pc band karo", confirm=lambda a, r: False)
    assert out.steps[0].status == "skipped"


def test_confirm_accepted(app):
    out = app.handle("pc band karo", confirm=lambda a, r: True)
    assert out.steps[0].status == "done"


def test_no_ai_configured(app):
    out = app.handle("order pizza on swiggy")
    assert out.route == "none" and not out.steps


def test_ai_route_goes_through_gate(app, monkeypatch):
    app.cfg.ai_provider = "openai"
    plan = llm.Plan(actions=[Action("open_app", {"app": "netbanking"}, source="ai"),
                             Action("volume_up", source="ai")], say="ok")
    monkeypatch.setattr(llm, "ask", lambda u, c: plan)
    out = app.handle("do my banking")
    assert out.route == "ai"
    assert out.steps[0].status == "blocked"
    assert len(out.steps) == 1  # stops after a blocked step
