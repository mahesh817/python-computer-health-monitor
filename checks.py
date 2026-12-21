"""Health check classes that return normalized OK, WARN, or FAIL results."""

import os
import shutil
import time
import warnings

warnings.filterwarnings("ignore", message="urllib3 v2 only supports OpenSSL")
import requests

from config import (
    BASE_DIR,
    DEFAULT_REQUEST_TIMEOUT_SECONDS,
    DEFAULT_WARN_RESPONSE_MS,
    resolve_path,
)


BYTES_PER_MB = 1024 ** 2
BYTES_PER_GB = 1024 ** 3
SECONDS_PER_DAY = 86400.0


def human_size(num_bytes):
    """Format a byte count into a human-readable string (e.g., 5.0 MB)."""
    size = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if size < 1024.0 or unit == "TB":
            return f"{size:.1f} {unit}" if unit != "B" else f"{int(size)} B"
        size /= 1024.0
    return f"{size:.1f} TB"


def _iter_files(path):
    """Yield (size_in_bytes, mtime, filepath) for accessible files under path."""
    for root, _, filenames in os.walk(path):
        for name in filenames:
            filepath = os.path.join(root, name)
            try:
                stat = os.stat(filepath)
            except (PermissionError, FileNotFoundError, OSError):
                # Skip protected system files or broken symlinks.
                continue
            yield stat.st_size, stat.st_mtime, filepath


def _format_thresholds(operator, warn_value, fail_value, unit):
    """Build a short threshold label such as 'warn >250 MB, fail >500 MB'."""
    parts = []
    if warn_value is not None:
        parts.append(f"warn {operator}{warn_value:g}{unit}")
    if fail_value is not None:
        parts.append(f"fail {operator}{fail_value:g}{unit}")
    return ", ".join(parts)


class Check:
    """Base class for all health checks."""

    def __init__(self, name):
        self.name = name

    @classmethod
    def from_config(cls, config):
        """Return a list of check instances built from the config dictionary."""
        raise NotImplementedError("Subclasses must implement from_config().")

    def make_result(self, status, detail):
        """Return the standard result dictionary shape for every check."""
        return {
            "name": self.name,
            "status": status,
            "detail": detail,
        }

    def run(self):
        """Run the check and return {'name': ..., 'status': ..., 'detail': ...}."""
        raise NotImplementedError("Subclasses must implement run().")


class DiskSpaceCheck(Check):
    """Check free disk space percentage on the filesystem containing a path."""

    def __init__(
        self,
        path=".",
        warn_free_percent=20,
        min_free_percent=10,
        base_dir=BASE_DIR,
    ):
        super().__init__(f"Disk Space ({path})")
        self.path = path
        self.resolved_path = resolve_path(path, base_dir)
        self.warn_free_percent = warn_free_percent
        self.min_free_percent = min_free_percent

    @classmethod
    def from_config(cls, config):
        base_dir = config.get("_base_dir", BASE_DIR)
        disk_path = config.get("disk_path", ".")
        min_free = config.get("min_free_percent", 10)
        warn_free = config.get("warn_free_percent", 20)
        return [
            cls(
                path=disk_path,
                warn_free_percent=warn_free,
                min_free_percent=min_free,
                base_dir=base_dir,
            )
        ]

    def run(self):
        if not os.path.exists(self.resolved_path):
            return self.make_result("FAIL", f"Path not found: {self.path}")

        try:
            usage = shutil.disk_usage(self.resolved_path)
        except OSError as exc:
            return self.make_result("FAIL", f"Could not read disk usage: {exc}")

        free_pct = (usage.free / usage.total * 100.0) if usage.total else 0.0
        free_gb = usage.free / BYTES_PER_GB
        total_gb = usage.total / BYTES_PER_GB

        # Evaluate FAIL before WARN so an impossible fail threshold always fails.
        if free_pct < self.min_free_percent:
            status = "FAIL"
        elif self.warn_free_percent is not None and free_pct < self.warn_free_percent:
            status = "WARN"
        else:
            status = "OK"

        limits = _format_thresholds("<", self.warn_free_percent, self.min_free_percent, "%")
        detail = f"{free_pct:.1f}% free ({free_gb:.1f} GB / {total_gb:.1f} GB, {limits})"
        return self.make_result(status, detail)


