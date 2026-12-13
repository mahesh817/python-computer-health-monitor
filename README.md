# Python Computer Health Monitor

A beginner-friendly Python script that prints a quick computer health report using only the Python standard library.

## What it reports

- Total, used, and free disk space
- Total size of a folder you choose
- The five largest accessible files in that folder
- A timestamped, one-line summary appended to `health_log.txt` each time it runs

## Requirements

Python 3. No third-party packages are needed.

## Run

```bash
python3 monitor.py
```

Enter a folder path when prompted, or press Enter to scan the current folder. The script prints a friendly message if the folder does not exist. It skips files it cannot access.

`health_log.txt` is created beside the script when you run it. It is excluded from Git because it contains machine-specific disk and folder measurements.
