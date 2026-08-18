import os
os.environ['IGTOOL_DB_URL'] = 'sqlite://'

from igtool.database.database import init_db, get_raw_session
init_db()
session = get_raw_session()

# 1. Add account
from igtool.accounts.manager import add_account, select_account
acc = add_account(session, 'demo_account', display_name='Demo')
select_account(session, acc.id)
print(f'[1] Account created: @{acc.username}')

# 2. Target list
from igtool.targeting.manager import create_target_list, import_from_usernames, add_to_suppression, get_eligible_targets
tl = create_target_list(session, 'Demo Founders')
import_from_usernames(session, tl.id, [f'founder_{i}' for i in range(20)])
add_to_suppression(session, 'founder_3')
eligible, stats = get_eligible_targets(session, tl.id, 20)
print(f'[2] Target list: {stats}')

# 3. Template
from igtool.messaging.templates import create_template, preview_template
t = create_template(session, 'Cold Outreach', 'Hi {username}, check {campaign}!')
preview = preview_template(t, campaign_name='Demo Campaign')
print(f'[3] Template preview: {preview}')

# 4. Campaign
from igtool.campaigns.manager import create_campaign
from igtool.campaigns.models import CampaignCreate
data = CampaignCreate(
    name='Demo Campaign',
    account_id=acc.id,
    target_list_id=tl.id,
    template_id=t.id,
    action='DM',
    limit=10,
    execution_mode='AUTOMATED',
)
campaign = create_campaign(session, data)
print(f'[4] Campaign: {campaign.name} | Status: {campaign.status}')

# 5. Dry run
from igtool.campaigns.engine import CampaignEngine
from igtool.providers.mock import MockInstagramProvider
provider = MockInstagramProvider(failure_rate=0.0)
engine = CampaignEngine(session, provider=provider)
dry = engine.run_dry_run(campaign.id)
print(f'[5] Dry run: eligible={dry["eligible"]}, suppressed={dry["suppressed"]}')

# 6. Queue and run
from igtool.queue.manager import enqueue_campaign
enqueue_campaign(session, campaign.id)
run_stats = engine.run(campaign.id)
print(f'[6] Run complete: processed={run_stats.processed}, success={run_stats.success}')

# 7. Stats
from igtool.statistics.analytics import get_campaign_stats
cs = get_campaign_stats(session, campaign.id)
print(f'[7] Stats: success_rate={cs["success_rate"]}%, status={cs["status"]}')

# 8. Backup
import tempfile
from pathlib import Path
from igtool.configuration.config import get_config
cfg = get_config()
cfg.backup_dir = Path(tempfile.mkdtemp())
from igtool.storage.backup import create_backup
bak = create_backup(session)
print(f'[8] Backup: {bak.name} ({bak.stat().st_size} bytes)')

print()
print('=== FULL MOCK WORKFLOW: SUCCESS ===')
session.close()
