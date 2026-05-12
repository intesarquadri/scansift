"""
WSGI entry point for Gunicorn / Render deployment.
Initialises the database on first run, then returns the Flask app.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(__file__))

from backend.models.database import init_db
from app import create_app

# Initialise DB (safe to call multiple times — uses CREATE TABLE IF NOT EXISTS)
init_db()

application = create_app()
app = application  # gunicorn can reference either name
