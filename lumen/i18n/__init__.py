"""Centralised localisation for Lumen.

Usage:
    from lumen.i18n import t, set_language, current_language, available_languages

`t("key")` returns the string for the active language, formatted with keyword
arguments (`t("key", n=3)`). Unknown keys fall back to English, then to the key
itself, and a warning is emitted to stderr (developer log, never to the UI).
"""
from __future__ import annotations

import locale
import os
import warnings
from string import Template

from . import en, fr

LANGUAGES = {"en": en, "fr": fr}
DEFAULT_LANGUAGE = "en"
SUPPORTED = tuple(LANGUAGES)

_current = DEFAULT_LANGUAGE
_strings: dict[str, str] = dict(en.STRINGS)


def available_languages() -> list[str]:
    return list(SUPPORTED)


def language_name(code: str) -> str:
    module = LANGUAGES.get(code)
    return module.LANGUAGE_NAME if module else code


def current_language() -> str:
    return _current


def set_language(code: str) -> str:
    """Switch language; unknown codes fall back to English. Returns the active code."""
    global _current, _strings
    code = (code or "").strip().lower()[:2]
    if code not in LANGUAGES:
        code = DEFAULT_LANGUAGE
    _current = code
    _strings = dict(LANGUAGES[code].STRINGS)
    return _current


def t(key: str, **kwargs) -> str:
    """Translate a key and substitute %(name) placeholders when kwargs are given."""
    if not key:
        return ""
    value = _strings.get(key)
    if value is None:
        value = en.STRINGS.get(key, key)
        if value == key:
            warnings.warn(f"missing translation key: {key}", stacklevel=2)
    if kwargs:
        try:
            value = Template(value).substitute(kwargs)
        except (KeyError, ValueError):
            pass
    return value


def detect_system_language() -> str:
    """Detect the OS language and map it to a supported code (English fallback)."""
    raw = ""
    try:
        import ctypes

        buf = ctypes.create_unicode_buffer(2)
        if ctypes.windll.kernel32.GetUserDefaultLocaleName(buf, 2) > 0:
            raw = buf.value
    except Exception:
        pass
    if not raw:
        raw = os.environ.get("LANG") or os.environ.get("LC_ALL") or os.environ.get("LANGUAGE", "")
    primary = raw.replace("_", "-").split("-")[0].lower()
    return primary if primary in LANGUAGES else DEFAULT_LANGUAGE
