#!/bin/bash
# Scansift SaaS — First-Time Setup
# Run as the scansift user from /var/scansift_saas
set -euo pipefail
echo "🚀 Scansift SaaS Setup"
[ ! -f ".env" ] && echo "❌ .env missing — copy .env.example and fill in values" && exit 1
[ ! -f "frontend/.env.production" ] && echo "❌ frontend/.env.production missing — copy .env.example and set VITE_API_URL" && exit 1
python3 -m venv venv 2>/dev/null || true
source venv/bin/activate
pip install -q -r requirements.txt
# If DATABASE_URL is set to postgresql://, this will initialise the Postgres schema instead of SQLite
python3 -c "from backend.models.database import init_db; init_db(); print('✅ Database initialised')"
cd frontend && npm install -q && npm run build && cd ..
sudo mkdir -p /var/log/scansift && sudo chown "$(whoami)":"$(whoami)" /var/log/scansift
mkdir -p backups
echo "✅ Setup complete!"
echo "   Next: sudo cp scripts/scansift.service /etc/systemd/system/"
echo "         sudo systemctl enable --now scansift"
echo "         sudo cp scripts/nginx.conf /etc/nginx/sites-available/scansift"
echo "         sudo certbot --nginx -d yourdomain.com"
