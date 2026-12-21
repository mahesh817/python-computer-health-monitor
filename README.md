# Python Computer Health Monitor

A Python system and website monitoring tool. It checks disk space, folder size, largest files, backup freshness, and website availability/latency, returning coloured `OK`, `WARN`, or `FAIL` results driven by `config.json`.

## What It Checks

- **DiskSpaceCheck** — Free disk space percentage against `warn_free_percent` and `min_free_percent`
- **FolderSizeCheck** — Total size of each watched folder against `warn_folder_mb` and `max_folder_mb`
- **LargeFileCheck** — Largest accessible file in each watched folder against `warn_file_mb` and `max_file_mb`
- **FileAgeCheck** — Warns if `backup_folder` has no files newer than `warn_backup_age_days` (default `7` days) and fails past `fail_backup_age_days`
- **WebsiteCheck** — Sends HTTP `GET` requests with `requests` and a timeout, returning `OK` for fast 2xx responses, `WARN` when slower than `warn_response_ms`, and `FAIL` for non-2xx status codes, missing `expected_text`, timeouts, connection failures, or request errors

Every check returns the same dictionary shape:

```python
{"name": "...", "status": "OK", "detail": "..."}
```

## Requirements

Python 3 and `requests`:

```bash
pip install -r requirements.txt
```

## Project Structure

- `config.json` — Thresholds, watched folders, and website URLs (edit without touching Python code)
- `config.py` — Loads and validates `config.json` and resolves relative paths and `~`
- `checks.py` — Base class `Check` and check subclasses (auto-discovered via `build_checks()`)
- `main.py` — Runs checks, prints ANSI-coloured results, saves `history.json` and `uptime.csv`, and supports `--summary` / `--report`
- `requirements.txt` — Python dependencies (`requests`)
- `monitor.py` — Original Week 1 interactive report script

## Usage

Run all configured system and website checks:

```bash
python3 main.py
```

Show how many times each check failed across saved runs in `history.json`:

```bash
python3 main.py --summary
```

Show uptime percentage and average response time per website from `uptime.csv`:

```bash
python3 main.py --report
```

On Windows, ANSI colour support is enabled automatically via `os.system("")`. Set `NO_COLOR=1` to disable ANSI colours.

## Configuration (`config.json`)

| Key | Purpose |
| --- | --- |
| `disk_path` | Path whose filesystem free space is checked |
| `warn_free_percent` | Free disk % below this returns `WARN` |
| `min_free_percent` | Free disk % below this returns `FAIL` |
| `folders` | List of folders watched by `FolderSizeCheck` and `LargeFileCheck` |
| `warn_folder_mb` / `max_folder_mb` | Folder size thresholds in MB (`WARN` / `FAIL`) |
| `warn_file_mb` / `max_file_mb` | Largest file thresholds in MB (`WARN` / `FAIL`) |
| `backup_folder` | Folder checked by `FileAgeCheck` (set to `""` to skip) |
| `warn_backup_age_days` / `fail_backup_age_days` | Days since the newest file before `WARN` / `FAIL` |
| `history_limit` | Maximum number of runs kept in `history.json` (default `50`) |
| `request_timeout_seconds` | HTTP request timeout in seconds for `WebsiteCheck` (default `5`) |
| `warn_response_ms` | Response time in ms above which a 2xx response returns `WARN` (default `1500`) |
| `sites` | List of URL strings or `{"url": "...", "expected_text": "..."}` objects to check |

Relative paths in `config.json` resolve relative to the directory containing `config.json`.

`history.json`, `uptime.csv`, and `health_log.txt` are created beside the scripts when you run them and are excluded from Git because they contain machine-specific measurements.

## Screenshots

### Website & System Monitoring (`python3 main.py`)

![Combined system and website monitoring run](screenshots/04-website-monitoring-run.png)

### HTTP Status Codes, Slow Warning & Network Errors

![Website checks showing 200 OK, slow WARN, 404, missing text, timeout, and connection refused](screenshots/05-website-error-cases.png)

### Uptime CSV Report (`python3 main.py --report`)

![Uptime percentage and average response time report from uptime.csv](screenshots/06-uptime-csv-report.png)

### Week 2 Thresholds & History Summary (`--summary`)

![Normal run showing all checks OK](screenshots/01-health-check-ok.png)

![Run with tighter thresholds in config.json showing FAIL, WARN, and OK](screenshots/02-health-check-warn-fail.png)

![Summary output showing failure, warning, and OK counts from history.json](screenshots/03-health-check-summary.png)

## Adding a New Check

Every `Check` subclass in `checks.py` is discovered automatically by `build_checks(config)`, so adding a new check never requires editing `main.py`:

1. Subclass `Check` in `checks.py`.
2. Implement `from_config(cls, config)` returning a list of instances.
3. Implement `run(self)` returning `self.make_result(status, detail)`.

## Week 1 Script (`monitor.py`)

The original Week 1 script is still included and prints a one-off report while appending a line to `health_log.txt`:

```bash
python3 monitor.py
```
