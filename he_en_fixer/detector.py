"""Decide whether typed text was produced on the wrong keyboard layout."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache
from math import inf

from .layouts import GERESH, GERSHAYIM, LATIN_LETTERS, KeyboardLayout, get_layout
from .mapping import DEFAULT_LANGUAGE

try:
    from wordfreq import zipf_frequency
except ImportError:  # pragma: no cover
    def zipf_frequency(word: str, lang: str, wordlist: str = "best") -> float:
        return 0.0


_WORD_CHARS = (
    r"A-Za-z\u0590-\u05FF\u0600-\u06FF\u0400-\u04FF';" + GERESH + GERSHAYIM
)
_WORD_RE = re.compile(r"[" + _WORD_CHARS + r"]+")


def _letter_punctuation(layout: KeyboardLayout) -> str:
    """English punctuation keys that type a letter on this layout ("," is ת in Hebrew)."""
    return _letter_punctuation_for(layout.code)


@lru_cache(maxsize=None)
def _letter_punctuation_for(code: str) -> str:
    # ' and ; are already word characters, so only the remaining keys are added.
    return "".join(
        key
        for key, value in get_layout(code).en_to_other.items()
        if not key.isalnum() and value.isalpha() and not _WORD_RE.fullmatch(key)
    )


def _word_re(layout: KeyboardLayout) -> re.Pattern[str]:
    """Words may contain punctuation keys that are letters on the other layout."""
    return _word_re_for(layout.code)


@lru_cache(maxsize=None)
def _word_re_for(code: str) -> re.Pattern[str]:
    punct = _letter_punctuation_for(code)
    return re.compile(r"[" + _WORD_CHARS + re.escape(punct) + r"]+")


# English words that need the Hebrew-layout "," (the ' key) or "/" (the q key).
_ENGLISH_WORD_RE = re.compile(r"[a-z]+(?:'[a-z]+)?", re.IGNORECASE)


def _hides_english_letters(token: str, layout: KeyboardLayout) -> bool:
    """True for don't typed as גםמ,א or quick typed as /וןבל."""
    mapped = layout.other_to_en_text(token)
    return bool(
        layout.script_counts(token)[0]
        and _ENGLISH_WORD_RE.fullmatch(mapped)
        and _looks_like_word(_zipf(mapped, "en"), mapped)
    )


def _word_spans(text: str, layout: KeyboardLayout) -> list[tuple[int, int]]:
    """Word positions in text.

    Text typed on the English layout can hide letters behind punctuation keys.
    In text already in the other script a comma is a real comma, so those tokens
    are split the plain way unless the whole token is an English word.
    """
    spans: list[tuple[int, int]] = []
    punct = _letter_punctuation(layout)
    for chunk in re.finditer(r"\S+", text):
        if _hides_english_letters(chunk.group(0), layout):
            spans.append(chunk.span())
            continue
        for match in _word_re(layout).finditer(text, *chunk.span()):
            token = match.group(0)
            if not any(ch in punct for ch in token) or all(
                ch in LATIN_LETTERS or ch in punct or ch in "';" for ch in token
            ):
                spans.append(match.span())
                continue
            spans.extend(
                (match.start() + sub.start(), match.start() + sub.end())
                for sub in _WORD_RE.finditer(token)
            )
    return spans


def _splits(token: str, layout: KeyboardLayout) -> list[tuple[str, str, str]]:
    """Ways to read a token as (prefix, word, suffix).

    A comma or period at the edge of a word may be a letter typed on the wrong
    layout (krtu, = לראות) or real punctuation (akuo, = שלום,). The whole
    token comes first, so a letter reading wins when it makes a real word.
    """
    punct = _letter_punctuation(layout)
    core = token.strip(punct)
    if not core:
        return [("", token, "")]
    start = token.index(core)
    prefix, suffix = token[:start], token[start + len(core) :]
    options = [("", token, "")]
    if suffix:
        options.append(("", token[: start + len(core)], suffix))
    if prefix:
        options.append((prefix, token[start:], ""))
    if prefix and suffix:
        options.append((prefix, core, suffix))
    return options


# zipf >= this is a reasonably common word in wordfreq.
REAL_WORD_ZIPF = 3.2
# Short tokens need a higher bar: wordfreq ranks fragments like שמ (~3.7)
# above the general cutoff even though שם (final ם) is the real word.
SHORT_WORD_ZIPF = 5.0
SHORT_WORD_MAX_LEN = 2
# Typed text at or above this is known to the dictionary (src, sdk, js), so the
# other reading must be far more common before it wins without any context.
KNOWN_WORD_ZIPF = 2.0
KNOWN_WORD_MIN_GAP = 2.5

