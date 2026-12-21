"""Load and resolve settings from config.json."""

import json
import os


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
DEFAULT_HISTORY_PATH = os.path.join(BASE_DIR, "history.json")
DEFAULT_UPTIME_CSV_PATH = os.path.join(BASE_DIR, "uptime.csv")
DEFAULT_HISTORY_LIMIT = 50
DEFAULT_REQUEST_TIMEOUT_SECONDS = 5
DEFAULT_WARN_RESPONSE_MS = 1500


def _is_positive_number(value):
    """Return True if value is a positive int or float (excluding bool)."""
    return not isinstance(value, bool) and isinstance(value, (int, float)) and value > 0


def load_config(config_path=DEFAULT_CONFIG_PATH):
    """Read config.json and return a validated configuration dictionary."""
    if not os.path.exists(config_path):
        raise FileNotFoundError(
            f"Config file not found: '{config_path}'. Create it before running."
        )

    try:
        with open(config_path, "r", encoding="utf-8") as config_file:
            data = json.load(config_file)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in '{config_path}': {exc}") from exc

    if not isinstance(data, dict):
        raise ValueError(f"Config in '{config_path}' must be a JSON object.")

    folders = data.get("folders", [])
    if not isinstance(folders, list) or not all(isinstance(f, str) for f in folders):
        raise ValueError("'folders' in config.json must be a list of folder paths.")

    history_limit = data.get("history_limit", DEFAULT_HISTORY_LIMIT)
    if (
        isinstance(history_limit, bool)
        or not isinstance(history_limit, int)
        or history_limit < 1
    ):
        raise ValueError("'history_limit' in config.json must be a positive integer.")

    timeout_seconds = data.get(
        "request_timeout_seconds", DEFAULT_REQUEST_TIMEOUT_SECONDS
    )
    if not _is_positive_number(timeout_seconds):
        raise ValueError(
            "'request_timeout_seconds' in config.json must be a positive number."
        )

    warn_response_ms = data.get("warn_response_ms", DEFAULT_WARN_RESPONSE_MS)
    if warn_response_ms is not None and not _is_positive_number(warn_response_ms):
        raise ValueError(
            "'warn_response_ms' in config.json must be a positive number or null."
        )

    sites = data.get("sites", [])
    if not isinstance(sites, list):
        raise ValueError("'sites' in config.json must be a list of URLs or site objects.")
    for entry in sites:
        if isinstance(entry, str):
            if not entry.strip():
                raise ValueError("Entries in 'sites' cannot be empty strings.")
        elif isinstance(entry, dict):
            url = entry.get("url")
            if not isinstance(url, str) or not url.strip():
                raise ValueError(
                    "Object entries in 'sites' must include a non-empty 'url' string."
                )
            expected_text = entry.get("expected_text")
            if expected_text is not None and not isinstance(expected_text, str):
                raise ValueError("'expected_text' in a site entry must be a string.")
        else:
            raise ValueError(
                "Each entry in 'sites' must be a URL string or a dict with 'url'."
            )

    # Store the config directory so relative paths resolve next to config.json.
    config = dict(data)
    config["_base_dir"] = os.path.dirname(os.path.abspath(config_path))
    config["history_limit"] = history_limit
    config["request_timeout_seconds"] = timeout_seconds
    config["warn_response_ms"] = warn_response_ms
    return config


def resolve_path(path, base_dir=BASE_DIR):
    """Expand '~' and resolve relative paths against base_dir."""
    expanded = os.path.expanduser(path)
    if os.path.isabs(expanded):
        return expanded
    return os.path.normpath(os.path.join(base_dir, expanded))
