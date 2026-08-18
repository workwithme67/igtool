"""
Typer CLI commands for IGTool.
Supports both direct command invocation and interactive menu.
"""
from __future__ import annotations

from typing import Optional

import typer
from rich.console import Console
from rich.prompt import Prompt

app = typer.Typer(
    name="igtool",
    help="Instagram Campaign Management CLI",
    no_args_is_help=False,
    add_completion=False,
)
console = Console()

campaign_app = typer.Typer(help="Campaign management commands")
app.add_typer(campaign_app, name="campaign")


def _ensure_db():
    """Initialize DB and set up environment."""
    from igtool.database.database import init_db
    init_db()


# ─────────────────────────── Main menu ──────────────────────

@app.callback(invoke_without_command=True)
def main_menu(ctx: typer.Context):
    """Launch the interactive IGTool menu."""
    if ctx.invoked_subcommand is not None:
        return

    _ensure_db()

    from igtool.accounts.manager import get_active_account
    from igtool.cli.display import print_banner
    from igtool.cli.menu import (
        accounts_menu,
        backup_menu,
        campaigns_menu,
        logs_menu,
        stats_menu,
        target_lists_menu,
        templates_menu,
    )
    from igtool.database.database import get_session

    while True:
        with get_session() as session:
            active = get_active_account(session)
            username = active.username if active else None
            status = active.status if active else "NO ACCOUNT"

        print_banner(username, status)
        console.print("  [bold cyan]1[/bold cyan]  Accounts")
        console.print("  [bold cyan]2[/bold cyan]  Campaigns")
        console.print("  [bold cyan]3[/bold cyan]  Target Lists")
        console.print("  [bold cyan]4[/bold cyan]  Templates")
        console.print("  [bold cyan]5[/bold cyan]  Queue")
        console.print("  [bold cyan]6[/bold cyan]  Statistics")
        console.print("  [bold cyan]7[/bold cyan]  Logs")
        console.print("  [bold cyan]8[/bold cyan]  Backup / Restore")
        console.print("  [bold cyan]9[/bold cyan]  Settings")
        console.print("  [bold cyan]0[/bold cyan]  Exit\n")

        choice = Prompt.ask("Select option").strip()

        if choice == "0" or choice.upper() == "Q":
            console.print("[bold green]Goodbye![/bold green]")
            raise typer.Exit(0)
        elif choice == "1":
            accounts_menu()
        elif choice == "2":
            campaigns_menu()
        elif choice == "3":
            target_lists_menu()
        elif choice == "4":
            templates_menu()
        elif choice == "5":
            _queue_menu()
        elif choice == "6":
            stats_menu()
        elif choice == "7":
            logs_menu()
        elif choice == "8":
            backup_menu()
        elif choice == "9":
            console.print("[dim]Settings not yet implemented in this MVP.[/dim]")
        else:
            console.print("[red]Invalid option.[/red]")


def _queue_menu():
    from igtool.cli.display import print_info
    from igtool.database.database import get_session
    from igtool.queue.manager import get_queue

    with get_session() as session:
        queue = get_queue(session)
        if not queue:
            print_info("Queue is empty.")
        else:
            console.print("\n[bold]Campaign Queue[/bold]")
            for i, c in enumerate(queue, 1):
                console.print(f"  {i}. [{c.priority}] {c.name} (ID: {c.id})")
        Prompt.ask("\nPress Enter to continue", default="")


# ─────────────────────────── Direct Commands ────────────────

@app.command("accounts")
def accounts_cmd():
    """Open accounts management menu."""
    _ensure_db()
    from igtool.cli.menu import accounts_menu
    accounts_menu()


@app.command("targets")
def targets_cmd():
    """Open target lists menu."""
    _ensure_db()
    from igtool.cli.menu import target_lists_menu
    target_lists_menu()


@app.command("templates")
def templates_cmd():
    """Open templates menu."""
    _ensure_db()
    from igtool.cli.menu import templates_menu
    templates_menu()


@app.command("stats")
def stats_cmd():
    """Show statistics."""
    _ensure_db()
    from igtool.cli.menu import stats_menu
    stats_menu()


@app.command("logs")
def logs_cmd():
    """Show action logs."""
    _ensure_db()
    from igtool.cli.menu import logs_menu
    logs_menu()


@app.command("backup")
def backup_cmd():
    """Create a backup."""
    _ensure_db()
    from igtool.database.database import get_session
    from igtool.storage.backup import create_backup
    with get_session() as session:
        path = create_backup(session)
        console.print(f"[green]✓[/green] Backup created: {path}")


@app.command("restore")
def restore_cmd(backup_file: str = typer.Argument(..., help="Path to backup ZIP file")):
    """Restore from a backup ZIP file."""
    _ensure_db()
    from pathlib import Path
    from igtool.database.database import get_session
    from igtool.storage.backup import restore_backup
    with get_session() as session:
        result = restore_backup(session, Path(backup_file))
        console.print(f"[green]✓[/green] Restored: {result}")


@app.command("queue")
def queue_cmd():
    """Show campaign queue."""
    _ensure_db()
    _queue_menu()


# ─────────────────────────── Campaign sub-commands ──────────

@campaign_app.command("list")
def campaign_list():
    """List all campaigns."""
    _ensure_db()
    from igtool.campaigns.manager import list_campaigns
    from igtool.cli.display import campaigns_table
    from igtool.database.database import get_session
    with get_session() as session:
        campaigns = list_campaigns(session)
        console.print(campaigns_table(campaigns))


@campaign_app.command("create")
def campaign_create():
    """Launch campaign creation wizard."""
    _ensure_db()
    from igtool.cli.menu import campaigns_menu
    campaigns_menu()


@campaign_app.command("start")
def campaign_start(campaign_id: int = typer.Argument(..., help="Campaign ID")):
    """Start a campaign by ID."""
    _ensure_db()
    from igtool.cli.menu import _run_campaign
    from igtool.database.database import get_session
    with get_session() as session:
        _run_campaign(session, campaign_id)


@campaign_app.command("pause")
def campaign_pause(campaign_id: int = typer.Argument(..., help="Campaign ID")):
    """Pause a campaign."""
    _ensure_db()
    from igtool.campaigns.manager import transition_campaign
    from igtool.cli.display import print_success, print_error
    from igtool.database.database import get_session
    from igtool.database.models import CampaignStatus
    with get_session() as session:
        try:
            transition_campaign(session, campaign_id, CampaignStatus.PAUSED.value)
            print_success(f"Campaign {campaign_id} paused.")
        except ValueError as e:
            print_error(str(e))


@campaign_app.command("resume")
def campaign_resume(campaign_id: int = typer.Argument(..., help="Campaign ID")):
    """Resume an interrupted/paused campaign."""
    _ensure_db()
    from igtool.cli.menu import _run_campaign
    from igtool.database.database import get_session
    with get_session() as session:
        _run_campaign(session, campaign_id, resume=True)


@campaign_app.command("cancel")
def campaign_cancel(campaign_id: int = typer.Argument(..., help="Campaign ID")):
    """Cancel a campaign."""
    _ensure_db()
    from igtool.campaigns.manager import transition_campaign
    from igtool.cli.display import print_success, print_error
    from igtool.database.database import get_session
    from igtool.database.models import CampaignStatus
    with get_session() as session:
        try:
            transition_campaign(session, campaign_id, CampaignStatus.CANCELLED.value)
            print_success(f"Campaign {campaign_id} cancelled.")
        except ValueError as e:
            print_error(str(e))
