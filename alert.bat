@echo off
cd /d C:\Users\DELL\job_alerts

set DISCORD_WEBHOOK_URL=https://discord.com/api/webhooks/1484690680096755887/V8VpGcSM5dNijJcECjQCMDSc6wSFFhFlRQoeoqFQPEDNi1TLtAssKf9aU062X_J5GWeD
set REQUEST_DELAY_SECONDS=1.5
set MAX_PER_SOURCE=25
set HTTP_TIMEOUT=15
set STATE_FILE=seen_jobs.json

python job_alert.py