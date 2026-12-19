import pytest

from freedive.rules import RuleBook


@pytest.fixture(scope="module")
def book():
    return RuleBook.load()


@pytest.mark.parametrize(
    "said, action, args",
    [
        # English
        ("open chrome", "open_app", {"app": "chrome"}),
        ("Open my Downloads", "open_app", {"app": "downloads"}),
        ("open the downloads folder", "open_app", {"app": "downloads"}),
        ("turn up the volume", "volume_up", {}),
        ("play lo-fi beats on YouTube", "play_youtube", {"query": "lo fi beats"}),
        ("search for weather in Mumbai", "search_web", {"query": "weather in mumbai"}),
        ("take a screenshot", "screenshot", {}),
        ("lock my PC", "lock_screen", {}),
        ("what time is it?", "tell_time", {}),
        # Hinglish, various spellings
        ("chrome kholo", "open_app", {"app": "chrome"}),
        ("Chrome khol do please", "open_app", {"app": "chrome"}),
        ("chrome open karo", "open_app", {"app": "chrome"}),
        ("downloads folder kholo", "open_app", {"app": "downloads"}),
        ("volume thoda kam karo", "volume_down", {}),
        ("awaaz badhao yaar", "volume_up", {}),
        ("awaz badao", "volume_up", {}),
        ("chrom khol", "open_app", {"app": "chrome"}),
        ("awaaz band karo", "mute", {}),
        ("youtube pe arijit singh chalao", "play_youtube", {"query": "arijit singh"}),
        ("arijit singh youtube pe lagao", "play_youtube", {"query": "arijit singh"}),
        ("google pe best biryani near me search karo", "search_web", {"query": "best biryani near me"}),
        ("gaana roko", "media_play_pause", {}),
        ("agla gaana", "media_next", {}),
        ("screenshot lo", "screenshot", {}),
        ("laptop lock kar do", "lock_screen", {}),
        ("time kya hua hai", "tell_time", {}),
        ("pc band karo", "shutdown", {}),
        ("whatsapp band karo", "close_app", {"app": "whatsapp"}),
        ("window chhota karo", "minimize_window", {}),
        # Devanagari is turned into Roman letters first
        ("क्रोम खोलो", "open_app", {"app": "chrome"}),
        ("आवाज़ बढ़ाओ", "volume_up", {}),
        ("स्क्रीनशॉट लो", "screenshot", {}),
    ],
)
def test_matches(book, said, action, args):
    m = book.match(said)
    assert m is not None, f"no match for {said!r}"
    assert m.action.name == action
    assert m.action.args == args


def test_typed_text_keeps_case_and_punctuation(book):
    m = book.match("type Hello, how are you?")
    assert m.action.args == {"text": "Hello, how are you?"}
    m = book.match("Kal milte hain likho")
    assert m.action.args == {"text": "Kal milte hain"}


def test_fixed_phrase_beats_slot_phrase(book):
    # "pc band karo" must shut down, not try to close an app called "pc"
    assert book.match("pc band karo").action.name == "shutdown"
    # "music chalao" is play/pause, not a YouTube search for "music"
    assert book.match("music chalao").action.name == "media_play_pause"


def test_typos_use_fuzzy_match(book):
    m = book.match("volme badhao")
    assert m.action.name == "volume_up"
    assert m.how == "fuzzy"


def test_unknown_returns_none(book):
    assert book.match("order pizza on swiggy") is None
    assert book.match("") is None


def test_user_pack(tmp_path):
    (tmp_path / "mine.yaml").write_text(
        "name: mine\nintents:\n  office:\n    action: open_app\n    args: {app: vs code}\n"
        "    hinglish:\n      - office ka kaam shuru karo\n",
        encoding="utf-8",
    )
    book = RuleBook.load([tmp_path])
    assert "mine" in book.packs
    m = book.match("office ka kaam shuru karo")
    assert m.action.name == "open_app"
    assert m.action.args == {"app": "vs code"}


def test_pack_with_unknown_action_is_rejected():
    book = RuleBook()
    with pytest.raises(ValueError):
        book.add_pack({"intents": {"x": {"action": "format_disk", "en": ["format"]}}})
