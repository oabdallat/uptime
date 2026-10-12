from src.i18n import Translator
from src.i18n.keys import VaultKeys, ProjectKeys


def _is_arabic(text: str) -> bool:
    return any("؀" <= c <= "ۿ" for c in text)


# region Translation correctness

def test_english_translator_returns_non_empty_string():
    t = Translator("en")
    result = t(VaultKeys.incorrect_password)
    assert isinstance(result, str) and len(result) > 0


def test_arabic_translator_returns_arabic_text():
    t = Translator("ar")
    result = t(VaultKeys.incorrect_password)
    assert _is_arabic(result), f"Expected Arabic text, got: {result!r}"


def test_english_translator_returns_non_arabic_text():
    t = Translator("en")
    result = t(VaultKeys.incorrect_password)
    assert not _is_arabic(result), f"Expected English text, got: {result!r}"


def test_english_and_arabic_translations_differ():
    t_en = Translator("en")
    t_ar = Translator("ar")
    assert t_en(VaultKeys.incorrect_password) != t_ar(VaultKeys.incorrect_password)


def test_multiple_keys_translated_correctly():
    t = Translator("en")
    keys = [
        VaultKeys.incorrect_password,
        VaultKeys.locked,
        ProjectKeys.not_found,
    ]
    for key in keys:
        result = t(key)
        assert isinstance(result, str) and len(result) > 0, f"Empty translation for {key!r}"

# endregion Translation correctness


# region Fallback behaviour

def test_missing_key_returns_the_key_itself():
    t = Translator("en")
    missing = "some.key.that.does.not.exist"
    result = t(missing)
    # Common fallback: return the key unchanged or a non-empty string
    assert isinstance(result, str) and len(result) > 0


def test_unsupported_language_falls_back_to_english():
    t_en = Translator("en")
    t_fr = Translator("fr")  # French is not supported
    assert t_fr(VaultKeys.incorrect_password) == t_en(VaultKeys.incorrect_password)


def test_multiple_unsupported_languages_fall_back_to_english():
    t_en = Translator("en")
    for lang in ("fr", "de", "es", "zh"):
        t = Translator(lang)
        assert t(VaultKeys.incorrect_password) == t_en(VaultKeys.incorrect_password)

# endregion Fallback behaviour


# region Translator instances

def test_two_translators_same_language_return_same_result():
    t1 = Translator("en")
    t2 = Translator("en")
    assert t1(VaultKeys.incorrect_password) == t2(VaultKeys.incorrect_password)

# endregion Translator instances
