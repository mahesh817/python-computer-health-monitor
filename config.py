"""Load and resolve settings from config.json."""

import json
import os


BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_CONFIG_PATH = os.path.join(BASE_DIR, "config.json")
DEFAULT_HISTORY_PATH = os.path.join(BASE_DIR, "history.json")
DEFAULT_HISTORY_LIMIT = 50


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

    # Store the config directory so relative paths resolve next to config.json.
    config = dict(data)
    config["_base_dir"] = os.path.dirname(os.path.abspath(config_path))
    config["history_limit"] = history_limit
    return config


def resolve_path(path, base_dir=BASE_DIR):
    """Expand '~' and resolve relative paths against base_dir."""
    expanded = os.path.expanduser(path)
    if os.path.isabs(expanded):
        return expanded
    return os.path.normpath(os.path.join(base_dir, expanded))
