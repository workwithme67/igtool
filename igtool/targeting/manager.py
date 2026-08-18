"""
Target list manager: CRUD, import/export, deduplication, suppression.
"""
from __future__ import annotations

import csv
import io
import json
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from igtool.database.models import SuppressionEntry, Target, TargetList
from igtool.security.security import sanitize_username, validate_username
from igtool.targeting.deduplication import apply_suppression, deduplicate_usernames


# ─────────────────────────── Target Lists ───────────────────

def create_target_list(
    session: Session, name: str, description: Optional[str] = None
) -> TargetList:
    """Create an empty target list."""
    tl = TargetList(name=name.strip(), description=description)
    session.add(tl)
    session.commit()
    session.refresh(tl)
    return tl


def list_target_lists(session: Session) -> list[TargetList]:
    return session.query(TargetList).order_by(TargetList.name).all()


def get_target_list(session: Session, list_id: int) -> Optional[TargetList]:
    return session.get(TargetList, list_id)


def rename_target_list(session: Session, list_id: int, new_name: str) -> bool:
    tl = get_target_list(session, list_id)
    if not tl:
        return False
    tl.name = new_name.strip()
    session.commit()
    return True


def delete_target_list(session: Session, list_id: int) -> bool:
    tl = get_target_list(session, list_id)
    if not tl:
        return False
    session.delete(tl)
    session.commit()
    return True


def get_target_count(session: Session, list_id: int) -> int:
    return session.query(Target).filter_by(target_list_id=list_id).count()


# ─────────────────────────── Targets ────────────────────────

def add_target(
    session: Session, list_id: int, username: str
) -> Optional[Target]:
    """Add a single target to a list. Returns None if duplicate."""
    username = sanitize_username(username)
    if not validate_username(username):
        return None
    existing = (
        session.query(Target)
        .filter_by(target_list_id=list_id, username=username)
        .first()
    )
    if existing:
        return None
    t = Target(target_list_id=list_id, username=username)
    session.add(t)
    session.commit()
    return t


def remove_target(session: Session, list_id: int, username: str) -> bool:
    username = sanitize_username(username)
    t = (
        session.query(Target)
        .filter_by(target_list_id=list_id, username=username)
        .first()
    )
    if not t:
        return False
    session.delete(t)
    session.commit()
    return True


def get_targets(
    session: Session,
    list_id: int,
    offset: int = 0,
    limit: Optional[int] = None,
) -> list[Target]:
    """Return targets for a list, with optional pagination."""
    query = (
        session.query(Target)
        .filter_by(target_list_id=list_id)
        .order_by(Target.id)
        .offset(offset)
    )
    if limit is not None:
        query = query.limit(limit)
    return query.all()


def get_target_usernames(session: Session, list_id: int) -> list[str]:
    """Return all usernames in a list (no ORM overhead)."""
    rows = (
        session.query(Target.username)
        .filter_by(target_list_id=list_id)
        .order_by(Target.id)
        .all()
    )
    return [r[0] for r in rows]


def search_targets(session: Session, list_id: int, query_str: str) -> list[Target]:
    return (
        session.query(Target)
        .filter(
            Target.target_list_id == list_id,
            Target.username.ilike(f"%{query_str}%"),
        )
        .all()
    )


# ─────────────────────────── Import / Export ────────────────

def import_from_csv(
    session: Session, list_id: int, file_path: Path
) -> tuple[int, int]:
    """
    Import usernames from a CSV file.
    First column is treated as username (header skipped if non-numeric).
    Returns (added, skipped).
    """
    added = skipped = 0
    with open(file_path, newline="", encoding="utf-8") as f:
        reader = csv.reader(f)
        for i, row in enumerate(reader):
            if not row:
                continue
            username = row[0].strip().lstrip("@")
            if i == 0 and not validate_username(username):
                continue  # Skip header
            result = add_target(session, list_id, username)
            if result:
                added += 1
            else:
                skipped += 1
    return added, skipped


def import_from_txt(
    session: Session, list_id: int, file_path: Path
) -> tuple[int, int]:
    """
    Import usernames from a plain-text file (one per line).
    Returns (added, skipped).
    """
    added = skipped = 0
    with open(file_path, encoding="utf-8") as f:
        for line in f:
            username = line.strip().lstrip("@")
            if not username or username.startswith("#"):
                continue
            result = add_target(session, list_id, username)
            if result:
                added += 1
            else:
                skipped += 1
    return added, skipped


