"""Persistent per-user memory: history, settings, notes, and usage stats."""

import json
import logging
from pathlib import Path

logger = logging.getLogger(__name__)

MEMORY_DIR = Path(__file__).parent / "user_memories"

# Bigger memory
MAX_HISTORY = 10000
MAX_NOTES = 1000


SUPPORTED_LANGUAGES = {
    "en": "English 🇬🇧",
    "fa": "فارسی 🇮🇷",
    "ar": "العربية 🇸🇦",
    "de": "Deutsch 🇩🇪",
    "fr": "Français 🇫🇷",
    "es": "Español 🇪🇸",
    "tr": "Türkçe 🇹🇷",
    "ru": "Русский 🇷🇺",
    "zh": "中文 🇨🇳",
    "hi": "हिन्दी 🇮🇳",
    "pt": "Português 🇵🇹",
    "it": "Italiano 🇮🇹",
    "ja": "日本語 🇯🇵",
    "ko": "한국어 🇰🇷"
}


def _ensure_dir() -> None:
    MEMORY_DIR.mkdir(exist_ok=True)


def _path(user_id: int, suffix: str) -> Path:
    _ensure_dir()
    return MEMORY_DIR / f"{user_id}_{suffix}.json"


def _read_json(path: Path, default):
    if not path.exists():
        return default

    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)

    except Exception as e:
        logger.error("Failed to read %s: %s", path, e)
        return default


def _write_json(path: Path, data) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(
                data,
                f,
                ensure_ascii=False,
                indent=2
            )

    except Exception as e:
        logger.error("Failed to write %s: %s", path, e)


# ── Conversation history ─────────────────────────────────────────────

def load_history(user_id: int) -> list[dict]:
    data = _read_json(
        _path(user_id, "history"),
        []
    )

    return data if isinstance(data, list) else []


def save_history(user_id: int, history: list[dict]) -> None:
    _write_json(
        _path(user_id, "history"),
        history[-MAX_HISTORY:]
    )


def append_messages(user_id: int, *messages: tuple[str, str]) -> None:
    history = load_history(user_id)

    for role, content in messages:
        history.append(
            {
                "role": role,
                "content": content
            }
        )

    save_history(user_id, history)


def clear_history(user_id: int) -> None:
    path = _path(user_id, "history")

    if path.exists():
        path.unlink()



# ── Settings ─────────────────────────────────────────────────────────

def load_settings(user_id: int) -> dict:
    return _read_json(
        _path(user_id, "settings"),
        {}
    )


def save_settings(user_id: int, settings: dict) -> None:
    _write_json(
        _path(user_id, "settings"),
        settings
    )


def get_language(user_id: int) -> str | None:
    return load_settings(user_id).get("language")


def set_language(user_id: int, lang: str) -> None:

    if lang not in SUPPORTED_LANGUAGES:
        raise ValueError(
            f"Unsupported language: {lang}"
        )

    settings = load_settings(user_id)

    settings["language"] = lang

    save_settings(
        user_id,
        settings
    )


def clear_language(user_id: int) -> None:

    settings = load_settings(user_id)

    settings.pop(
        "language",
        None
    )

    save_settings(
        user_id,
        settings
    )


def get_voice_mode(user_id: int) -> bool:

    return bool(
        load_settings(user_id).get(
            "voice_mode",
            False
        )
    )


def set_voice_mode(user_id: int, enabled: bool) -> None:

    settings = load_settings(user_id)

    settings["voice_mode"] = enabled

    save_settings(
        user_id,
        settings
    )



# ── User notes ───────────────────────────────────────────────────────

def load_notes(user_id: int) -> list[str]:

    data = _read_json(
        _path(user_id, "notes"),
        []
    )

    return data if isinstance(data, list) else []


def add_note(user_id: int, note: str) -> None:

    notes = load_notes(user_id)

    note = note.strip()

    if note and note not in notes:

        notes.append(note)

        _write_json(
            _path(user_id, "notes"),
            notes[-MAX_NOTES:]
        )


def clear_notes(user_id: int) -> None:

    path = _path(
        user_id,
        "notes"
    )

    if path.exists():
        path.unlink()