# Word lists spell ג'ינס with an ASCII apostrophe, not the Hebrew geresh.
_QUOTE_NORMALISATION = str.maketrans({GERESH: "'", GERSHAYIM: '"'})


@dataclass(frozen=True)
class Suggestion:
    original: str
    replacement: str
    direction: str
    original_score: float
    replacement_score: float


def _zipf(word: str, lang: str) -> float:
    cleaned = word.strip().lower().translate(_QUOTE_NORMALISATION)
    if not cleaned:
        return 0.0
    if cleaned[0] in "'\"":
        return 0.0
    return float(zipf_frequency(cleaned, lang))


def _letters_only(text: str, layout: KeyboardLayout) -> str:
    extra = ("'", GERESH, GERSHAYIM) if layout.code == "he" else ("'",)
    return "".join(
        ch
        for ch in text
        if ch in layout.letter_chars or ch in LATIN_LETTERS or ch in extra
    )


def _alpha_only(text: str) -> str:
    return "".join(ch for ch in text if ch.isalpha())


def _looks_like_word(score: float, text: str = "") -> bool:
    """Single letters never count as real words (wordfreq ranks ק alone very high).

    Two-letter tokens need a higher zipf so fragments (שמ) do not block remaps
    the way true short words (אם, שם, to, an) do.
    """
    alpha_len = len(_alpha_only(text)) if text else 0
    if text and alpha_len < 2:
        return False
    threshold = SHORT_WORD_ZIPF if alpha_len <= SHORT_WORD_MAX_LEN else REAL_WORD_ZIPF
    return score >= threshold


def toggle_layout(text: str, *, language: str = DEFAULT_LANGUAGE) -> str:
    """Unconditionally remap a token to the other layout."""
    layout = get_layout(language)
    script = layout.dominant_script(text)
    if script == layout.code:
        return layout.other_to_en_text(text)
    if script == "en":
        return layout.en_to_other_text(text)
    converted = layout.other_to_en_text(text)
    if converted != text:
        return converted
    return layout.en_to_other_text(text)


# Letters that take a geresh in Hebrew (ג'ינס, צ'יפס). After any other letter the
# apostrophe is just the "w" key, not part of a word.
_GERESH_LETTERS = "גזצץתדטחע"


def _mapped_core(mapped: str, layout: KeyboardLayout, to_en: bool) -> str:
    """The word inside a converted token, or "" when it cannot be a word.

    "נשאתי" converts to "bat,h". Dropping the comma would score it as "bath".
    """
    if to_en:
        core = mapped.rstrip(",.;")
        return core if _ENGLISH_WORD_RE.fullmatch(core) else ""
    core = mapped.rstrip(",")
    for index, ch in enumerate(core):
        if ch.lower() in layout.letter_chars:
            continue
        if ch == "'" and index > 0 and core[index - 1] in _GERESH_LETTERS:
            continue
        return ""
    return core


def _typed_score(text: str, layout: KeyboardLayout, to_en: bool) -> float:
    if to_en:
        return _zipf(_letters_only(text, layout), layout.wordfreq_lang)
    core = text.strip("'" + _letter_punctuation(layout))
    # A lone letter is not a word, and "t,v" is not the English word "tv": the
    # comma was typed as a letter.
    if core != text and len(core) == 1:
        return 0.0
    if any(ch in _letter_punctuation(layout) for ch in core):
        return 0.0
    return _zipf(_letters_only(core, layout), "en")


def _reading(text: str, layout: KeyboardLayout) -> Suggestion | None:
    """The same keys on the other layout, with a score for each side."""
    other_count, en_count = layout.script_counts(text)
    if other_count == 0 and en_count == 0:
        return None
    # The English layout cannot type a Hebrew letter, so in a mixed token like
    # "הPR" the Latin part was typed on purpose.
    to_en = other_count > 0
    if to_en and en_count > other_count:
        return None
    mapped = layout.other_to_en_text(text) if to_en else layout.en_to_other_text(text)
    if mapped == text:
        return None
    core = _mapped_core(mapped, layout, to_en)
    return Suggestion(
        text,
        mapped,
        layout.direction_to_en() if to_en else layout.direction_to_other(),
        _typed_score(text, layout, to_en),
        _zipf(core, "en" if to_en else layout.wordfreq_lang),
    )


def _is_word(reading: Suggestion) -> bool:
    return _looks_like_word(reading.replacement_score, reading.replacement)


def _is_typed_word(reading: Suggestion) -> bool:
    return _looks_like_word(reading.original_score, reading.original)


def _is_confident(reading: Suggestion) -> bool:
    if not _is_word(reading) or _is_typed_word(reading):
        return False
    if len(_alpha_only(reading.original)) < 2 and reading.original[0] != "'":
        return False  # "t," may be a list item, so only its neighbours can tell.
    if reading.original_score < KNOWN_WORD_ZIPF:
        return True
    return reading.replacement_score - reading.original_score >= KNOWN_WORD_MIN_GAP


