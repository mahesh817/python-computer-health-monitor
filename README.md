# Python Computer Health Monitor

A beginner-friendly Python monitoring tool using only the Python standard library. It checks disk space, folder size, largest files, and backup freshness, returning coloured `OK`, `WARN`, or `FAIL` results driven by `config.json`.

## What It Checks

- **DiskSpaceCheck** — Free disk space percentage against `warn_free_percent` and `min_free_percent`
- **FolderSizeCheck** — Total size of each watched folder against `warn_folder_mb` and `max_folder_mb`
- **LargeFileCheck** — Largest accessible file in each watched folder against `warn_file_mb` and `max_file_mb`
- **FileAgeCheck** — Warns if `backup_folder` has no files newer than `warn_backup_age_days` (default `7` days) and fails past `fail_backup_age_days`

Every check returns the same dictionary shape:

```python
{"name": "...", "status": "OK", "detail": "..."}
```

## Requirements

Python 3. No third-party packages are needed.

## Project Structure

- `config.json` — Thresholds and watched folders (edit this without touching Python code)
- `config.py` — Loads and validates `config.json` and resolves relative paths and `~`
- `checks.py` — Base class `Check` and check subclasses (auto-discovered via `build_checks()`)
- `main.py` — Runs checks, prints ANSI-coloured results, saves `history.json`, and supports `--summary`
- `monitor.py` — Original Week 1 interactive report script

## Usage

Run all configured checks:

```bash
python3 main.py
```

Show how many times each check failed across saved runs in `history.json`:

```bash
python3 main.py --summary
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

Relative paths in `config.json` resolve relative to the directory containing `config.json`.

`history.json` and `health_log.txt` are created beside the scripts when you run them and are excluded from Git because they contain machine-specific measurements.

## Screenshots

### Normal Run (`OK`)

![Normal run showing all checks OK](screenshots/01-health-check-ok.png)

### Thresholds Crossed via `config.json` (`FAIL`, `WARN`, `OK`)

![Run with tighter thresholds in config.json showing FAIL, WARN, and OK](screenshots/02-health-check-warn-fail.png)

### History Summary (`--summary`)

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
