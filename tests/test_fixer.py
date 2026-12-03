from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from he_en_fixer.calibrate import CalibrationError, delay_from_typing
from he_en_fixer.config import Settings, load_settings, save_settings
from he_en_fixer.detector import convert_document, fix_burst, suggest_auto, toggle_layout
from he_en_fixer.install import _copy_frozen, _mac_app_bundle
from he_en_fixer.layout_switch import language_for
from he_en_fixer.layouts import get_layout
from he_en_fixer.mapping import en_to_he, en_to_other, he_to_en, other_to_en
from he_en_fixer.paths import install_dir


class MappingTests(unittest.TestCase):
    def test_hello_roundtrip(self) -> None:
        self.assertEqual(en_to_he("hello"), "יקךךם")
        self.assertEqual(he_to_en("יקךךם"), "hello")

    def test_world(self) -> None:
        self.assertEqual(en_to_he("world"), "'םרךג")
        self.assertEqual(he_to_en("'םרךג"), "world")

    def test_python(self) -> None:
        self.assertEqual(en_to_he("python"), "פטאיםמ")
        self.assertEqual(he_to_en("פטאיםמ"), "python")

    def test_the(self) -> None:
        self.assertEqual(en_to_he("the"), "איק")
        self.assertEqual(he_to_en("איק"), "the")

    def test_preserves_latin_case_in_hebrew_to_english(self) -> None:
        self.assertEqual(he_to_en("Hקךךם"), "Hello")

    def test_hebrew_standard_geresh_maps_to_w(self) -> None:
        self.assertEqual(he_to_en("\u05f3םרלד"), "works")
        self.assertEqual(he_to_en("\u05f4שמא"), "Want")


class DetectorTests(unittest.TestCase):
    def test_auto_fixes_hebrew_gibberish_to_english(self) -> None:
        suggestion = suggest_auto("יקךךם")
        self.assertIsNotNone(suggestion)
        assert suggestion is not None
        self.assertEqual(suggestion.replacement, "hello")
        self.assertEqual(suggestion.direction, "he_to_en")

    def test_auto_fixes_the(self) -> None:
        suggestion = suggest_auto("איק")
        self.assertIsNotNone(suggestion)
        assert suggestion is not None
        self.assertEqual(suggestion.replacement, "the")

    def test_does_not_replace_real_hebrew(self) -> None:
        self.assertIsNone(suggest_auto("שלום"))
        self.assertIsNone(suggest_auto("אם"))

    def test_does_not_replace_real_english(self) -> None:
        self.assertIsNone(suggest_auto("hello"))
        self.assertIsNone(suggest_auto("to"))

    def test_leaves_words_that_are_real_in_both_layouts(self) -> None:
        # Typed Hebrew that is also a real English word on the other layout.
        self.assertIsNone(suggest_auto("אם"))  # to
        self.assertIsNone(suggest_auto("גם"))  # do
        self.assertIsNone(suggest_auto("עם"))  # go
        self.assertIsNone(suggest_auto("דם"))  # so
        self.assertIsNone(suggest_auto("כשבא"))  # fact
        self.assertIsNone(suggest_auto("פורק"))  # pure
        # Typed English that is also a real Hebrew word on the other layout.
        self.assertIsNone(suggest_auto("to"))
        self.assertIsNone(suggest_auto("do"))
        self.assertIsNone(suggest_auto("go"))
        self.assertIsNone(suggest_auto("so"))
        self.assertIsNone(suggest_auto("fact"))
        self.assertIsNone(suggest_auto("dusk"))  # גודל

    def test_hebrew_fragment_sham_is_not_a_real_word(self) -> None:
        # שמ (non-final מ) is not the word שם; it should remap to "an" alone.
        suggestion = suggest_auto("שמ")
        self.assertIsNotNone(suggestion)
        assert suggestion is not None
        self.assertEqual(suggestion.replacement, "an")

    def test_apostrophe_key_does_not_block_english_word(self) -> None:
        # Leading ' is the Hebrew-layout w key, not a Hebrew letter.
        suggestion = suggest_auto("'ק")
        self.assertIsNotNone(suggestion)
        assert suggestion is not None
        self.assertEqual(suggestion.replacement, "we")

    def test_auto_fixes_english_gibberish_to_hebrew(self) -> None:
        suggestion = suggest_auto("akuo")
        self.assertIsNotNone(suggestion)
        assert suggestion is not None
        self.assertEqual(suggestion.replacement, "שלום")
        self.assertEqual(suggestion.direction, "en_to_he")

    def test_fixes_english_typed_with_a_geresh(self) -> None:
        result = fix_burst("\u05f3שמא אם \u05f3םרלד")
        self.assertEqual(result.text, "want to works")
        self.assertEqual(result.direction, "he_to_en")

    def test_fixes_english_gibberish_to_hebrew_word_with_a_geresh(self) -> None:
        self.assertEqual(fix_burst("mwhpx").text, "צ'יפס")

    def test_does_not_replace_real_hebrew_with_a_geresh(self) -> None:
        self.assertIsNone(suggest_auto("ג'ינס"))
        self.assertIsNone(suggest_auto("ג\u05f3ינס"))

    def test_toggle_is_reversible(self) -> None:
        self.assertEqual(toggle_layout("יקךךם"), "hello")
        self.assertEqual(toggle_layout("hello"), "יקךךם")

    def test_convert_sentence(self) -> None:
        text = "יקךךם 'םרךג"
        self.assertEqual(convert_document(text), "hello world")

    def test_convert_document_settles_bilingual_words_from_neighbours(self) -> None:
        self.assertEqual(convert_document("אם כשבא יקךךם"), "to fact hello")
        self.assertEqual(convert_document("to fact akuo"), "אם כשבא שלום")

    def test_convert_document_leaves_bilingual_words_without_certain_neighbours(self) -> None:
        self.assertEqual(convert_document("אם כשבא"), "אם כשבא")
        self.assertEqual(convert_document("to fact"), "to fact")


