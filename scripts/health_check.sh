#!/bin/bash
# Scansift SaaS — Health Monitor (run every 5 min via cron)
# 0 2 * * * /var/scansift_saas/scripts/db_backup.sh
# */5 * * * * /var/scansift_saas/scripts/health_check.sh
API="https://yourdomain.com/api/health"
LOG="/var/log/scansift/health.log"
STATUS=$(curl -sf -o /dev/null -w "%{http_code}" --max-time 10 "$API" 2>/dev/null || echo "000")
if [ "$STATUS" != "200" ]; then
    echo "[$(date)] ❌ DOWN — HTTP $STATUS" | tee -a "$LOG"
    # Uncomment to email: echo "Scansift DOWN" | mail -s "Alert" you@email.com
    # Uncomment for Slack: curl -s -X POST -H 'Content-type: application/json' --data '{"text":"Scansift API is DOWN"}' YOUR_SLACK_WEBHOOK
else
    echo "[$(date)] ✅ OK ($STATUS)" >> "$LOG"
fi
