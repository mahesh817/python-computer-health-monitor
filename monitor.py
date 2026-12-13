"""Quick computer health report: disk usage, folder size, and largest files."""

from datetime import datetime
import os
import shutil


BYTES_PER_GB = 1024 ** 3


def disk_usage(path):
    """Return (total_gb, used_gb, free_gb) for the filesystem containing path."""
    usage = shutil.disk_usage(path)
    return (
        usage.total / BYTES_PER_GB,
        usage.used / BYTES_PER_GB,
        usage.free / BYTES_PER_GB,
    )


def human_size(num_bytes):
    """Format a byte count into a human-readable string (e.g., 5.0 MB)."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size:.1f} TB"


def _iter_file_sizes(path):
    """Yield (size_in_bytes, filepath) for accessible files under path."""
    for root, _, filenames in os.walk(path):
        for name in filenames:
            filepath = os.path.join(root, name)
            try:
                size = os.path.getsize(filepath)
            except (PermissionError, FileNotFoundError, OSError):
                # Skip protected system files or broken symlinks.
                continue
            yield size, filepath


def folder_size(path):
    """Return the total size in bytes of all accessible files inside path."""
    return sum(size for size, _ in _iter_file_sizes(path))


def largest_files(path, n=5):
    """Return up to n largest files under path as [(size, filepath), ...], largest first."""
    files = list(_iter_file_sizes(path))
    files.sort(key=lambda item: item[0], reverse=True)
    return files[:n]


def append_log(log_path, timestamp, free_pct, scanned_size_bytes):
    """Append a one-line health summary to log_path."""
    line = (
        f"{timestamp:%Y-%m-%d %H:%M:%S} | "
        f"Free disk: {free_pct:.1f}% | "
        f"Folder size: {human_size(scanned_size_bytes)}\n"
    )
    with open(log_path, "a", encoding="utf-8") as log_file:
        log_file.write(line)


def print_report(target_path, timestamp, disk_stats, scanned_size, top_files):
    """Print a formatted health report to the console."""
    total_gb, used_gb, free_gb = disk_stats
    free_pct = (free_gb / total_gb * 100.0) if total_gb else 0.0

    print("\n" + "=" * 56)
    print(f"System Health Report - {timestamp:%Y-%m-%d %H:%M:%S}")
    print("=" * 56)
    print(f"Scanned folder : {os.path.abspath(target_path)}")
    print(
        f"Disk usage     : {used_gb:.1f} GB used / {total_gb:.1f} GB total "
        f"({free_gb:.1f} GB free, {free_pct:.1f}%)"
    )
    print(f"Folder size    : {human_size(scanned_size)}")
    print("\nTop 5 Largest Files:")
    if not top_files:
        print("  (No accessible files found)")
    else:
        for index, (size, filepath) in enumerate(top_files, start=1):
            print(f"  {index}. {human_size(size):>10}  {filepath}")
    print("=" * 56 + "\n")


def main():
    user_input = input("Enter a folder path to scan (press Enter for current folder): ").strip()
    target_path = os.path.expanduser(user_input) if user_input else "."

    if not os.path.exists(target_path):
        print(f"Folder not found: '{target_path}'. Please check the path and try again.")
        return
    if not os.path.isdir(target_path):
        print(f"'{target_path}' is a file, not a folder. Please enter a folder path.")
        return

    now = datetime.now()
    disk_stats = disk_usage(target_path)
    total_gb, _, free_gb = disk_stats
    free_pct = (free_gb / total_gb * 100.0) if total_gb else 0.0

    scanned_size = folder_size(target_path)
    top_files = largest_files(target_path, 5)

    print_report(target_path, now, disk_stats, scanned_size, top_files)

    log_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "health_log.txt")
    append_log(log_path, now, free_pct, scanned_size)
    print(f"Summary appended to {log_path}")


if __name__ == "__main__":
    main()
