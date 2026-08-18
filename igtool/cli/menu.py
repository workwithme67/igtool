"""
Interactive CLI menu system for IGTool.
"""
from __future__ import annotations

from typing import Optional

from rich.console import Console
from rich.prompt import Confirm, Prompt

from igtool.cli.display import (
    accounts_table,
    campaigns_table,
    console,
    dry_run_panel,
    logs_table,
    print_banner,
    print_error,
    print_info,
    print_menu,
    print_success,
    print_warning,
    progress_panel,
    stats_panel,
    target_lists_table,
    templates_table,
)
from igtool.database.database import get_session


def _get_choice(prompt: str = "Enter choice") -> str:
    return Prompt.ask(prompt).strip().upper()


# ─────────────────────────── Accounts Menu ──────────────────

def accounts_menu() -> None:
    from igtool.accounts.manager import (
        add_account,
        get_active_account,
        list_accounts,
        remove_account,
        select_account,
        update_account_status,
    )
    from igtool.database.models import AccountStatus

    with get_session() as session:
        while True:
            accs = list_accounts(session)
            console.print(accounts_table(accs))
            print_menu([
                ("A", "Add Account"),
                ("S", "Select Account"),
                ("D", "Delete Account"),
                ("R", "Re-authenticate (Mock)"),
                ("B", "Back"),
            ], title="Account Management")

            choice = _get_choice()
            if choice == "B":
                break
            elif choice == "Q":
                raise SystemExit(0)
            elif choice == "A":
                username = Prompt.ask("Instagram username").strip().lstrip("@")
                display = Prompt.ask("Display name (optional)", default=username)
                try:
                    acc = add_account(session, username, display_name=display)
                    print_success(f"Account @{acc.username} added (ID: {acc.id})")
                except ValueError as e:
                    print_error(str(e))
            elif choice == "S":
                if not accs:
                    print_warning("No accounts available. Add one first.")
                    continue
                idx = Prompt.ask("Enter account number to select")
                try:
                    idx = int(idx) - 1
                    if 0 <= idx < len(accs):
                        selected = select_account(session, accs[idx].id)
                        print_success(f"Selected @{selected.username}")
                    else:
                        print_error("Invalid selection.")
                except ValueError:
                    print_error("Please enter a number.")
            elif choice == "D":
                if not accs:
                    print_warning("No accounts to delete.")
                    continue
                idx = Prompt.ask("Enter account number to delete")
                try:
                    idx = int(idx) - 1
                    if 0 <= idx < len(accs):
                        if Confirm.ask(f"Delete @{accs[idx].username}?"):
                            remove_account(session, accs[idx].id)
                            print_success("Account removed.")
                    else:
                        print_error("Invalid selection.")
                except ValueError:
                    print_error("Please enter a number.")
            elif choice == "R":
                print_info("Mock re-authentication: session validated (no real API call).")
                if accs:
                    update_account_status(session, accs[0].id, AccountStatus.READY)


# ─────────────────────────── Target Lists Menu ──────────────