class BurstTests(unittest.TestCase):
    def test_fixes_whole_burst_and_reports_direction(self) -> None:
        result = fix_burst("יקךךם 'םרךג")
        self.assertEqual(result.text, "hello world")
        self.assertEqual(result.direction, "he_to_en")

    def test_keeps_spacing(self) -> None:
        self.assertEqual(fix_burst("יקךךם  'םרךג ").text, "hello  world ")

    def test_real_text_is_left_alone(self) -> None:
        result = fix_burst("שלום עולם")
        self.assertEqual(result.text, "שלום עולם")
        self.assertIsNone(result.direction)

    def test_direction_follows_the_majority_of_fixed_words(self) -> None:
        # Two Hebrew-layout words, one English-layout word.
        result = fix_burst("יקךךם 'םרךג akuo")
        self.assertEqual(result.direction, "he_to_en")

    def test_bilingual_words_follow_their_wrong_layout_neighbours(self) -> None:
        # "cut" (בוא) and "to" (אם) are real either way, so only the neighbours say
        # that the whole sentence was meant to be Hebrew.
        result = fix_burst("cut brtv to zv gucs")
        self.assertEqual(result.text, "בוא נראה אם זה עובד")
        self.assertEqual(result.direction, "en_to_he")

    def test_bilingual_words_follow_a_single_neighbour(self) -> None:
        self.assertEqual(fix_burst("שלום cut").text, "שלום בוא")
        self.assertEqual(fix_burst("אם כשבא יקךךם").text, "to fact hello")

    def test_the_nearest_neighbour_wins(self) -> None:
        # "need" and "fix" are English only and sit next to "to", while the one
        # Hebrew word is further away, so "to" stays English.
        self.assertEqual(fix_burst("we need to fix zv").text, "we need to fix זה")

    def test_bilingual_words_stay_on_a_language_boundary(self) -> None:
        # One neighbour points each way, so "to" has nothing to follow.
        self.assertEqual(fix_burst("יקךךם to akuo").text, "hello to שלום")
        self.assertEqual(fix_burst("אני עובד עם google אם אפשר").text, "אני עובד עם google אם אפשר")

    def test_bilingual_words_stay_without_certain_neighbours(self) -> None:
        self.assertEqual(fix_burst("to do go so").text, "to do go so")
        self.assertEqual(fix_burst("I need to cut this").text, "I need to cut this")

    def test_comma_and_period_keys_are_hebrew_letters(self) -> None:
        # On the Hebrew layout "," is ת and "." is ץ, at the end, start or middle.
        self.assertEqual(
            fix_burst("zu cshev krtu, to zv gucs").text, "זו בדיקה לראות אם זה עובד"
        )
        self.assertEqual(fix_burst("t,v").text, "אתה")
        self.assertEqual(fix_burst(",usv").text, "תודה")
        self.assertEqual(fix_burst("zv tr. akuo").text, "זה ארץ שלום")

    def test_real_punctuation_after_a_fixed_word_stays_punctuation(self) -> None:
        self.assertEqual(fix_burst("akuo, nv").text, "שלום, מה")
        self.assertEqual(fix_burst("akuo.").text, "שלום.")
        self.assertEqual(fix_burst("hello, world.").text, "hello, world.")
        self.assertEqual(fix_burst("יקךךם, 'םרךג").text, "hello, world")

    def test_russian_comma_and_period_keys_are_letters(self) -> None:
        # "," is б and "." is ю on the Russian layout: ,fyr = банк.
        self.assertEqual(fix_burst(",fyr", language="ru").text, "банк")

    def test_language_for_direction(self) -> None:
        self.assertEqual(language_for("he_to_en", language="he"), "en")
        self.assertEqual(language_for("en_to_he", language="he"), "he")
        self.assertIsNone(language_for("nonsense", language="he"))


