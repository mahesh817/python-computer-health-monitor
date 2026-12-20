"""Run configured health checks, print coloured results, and track run history."""

import argparse
import json
import os
import sys
from datetime import datetime

from checks import build_checks
from config import DEFAULT_HISTORY_LIMIT, DEFAULT_HISTORY_PATH, load_config


STATUS_COLORS = {
    "OK": "\033[92m",
    "WARN": "\033[93m",
    "FAIL": "\033[91m",
}
COLOR_RESET = "\033[0m"


def colorize(text, status, use_color=True):
    """Wrap text in ANSI color codes for status when color output is enabled."""
    if not use_color:
        return text
    color = STATUS_COLORS.get(status, "")
    return f"{color}{text}{COLOR_RESET}" if color else text


def load_history(history_path=DEFAULT_HISTORY_PATH):
    """Load the list of recorded runs from history.json."""
    if not os.path.exists(history_path):
        return []

    with open(history_path, "r", encoding="utf-8") as history_file:
        raw = history_file.read().strip()
        if not raw:
            return []

    try:
        data = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise ValueError(f"Invalid JSON in '{history_path}': {exc}") from exc

    if not isinstance(data, list):
        raise ValueError(f"History in '{history_path}' must be a JSON list.")
    return data


def save_run(results, timestamp, history_path=DEFAULT_HISTORY_PATH, max_entries=DEFAULT_HISTORY_LIMIT):
    """Append a run's results to history.json, keeping only the last max_entries runs."""
    history = load_history(history_path)
    history.append(
        {
            "timestamp": timestamp,
            "results": results,
        }
    )
    history = history[-max_entries:]

    with open(history_path, "w", encoding="utf-8") as history_file:
        json.dump(history, history_file, indent=2)

    return len(history)


def print_results(results, timestamp, use_color=True):
    """Print one coloured line per check result plus a short run summary."""
    print(f"\nSystem Health Check - {timestamp.replace('T', ' ')}")
    print("-" * 64)

    counts = {"OK": 0, "WARN": 0, "FAIL": 0}
    for result in results:
        status = result["status"]
        counts[status] = counts.get(status, 0) + 1
        tag = f"[{status}]".ljust(6)
        line = f"{tag} {result['name']}: {result['detail']}"
        print(colorize(line, status, use_color=use_color))

    if not results:
        print("No checks were configured.")

    print("-" * 64)
    print(
        f"Summary: {counts['OK']} OK, {counts['WARN']} WARN, {counts['FAIL']} FAIL"
    )


def print_summary(history_path=DEFAULT_HISTORY_PATH, use_color=True):
    """Read history.json and print failure (and warn/ok) counts for each check."""
    history = load_history(history_path)
    if not history:
        print("No history found yet. Run 'python3 main.py' first to record results.")
        return

    counts_by_check = {}
    for entry in history:
        if not isinstance(entry, dict):
            continue
        for result in entry.get("results", []):
            name = result.get("name", "Unknown Check")
            status = result.get("status", "UNKNOWN")
            stats = counts_by_check.setdefault(name, {"FAIL": 0, "WARN": 0, "OK": 0})
            stats[status] = stats.get(status, 0) + 1

    first_ts = history[0].get("timestamp", "?").replace("T", " ")
    last_ts = history[-1].get("timestamp", "?").replace("T", " ")

    print(f"\nHealth Check History Summary ({len(history)} runs: {first_ts} to {last_ts})")
    print("-" * 64)

    if not counts_by_check:
        print("No check results recorded in history.json.")
    else:
        name_width = max(len(name) for name in counts_by_check)
        ordered = sorted(
            counts_by_check.items(),
            key=lambda item: (-item[1]["FAIL"], -item[1]["WARN"], item[0]),
        )
        for name, stats in ordered:
            if stats["FAIL"] > 0:
                status = "FAIL"
            elif stats["WARN"] > 0:
                status = "WARN"
            else:
                status = "OK"
            line = (
                f"{name:<{name_width}} : "
                f"{stats['FAIL']} FAIL, {stats['WARN']} WARN, {stats['OK']} OK"
            )
            print(colorize(line, status, use_color=use_color))

    print("-" * 64 + "\n")


def parse_args(argv=None):
    """Parse command-line arguments."""
    parser = argparse.ArgumentParser(
        description="Run system health checks configured in config.json."
    )
    parser.add_argument(
        "--summary",
        action="store_true",
        help="Read history.json and print how many times each check failed.",
    )
    return parser.parse_args(argv)


def main(argv=None):
    if os.name == "nt":
        os.system("")

    args = parse_args(argv)
    use_color = "NO_COLOR" not in os.environ

    try:
        if args.summary:
            print_summary(DEFAULT_HISTORY_PATH, use_color=use_color)
            return 0

        config = load_config()
        checks = build_checks(config)
        results = [check.run() for check in checks]
        timestamp = datetime.now().isoformat(timespec="seconds")

        print_results(results, timestamp, use_color=use_color)

        history_limit = config.get("history_limit", DEFAULT_HISTORY_LIMIT)
        total_entries = save_run(
            results,
            timestamp,
            history_path=DEFAULT_HISTORY_PATH,
            max_entries=history_limit,
        )
        print(f"Saved run to history.json ({total_entries}/{history_limit} entries)\n")
        return 0
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