def target_lists_menu() -> None:
    from igtool.targeting.manager import (
        add_target,
        add_to_suppression,
        create_target_list,
        deduplicate_list,
        delete_target_list,
        get_eligible_targets,
        get_suppression_list,
        get_target_count,
        import_from_usernames,
        list_target_lists,
        remove_from_suppression,
        rename_target_list,
    )

    with get_session() as session:
        while True:
            lists = list_target_lists(session)
            counts = {tl.id: get_target_count(session, tl.id) for tl in lists}
            console.print(target_lists_table(lists, counts))
            print_menu([
                ("C", "Create List"),
                ("A", "Add Targets"),
                ("I", "Import Usernames (paste)"),
                ("D", "Deduplicate List"),
                ("E", "Export List (preview)"),
                ("S", "Suppression List"),
                ("X", "Delete List"),
                ("B", "Back"),
            ], title="Target Lists")

            choice = _get_choice()
            if choice == "B":
                break
            elif choice == "Q":
                raise SystemExit(0)
            elif choice == "C":
                name = Prompt.ask("List name")
                desc = Prompt.ask("Description (optional)", default="")
                tl = create_target_list(session, name, desc or None)
                print_success(f"Created list '{tl.name}' (ID: {tl.id})")
            elif choice == "A":
                if not lists:
                    print_warning("No lists. Create one first.")
                    continue
                idx = int(Prompt.ask("List number")) - 1
                if 0 <= idx < len(lists):
                    username = Prompt.ask("Username to add").strip().lstrip("@")
                    result = add_target(session, lists[idx].id, username)
                    if result:
                        print_success(f"Added @{username}")
                    else:
                        print_warning("Already exists or invalid username.")
            elif choice == "I":
                if not lists:
                    print_warning("No lists. Create one first.")
                    continue
                idx = int(Prompt.ask("List number")) - 1
                if 0 <= idx < len(lists):
                    console.print("[dim]Paste usernames (one per line), blank line to finish:[/dim]")
                    lines = []
                    while True:
                        line = input()
                        if not line.strip():
                            break
                        lines.append(line.strip().lstrip("@"))
                    added, skipped = import_from_usernames(session, lists[idx].id, lines)
                    print_success(f"Imported {added} targets, {skipped} skipped.")
            elif choice == "D":
                if not lists:
                    print_warning("No lists.")
                    continue
                idx = int(Prompt.ask("List number")) - 1
                if 0 <= idx < len(lists):
                    removed = deduplicate_list(session, lists[idx].id)
                    print_success(f"Removed {removed} duplicates.")
            elif choice == "E":
                if not lists:
                    print_warning("No lists.")
                    continue
                idx = int(Prompt.ask("List number")) - 1
                if 0 <= idx < len(lists):
                    eligible, stats = get_eligible_targets(session, lists[idx].id)
                    console.print(f"\n[bold]Eligible targets:[/bold] {stats['eligible']}")
                    console.print(f"[dim]Duplicates removed: {stats['duplicates_removed']}, Suppressed: {stats['suppressed']}[/dim]")
                    for u in eligible[:10]:
                        console.print(f"  @{u}")
                    if len(eligible) > 10:
                        console.print(f"  [dim]... and {len(eligible) - 10} more[/dim]")
            elif choice == "S":
                suppression_menu(session)
            elif choice == "X":
                if not lists:
                    print_warning("No lists.")
                    continue
                idx = int(Prompt.ask("List number")) - 1
                if 0 <= idx < len(lists):
                    if Confirm.ask(f"Delete list '{lists[idx].name}'?"):
                        delete_target_list(session, lists[idx].id)
                        print_success("List deleted.")


def suppression_menu(session) -> None:
    from igtool.targeting.manager import (
        add_to_suppression,
        get_suppression_list,
        remove_from_suppression,
    )

    while True:
        entries = get_suppression_list(session)
        console.print(f"\n[bold]Suppression List[/bold] ({len(entries)} entries)")
        for e in entries[:20]:
            console.print(f"  [dim]@{e.username}[/dim] — {e.reason or '-'}")
        if len(entries) > 20:
            console.print(f"  [dim]... and {len(entries) - 20} more[/dim]")

        print_menu([
            ("A", "Add username"),
            ("R", "Remove username"),
            ("B", "Back"),
        ], title="Suppression List")

        choice = _get_choice()
        if choice == "B":
            break
        elif choice == "A":
            username = Prompt.ask("Username to suppress").strip().lstrip("@")
            reason = Prompt.ask("Reason (optional)", default="")
            if add_to_suppression(session, username, reason or None):
                print_success(f"@{username} added to suppression list.")
            else:
                print_warning("Already suppressed or invalid username.")
        elif choice == "R":
            username = Prompt.ask("Username to remove").strip().lstrip("@")
            if remove_from_suppression(session, username):
                print_success(f"@{username} removed from suppression list.")
            else:
                print_warning("Username not found in suppression list.")