class RussianMappingTests(unittest.TestCase):
    def test_hello_roundtrip(self) -> None:
        gibberish = en_to_other("hello", "ru")
        self.assertEqual(gibberish, "руддщ")
        self.assertEqual(other_to_en(gibberish, "ru"), "hello")


class ArabicMappingTests(unittest.TestCase):
    def test_hello_roundtrip(self) -> None:
        gibberish = en_to_other("hello", "ar")
        self.assertEqual(other_to_en(gibberish, "ar"), "hello")


class MultiLanguageDetectorTests(unittest.TestCase):
    def test_russian_gibberish_to_english(self) -> None:
        suggestion = suggest_auto("руддщ", language="ru")
        self.assertIsNotNone(suggestion)
        assert suggestion is not None
        self.assertEqual(suggestion.replacement, "hello")
        self.assertEqual(suggestion.direction, "ru_to_en")

    def test_arabic_gibberish_to_english(self) -> None:
        gibberish = en_to_other("hello", "ar")
        suggestion = suggest_auto(gibberish, language="ar")
        self.assertIsNotNone(suggestion)
        assert suggestion is not None
        self.assertEqual(suggestion.replacement, "hello")
        self.assertEqual(suggestion.direction, "ar_to_en")

    def test_pair_isolation_hebrew_not_fixed_as_arabic(self) -> None:
        self.assertIsNone(suggest_auto("יקךךם", language="ar"))

    def test_language_for_russian_and_arabic(self) -> None:
        self.assertEqual(language_for("ru_to_en", language="ru"), "en")
        self.assertEqual(language_for("en_to_ru", language="ru"), "ru")
        self.assertEqual(language_for("ar_to_en", language="ar"), "en")
        self.assertEqual(language_for("en_to_ar", language="ar"), "ar")


