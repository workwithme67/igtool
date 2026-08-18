"""
Rich display helpers for IGTool CLI.
"""
from __future__ import annotations

from datetime import datetime
from typing import Optional

from rich import print as rprint
from rich.console import Console
from rich.panel import Panel
from rich.progress import BarColumn, Progress, SpinnerColumn, TextColumn, TimeElapsedColumn
from rich.table import Table
from rich.text import Text

from igtool.accounts.manager import get_active_account_id
from igtool.utils.helpers import format_datetime, truncate

console = Console()


# ─────────────────────────── Banner ─────────────────────────

def print_banner(account_username: Optional[str] = None, status: str = "READY") -> None:
    account_str = f"@{account_username}" if account_username else "No account selected"
    content = (
        f"[bold cyan]Account:[/bold cyan] {account_str}\n"
        f"[bold cyan]Status:[/bold cyan]  [green]{status}[/green]"
    )
    console.print(Panel(
        content,
        title="[bold magenta]INSTAGRAM CAMPAIGN TOOL[/bold magenta]",
        border_style="cyan",
        padding=(1, 4),
    ))


def print_menu(options: list[tuple[str, str]], title: str = "Menu") -> None:
    """Print a numbered/lettered menu."""
    console.print(f"\n[bold yellow]{title}[/bold yellow]\n")
    for key, label in options:
        console.print(f"  [bold cyan]{key}[/bold cyan]  {label}")
    console.print()
    console.print("  [dim][B] Back  [H] Help  [Q] Quit[/dim]\n")


def print_error(message: str) -> None:
    console.print(f"[bold red]✗ Error:[/bold red] {message}")


def print_success(message: str) -> None:
    console.print(f"[bold green]✓[/bold green] {message}")


def print_warning(message: str) -> None:
    console.print(f"[bold yellow]⚠[/bold yellow] {message}")


def print_info(message: str) -> None:
    console.print(f"[cyan]ℹ[/cyan] {message}")


# ─────────────────────────── Tables ─────────────────────────

