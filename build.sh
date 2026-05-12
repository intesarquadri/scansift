#!/usr/bin/env bash
set -e

echo "==> Installing Python dependencies..."
pip install -r requirements.txt

echo "==> Installing Node.js..."
curl -fsSL https://deb.nodesource.com/setup_20.x | bash -
apt-get install -y nodejs

echo "==> Building React frontend..."
cd frontend
npm install
npm run build
cd ..

echo "==> Initialising database..."
python3 -c "from backend.models.database import init_db; init_db()"

echo "==> Build complete!"
