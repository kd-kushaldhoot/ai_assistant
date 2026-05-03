import json
import threading
from pathlib import Path

CONFIG_PATH = Path(__file__).resolve().parent / "api_keys.json"
_LOCK = threading.Lock()
_KEYS: list[str] | None = None
_CURRENT_KEY_INDEX = 0


def _load_keys() -> list[str]:
    global _KEYS
    if _KEYS is not None:
        return _KEYS

    try:
        raw = json.loads(CONFIG_PATH.read_text(encoding="utf-8"))
    except Exception:
        raw = {}

    keys = []
    if isinstance(raw, dict):
        raw_keys = raw.get("gemini_api_keys") or raw.get("gemini_api_key")
        if isinstance(raw_keys, str) and raw_keys.strip():
            keys = [raw_keys.strip()]
        elif isinstance(raw_keys, list):
            keys = [k.strip() for k in raw_keys if isinstance(k, str) and k.strip()]

    if not keys:
        raise RuntimeError(
            "No Gemini API keys found in config/api_keys.json. "
            "Add a `gemini_api_key` string or `gemini_api_keys` list."
        )

    _KEYS = keys
    return _KEYS


def get_api_key() -> str:
    """Return the next available Gemini API key in round-robin order."""
    global _CURRENT_KEY_INDEX
    keys = _load_keys()
    with _LOCK:
        key = keys[_CURRENT_KEY_INDEX]
        _CURRENT_KEY_INDEX = (_CURRENT_KEY_INDEX + 1) % len(keys)
    return key


def rotate_api_key() -> str:
    """Advance to the next key immediately and return it."""
    global _CURRENT_KEY_INDEX
    keys = _load_keys()
    with _LOCK:
        _CURRENT_KEY_INDEX = (_CURRENT_KEY_INDEX + 1) % len(keys)
        return keys[_CURRENT_KEY_INDEX]


def get_all_api_keys() -> list[str]:
    return list(_load_keys())