# ─────────────────────────── Templates Menu ─────────────────

def templates_menu() -> None:
    from igtool.messaging.templates import (
        create_template,
        delete_template,
        duplicate_template,
        list_templates,
        preview_template,
        update_template,
    )

    with get_session() as session:
        while True:
            tmpls = list_templates(session)
            console.print(templates_table(tmpls))
            print_menu([
                ("C", "Create Template"),
                ("E", "Edit Template"),
                ("P", "Preview Template"),
                ("D", "Duplicate Template"),
                ("X", "Delete Template"),
                ("B", "Back"),
            ], title="Templates")

            choice = _get_choice()
            if choice == "B":
                break
            elif choice == "Q":
                raise SystemExit(0)
            elif choice == "C":
                name = Prompt.ask("Template name")
                console.print("[dim]Enter message content (blank line to finish):[/dim]")
                console.print("[dim]Variables: {username}, {campaign}, {keyword}[/dim]")
                lines = []
                while True:
                    line = input()
                    if not line:
                        break
                    lines.append(line)
                content = "\n".join(lines)
                try:
                    t = create_template(session, name, content)
                    print_success(f"Template '{t.name}' created (ID: {t.id})")
                except ValueError as e:
                    print_error(str(e))
            elif choice == "P":
                if not tmpls:
                    print_warning("No templates.")
                    continue
                idx = int(Prompt.ask("Template number")) - 1
                if 0 <= idx < len(tmpls):
                    preview = preview_template(tmpls[idx])
                    console.print(f"\n[bold]Preview:[/bold]\n[dim]{preview}[/dim]\n")
            elif choice == "D":
                if not tmpls:
                    print_warning("No templates.")
                    continue
                idx = int(Prompt.ask("Template number to duplicate")) - 1
                if 0 <= idx < len(tmpls):
                    dup = duplicate_template(session, tmpls[idx].id)
                    print_success(f"Duplicated as '{dup.name}'")
            elif choice == "X":
                if not tmpls:
                    print_warning("No templates.")
                    continue
                idx = int(Prompt.ask("Template number to delete")) - 1
                if 0 <= idx < len(tmpls):
                    if Confirm.ask(f"Delete template '{tmpls[idx].name}'?"):
                        delete_template(session, tmpls[idx].id)
                        print_success("Template deleted.")


# ─────────────────────────── Campaigns Menu ─────────────────

