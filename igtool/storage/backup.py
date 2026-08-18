"""
Backup and restore functionality.
Credentials and secrets are NEVER included in backups.
"""
from __future__ import annotations

import json
import shutil
import zipfile
from datetime import datetime
from pathlib import Path
from typing import Optional

from sqlalchemy.orm import Session

from igtool.configuration.config import get_config
from igtool.database.database import get_db_path
from igtool.database.models import Campaign, Setting, TargetList, Template
from igtool.targeting.manager import get_target_usernames


def create_backup(session: Session, label: Optional[str] = None) -> Path:
    """
    Create a ZIP backup containing:
    - Campaign metadata (no credentials)
    - Target lists
    - Templates
    - Settings
    Returns the path to the created backup file.
    """
    cfg = get_config()
    timestamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
    name = f"igtool_backup_{timestamp}"
    if label:
        name = f"igtool_backup_{label}_{timestamp}"

    backup_path = cfg.backup_dir / f"{name}.zip"
    cfg.backup_dir.mkdir(parents=True, exist_ok=True)

    # Collect data
    data = {
        "backup_version": "1.0",
        "created_at": datetime.utcnow().isoformat(),
        "campaigns": [],
        "target_lists": [],
        "templates": [],
        "settings": [],
    }

    # Campaigns (strip credentials)
    for c in session.query(Campaign).all():
        data["campaigns"].append({
            "id": c.id,
            "name": c.name,
            "action": c.action,
            "status": c.status,
            "limit": c.limit,
            "processed_count": c.processed_count,
            "success_count": c.success_count,
            "failure_count": c.failure_count,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        })

    # Target lists
    for tl in session.query(TargetList).all():
        usernames = get_target_usernames(session, tl.id)
        data["target_lists"].append({
            "id": tl.id,
            "name": tl.name,
            "description": tl.description,
            "usernames": usernames,
        })

    # Templates
    for t in session.query(Template).all():
        data["templates"].append({
            "id": t.id,
            "name": t.name,
            "content": t.content,
            "description": t.description,
        })

    # Settings
    for s in session.query(Setting).all():
        # Never backup sensitive setting keys
        if "credential" not in s.key.lower() and "secret" not in s.key.lower():
            data["settings"].append({"key": s.key, "value": s.value})

    with zipfile.ZipFile(backup_path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("backup.json", json.dumps(data, indent=2, default=str))

    return backup_path


def restore_backup(session: Session, backup_path: Path) -> dict:
    """
    Restore from a backup ZIP.
    Returns a summary of restored items.
    Note: Does NOT overwrite existing records with the same name.
    Credentials are never included or restored.
    """
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found: {backup_path}")

    with zipfile.ZipFile(backup_path, "r") as zf:
        with zf.open("backup.json") as f:
            data = json.loads(f.read().decode("utf-8"))

    restored = {"templates": 0, "target_lists": 0, "settings": 0}

    # Restore templates
    existing_templates = {t.name for t in session.query(Template).all()}
    for td in data.get("templates", []):
        if td["name"] not in existing_templates:
            session.add(Template(
                name=td["name"],
                content=td["content"],
                description=td.get("description"),
            ))
            restored["templates"] += 1
    session.commit()

    # Restore target lists
    from igtool.targeting.manager import create_target_list, import_from_usernames
    existing_lists = {tl.name for tl in session.query(TargetList).all()}
    for tld in data.get("target_lists", []):
        if tld["name"] not in existing_lists:
            tl = create_target_list(session, tld["name"], tld.get("description"))
            import_from_usernames(session, tl.id, tld.get("usernames", []))
            restored["target_lists"] += 1

    # Restore settings
    for sd in data.get("settings", []):
        existing = session.query(Setting).filter_by(key=sd["key"]).first()
        if not existing:
            session.add(Setting(key=sd["key"], value=sd["value"]))
            restored["settings"] += 1
    session.commit()

    return restored


def list_backups() -> list[Path]:
    """Return all backup ZIP files sorted by date (newest first)."""
    cfg = get_config()
    backups = sorted(
        cfg.backup_dir.glob("igtool_backup_*.zip"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    return backups
