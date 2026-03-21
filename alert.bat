@echo off
cd /d C:\Users\DELL\job_alerts

set DISCORD_WEBHOOK_URL=add_discord_webhook
set REQUEST_DELAY_SECONDS=1.5
set MAX_PER_SOURCE=25
set HTTP_TIMEOUT=15
set STATE_FILE=seen_jobs.json

python job_alert.py