def campaigns_menu() -> None:
    from igtool.campaigns.manager import (
        get_campaign,
        get_interrupted_campaigns,
        list_campaigns,
        transition_campaign,
    )
    from igtool.campaigns.engine import CampaignEngine, EngineStats
    from igtool.database.models import CampaignStatus
    from igtool.queue.manager import enqueue_campaign

    with get_session() as session:
        # Check for interrupted campaigns on entry
        interrupted = get_interrupted_campaigns(session)
        if interrupted:
            print_warning(f"{len(interrupted)} interrupted campaign(s) detected.")
            for ic in interrupted:
                console.print(
                    f"  [yellow]Campaign: {ic.name} | Processed: {ic.processed_count}/{ic.limit}[/yellow]"
                )
            if Confirm.ask("Resume the first interrupted campaign?"):
                _run_campaign(session, interrupted[0].id, resume=True)

        while True:
            campaigns = list_campaigns(session)
            console.print(campaigns_table(campaigns))
            print_menu([
                ("C", "Create Campaign"),
                ("S", "Start Campaign"),
                ("P", "Pause Campaign"),
                ("R", "Resume Campaign"),
                ("X", "Cancel Campaign"),
                ("D", "Dry Run"),
                ("Q", "Queue Campaign"),
                ("B", "Back"),
            ], title="Campaigns")

            choice = _get_choice()
            if choice == "B":
                break
            elif choice == "C":
                _create_campaign_wizard(session)
            elif choice == "S":
                if not campaigns:
                    print_warning("No campaigns.")
                    continue
                idx = int(Prompt.ask("Campaign number to start")) - 1
                if 0 <= idx < len(campaigns):
                    _run_campaign(session, campaigns[idx].id)
            elif choice == "P":
                if not campaigns:
                    print_warning("No campaigns.")
                    continue
                idx = int(Prompt.ask("Campaign number to pause")) - 1
                if 0 <= idx < len(campaigns):
                    try:
                        transition_campaign(session, campaigns[idx].id, CampaignStatus.PAUSED.value)
                        print_success("Campaign paused.")
                    except ValueError as e:
                        print_error(str(e))
            elif choice == "R":
                if not campaigns:
                    print_warning("No campaigns.")
                    continue
                idx = int(Prompt.ask("Campaign number to resume")) - 1
                if 0 <= idx < len(campaigns):
                    _run_campaign(session, campaigns[idx].id, resume=True)
            elif choice == "X":
                if not campaigns:
                    print_warning("No campaigns.")
                    continue
                idx = int(Prompt.ask("Campaign number to cancel")) - 1
                if 0 <= idx < len(campaigns):
                    try:
                        transition_campaign(session, campaigns[idx].id, CampaignStatus.CANCELLED.value)
                        print_success("Campaign cancelled.")
                    except ValueError as e:
                        print_error(str(e))
            elif choice == "D":
                if not campaigns:
                    print_warning("No campaigns.")
                    continue
                idx = int(Prompt.ask("Campaign number for dry run")) - 1
                if 0 <= idx < len(campaigns):
                    engine = CampaignEngine(session)
                    try:
                        result = engine.run_dry_run(campaigns[idx].id)
                        console.print(dry_run_panel(result))
                    except ValueError as e:
                        print_error(str(e))
            elif choice == "Q":
                if not campaigns:
                    print_warning("No campaigns.")
                    continue
                idx = int(Prompt.ask("Campaign number to queue")) - 1
                if 0 <= idx < len(campaigns):
                    try:
                        enqueue_campaign(session, campaigns[idx].id)
                        print_success("Campaign queued.")
                    except ValueError as e:
                        print_error(str(e))


