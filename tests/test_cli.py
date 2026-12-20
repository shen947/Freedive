import builtins
import json

import pytest

from freedive import cli, config, llm


@pytest.fixture
def answers(monkeypatch):
    """Feed lines to input(); EOF when they run out."""
    queue = []

    def fake_input(prompt=""):
        if not queue:
            raise EOFError
        return queue.pop(0)

    monkeypatch.setattr(builtins, "input", fake_input)
    return queue


def run(capsys, *argv):
    code = cli.main(list(argv))
    return code, capsys.readouterr().out


def test_one_command_dry_run(capsys):
    code, out = run(capsys, "--dry-run", "--explain", "open chrome")
    assert code == 0 and "open_app" in out and "rule: open_app" in out


def test_unknown_command_suggests(capsys):
    code, out = run(capsys, "--dry-run", "open chrom pls")
    assert "Opening" in out or "open_app" in out or "Did you mean" in out


def test_risky_command_declined_by_default(capsys, answers):
    answers.append("n")
    code, out = run(capsys, "--dry-run", "shut down")
    assert code == 1 and "not doing that" in out


def test_risky_command_accepted_in_hinglish(capsys, answers):
    answers.append("haan")
    code, out = run(capsys, "--dry-run", "pc band karo")
    assert code == 0 and "shutdown" in out


def test_eof_on_confirm_is_no(capsys, answers):
    code, out = run(capsys, "--dry-run", "shut down")
    assert code == 1


def test_repl(capsys, answers):
    answers.extend(["volume badhao", "help", "", "exit"])
    code, out = run(capsys, "--dry-run")
    assert code == 0 and "volume_up" in out and "open_app" in out


def test_phrases_and_init(capsys):
    code, out = run(capsys, "phrases")
    assert code == 0 and "open_app" in out
    code, out = run(capsys, "init")
    assert code == 0 and (config.HOME / "config.yaml").exists()


def test_bad_settings_are_reported(capsys):
    (config.HOME / "config.yaml").write_text("confirm_risky: maybe\n", encoding="utf-8")
    try:
        code, out = run(capsys, "--dry-run", "open chrome")
        assert code == 2 and "Settings problem" in out
    finally:
        (config.HOME / "config.yaml").unlink()


def test_history_command(capsys):
    run(capsys, "--dry-run", "volume badhao")
    code, out = run(capsys, "history")
    assert code == 0 and "volume_up" in out


def test_doctor(capsys):
    code, out = run(capsys, "doctor")
    assert "phrases from" in out


def test_key_usage_errors(capsys):
    code, out = run(capsys, "key", "set", "nothing")
    assert code == 2 and "Usage" in out
    code, out = run(capsys, "key", "set", "ollama")
    assert code == 0 and "doesn't need a key" in out


def test_ai_plan_prompt_shows_every_step(capsys, answers, monkeypatch):
    from freedive.actions import Action
    answers.append("n")
    plan = [Action("open_app", {"app": "notepad"}, source="ai"), Action("volume_up", source="ai")]
    assert cli.ask_plan(plan, "two things") is False
    out = capsys.readouterr().out
    assert "1. open_app" in out and "2. volume_up" in out


# --- AI requests, with the network faked -----------------------------------------

def test_openai_style_request(monkeypatch):
    sent = {}

    def fake_post(url, headers, body, timeout=30):
        sent.update(url=url, headers=headers, body=body)
        reply = {"actions": [{"name": "volume_up"}], "say": "Louder"}
        return {"choices": [{"message": {"content": json.dumps(reply)}}]}

    monkeypatch.setattr(llm, "_post", fake_post)
    monkeypatch.setenv("OPENAI_API_KEY", "sk-test")
    cfg = config.Config(ai_provider="openai")
    plan = llm.ask("make it louder", cfg)
    assert [a.name for a in plan.actions] == ["volume_up"]
    assert sent["url"].endswith("/chat/completions")
    assert sent["headers"]["authorization"] == "Bearer sk-test"
    user_msg = sent["body"]["messages"][1]["content"]
    assert user_msg == "<request>make it louder</request>"


def test_anthropic_style_request(monkeypatch):
    def fake_post(url, headers, body, timeout=30):
        assert url.endswith("/messages") and headers["x-api-key"] == "k"
        return {"content": [{"type": "text", "text": '{"actions": [], "say": "Nothing to do"}'}]}

    monkeypatch.setattr(llm, "_post", fake_post)
    monkeypatch.setenv("ANTHROPIC_API_KEY", "k")
    plan = llm.ask("hello", config.Config(ai_provider="anthropic"))
    assert plan.actions == [] and plan.say == "Nothing to do"


def test_ollama_needs_no_key(monkeypatch):
    monkeypatch.setattr(llm, "_post", lambda u, h, b, timeout=30: {"choices": [{"message": {"content": "{}"}}]})
    plan = llm.ask("hi", config.Config(ai_provider="ollama"))
    assert plan.actions == []


def test_missing_key_and_bad_reply(monkeypatch):
    monkeypatch.delenv("OPENAI_API_KEY", raising=False)
    monkeypatch.setattr(llm, "get_key", lambda p: "")
    with pytest.raises(llm.AIError, match="freedive key set openai"):
        llm.ask("hi", config.Config(ai_provider="openai"))
    monkeypatch.setattr(llm, "get_key", lambda p: "k")
    monkeypatch.setattr(llm, "_post", lambda u, h, b, timeout=30: {"weird": True})
    with pytest.raises(llm.AIError, match="Unexpected reply"):
        llm.ask("hi", config.Config(ai_provider="openai"))


def test_ai_disabled():
    with pytest.raises(llm.AIError, match="No AI provider"):
        llm.ask("hi", config.Config())


def test_bar_falls_back_to_terminal_without_a_screen(capsys, answers, monkeypatch):
    import freedive.bar
    monkeypatch.setattr(freedive.bar, "available", lambda: False)
    answers.extend(["volume badhao", "exit"])
    code, out = run(capsys, "--dry-run", "--bar")
    assert code == 0 and "Can't open the Freedive bar" in out and "volume_up" in out


def test_bar_mode_runs_commands_and_asks_in_the_bar(capsys, monkeypatch):
    import freedive.bar

    class Script:
        def __init__(self, bar):
            self.bar = bar

        def start(self, first):
            assert first.kind == "input"
            self.bar.on_command("volume badhao")
            # a risky command: the bar answers "no"
            import threading
            t = threading.Thread(target=self.bar.on_command, args=("shut down",))
            t.start()
            while True:
                state, reply = self.bar.q.get()
                if reply is not None:
                    box, done = reply
                    box["answer"] = "no"
                    done.set()
                    break
            t.join(5)
            self.bar.on_command("exit")
            assert self.bar.q.get()[0].kind in {"result", "close"}

    monkeypatch.setattr(freedive.bar, "available", lambda: True)
    monkeypatch.setattr(freedive.bar, "TkView", Script)
    code, out = run(capsys, "--dry-run", "--bar")
    assert code == 0 and "volume_up" in out and "not doing that" in out
