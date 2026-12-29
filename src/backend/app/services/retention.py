import os
import time


def cutoff(setting: str, default_days: int) -> int:
    days = int(os.environ.get(setting, str(default_days)))
    if not 1 <= days <= 3650:
        raise ValueError(f"{setting} must be between 1 and 3650 days.")
    return int(time.time()) - days * 86400


def report_cutoff() -> int:
    return cutoff("REPORT_RETENTION_DAYS", 90)


def audit_cutoff() -> int:
    return cutoff("AUDIT_RETENTION_DAYS", 365)
