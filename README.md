# Scansift SaaS

A multi-tenant barcode price-checking SaaS platform for grocery stores.

## v2.1 Improvements

This version includes several major improvements over the v2.0 MVP:

1. **PostgreSQL Support**: The app now supports PostgreSQL for production deployments. Set `DATABASE_URL=postgresql://...` in your `.env` file to switch from SQLite to PostgreSQL.
2. **Email & Notifications**: A full transactional email system using standard `smtplib`. Includes welcome emails, trial expiry warnings, subscription upgrade confirmations, and a complete password reset flow.
3. **Barcode Scanner Fallback**: The frontend barcode scanner now uses a three-tier strategy. It defaults to the native `BarcodeDetector` API (Chrome/Edge), falls back to `ZXing-js` loaded lazily from a CDN (Firefox/Safari iOS), and always offers manual entry.
4. **Pinned Dependencies**: All Python dependencies are now strictly pinned in `requirements.txt` for reproducible deployments.
5. **Test Suite**: A comprehensive `pytest` suite with 200 tests covering all routes, auth flows, subscription enforcement, and edge cases is now embedded in the `/tests` directory.
6. **Bug Fixes**: Fixed a business-logic bug where suspended stores could still edit items via the merchant API.

## Quick Start

1. Copy `.env.example` to `.env` and fill in the values.
2. Copy `frontend/.env.example` to `frontend/.env.production`.
3. Run `./scripts/setup.sh` to install dependencies, initialise the database, and build the frontend.
4. Run `source venv/bin/activate && gunicorn -w 4 -b 127.0.0.1:5000 app:app` to start the backend.
5. Access the app at `http://localhost:5000`.

## Testing

To run the test suite:

```bash
pip install -r requirements-dev.txt
cd tests
python3 -m pytest . -v
```
