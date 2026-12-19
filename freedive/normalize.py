"""Turn what someone said into a clean, predictable string the rules can match.

People write and speak Hinglish in many spellings ("kholo", "kolo", "khol do").
This module lowercases, strips punctuation, turns Devanagari into Roman letters,
maps spelling variants to one canonical form and drops polite filler words.
"""

from __future__ import annotations

import re
import unicodedata

# Words that carry no meaning for a command. Removed before matching.
FILLERS = {
    "please", "pls", "plz", "plzz", "kindly",
    "zara", "jara", "thoda", "thodi", "thora",
    "yaar", "yar", "bhai", "bro", "na", "ji", "abhi", "jaldi", "jaldi se",
    "hey", "hi", "ok", "okay",
    "freedive",
    "can you", "could you", "would you", "will you",
    "for me", "the",
}

# Multi-word variants first (longest first), then single words.
PHRASE_VARIANTS = {
    "khol do": "kholo",
    "kholo do": "kholo",
    "kholo dena": "kholo",
    "khol dena": "kholo",
    "open karo": "kholo",
    "open kar do": "kholo",
    "open kardo": "kholo",
    "chalu karo": "kholo",
    "chalu kar do": "kholo",
    "start karo": "kholo",
    "band kar do": "band karo",
    "band kardo": "band karo",
    "close karo": "band karo",
    "close kar do": "band karo",
    "chala do": "chalao",
    "laga do": "chalao",
    "play karo": "chalao",
    "play kar do": "chalao",
    "badha do": "badhao",
    "increase karo": "badhao",
    "badha": "badhao",
    "kam kar do": "kam karo",
    "kam kardo": "kam karo",
    "decrease karo": "kam karo",
    "search kar do": "search karo",
    "search kardo": "search karo",
    "likh do": "likho",
    "type karo": "likho",
    "type kar do": "likho",
    "bhej do": "bhejo",
    "send karo": "bhejo",
    "send kar do": "bhejo",
    "lock kar do": "lock karo",
    "lock kardo": "lock karo",
    "le lo": "lo",
    "le do": "lo",
    "rok do": "roko",
    "kya hua hai": "kya hai",
    "kitne baje hain": "time kya hai",
    "kitna baja hai": "time kya hai",
}

WORD_VARIANTS = {
    "kolo": "kholo", "kholdo": "kholo", "khlo": "kholo", "khol": "kholo",
    "kro": "karo", "kr": "kar", "krdo": "kar do", "kardo": "kar do",
    "bnd": "band", "bandh": "band",
    "chalado": "chalao", "lagao": "chalao", "chlao": "chalao", "bajao": "chalao",
    "badao": "badhao", "barhao": "badhao", "badhaao": "badhao", "badhado": "badhao",
    "ghatao": "kam karo", "ghata": "kam karo",
    "awaz": "awaaz", "aawaz": "awaaz", "aawaaz": "awaaz", "avaaz": "awaaz", "awaj": "awaaz",
    "dhundo": "search karo", "dhoondo": "search karo", "dhundho": "search karo", "khojo": "search karo",
    "par": "pe", "pr": "pe",
    "likhdo": "likho", "likh": "likho",
    "bhejdo": "bhejo",
    "gana": "gaana", "gaane": "gaana", "song": "gaana",
    "agla": "next", "agle": "next", "agli": "next",
    "pichla": "previous", "pichle": "previous",
    "ruko": "roko", "rokdo": "roko",
    "screenshoot": "screenshot", "ss": "screenshot",
    "utube": "youtube", "yt": "youtube",
    "chrom": "chrome", "crome": "chrome",
    # Spellings that come out of Devanagari transliteration
    "krom": "chrome", "yootyoob": "youtube", "yutyub": "youtube", "volyoom": "volume",
    "skreenshot": "screenshot", "aavaaz": "awaaz", "chalaao": "chalao", "gaanaa": "gaana",
    "daaunlod": "downloads", "daaunlods": "downloads", "lok": "lock", "gugal": "google",
    "kailkuletar": "calculator", "noteped": "notepad", "setings": "settings", "vhaatsaep": "whatsapp",
}

_ZERO_WIDTH = re.compile(r"[\u200b-\u200f\u2060-\u2064\ufeff\u00ad]")
_PUNCT = re.compile(r"[^\w\s.]", re.UNICODE)
_SPACES = re.compile(r"\s+")

# --- Devanagari to Roman -----------------------------------------------------
# A small, dependency-free transliterator. Good enough for spoken commands
# ("क्रोम खोलो" -> "krom kholo"). If the optional `indic-transliteration`
# package is installed, it is not used here on purpose: we want simple,
# chat-style spellings, not scholarly ones.