class FolderSizeCheck(Check):
    """Check total size of all accessible files inside a watched folder."""

    def __init__(
        self,
        path,
        warn_folder_mb=250,
        max_folder_mb=500,
        base_dir=BASE_DIR,
    ):
        super().__init__(f"Folder Size ({path})")
        self.path = path
        self.resolved_path = resolve_path(path, base_dir)
        self.warn_folder_mb = warn_folder_mb
        self.max_folder_mb = max_folder_mb

    @classmethod
    def from_config(cls, config):
        base_dir = config.get("_base_dir", BASE_DIR)
        folders = config.get("folders", [])
        warn_mb = config.get("warn_folder_mb", 250)
        max_mb = config.get("max_folder_mb", 500)
        return [
            cls(
                path=folder,
                warn_folder_mb=warn_mb,
                max_folder_mb=max_mb,
                base_dir=base_dir,
            )
            for folder in folders
        ]

    def run(self):
        if not os.path.exists(self.resolved_path):
            return self.make_result("FAIL", f"Folder not found: {self.path}")
        if not os.path.isdir(self.resolved_path):
            return self.make_result("FAIL", f"Not a folder: {self.path}")

        total_bytes = sum(size for size, _, _ in _iter_files(self.resolved_path))
        total_mb = total_bytes / BYTES_PER_MB

        if total_mb > self.max_folder_mb:
            status = "FAIL"
        elif self.warn_folder_mb is not None and total_mb > self.warn_folder_mb:
            status = "WARN"
        else:
            status = "OK"

        limits = _format_thresholds(">", self.warn_folder_mb, self.max_folder_mb, " MB")
        detail = f"{human_size(total_bytes)} ({limits})"
        return self.make_result(status, detail)


class LargeFileCheck(Check):
    """Check whether the largest file in a watched folder crosses a size threshold."""

    def __init__(
        self,
        path,
        warn_file_mb=50,
        max_file_mb=100,
        base_dir=BASE_DIR,
    ):
        super().__init__(f"Large File ({path})")
        self.path = path
        self.resolved_path = resolve_path(path, base_dir)
        self.warn_file_mb = warn_file_mb
        self.max_file_mb = max_file_mb

    @classmethod
    def from_config(cls, config):
        base_dir = config.get("_base_dir", BASE_DIR)
        folders = config.get("folders", [])
        warn_mb = config.get("warn_file_mb", 50)
        max_mb = config.get("max_file_mb", 100)
        return [
            cls(
                path=folder,
                warn_file_mb=warn_mb,
                max_file_mb=max_mb,
                base_dir=base_dir,
            )
            for folder in folders
        ]

    def run(self):
        if not os.path.exists(self.resolved_path):
            return self.make_result("FAIL", f"Folder not found: {self.path}")
        if not os.path.isdir(self.resolved_path):
            return self.make_result("FAIL", f"Not a folder: {self.path}")

        largest_size = -1
        largest_path = None
        for size, _, filepath in _iter_files(self.resolved_path):
            if size > largest_size:
                largest_size = size
                largest_path = filepath

        if largest_path is None:
            return self.make_result("OK", "No accessible files found")

        size_mb = largest_size / BYTES_PER_MB
        if size_mb > self.max_file_mb:
            status = "FAIL"
        elif self.warn_file_mb is not None and size_mb > self.warn_file_mb:
            status = "WARN"
        else:
            status = "OK"

        rel_path = os.path.relpath(largest_path, self.resolved_path)
        limits = _format_thresholds(">", self.warn_file_mb, self.max_file_mb, " MB")
        detail = f"{rel_path} is {human_size(largest_size)} ({limits})"
        return self.make_result(status, detail)


class FileAgeCheck(Check):
    """Warn if a backup folder has no files newer than warn_age_days."""

    def __init__(
        self,
        path,
        warn_age_days=7,
        fail_age_days=30,
        base_dir=BASE_DIR,
    ):
        super().__init__(f"File Age ({path})")
        self.path = path
        self.resolved_path = resolve_path(path, base_dir)
        self.warn_age_days = warn_age_days
        self.fail_age_days = fail_age_days

    @classmethod
    def from_config(cls, config):
        backup_folder = config.get("backup_folder")
        if not backup_folder:
            return []
        base_dir = config.get("_base_dir", BASE_DIR)
        warn_days = config.get("warn_backup_age_days", 7)
        fail_days = config.get("fail_backup_age_days", 30)
        return [
            cls(
                path=backup_folder,
                warn_age_days=warn_days,
                fail_age_days=fail_days,
                base_dir=base_dir,
            )
        ]

    def run(self):
        if not os.path.exists(self.resolved_path):
            return self.make_result("FAIL", f"Backup folder not found: {self.path}")
        if not os.path.isdir(self.resolved_path):
            return self.make_result("FAIL", f"Not a folder: {self.path}")

        newest_mtime = None
        newest_path = None
        for _, mtime, filepath in _iter_files(self.resolved_path):
            if newest_mtime is None or mtime > newest_mtime:
                newest_mtime = mtime
                newest_path = filepath

        if newest_path is None:
            return self.make_result("WARN", "No accessible files found in backup folder")

        age_days = max(0.0, (time.time() - newest_mtime) / SECONDS_PER_DAY)
        if self.fail_age_days is not None and age_days > self.fail_age_days:
            status = "FAIL"
        elif age_days > self.warn_age_days:
            status = "WARN"
        else:
            status = "OK"

        rel_path = os.path.relpath(newest_path, self.resolved_path)
        limits = _format_thresholds(">", self.warn_age_days, self.fail_age_days, "d")
        detail = f"newest file {rel_path} is {age_days:.1f} days old ({limits})"
        return self.make_result(status, detail)


