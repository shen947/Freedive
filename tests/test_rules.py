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


def test_long_unknown_app_names_go_to_ai(book):
    assert book.match("open notepad and write a shopping list") is None
    assert book.match("open obs studio").action.args == {"app": "obs studio"}
    assert book.match("open visual studio code").action.args == {"app": "visual studio code"}


@pytest.mark.parametrize("said, actions", [
    ("chrome kholo aur volume badhao", ["open_app", "volume_up"]),
    ("notepad kholo aur usme shopping list likho", ["open_app", "type_text"]),
    ("open spotify and then next song", ["open_app", "media_next"]),
    ("screenshot lo phir lock karo", ["screenshot", "lock_screen"]),
])
def test_multi_step(book, said, actions):
    steps = book.match_steps(said)
    assert [m.action.name for m in steps] == actions


def test_no_split_when_a_part_is_unknown(book):
    assert book.match_steps("type rock and roll") is None
    assert book.match_steps("chrome kholo aur kuch bhi karo") is None
    assert book.match_steps("chrome kholo") is None


def test_plain_and_joins_known_steps(book):
    steps = book.match_steps("open notepad and type meeting notes")
    assert [m.action.name for m in steps] == ["open_app", "type_text"]
    assert steps[1].action.args == {"text": "meeting notes"}
    # but not when a part is unknown
    assert book.match_steps("type salt and pepper") is None
    assert book.match_steps("search cats and dogs") is None
