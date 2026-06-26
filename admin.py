"""Admin statistics — usage counters, known-user registry, and admin config."""
import json
import logging
import os
from pathlib import Path

logger = logging.getLogger(__name__)

_BASE = Path(__file__).parent
STATS_FILE       = _BASE / "admin_stats.json"
USERS_FILE       = _BASE / "known_users.json"
ADMIN_CONFIG_FILE = _BASE / "admin_config.json"

_DEFAULT_STATS = {
    "total_messages": 0,
    "files_processed": 0,
    "voices_processed": 0,
    "image_requests": 0,
    "images_generated": 0,
    "news_requests": 0,
    "errors": 0,
    "tts_requests": 0,
}


# ── Internal I/O ──────────────────────────────────────────────────────────────

def _read_json(path: Path, default):
    if not path.exists():
        return default
    try:
        with open(path, "r", encoding="utf-8") as f:
            return json.load(f)
    except Exception as e:
        logger.error("admin read error %s: %s", path.name, e)
        return default


def _write_json(path: Path, data) -> None:
    try:
        with open(path, "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.error("admin write error %s: %s", path.name, e)


# ── Admin identity ────────────────────────────────────────────────────────────

def get_admin_id() -> int | None:
    """
    Return the configured admin Telegram user ID.

    Priority order:
      1. ADMIN_USER_ID environment variable (set in Replit Secrets)
      2. admin_config.json  (set via /setadmin command inside Telegram)
      3. None              (no admin configured — /stats will refuse access)
    """
    # 1. Environment variable
    raw = os.environ.get("ADMIN_USER_ID", "").strip()
    if raw.isdigit():
        return int(raw)

    # 2. Persistent file set by /setadmin
    cfg = _read_json(ADMIN_CONFIG_FILE, {})
    uid = cfg.get("admin_user_id")
    if isinstance(uid, int) and uid > 0:
        return uid

    return None


def set_admin_id(user_id: int) -> None:
    """Persist admin user ID to admin_config.json."""
    _write_json(ADMIN_CONFIG_FILE, {"admin_user_id": user_id})
    logger.info("Admin user ID set to %d", user_id)


def is_admin(user_id: int) -> bool:
    admin_id = get_admin_id()
    return admin_id is not None and user_id == admin_id


def admin_configured() -> bool:
    return get_admin_id() is not None


# ── Usage counters ────────────────────────────────────────────────────────────

def increment(key: str, amount: int = 1) -> None:
    stats = _read_json(STATS_FILE, dict(_DEFAULT_STATS))
    stats[key] = stats.get(key, 0) + amount
    _write_json(STATS_FILE, stats)


def register_user(user_id: int) -> bool:
    """Record a new user. Returns True if first-time."""
    users: list = _read_json(USERS_FILE, [])
    if user_id not in users:
        users.append(user_id)
        _write_json(USERS_FILE, users)
        return True
    return False


def get_stats() -> dict:
    stats = _read_json(STATS_FILE, dict(_DEFAULT_STATS))
    users: list = _read_json(USERS_FILE, [])
    stats["total_users"] = len(users)
    return stats