def _create_campaign_wizard(session) -> None:
    """9-step campaign creation wizard."""
    from igtool.accounts.manager import list_accounts
    from igtool.campaigns.manager import create_campaign
    from igtool.campaigns.models import CampaignCreate
    from igtool.database.models import ActionType, ExecutionMode
    from igtool.messaging.templates import list_templates
    from igtool.targeting.manager import list_target_lists, get_target_count

    console.print("\n[bold cyan]═══ Campaign Creation Wizard ═══[/bold cyan]\n")

    # Step 1: Name
    console.print("[dim]Step 1/9[/dim] Campaign name")
    name = Prompt.ask("Name")
    if not name.strip():
        print_error("Name cannot be empty.")
        return

    # Step 2: Account
    console.print("\n[dim]Step 2/9[/dim] Select account")
    accounts = list_accounts(session, active_only=True)
    if not accounts:
        print_warning("No active accounts. Creating without account assignment.")
        account_id = None
    else:
        console.print(accounts_table(accounts))
        idx = Prompt.ask("Account number (or Enter to skip)", default="0")
        try:
            idx = int(idx) - 1
            account_id = accounts[idx].id if 0 <= idx < len(accounts) else None
        except ValueError:
            account_id = None

    # Step 3: Target list
    console.print("\n[dim]Step 3/9[/dim] Select target list")
    lists = list_target_lists(session)
    if not lists:
        print_warning("No target lists available.")
        return
    for i, tl in enumerate(lists, 1):
        count = get_target_count(session, tl.id)
        console.print(f"  {i}. {tl.name} ({count} targets)")
    idx = Prompt.ask("List number")
    try:
        idx = int(idx) - 1
        target_list_id = lists[idx].id if 0 <= idx < len(lists) else None
    except ValueError:
        target_list_id = None

    # Step 4: Action
    console.print("\n[dim]Step 4/9[/dim] Select action")
    actions = [a.value for a in ActionType]
    for i, a in enumerate(actions, 1):
        console.print(f"  {i}. {a}")
    idx = Prompt.ask(f"Action number (1-{len(actions)})", default="1")
    try:
        action = actions[int(idx) - 1]
    except (ValueError, IndexError):
        action = ActionType.DM.value

    # Step 5: Template
    console.print("\n[dim]Step 5/9[/dim] Select template")
    templates = list_templates(session)
    template_id = None
    if templates:
        for i, t in enumerate(templates, 1):
            console.print(f"  {i}. {t.name}")
        idx = Prompt.ask("Template number (or Enter to skip)", default="0")
        try:
            idx = int(idx) - 1
            template_id = templates[idx].id if 0 <= idx < len(templates) else None
        except ValueError:
            pass

    # Step 6: Limit
    console.print("\n[dim]Step 6/9[/dim] Set limit")
    limit = Prompt.ask("Max targets to process", default="100")
    try:
        limit = int(limit)
    except ValueError:
        limit = 100

    # Step 7: Execution mode
    console.print("\n[dim]Step 7/9[/dim] Execution mode")
    modes = [m.value for m in ExecutionMode]
    for i, m in enumerate(modes, 1):
        console.print(f"  {i}. {m}")
    idx = Prompt.ask("Mode number", default="2")
    try:
        execution_mode = modes[int(idx) - 1]
    except (ValueError, IndexError):
        execution_mode = ExecutionMode.MANUAL_APPROVAL.value

    # Step 8: Preview
    console.print("\n[dim]Step 8/9[/dim] Preview")
    console.print(f"  [bold]Name:[/bold]           {name}")
    console.print(f"  [bold]Account ID:[/bold]     {account_id or 'None'}")
    console.print(f"  [bold]Target List:[/bold]    {target_list_id or 'None'}")
    console.print(f"  [bold]Action:[/bold]         {action}")
    console.print(f"  [bold]Template ID:[/bold]    {template_id or 'None'}")
    console.print(f"  [bold]Limit:[/bold]          {limit}")
    console.print(f"  [bold]Mode:[/bold]           {execution_mode}")

    # Step 9: Confirm
    console.print("\n[dim]Step 9/9[/dim] Confirm")
    if not Confirm.ask("Create this campaign?"):
        print_info("Campaign creation cancelled.")
        return

    data = CampaignCreate(
        name=name,
        account_id=account_id,
        target_list_id=target_list_id,
        action=action,
        template_id=template_id,
        limit=limit,
        execution_mode=execution_mode,
    )
    c = create_campaign(session, data)
    print_success(f"Campaign '{c.name}' created (ID: {c.id}, Status: DRAFT)")


def _run_campaign(session, campaign_id: int, resume: bool = False) -> None:
    """Run a campaign with live progress display."""
    import signal
    from igtool.campaigns.engine import CampaignEngine, EngineStats
    from igtool.campaigns.manager import get_campaign, transition_campaign
    from igtool.database.models import CampaignStatus
    from rich.live import Live

    campaign = get_campaign(session, campaign_id)
    if not campaign:
        print_error("Campaign not found.")
        return

    # Approval gate
    if campaign.execution_mode == "MANUAL_APPROVAL":
        console.print(f"\n[bold]Campaign:[/bold] {campaign.name}")
        console.print(f"[bold]Targets:[/bold]   {campaign.limit}")
        console.print(f"[bold]Action:[/bold]    {campaign.action}")
        if not Confirm.ask("\nStart campaign?"):
            print_info("Campaign start cancelled.")
            return

    engine = CampaignEngine(session)
    last_stats = EngineStats()

    def _progress_cb(stats: EngineStats):
        nonlocal last_stats
        last_stats = stats

    engine._progress_callback = _progress_cb

    # Handle Ctrl+C
    def _sigint_handler(sig, frame):
        console.print("\n[yellow]⚠ Interrupt received. Saving checkpoint...[/yellow]")
        engine.request_cancel()

    old_handler = signal.signal(signal.SIGINT, _sigint_handler)

    try:
        with Live(console=console, refresh_per_second=4) as live:
            def _update_live(stats: EngineStats):
                campaign_fresh = get_campaign(session, campaign_id)
                live.update(progress_panel(campaign_fresh, stats))

            engine._progress_callback = _update_live

            stats = engine.run(campaign_id, resume=resume)

        campaign = get_campaign(session, campaign_id)
        console.print(f"\n[bold green]✓ Campaign {campaign.status}[/bold green]")
        console.print(f"  Processed: {stats.processed} | Success: {stats.success} | Failed: {stats.failed} | Skipped: {stats.skipped}")
    finally:
        signal.signal(signal.SIGINT, old_handler)