_CONSONANTS = {
    "क": "k", "ख": "kh", "ग": "g", "घ": "gh", "ङ": "n",
    "च": "ch", "छ": "chh", "ज": "j", "झ": "jh", "ञ": "n",
    "ट": "t", "ठ": "th", "ड": "d", "ढ": "dh", "ण": "n",
    "त": "t", "थ": "th", "द": "d", "ध": "dh", "न": "n",
    "प": "p", "फ": "ph", "ब": "b", "भ": "bh", "म": "m",
    "य": "y", "र": "r", "ल": "l", "व": "v", "श": "sh",
    "ष": "sh", "स": "s", "ह": "h", "क़": "q", "ख़": "kh",
    "ग़": "g", "ज़": "z", "ड़": "d", "ढ़": "dh", "फ़": "f",
}
_VOWELS = {
    "अ": "a", "आ": "aa", "इ": "i", "ई": "ee", "उ": "u", "ऊ": "oo",
    "ए": "e", "ऐ": "ai", "ओ": "o", "औ": "au", "ऋ": "ri", "ऑ": "o",
}
_MATRAS = {
    "ा": "aa", "ि": "i", "ी": "ee", "ु": "u", "ू": "oo", "े": "e",
    "ै": "ai", "ो": "o", "ौ": "au", "ृ": "ri", "ॉ": "o", "ॅ": "e",
}
_VIRAMA = "्"
_NUKTA = "़"
_MARKS = {"ं": "n", "ँ": "n", "ः": "h"}


def has_devanagari(text: str) -> bool:
    return any("\u0900" <= ch <= "\u097f" for ch in text)


def devanagari_to_roman(text: str) -> str:
    """Transliterate Devanagari to everyday Roman Hinglish spelling.

    Handles the Hindi "schwa deletion" that makes क्रोम "krom" and
    स्क्रीनशॉट "skreenshot": the built-in "a" after a consonant is dropped at
    the end of a word, and between two syllables that both have a vowel.
    """
    text = unicodedata.normalize("NFC", text)
    # Tokens: [kind, roman_consonant, vowel, inherent]
    #   kind "C" = consonant syllable, "V" = vowel, "X" = anything else
    tokens: list[list] = []
    i, n = 0, len(text)
    while i < n:
        ch = text[i]
        if i + 1 < n and text[i + 1] == _NUKTA and (ch + _NUKTA) in _CONSONANTS:
            ch = ch + _NUKTA
            i += 1
        nxt = text[i + 1] if i + 1 < n else ""
        if ch in _CONSONANTS:
            if nxt == _VIRAMA:
                tokens.append(["C", _CONSONANTS[ch], "", False])
                i += 2
            elif nxt in _MATRAS:
                tokens.append(["C", _CONSONANTS[ch], _MATRAS[nxt], False])
                i += 2
            else:
                tokens.append(["C", _CONSONANTS[ch], "a", True])
                i += 1
            continue
        if ch in _VOWELS:
            tokens.append(["V", "", _VOWELS[ch], False])
        elif ch in _MARKS:
            tokens.append(["X", _MARKS[ch], "", False])
        elif ch == "।":
            tokens.append(["X", ".", "", False])
        else:
            tokens.append(["X", ch, "", False])
        i += 1

    def is_letter(t):
        return t[0] in ("C", "V")

    def has_vowel(t):
        return t[0] == "V" or (t[0] == "C" and t[2] != "")

    for idx, tok in enumerate(tokens):
        if not (tok[0] == "C" and tok[3]):
            continue
        nxt = tokens[idx + 1] if idx + 1 < len(tokens) else None
        prev = tokens[idx - 1] if idx > 0 else None
        word_end = nxt is None or not is_letter(nxt)
        if word_end:
            tok[2] = ""
        elif prev is not None and is_letter(prev) and has_vowel(prev) and nxt[0] == "C" and nxt[2] not in ("", "a"):
            tok[2] = ""
    return "".join(t[1] + t[2] for t in tokens)


def normalize(text: str) -> str:
    """Return a lowercase, canonical form of an utterance."""
    # NFKC folds look-alikes such as fullwidth "ｓｅｎｄ" into plain "send";
    # zero-width characters are dropped so "se\u200bnd" can't hide a word.
    text = unicodedata.normalize("NFKC", text)
    text = _ZERO_WIDTH.sub("", text)
    if has_devanagari(text):
        text = devanagari_to_roman(text)
    text = text.lower().strip()
    text = text.replace("’", "'").replace("'", "")
    text = _PUNCT.sub(" ", text)
    # Keep dots inside words like "github.com"; drop the rest.
    text = re.sub(r"(?<!\w)\.|\.(?!\w)", " ", text)
    text = _SPACES.sub(" ", text).strip()

    words = [WORD_VARIANTS.get(w, w) for w in text.split(" ")]
    text = " ".join(words)

    for variant in sorted(PHRASE_VARIANTS, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(variant)}\b", PHRASE_VARIANTS[variant], text)

    for filler in sorted(FILLERS, key=len, reverse=True):
        text = re.sub(rf"\b{re.escape(filler)}\b", " ", text)

    return _SPACES.sub(" ", text).strip()