def suggest_auto(
    text: str,
    *,
    language: str = DEFAULT_LANGUAGE,
    other_to_en_enabled: bool = True,
    en_to_other_enabled: bool = True,
    he_to_en_enabled: bool | None = None,
    en_to_he_enabled: bool | None = None,
) -> Suggestion | None:
    """Return a correction only when the typed token looks like layout-gibberish."""
    if he_to_en_enabled is not None:
        other_to_en_enabled = he_to_en_enabled
    if en_to_he_enabled is not None:
        en_to_other_enabled = en_to_he_enabled
    layout = get_layout(language)
    reading = _reading(text, layout)
    if reading is None or not _is_confident(reading):
        return None
    to_en = reading.direction == layout.direction_to_en()
    return reading if (other_to_en_enabled if to_en else en_to_other_enabled) else None


def _phrase_direction(directions: list[str]) -> str | None:
    if not directions:
        return None
    ranked = Counter(directions).most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None
    return ranked[0][0]


# Costs for picking the language each word was meant to be in. The cheapest path
# over the whole text wins, so words are never judged alone.
#
# Changing language in the middle of one layout is what a wrong-layout mistake
# looks like, and it is rare: it takes real evidence. Changing language together
# with the layout is normal bilingual typing and costs nothing.
SWITCH_COST = 3.0
# Changing layout without changing language, so "אני עובד עם sdk עם" stays as typed.
LAYOUT_ONLY_COST = 0.3
# Converting a word that gives no evidence: names, slang, or a real word in both
# languages. Small, so it follows the rest of the sentence.
UNCLEAR_COST = 0.35
# Leaving a word that is unknown as typed but known when converted (vctd = הבאג).
# Alone it changes nothing; it only decides where the wrong part of a text begins.
WEAK_EVIDENCE = 0.1
# Converting from the very first word, so weak evidence alone does not do it.
START_COST = 1.0
# Below SWITCH_COST, so it never splits a sentence on its own.
ACCIDENTAL_WORD_COST = 2.7


def _evidence(text: str) -> float:
    """How much one clear word weighs, by length.

    Two SWITCH_COSTs isolate a word in the middle of a sentence and one isolates
    it at the edge, so long words can stand alone and short ones cannot.
    """
    letters = len(_alpha_only(text))
    if letters <= 2:
        return 3.3
    return 4.5 if letters == 3 else 7.0


def _costs(reading: Suggestion) -> tuple[float, float]:
    """(cost of leaving the word as typed, cost of converting it)."""
    if _is_confident(reading):
        return _evidence(reading.replacement), 0.0
    letters = len(_alpha_only(reading.original))
    if _is_typed_word(reading) and not _is_word(reading) and letters >= 2:
        # Gibberish is sometimes a real word by accident (דגל = sdk).
        if reading.original_score < SHORT_WORD_ZIPF and (
            reading.replacement_score >= KNOWN_WORD_ZIPF
        ):
            return 0.0, ACCIDENTAL_WORD_COST
        return 0.0, _evidence(reading.original)
    if (
        reading.original_score < KNOWN_WORD_ZIPF <= reading.replacement_score
        and len(_alpha_only(reading.replacement)) >= 2
    ):
        return WEAK_EVIDENCE, 0.0
    return 0.0, UNCLEAR_COST


def _best_split(token: str, layout: KeyboardLayout) -> tuple[str, Suggestion, str] | None:
    options = [
        (prefix, reading, suffix)
        for prefix, word, suffix in _splits(token, layout)
        if (reading := _reading(word, layout)) is not None
    ]
    if not options:
        return None
    # Not in the dictionary: keep the whole token, since the real comma and full
    # stop are on other keys of the layout the user meant (",rh." = תריץ).
    return next((option for option in options if _is_word(option[1])), options[0])


# Identifiers, versions, paths, emails and links are typed on purpose.
_CODE_RE = re.compile(r"[\d_@\\#$]|://|[a-z][A-Z]|[A-Za-z]/[A-Za-z]")
_FILE_NAME_RE = re.compile(r"[A-Za-z]\.[A-Za-z]")


def _is_deliberate(text: str, start: int, end: int, layout: KeyboardLayout) -> bool:
    word = text[start:end]
    if len(_alpha_only(word)) >= 2 and word.isupper() and word.isascii():
        return True
    left = start
    while left > 0 and not text[left - 1].isspace():
        left -= 1
    right = end
    while right < len(text) and not text[right].isspace():
        right += 1
    chunk = text[left:right]
    if _CODE_RE.search(chunk):
        return True
    # "." is ץ, which only ends a word, so a "." between letters is a file name.
    return bool(_FILE_NAME_RE.search(chunk))


