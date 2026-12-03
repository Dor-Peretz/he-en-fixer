"""Decide whether typed text was produced on the wrong keyboard layout."""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass
from functools import lru_cache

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


def _word_spans(text: str, layout: KeyboardLayout) -> list[tuple[int, int]]:
    """Word positions in text.

    Only text typed on the English layout can hide letters behind punctuation
    keys. In text already in the other script a comma is a real comma, so those
    tokens are split the plain way.
    """
    spans: list[tuple[int, int]] = []
    punct = _letter_punctuation(layout)
    for match in _word_re(layout).finditer(text):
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
# The other layout must be clearly better, not a near-tie.
MIN_SCORE_GAP = 0.4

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


def _should_auto_remap(
    original_score: float,
    replacement_score: float,
    original_text: str = "",
    replacement_text: str = "",
) -> bool:
    if not _looks_like_word(replacement_score, replacement_text):
        return False
    if _looks_like_word(original_score, original_text):
        return False
    return replacement_score > original_score + MIN_SCORE_GAP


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


def _readings(
    text: str,
    layout: KeyboardLayout,
    *,
    other_to_en_enabled: bool = True,
    en_to_other_enabled: bool = True,
) -> list[Suggestion]:
    if not text or text.isspace():
        return []

    letters = _letters_only(text, layout)
    if len(letters) < 2:
        return []

    other_count, en_count = layout.script_counts(text)
    if other_count == 0 and en_count == 0:
        return []

    found: list[Suggestion] = []
    other_lang = layout.wordfreq_lang

    if other_to_en_enabled and other_count > 0 and other_count >= en_count:
        mapped = layout.other_to_en_text(text)
        if mapped != text:
            mapped_letters = _letters_only(mapped, layout)
            orig = _zipf(letters, other_lang)
            new = _zipf(mapped_letters, "en")
            if _looks_like_word(new, mapped_letters):
                found.append(
                    Suggestion(text, mapped, layout.direction_to_en(), orig, new)
                )

    if en_to_other_enabled and en_count > 0 and en_count >= other_count:
        mapped = layout.en_to_other_text(text)
        if mapped != text:
            mapped_letters = _letters_only(mapped, layout)
            # "t,v" is not the English word "tv": the comma was typed as a letter.
            punct = _letter_punctuation(layout)
            orig = 0.0 if any(ch in punct for ch in text) else _zipf(letters, "en")
            new = _zipf(mapped_letters, other_lang)
            if _looks_like_word(new, mapped_letters):
                found.append(
                    Suggestion(text, mapped, layout.direction_to_other(), orig, new)
                )

    return found


def _confident(readings: list[Suggestion]) -> Suggestion | None:
    for reading in readings:
        if _should_auto_remap(
            reading.original_score,
            reading.replacement_score,
            reading.original,
            reading.replacement,
        ):
            return reading
    return None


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
    return _confident(
        _readings(
            text,
            layout,
            other_to_en_enabled=other_to_en_enabled,
            en_to_other_enabled=en_to_other_enabled,
        )
    )


def _phrase_direction(directions: list[str]) -> str | None:
    if not directions:
        return None
    ranked = Counter(directions).most_common()
    if len(ranked) > 1 and ranked[0][1] == ranked[1][1]:
        return None
    return ranked[0][0]


def _certain_language(
    text: str,
    layout: KeyboardLayout,
    readings: list[Suggestion],
    fix: Suggestion | None,
) -> str | None:
    if fix is not None:
        return layout.target_lang_for_direction(fix.direction)
    if readings:
        return None
    script = layout.dominant_script(text)
    if script is None:
        return None
    lang = layout.wordfreq_lang if script == layout.code else "en"
    letters = _letters_only(text, layout)
    if not _looks_like_word(_zipf(letters, lang), letters):
        return None
    return script


def _nearest_language(languages: list[str | None], index: int) -> str | None:
    for distance in range(1, len(languages)):
        before = languages[index - distance] if index - distance >= 0 else None
        after = languages[index + distance] if index + distance < len(languages) else None
        if before is not None and after is not None:
            return before if before == after else None
        if before is not None:
            return before
        if after is not None:
            return after
    return None


def _fix_words(
    text: str,
    layout: KeyboardLayout,
    *,
    other_to_en_enabled: bool = True,
    en_to_other_enabled: bool = True,
) -> tuple[str, str | None]:
    spans = _word_spans(text, layout)
    tokens: list[tuple[str, str, str]] = []
    readings: list[list[Suggestion]] = []
    fixes: list[Suggestion | None] = []
    for start, end in spans:
        splits = _splits(text[start:end], layout)
        chosen = None
        for split in splits:
            options = _readings(
                split[1],
                layout,
                other_to_en_enabled=other_to_en_enabled,
                en_to_other_enabled=en_to_other_enabled,
            )
            fix = _confident(options)
            if fix is not None:
                chosen = (split, options, fix)
                break
        if chosen is None:
            # No reading is a confident fix: treat edge punctuation as punctuation.
            split = splits[-1]
            options = _readings(
                split[1],
                layout,
                other_to_en_enabled=other_to_en_enabled,
                en_to_other_enabled=en_to_other_enabled,
            )
            chosen = (split, options, None)
        tokens.append(chosen[0])
        readings.append(chosen[1])
        fixes.append(chosen[2])
    languages = [
        _certain_language(word, layout, options, fix)
        for (_, word, _), options, fix in zip(tokens, readings, fixes)
    ]

    for index, options in enumerate(readings):
        if fixes[index] is not None or not options:
            continue
        wanted = _nearest_language(languages, index)
        if wanted is None:
            continue
        fixes[index] = next(
            (
                option
                for option in options
                if layout.target_lang_for_direction(option.direction) == wanted
            ),
            None,
        )

    pieces: list[str] = []
    applied: list[str] = []
    cursor = 0
    for (start, end), (prefix, word, suffix), fix in zip(spans, tokens, fixes):
        pieces.append(text[cursor:start])
        pieces.append(prefix + (word if fix is None else fix.replacement) + suffix)
        cursor = end
        if fix is not None:
            applied.append(fix.direction)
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