class SettingsMigrationTests(unittest.TestCase):
    def test_legacy_direction_flags_map_to_generic(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "settings.json"
            path.write_text(
                json.dumps({"he_to_en": False, "en_to_he": True}) + "\n",
                encoding="utf-8",
            )
            with mock.patch("he_en_fixer.config.SETTINGS_PATH", path), mock.patch(
                "he_en_fixer.config.APP_DIR", Path(tmp)
            ):
                settings = load_settings()
        self.assertFalse(settings.other_to_en)
        self.assertTrue(settings.en_to_other)
        self.assertEqual(settings.language, "he")

    def test_missing_language_defaults_to_hebrew(self) -> None:
        settings = Settings()
        self.assertEqual(settings.language, "he")


def _typed(text: str, letter: float, word: float) -> list[tuple[str, float]]:
    stamp = 1.0
    events: list[tuple[str, float]] = []
    previous = ""
    for char in text:
        if events:
            stamp += word if previous.isspace() or char.isspace() else letter
        events.append((char, stamp))
        previous = char
    return events


class CalibrationTests(unittest.TestCase):
    def test_faster_typing_waits_less_than_slower_typing(self) -> None:
        sentence = "the cat sat on the mat"
        fast = delay_from_typing(_typed(sentence, letter=0.08, word=0.2))
        slow = delay_from_typing(_typed(sentence, letter=0.25, word=0.9))
        self.assertLess(fast.idle_fix_delay, slow.idle_fix_delay)
        self.assertGreaterEqual(fast.idle_fix_delay, 0.3)
        self.assertLessEqual(slow.idle_fix_delay, 3.0)

    def test_needs_a_sentence_not_one_word(self) -> None:
        with self.assertRaises(CalibrationError):
            delay_from_typing(_typed("hello", letter=0.1, word=0.4))

    def test_ignores_a_long_interruption(self) -> None:
        events = _typed("the cat sat on the mat", letter=0.1, word=0.3)
        events.insert(4, (" ", 100.0))
        result = delay_from_typing(events)
        self.assertLess(result.idle_fix_delay, 2.0)


class InstallSafetyTests(unittest.TestCase):
    def test_install_dir_stays_inside_home(self) -> None:
        from pathlib import Path

        home = Path.home().resolve()
        dest = install_dir().resolve()
        self.assertEqual(dest.anchor, home.anchor)
        self.assertTrue(dest.is_relative_to(home))

    def test_finds_containing_macos_app_bundle(self) -> None:
        executable = Path(
            "/tmp/HE-EN Fixer.app/Contents/MacOS/HE-EN Fixer"
        )
        self.assertEqual(
            _mac_app_bundle(executable),
            Path("/tmp/HE-EN Fixer.app"),
        )

    def test_non_bundle_executable_has_no_macos_app(self) -> None:
        self.assertIsNone(_mac_app_bundle(Path("/tmp/HE-EN Fixer")))

    def test_macos_frozen_install_copies_the_complete_app_bundle(self) -> None:
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp)
            app = root / "source" / "HE-EN Fixer.app"
            executable = app / "Contents" / "MacOS" / "HE-EN Fixer"
            framework = app / "Contents" / "Frameworks" / "library.dylib"
            executable.parent.mkdir(parents=True)
            framework.parent.mkdir(parents=True)
            executable.write_text("executable")
            framework.write_text("framework")
            destination = root / "installed"
            destination.mkdir()

            with (
                mock.patch("he_en_fixer.install.sys.platform", "darwin"),
                mock.patch("he_en_fixer.install.sys.executable", str(executable)),
            ):
                _copy_frozen(destination, None)

            installed_app = destination / "HE-EN Fixer.app"
            self.assertEqual(
                (installed_app / "Contents" / "MacOS" / "HE-EN Fixer").read_text(),
                "executable",
            )
            self.assertEqual(
                (installed_app / "Contents" / "Frameworks" / "library.dylib").read_text(),
                "framework",
            )


if __name__ == "__main__":
    unittest.main()