# ─────────────────────────── Stats Menu ─────────────────────

def stats_menu() -> None:
    from igtool.statistics.analytics import get_global_stats, get_recent_activity

    with get_session() as session:
        stats = get_global_stats(session)
        console.print(stats_panel(stats))
        recent = get_recent_activity(session, limit=10)
        if recent:
            console.print("\n[bold]Recent Activity:[/bold]")
            for r in recent:
                console.print(
                    f"  [{r['status']}] @{r['target'] or '-'} — {r['action']} "
                    f"({r['timestamp'].strftime('%H:%M:%S')})"
                )
        Prompt.ask("\nPress Enter to continue", default="")


# ─────────────────────────── Logs Menu ──────────────────────

def logs_menu() -> None:
    from igtool.logging_system.logger import get_log_statuses, get_logs

    with get_session() as session:
        print_menu([
            ("A", "All logs"),
            ("S", "Filter by status"),
            ("B", "Back"),
        ], title="Logs")
        choice = _get_choice()
        if choice == "B":
            return
        elif choice == "S":
            statuses = get_log_statuses()
            for i, s in enumerate(statuses, 1):
                console.print(f"  {i}. {s}")
            idx = Prompt.ask("Status number")
            try:
                status_filter = statuses[int(idx) - 1]
            except (ValueError, IndexError):
                status_filter = None
            logs = get_logs(session, status_filter=status_filter)
        else:
            logs = get_logs(session)

        if logs:
            console.print(logs_table(logs))
        else:
            print_info("No logs found.")
        Prompt.ask("\nPress Enter to continue", default="")


# ─────────────────────────── Backup Menu ────────────────────

def backup_menu() -> None:
    from igtool.storage.backup import create_backup, list_backups, restore_backup

    with get_session() as session:
        while True:
            backups = list_backups()
            print_menu([
                ("B", "Create Backup"),
                ("R", "Restore Backup"),
                ("L", "List Backups"),
                ("X", "Back"),
            ], title="Backup / Restore")
            choice = _get_choice()
            if choice == "X" or choice == "B" and False:
                break
            elif choice == "B":
                label = Prompt.ask("Backup label (optional)", default="")
                path = create_backup(session, label=label or None)
                print_success(f"Backup created: {path.name}")
            elif choice == "L":
                if not backups:
                    print_info("No backups found.")
                else:
                    for i, b in enumerate(backups, 1):
                        size_kb = b.stat().st_size // 1024
                        console.print(f"  {i}. {b.name} ({size_kb} KB)")
            elif choice == "R":
                backups = list_backups()
                if not backups:
                    print_warning("No backups available.")
                    continue
                for i, b in enumerate(backups, 1):
                    console.print(f"  {i}. {b.name}")
                idx = Prompt.ask("Backup number to restore")
                try:
                    idx = int(idx) - 1
                    if 0 <= idx < len(backups):
                        if Confirm.ask(f"Restore from {backups[idx].name}?"):
                            result = restore_backup(session, backups[idx])
                            print_success(f"Restored: {result}")
                except (ValueError, FileNotFoundError) as e:
                    print_error(str(e))
            elif choice == "X":
                break
