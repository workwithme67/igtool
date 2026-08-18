"""
Shared utility helpers for IGTool.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional


def format_datetime(dt: Optional[datetime]) -> str:
    """Format a datetime for display, or return 'N/A'."""
    if dt is None:
        return "N/A"
    return dt.strftime("%Y-%m-%d %H:%M:%S")


def format_percentage(value: float, total: float) -> str:
    """Format a ratio as a percentage string."""
    if total == 0:
        return "0.0%"
    return f"{value / total * 100:.1f}%"


def progress_bar(current: int, total: int, width: int = 20) -> str:
    """
    Return a simple ASCII progress bar.
    Example: ████████░░░░ 40%
    """
    if total == 0:
        return "░" * width + " 0%"
    filled = int(width * current / total)
    bar = "█" * filled + "░" * (width - filled)
    pct = int(current / total * 100)
    return f"{bar} {pct}%"


def truncate(text: str, max_len: int = 40) -> str:
    """Truncate text to max_len characters."""
    if len(text) <= max_len:
        return text
    return text[: max_len - 3] + "..."


def parse_usernames_from_text(text: str) -> list[str]:
    """
    Parse usernames from a multiline text input.
    Strips @, whitespace, and blank lines.
    """
    result = []
    for line in text.splitlines():
        u = line.strip().lstrip("@").strip()
        if u and not u.startswith("#"):
            result.append(u)
    return result


def chunks(lst: list, n: int):
    """Yield successive n-sized chunks from list."""
    for i in range(0, len(lst), n):
        yield lst[i : i + n]


def human_duration(seconds: float) -> str:
    """Convert seconds to a human-readable duration string."""
    if seconds < 60:
        return f"{seconds:.0f}s"
    elif seconds < 3600:
        return f"{seconds / 60:.1f}m"
    else:
        return f"{seconds / 3600:.1f}h"