def accounts_table(accounts: list) -> Table:
    table = Table(title="Instagram Accounts", show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Username", style="bold")
    table.add_column("Display Name")
    table.add_column("Status")
    table.add_column("Provider")
    table.add_column("Last Used")

    status_colors = {
        "READY": "green",
        "SESSION_EXPIRED": "yellow",
        "SUSPENDED": "red",
        "DISABLED": "dim red",
        "UNKNOWN": "dim",
    }

    for i, a in enumerate(accounts, 1):
        color = status_colors.get(a.status, "white")
        table.add_row(
            str(i),
            f"@{a.username}",
            a.display_name or "-",
            f"[{color}]{a.status}[/{color}]",
            a.provider,
            format_datetime(a.last_used_at),
        )
    return table


def target_lists_table(lists: list, counts: dict[int, int]) -> Table:
    table = Table(title="Target Lists", show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Name", style="bold")
    table.add_column("Targets", justify="right")
    table.add_column("Description")

    for i, tl in enumerate(lists, 1):
        count = counts.get(tl.id, 0)
        table.add_row(
            str(i),
            tl.name,
            f"[green]{count}[/green]",
            tl.description or "-",
        )
    return table


def campaigns_table(campaigns: list) -> Table:
    table = Table(title="Campaigns", show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("ID", style="dim")
    table.add_column("Name", style="bold")
    table.add_column("Status")
    table.add_column("Action")
    table.add_column("Progress")
    table.add_column("Created")

    status_colors = {
        "DRAFT": "dim",
        "QUEUED": "yellow",
        "RUNNING": "green",
        "PAUSED": "yellow",
        "WAITING": "blue",
        "INTERRUPTED": "red",
        "COMPLETED": "bright_green",
        "FAILED": "red",
        "CANCELLED": "dim red",
    }

    for i, c in enumerate(campaigns, 1):
        color = status_colors.get(c.status, "white")
        progress = f"{c.processed_count}/{c.limit}"
        table.add_row(
            str(i),
            str(c.id),
            truncate(c.name, 30),
            f"[{color}]{c.status}[/{color}]",
            c.action,
            progress,
            format_datetime(c.created_at),
        )
    return table


def templates_table(templates: list) -> Table:
    table = Table(title="Templates", show_header=True, header_style="bold cyan")
    table.add_column("#", style="dim", width=4)
    table.add_column("Name", style="bold")
    table.add_column("Preview")
    table.add_column("Created")

    for i, t in enumerate(templates, 1):
        preview = truncate(t.content, 50)
        table.add_row(
            str(i),
            t.name,
            f"[dim]{preview}[/dim]",
            format_datetime(t.created_at),
        )
    return table


def logs_table(logs: list) -> Table:
    table = Table(title="Action Logs", show_header=True, header_style="bold cyan")
    table.add_column("Time", style="dim")
    table.add_column("Campaign", style="dim")
    table.add_column("Target", style="bold")
    table.add_column("Action")
    table.add_column("Status")
    table.add_column("Retries", justify="right")

    status_colors = {
        "SUCCESS": "green",
        "FAILED": "red",
        "SKIPPED": "yellow",
        "RETRY": "cyan",
        "AUTH": "magenta",
        "NETWORK": "blue",
        "DRY_RUN": "dim",
    }

    for log in logs:
        color = status_colors.get(log.status, "white")
        table.add_row(
            log.timestamp.strftime("%H:%M:%S"),
            str(log.campaign_id or "-"),
            f"@{log.target_username}" if log.target_username else "-",
            log.action,
            f"[{color}]{log.status}[/{color}]",
            str(log.retry_count),
        )
    return table


def stats_panel(stats: dict) -> Panel:
    lines = []
    for key, val in stats.items():
        if key in ("campaign_id", "status_breakdown"):
            continue
        label = key.replace("_", " ").title()
        if isinstance(val, float):
            lines.append(f"[cyan]{label}:[/cyan] [bold]{val:.1f}%[/bold]")
        elif isinstance(val, datetime):
            lines.append(f"[cyan]{label}:[/cyan] {format_datetime(val)}")
        else:
            lines.append(f"[cyan]{label}:[/cyan] [bold]{val}[/bold]")

    return Panel(
        "\n".join(lines),
        title="[bold magenta]Statistics[/bold magenta]",
        border_style="cyan",
    )


def dry_run_panel(result: dict) -> Panel:
    lines = [
        f"[bold yellow]⚠ DRY RUN — No external actions were performed.[/bold yellow]\n",
        f"[cyan]Total targets:[/cyan]        {result.get('total', 0)}",
        f"[cyan]Duplicates removed:[/cyan]   {result.get('duplicates_removed', 0)}",
        f"[cyan]Suppressed:[/cyan]           {result.get('suppressed', 0)}",
        f"[green bold]Eligible:[/green bold]             {result.get('eligible', 0)}",
    ]
    if result.get("previews"):
        lines.append("\n[bold]Message Previews:[/bold]")
        for p in result["previews"]:
            lines.append(f"  [dim]{p}[/dim]")

    return Panel(
        "\n".join(lines),
        title="[bold]DRY RUN RESULT[/bold]",
        border_style="yellow",
    )


def progress_panel(campaign, stats) -> str:
    """Return a Rich-formatted progress string."""
    from igtool.utils.helpers import progress_bar
    pct_bar = progress_bar(stats.processed, stats.total)
    return (
        f"[bold]Campaign:[/bold] {campaign.name}\n"
        f"[bold]Status:[/bold]   [green]{campaign.status}[/green]\n\n"
        f"[cyan]Targets:[/cyan]   {stats.total:>6}\n"
        f"[cyan]Processed:[/cyan] {stats.processed:>6}\n"
        f"[green]Success:[/green]   {stats.success:>6}\n"
        f"[red]Failed:[/red]    {stats.failed:>6}\n"
        f"[yellow]Skipped:[/yellow]   {stats.skipped:>6}\n\n"
        f"Progress: {pct_bar}"
    )
