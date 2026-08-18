# IGTool — Instagram Campaign Management CLI

[![Python 3.9+](https://img.shields.io/badge/python-3.9%2B-blue.svg)](https://www.python.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Tests: 93 passed](https://img.shields.io/badge/tests-93%20passed-brightgreen.svg)]()

> A Python-based Instagram campaign management CLI built for **Termux on Android** (also runs on Linux, macOS, Windows).  
> Uses a **mock provider** so the full workflow runs offline — no real Instagram access required for development or testing.

---

## Table of Contents
- [Features](#features)
- [Requirements](#requirements)
- [Installation](#installation)
  - [Termux (Android)](#termux-android)
  - [Linux / macOS / Windows](#linux--macos--windows)
- [Quick Start](#quick-start)
- [CLI Commands](#cli-commands)
- [Example Workflow](#example-workflow)
- [Project Structure](#project-structure)
- [Database Location](#database-location)
- [Testing](#testing)
- [Security](#security)
- [Authorized API Integration](#authorized-api-integration)
- [Troubleshooting](#troubleshooting)

---

## Features

- 🔐 Secure multi-account management with **Fernet-encrypted** credential storage
- 📋 Target list management with CSV / TXT import & export
- 🧹 Automatic deduplication and suppression list filtering
- 📝 Message template engine with variable substitution (`{username}`, `{campaign}`, `{keyword}`)
- 🚀 Campaign creation wizard (9-step guided setup)
- 🔄 Full campaign lifecycle: `DRAFT → QUEUED → RUNNING → PAUSED → COMPLETED`
- 💾 Checkpoint / resume system for interrupted campaigns
- 📊 Real-time Rich terminal progress display
- 🧪 Dry run mode — preview targets & messages without executing any actions
- 📅 Campaign scheduling (APScheduler, persisted in SQLite)
- 📈 Per-campaign and global statistics
- 💾 ZIP backup & restore (credentials never included)
- ✅ 93-test suite using mock provider — runs entirely offline

---

## Requirements

| Requirement | Version |
|-------------|---------|
| Python | 3.9 or later |
| Platform | Termux (Android), Linux, macOS, Windows |
| Git | Any recent version |

---

## Installation

### Termux (Android)

```bash
# 1. Update packages and install Python + Git
pkg update && pkg upgrade
pkg install python git

# 2. Clone the repository
git clone https://github.com/workwithme67/igtool.git
cd igtool

# 3. Install IGTool and all dependencies
pip install -e ".[dev]"

# 4. Verify installation
igtool --help
```

> **Tip:** Run `termux-setup-storage` once if you want to access phone storage from Termux.

---

### Linux / macOS / Windows

```bash
# Clone
git clone https://github.com/workwithme67/igtool.git
cd igtool

# Install (in a virtual environment is recommended)
python -m venv .venv
source .venv/bin/activate        # Linux / macOS
# .venv\Scripts\activate         # Windows PowerShell

pip install -e ".[dev]"

# Verify
igtool --help
```

---

## Quick Start

```bash
# Launch interactive menu
igtool

# Or run the end-to-end mock demo (no prompts)
python demo_workflow.py
```

### Demo output

```
[1] Account created: @demo_account
[2] Target list: {total: 20, suppressed: 1, eligible: 19}
[3] Template preview: Hi sample_user, check Demo Campaign!
[4] Campaign: Demo Campaign | Status: DRAFT
[5] Dry run: eligible=10, suppressed=1
[6] Run complete: processed=10, success=10
[7] Stats: success_rate=100.0%, status=COMPLETED
[8] Backup: igtool_backup_20260818_160521.zip ✅
```

---

## CLI Commands

```bash
# ── Interactive menu ─────────────────────────
igtool                       # Full interactive menu

# ── Accounts ────────────────────────────────
igtool accounts              # Account management menu

# ── Campaigns ───────────────────────────────
igtool campaign create       # Launch 9-step creation wizard
igtool campaign list         # List all campaigns
igtool campaign start <id>   # Start campaign by ID
igtool campaign pause <id>   # Pause a running campaign
igtool campaign resume <id>  # Resume interrupted/paused campaign
igtool campaign cancel <id>  # Cancel a campaign

# ── Targets & Templates ──────────────────────
igtool targets               # Target list management
igtool templates             # Template management

# ── Queue & Stats ────────────────────────────
igtool queue                 # Show campaign queue
igtool stats                 # Global statistics
igtool logs                  # Action logs (filterable)

# ── Backup ──────────────────────────────────
igtool backup                # Create a ZIP backup
igtool restore <file.zip>    # Restore from backup
```

---

## Example Workflow

```text
1.  igtool                          → Launch interactive menu
2.  Accounts → Add Account          → @my_account (mock, no real login)
3.  Target Lists → Create           → "Startup Founders"
4.  Target Lists → Import Usernames → Paste 100 usernames
5.  Target Lists → Deduplicate      → Remove duplicates
6.  Templates → Create              → "Hi {username}, check {campaign}!"
7.  Campaigns → Create              → 9-step wizard
8.  Campaigns → Dry Run             → Preview targets, no external calls
9.  Campaigns → Queue               → DRAFT → QUEUED
10. Campaigns → Start               → QUEUED → RUNNING (mock execution)
11. Live progress bar               → Processed / Success / Failed
12. Statistics                      → Success rate, counts
13. Logs                            → Per-action structured logs
14. Backup                          → ZIP snapshot saved
```

---

## Project Structure

```text
igtool/
├── pyproject.toml          # Build config + dependencies
├── README.md
├── FEATURE.md
├── .gitignore
├── demo_workflow.py        # Offline end-to-end demo script
│
└── igtool/
    ├── main.py
    ├── accounts/           CRUD + encrypted credential storage
    ├── authentication/     Auth abstraction (mock-ready)
    ├── campaigns/          Engine, manager, state machine, models
    ├── cli/                Typer commands + Rich menus + display
    ├── configuration/      Pydantic settings (env-var override)
    ├── database/           SQLAlchemy models (10 tables) + engine
    ├── logging_system/     Structured DB logs
    ├── messaging/          Template CRUD + renderer
    ├── providers/          base.py (ABC) + mock.py (zero network)
    ├── queue/              Priority queue (SQLite-backed)
    ├── scheduler/          APScheduler + SQLite persistence
    ├── security/           Fernet encryption + input validation
    ├── statistics/         Per-campaign & global analytics
    ├── storage/            Backup / restore (ZIP)
    ├── targeting/          Target lists + dedup + suppression
    └── utils/              Formatting + parsing helpers

tests/
├── conftest.py             In-memory SQLite fixture (no disk I/O)
├── test_accounts.py
├── test_campaigns.py       State machine + engine + dry run + retry
├── test_database.py
├── test_misc.py            Queue, scheduler, stats, backup, security
├── test_targeting.py       Dedup, suppression, merge, pipeline
├── test_templates.py
└── test_workflow.py        Full integration test (mock provider)
```

---

## Database Location

```
~/.igtool/igtool.db
```

Created automatically on first run. Use `IGTOOL_DB_DIR` env var to override:

```bash
IGTOOL_DB_DIR=/custom/path igtool
```

---

## Testing

```bash
# Run all 93 tests (no internet required)
pytest

# Verbose output
pytest -v

# With coverage report
pytest --cov=igtool --cov-report=term-missing

# Run a specific test module
pytest tests/test_workflow.py -v
```

All tests use an **in-memory SQLite** database and the **mock provider** — no real Instagram access, no disk writes, no network calls.

---

## Security

| Practice | Implementation |
|----------|---------------|
| Credential encryption | Fernet (AES-128-CBC + HMAC-SHA256) |
| Key storage | `~/.igtool/.igtool_key` — owner read/write only |
| Log sanitization | `sanitize_log_data()` redacts all sensitive fields |
| Git exclusions | `.gitignore` covers `*.db`, key files, backups |
| Input validation | Username regex + template variable whitelist |
| No hardcoded secrets | All config via env vars or runtime prompt |

---

## Authorized API Integration

The features below currently use the **mock provider** (zero network). To use real Instagram functionality, you must integrate an authorized API.

| Feature | Mock | Real API Required |
|---------|:----:|-------------------|
| Target discovery | ✅ | Instagram Graph API |
| Target validation | ✅ | Instagram Graph API |
| Send DMs | ✅ | Instagram Messaging API |
| Follow / Like / Comment | ✅ | Instagram Graph API |
| Authentication | ✅ | OAuth 2.0 with Instagram |
| Session validation | ✅ | Token introspection endpoint |

### How to add a real provider

1. Implement `InstagramProvider` from `igtool/providers/base.py`
2. Implement `AuthenticationProvider` from the same file
3. Register both in `igtool/providers/mock.py` → `get_provider()` / `get_auth_provider()`
4. Set the environment variable:

```bash
IGTOOL_PROVIDER=real igtool
```

> **Important:** Do not implement CAPTCHA bypass, rate-limit bypass, session theft, or any unauthorized scraping. Only use officially supported Instagram API endpoints.

---

## Troubleshooting

| Problem | Fix |
|---------|-----|
| `command not found: igtool` | Run `pip install -e ".[dev]"` first |
| `Database locked` | Only run one igtool instance at a time |
| `Permission error on DB` | Run `chmod 600 ~/.igtool/igtool.db` (Linux/macOS/Termux) |
| `Import error` | Verify install: `pip show igtool` |
| `Module not found` | Check Python version: `python --version` (need 3.9+) |
| `pkg: command not found` | You are not in Termux — use `pip` directly |
| Tests fail | Run `pip install -e ".[dev]"` to install dev extras |

---

## Repository

**GitHub:** [https://github.com/workwithme67/igtool](https://github.com/workwithme67/igtool)

```bash
git clone https://github.com/workwithme67/igtool.git
```

---

## License

MIT — see [LICENSE](LICENSE) for details.