def _choose_conversions(
    readings: list[Suggestion], layout: KeyboardLayout, allowed: set[str]
) -> list[bool]:
    """For each word, whether to convert it, minimising the total cost."""
    # best[convert] = (cost, decisions so far); leaving a word alone wins ties.
    best: dict[bool, tuple[float, list[bool]]] = {}
    typed_before = None
    for reading in readings:
        to_en = reading.direction == layout.direction_to_en()
        keep_cost, convert_cost = _costs(reading)
        if reading.direction not in allowed:
            convert_cost = inf
        step: dict[bool, tuple[float, list[bool]]] = {}
        for convert, cost in ((False, keep_cost), (True, convert_cost)):
            if typed_before is None:
                step[convert] = (cost + (START_COST if convert else 0.0), [convert])
                continue
            # The typed language is English when the reading goes to the other one.
            means_en = to_en == convert
            paths = []
            for before, (total, decisions) in best.items():
                switch = 0.0
                if (typed_before == before) != means_en:
                    deliberate = not before and not convert
                    switch = 0.0 if deliberate else SWITCH_COST
                elif typed_before != to_en:
                    switch = LAYOUT_ONLY_COST
                paths.append((total + switch + cost, decisions))
            total, decisions = min(paths, key=lambda path: path[0])
            step[convert] = (total, decisions + [convert])
        best = step
        typed_before = to_en
    if not best:
        return []
    return min(best.values(), key=lambda path: path[0])[1]


def _fix_words(
    text: str,
    layout: KeyboardLayout,
    *,
    other_to_en_enabled: bool = True,
    en_to_other_enabled: bool = True,
) -> tuple[str, str | None]:
    words: list[tuple[int, int, str, Suggestion, str]] = []
    for start, end in _word_spans(text, layout):
        if _is_deliberate(text, start, end, layout):
            continue
        split = _best_split(text[start:end], layout)
        if split is not None:
            words.append((start, end, *split))

    allowed: set[str] = set()
    if other_to_en_enabled:
        allowed.add(layout.direction_to_en())
    if en_to_other_enabled:
        allowed.add(layout.direction_to_other())
    decisions = _choose_conversions([word[3] for word in words], layout, allowed)

    pieces: list[str] = []
    applied: list[str] = []
    cursor = 0
    for (start, end, prefix, reading, suffix), convert in zip(words, decisions):
        if not convert:
            continue
        pieces.append(text[cursor:start])
        pieces.append(prefix + reading.replacement + suffix)
        cursor = end
        applied.append(reading.direction)
        # The Hebrew full stop sits on the "/" key.
        if (
            reading.direction == layout.direction_to_other()
            and layout.en_to_other.get("/") == "."
            and text[end : end + 1] == "/"
            and not text[end + 1 : end + 2].strip()
        ):
            pieces.append(".")
            cursor = end + 1
    pieces.append(text[cursor:])

    if not applied:
        return text, None
    return "".join(pieces), _phrase_direction(applied)


@dataclass(frozen=True)
class BurstFix:
    text: str
    direction: str | None


def fix_burst(
    text: str,
    *,
    language: str = DEFAULT_LANGUAGE,
    other_to_en_enabled: bool = True,
    en_to_other_enabled: bool = True,
    he_to_en_enabled: bool | None = None,
    en_to_he_enabled: bool | None = None,
) -> BurstFix:
    if he_to_en_enabled is not None:
        other_to_en_enabled = he_to_en_enabled
    if en_to_he_enabled is not None:
        en_to_other_enabled = en_to_he_enabled
    layout = get_layout(language)
    fixed, direction = _fix_words(
        text,
        layout,
        other_to_en_enabled=other_to_en_enabled,
        en_to_other_enabled=en_to_other_enabled,
    )
    return BurstFix(fixed, direction)


def convert_document(
    text: str,
    *,
    language: str = DEFAULT_LANGUAGE,
    other_to_en_enabled: bool = True,
    en_to_other_enabled: bool = True,
    he_to_en_enabled: bool | None = None,
    en_to_he_enabled: bool | None = None,
    force: bool = False,
) -> str:
    if he_to_en_enabled is not None:
        other_to_en_enabled = he_to_en_enabled
    if en_to_he_enabled is not None:
        en_to_other_enabled = en_to_he_enabled
    layout = get_layout(language)
    if force:

        def replace(match: re.Match[str]) -> str:
            token = match.group(0)
            converted = toggle_layout(token, language=language)
            return converted if converted else token

        return _WORD_RE.sub(replace, text)

    fixed, _ = _fix_words(
        text,
        layout,
        other_to_en_enabled=other_to_en_enabled,
        en_to_other_enabled=en_to_other_enabled,
    )
    return fixed
