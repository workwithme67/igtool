# IGTool Feature Specification

## Core Features (MVP)

### Account Management
- [x] Add multiple Instagram accounts
- [x] Switch between accounts
- [x] Store credentials securely (encrypted)
- [x] Track account status (READY, SESSION_EXPIRED, SUSPENDED, DISABLED)
- [x] Re-authentication flow (via provider abstraction)

### Target Lists
- [x] Create named target lists
- [x] Import from CSV (username column or bare list)
- [x] Import from TXT (one username per line)
- [x] Export to CSV and JSON
- [x] Add/remove individual targets
- [x] Search and filter targets
- [x] Deduplication (within list and across lists)
- [x] Merge two or more lists
- [x] Suppression list integration

### Suppression List
- [x] Global permanent suppression list
- [x] Add/remove usernames
- [x] Import/export
- [x] Applied before every campaign execution

### Message Templates
- [x] Create/edit/delete/duplicate templates
- [x] Variable support: {username}, {campaign}, {keyword}
- [x] Variable validation before campaign start
- [x] Template preview with sample data
- [x] Assign template to campaign

### Campaign Management
- [x] 9-step creation wizard
- [x] Campaign states: DRAFT, QUEUED, RUNNING, PAUSED, WAITING, INTERRUPTED, COMPLETED, FAILED, CANCELLED
- [x] State machine with valid transitions
- [x] Campaign fields including checkpoint, counters
- [x] Dry run mode
- [x] Manual approval gate
- [x] Batch processing with configurable limits

### Campaign Engine
- [x] Load targets in batches
- [x] Apply suppression filter
- [x] Call provider for each target
- [x] Record results in DB
- [x] Update counters atomically
- [x] Save checkpoint after each batch
- [x] Write structured logs

### Retry System
- [x] Failure classification (TEMPORARY, PERMANENT, NETWORK, AUTH, etc.)
- [x] Exponential backoff for retryable errors
- [x] No retry for permanent/auth errors
- [x] Max retry limit configurable

### Resume System
- [x] Checkpoint saved continuously
- [x] On startup: detect INTERRUPTED campaigns
- [x] Offer Resume/Cancel/View Details
- [x] Resume from exact checkpoint (skip already processed)

### Real-Time Progress
- [x] Live Rich progress bar
- [x] Counters: processed, success, failed, skipped
- [x] Interactive keys: Pause, Resume, Stats, Logs, Cancel

### Queue
- [x] Persistent SQLite-backed queue
- [x] Priority support
- [x] Start, pause, resume, cancel, retry, reorder

### Scheduler
- [x] Start now / start later / specific datetime
- [x] Schedules persisted in SQLite
- [x] Restored on application restart

### Logging
- [x] Structured DB logs per action
- [x] Fields: timestamp, campaign_id, action, target, result, status, error_category, retry_count
- [x] No secrets in logs
- [x] Filter by status

### Statistics
- [x] Per-campaign and global aggregates
- [x] Success rate calculation
- [x] Historical data preserved

### Backup / Restore
- [x] Export to ZIP: DB, config, templates
- [x] Restore from ZIP
- [x] No secrets exposed in backup

### Security
- [x] Fernet encryption for credentials
- [x] Secure file permissions
- [x] No hardcoded secrets
- [x] .gitignore for sensitive files
- [x] Input validation

## Future Features (Post-MVP)
- [ ] Real Instagram Graph API integration
- [ ] OAuth 2.0 authentication flow
- [ ] Webhook support for delivery receipts
- [ ] Analytics dashboard (web UI)
- [ ] Team/multi-user mode
- [ ] Campaign templates sharing
- [ ] AI-powered message personalization
- [ ] Rate limit management with official quotas
