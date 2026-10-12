from enum import Enum
import json
from pathlib import Path
from typing import Dict, Optional, Union

from fastapi import Request

from src.shared.configuration import get_config
from src.shared.logger import logger


class LanguageEnum(str, Enum):
    EN = "en"
    AR = "ar"


config = get_config()


def _load_all_translations() -> Dict[str, dict]:
    translations = {}
    locales_dir = Path(__file__).parent / "locales"

    if not locales_dir.exists():
        logger.error(f"Locales directory not found: {locales_dir}")
        return {"en": {}}

    for locale_file in locales_dir.glob("*.json"):
        lang_code = locale_file.stem

        with open(locale_file, "r", encoding="utf-8") as f:
            translations[lang_code] = json.load(f)

    if "en" not in translations:
        logger.warning("English translations not found, using empty fallback")
        translations["en"] = {}

    return translations


_TRANSLATIONS: Dict[str, dict] = _load_all_translations()


class Translator:
    _cache: Dict[tuple[str, str], Optional[str]] = {}
    _cache_max_size = 1000  # Limit cache size to prevent memory bloat

    def __init__(self, language: Union[LanguageEnum, str] = LanguageEnum.EN):
        if isinstance(language, LanguageEnum):
            self.language = language.value
        else:
            self.language = (
                language
                if language in LanguageEnum._value2member_map_
                else LanguageEnum.EN.value
            )

    def t(self, key: str, language: Optional[str] = None, **kwargs) -> str:
        # Validate input
        if not key or not isinstance(key, str):
            logger.warning(f"Invalid translation key: {key}")
            return str(key) if key else ""

        language = language or self.language

        if not kwargs:
            cache_key = (language, key)
            cached_value = self._cache.get(cache_key)
            if cached_value is not None:
                return cached_value

        keys = key.split(".")
        value = self._navigate_keys(keys, language)

        if value is None and language != "en":
            value = self._navigate_keys(keys, "en")

        if value is None or not isinstance(value, str):
            logger.debug(f"Translation key not found: {key}")
            return key

        if not kwargs and len(self._cache) < self._cache_max_size:
            cache_key = (language, key)
            self._cache[cache_key] = value

        if kwargs:
            try:
                return value.format(**kwargs)
            except (KeyError, ValueError) as e:
                logger.warning(f"Format error for key '{key}': {e}")
                return value

        return value

    def _navigate_keys(self, keys: list[str], language: str) -> Optional[str]:
        if language not in _TRANSLATIONS:
            return None

        value = _TRANSLATIONS[language]

        for k in keys:
            if isinstance(value, dict):
                value = value.get(k)
                if value is None:
                    return None
            else:
                return None

        return value if isinstance(value, str) else None

    def __call__(self, key: str, **kwargs) -> str:
        return self.t(key, None, **kwargs)


def get_translator(request: Request) -> Translator:
    language_header = request.headers.get("language", "en").lower().strip()
    language = (
        LanguageEnum(language_header)
        if language_header in LanguageEnum._value2member_map_
        else LanguageEnum.EN
    )
    return Translator(language)