def _clean_connection_error(exc):
    """Turn a verbose requests ConnectionError into a short, readable reason."""
    text = str(exc)
    if any(
        marker in text
        for marker in (
            "NameResolutionError",
            "nodename nor servname",
            "Name or service not known",
            "getaddrinfo failed",
        )
    ):
        return "Connection failed: could not resolve hostname"
    if "ConnectionRefusedError" in text or "Connection refused" in text:
        return "Connection failed: connection refused"
    if "SSLError" in text:
        return "Connection failed: SSL/TLS error"
    first_line = text.splitlines()[0] if text else "host unreachable"
    return f"Connection failed: {first_line[:120]}"


class WebsiteCheck(Check):
    """Check whether a website responds with 2xx within the response-time limit."""

    USER_AGENT = "python-computer-health-monitor/1.0"

    def __init__(
        self,
        url,
        timeout_seconds=DEFAULT_REQUEST_TIMEOUT_SECONDS,
        warn_response_ms=DEFAULT_WARN_RESPONSE_MS,
        expected_text="",
    ):
        super().__init__(f"Website ({url})")
        self.url = url
        self.timeout_seconds = timeout_seconds
        self.warn_response_ms = warn_response_ms
        self.expected_text = expected_text or ""
        self.last_record = None

    @classmethod
    def from_config(cls, config):
        sites = config.get("sites", [])
        timeout_seconds = config.get(
            "request_timeout_seconds", DEFAULT_REQUEST_TIMEOUT_SECONDS
        )
        warn_response_ms = config.get("warn_response_ms", DEFAULT_WARN_RESPONSE_MS)

        checks = []
        for entry in sites:
            if isinstance(entry, str):
                url = entry.strip()
                expected_text = ""
            else:
                url = entry["url"].strip()
                expected_text = entry.get("expected_text") or ""
            checks.append(
                cls(
                    url=url,
                    timeout_seconds=timeout_seconds,
                    warn_response_ms=warn_response_ms,
                    expected_text=expected_text,
                )
            )
        return checks

    def to_csv_row(self, timestamp):
        """Return [timestamp, url, status_code, response_ms, status] for uptime.csv."""
        if self.last_record is None:
            return None
        code = self.last_record["status_code"]
        return [
            timestamp,
            self.last_record["url"],
            "" if code is None else code,
            f"{self.last_record['response_ms']:.1f}",
            self.last_record["status"],
        ]

    def run(self):
        start = time.perf_counter()
        status_code = None

        try:
            response = requests.get(
                self.url,
                timeout=self.timeout_seconds,
                headers={"User-Agent": self.USER_AGENT},
            )
            response_ms = (time.perf_counter() - start) * 1000.0
            status_code = response.status_code

            if not (200 <= status_code < 300):
                status = "FAIL"
                reason = response.reason or "HTTP error"
                detail = f"HTTP {status_code} {reason} ({response_ms:.0f} ms)"
            elif self.expected_text and self.expected_text not in response.text:
                status = "FAIL"
                detail = (
                    f"HTTP {status_code}, missing expected text "
                    f"'{self.expected_text}' ({response_ms:.0f} ms)"
                )
            elif (
                self.warn_response_ms is not None
                and response_ms > self.warn_response_ms
            ):
                status = "WARN"
                detail = (
                    f"HTTP {status_code} slow ({response_ms:.0f} ms, "
                    f"warn >{self.warn_response_ms:g} ms)"
                )
            else:
                status = "OK"
                detail = f"HTTP {status_code} ({response_ms:.0f} ms)"

        except requests.exceptions.Timeout:
            response_ms = (time.perf_counter() - start) * 1000.0
            status = "FAIL"
            detail = f"Timed out after {self.timeout_seconds:g}s ({response_ms:.0f} ms)"

        except requests.exceptions.ConnectionError as exc:
            response_ms = (time.perf_counter() - start) * 1000.0
            status = "FAIL"
            detail = f"{_clean_connection_error(exc)} ({response_ms:.0f} ms)"

        except requests.exceptions.RequestException as exc:
            response_ms = (time.perf_counter() - start) * 1000.0
            status_code = getattr(exc.response, "status_code", None)
            status = "FAIL"
            detail = f"Request failed: {exc}"

        self.last_record = {
            "url": self.url,
            "status_code": status_code,
            "response_ms": round(response_ms, 1),
            "status": status,
        }
        return self.make_result(status, detail)


def _all_check_subclasses(base_cls=Check):
    """Recursively yield all subclasses of base_cls."""
    for subclass in base_cls.__subclasses__():
        yield subclass
        yield from _all_check_subclasses(subclass)


def build_checks(config):
    """Build check instances from every Check subclass registered in this module."""
    checks = []
    for check_cls in _all_check_subclasses(Check):
        checks.extend(check_cls.from_config(config))
    return checks
