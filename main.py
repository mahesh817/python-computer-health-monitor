"""Run configured health checks, print coloured results, and track run history."""

import argparse
import csv
import json
import os
import sys
from datetime import datetime

from checks import WebsiteCheck, build_checks
from config import (
    DEFAULT_HISTORY_LIMIT,
    DEFAULT_HISTORY_PATH,
    DEFAULT_UPTIME_CSV_PATH,
    load_config,
)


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


UPTIME_CSV_HEADERS = ["timestamp", "url", "status_code", "response_ms", "status"]


def append_uptime_csv(checks, timestamp, csv_path=DEFAULT_UPTIME_CSV_PATH):
    """Append WebsiteCheck results to uptime.csv and return rows written."""
    rows = []
    for check in checks:
        if isinstance(check, WebsiteCheck):
            row = check.to_csv_row(timestamp)
            if row is not None:
                rows.append(row)

    if not rows:
        return 0

    needs_header = not os.path.exists(csv_path) or os.path.getsize(csv_path) == 0
    with open(csv_path, "a", newline="", encoding="utf-8") as csv_file:
        writer = csv.writer(csv_file)
        if needs_header:
            writer.writerow(UPTIME_CSV_HEADERS)
        writer.writerows(rows)

    return len(rows)


def print_uptime_report(csv_path=DEFAULT_UPTIME_CSV_PATH, use_color=True):
    """Read uptime.csv and print uptime percentage and average response time per site."""
    if not os.path.exists(csv_path):
        print("No uptime data found yet. Run 'python3 main.py' first to record checks.")
        return

    stats_by_url = {}
    with open(csv_path, "r", newline="", encoding="utf-8") as csv_file:
        reader = csv.DictReader(csv_file)
        for row in reader:
            url = (row.get("url") or "").strip()
            if not url:
                continue
            entry = stats_by_url.setdefault(
                url, {"total": 0, "up": 0, "ms_total": 0.0, "ms_count": 0}
            )
            entry["total"] += 1
            if row.get("status") in ("OK", "WARN"):
                entry["up"] += 1
            try:
                entry["ms_total"] += float(row.get("response_ms", ""))
                entry["ms_count"] += 1
            except ValueError:
                pass

    if not stats_by_url:
        print("No uptime rows recorded in uptime.csv yet.")
        return

    print("\nWebsite Uptime Report (from uptime.csv)")
    print("-" * 76)

    url_width = max(len(url) for url in stats_by_url)
    ordered = sorted(
        stats_by_url.items(),
        key=lambda item: (item[1]["up"] / item[1]["total"], item[0]),
    )
    for url, entry in ordered:
        total = entry["total"]
        up = entry["up"]
        uptime_pct = (up / total) * 100.0 if total else 0.0
        avg_ms = (
            entry["ms_total"] / entry["ms_count"] if entry["ms_count"] else 0.0
        )

        if uptime_pct == 100.0:
            status = "OK"
        elif uptime_pct == 0.0:
            status = "FAIL"
        else:
            status = "WARN"

        line = (
            f"{url:<{url_width}} : {uptime_pct:5.1f}% uptime "
            f"({up}/{total} up) | avg {avg_ms:.1f} ms"
        )
        print(colorize(line, status, use_color=use_color))

    print("-" * 76 + "\n")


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
        description="Run system and website health checks configured in config.json."
    )
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument(
        "--summary",
        action="store_true",
        help="Read history.json and print how many times each check failed.",
    )
    mode.add_argument(
        "--report",
        action="store_true",
        help="Read uptime.csv and print uptime percentage and average response time per site.",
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
        if args.report:
            print_uptime_report(DEFAULT_UPTIME_CSV_PATH, use_color=use_color)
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
        csv_rows = append_uptime_csv(
            checks, timestamp, csv_path=DEFAULT_UPTIME_CSV_PATH
        )
        print(f"Saved run to history.json ({total_entries}/{history_limit} entries)")
        if csv_rows:
            print(f"Appended {csv_rows} website check(s) to uptime.csv")
        print()
        return 0
    except (FileNotFoundError, ValueError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main())