def import_from_usernames(
    session: Session, list_id: int, usernames: list[str]
) -> tuple[int, int]:
    """Bulk import from a list of username strings."""
    added = skipped = 0
    for u in usernames:
        result = add_target(session, list_id, u)
        if result:
            added += 1
        else:
            skipped += 1
    return added, skipped


def export_to_csv(session: Session, list_id: int) -> str:
    """Return CSV content as a string."""
    usernames = get_target_usernames(session, list_id)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(["username"])
    for u in usernames:
        writer.writerow([u])
    return output.getvalue()


def export_to_json(session: Session, list_id: int) -> str:
    """Return JSON content as a string."""
    tl = get_target_list(session, list_id)
    usernames = get_target_usernames(session, list_id)
    data = {
        "list_name": tl.name if tl else "unknown",
        "count": len(usernames),
        "usernames": usernames,
    }
    return json.dumps(data, indent=2)


def deduplicate_list(session: Session, list_id: int) -> int:
    """
    Remove duplicate usernames from a list in-place.
    Returns the number of duplicates removed.
    """
    usernames = get_target_usernames(session, list_id)
    _, removed = deduplicate_usernames(usernames)

    if removed == 0:
        return 0

    # Rebuild: delete all and re-insert unique
    session.query(Target).filter_by(target_list_id=list_id).delete()
    session.commit()

    unique, _ = deduplicate_usernames(usernames)
    for u in unique:
        session.add(Target(target_list_id=list_id, username=u))
    session.commit()
    return removed


def merge_lists(
    session: Session, source_ids: list[int], dest_id: int
) -> tuple[int, int]:
    """
    Merge all targets from source lists into dest_id (deduplicates).
    Returns (added, skipped).
    """
    added = skipped = 0
    for src_id in source_ids:
        usernames = get_target_usernames(session, src_id)
        a, s = import_from_usernames(session, dest_id, usernames)
        added += a
        skipped += s
    return added, skipped


# ─────────────────────────── Suppression ────────────────────

def add_to_suppression(
    session: Session, username: str, reason: Optional[str] = None
) -> bool:
    username = sanitize_username(username)
    if not validate_username(username):
        return False
    existing = session.query(SuppressionEntry).filter_by(username=username).first()
    if existing:
        return False
    session.add(SuppressionEntry(username=username, reason=reason))
    session.commit()
    return True


def remove_from_suppression(session: Session, username: str) -> bool:
    username = sanitize_username(username)
    entry = session.query(SuppressionEntry).filter_by(username=username).first()
    if not entry:
        return False
    session.delete(entry)
    session.commit()
    return True


def get_suppression_set(session: Session) -> set[str]:
    """Return a set of suppressed usernames (lowercase)."""
    rows = session.query(SuppressionEntry.username).all()
    return {r[0].lower() for r in rows}


def get_suppression_list(session: Session) -> list[SuppressionEntry]:
    return session.query(SuppressionEntry).order_by(SuppressionEntry.username).all()


def import_suppression_from_list(
    session: Session, usernames: list[str]
) -> tuple[int, int]:
    added = skipped = 0
    for u in usernames:
        if add_to_suppression(session, u):
            added += 1
        else:
            skipped += 1
    return added, skipped


def get_eligible_targets(
    session: Session, list_id: int, campaign_limit: int = 0
) -> tuple[list[str], dict]:
    """
    Full pipeline: Load → Deduplicate → Suppress → Limit.
    Returns (eligible_usernames, stats_dict).
    """
    all_usernames = get_target_usernames(session, list_id)
    total = len(all_usernames)

    deduped, dupes_removed = deduplicate_usernames(all_usernames)
    suppressed_set = get_suppression_set(session)
    eligible, suppressed_count = apply_suppression(deduped, suppressed_set)

    if campaign_limit and campaign_limit < len(eligible):
        eligible = eligible[:campaign_limit]

    stats = {
        "total": total,
        "duplicates_removed": dupes_removed,
        "suppressed": suppressed_count,
        "eligible": len(eligible),
    }
    return eligible, stats
