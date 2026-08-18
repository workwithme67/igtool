"""
Deduplication utilities for target lists.
"""
from __future__ import annotations

from collections import Counter


def deduplicate_usernames(usernames: list[str]) -> tuple[list[str], int]:
    """
    Deduplicate a list of usernames (case-insensitive).
    Returns (deduplicated_list, count_removed).
    """
    seen: set[str] = set()
    result: list[str] = []
    for u in usernames:
        key = u.strip().lower()
        if key and key not in seen:
            seen.add(key)
            result.append(u.strip())
    removed = len(usernames) - len(result)
    return result, removed


def apply_suppression(
    usernames: list[str], suppressed: set[str]
) -> tuple[list[str], int]:
    """
    Filter out suppressed usernames.
    Returns (eligible_list, count_suppressed).
    suppressed must be a set of lowercase usernames.
    """
    eligible = [u for u in usernames if u.strip().lower() not in suppressed]
    count = len(usernames) - len(eligible)
    return eligible, count


def find_duplicates(usernames: list[str]) -> list[str]:
    """Return a list of usernames that appear more than once."""
    counts = Counter(u.strip().lower() for u in usernames if u.strip())
    return [u for u, c in counts.items() if c > 1]
