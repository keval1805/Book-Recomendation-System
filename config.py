# config.py
# Central configuration for the entire application.
# All settings are loaded from here — easy to change without touching app logic.

import os
from dotenv import load_dotenv

# Load environment variables from a .env file (if it exists)
load_dotenv()


def _resolve_database_uri(base_dir):
    """Return production Postgres URI when configured, else writable SQLite path."""
    db_url = os.environ.get('DATABASE_URL') or os.environ.get('POSTGRES_URL')
    if db_url:
        if db_url.startswith('postgres://'):
            db_url = db_url.replace('postgres://', 'postgresql://', 1)
        return db_url

    # Vercel's deployment filesystem is read-only; /tmp is the only writable path.
    if os.environ.get('VERCEL'):
        print("⚠️  DATABASE_URL not set on Vercel — falling back to ephemeral /tmp/books.db")
        return 'sqlite:////tmp/books.db'

    return 'sqlite:///' + os.path.join(base_dir, 'database', 'books.db')


class Config:
    # Secret key for session security — change this in production!
    SECRET_KEY = os.environ.get('SECRET_KEY', 'your-secret-key-change-this')

    BASE_DIR = os.path.abspath(os.path.dirname(__file__))
    SQLALCHEMY_DATABASE_URI = _resolve_database_uri(BASE_DIR)
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    if not SQLALCHEMY_DATABASE_URI.startswith('sqlite'):
        SQLALCHEMY_ENGINE_OPTIONS = {
            'pool_pre_ping': True,
            'pool_recycle': 300,
        }

    # Paths for data and saved ML models
    DATA_DIR = os.path.join(BASE_DIR, 'data')
    MODELS_DIR = os.path.join(BASE_DIR, 'models')

    # Number of recommendations to show by default
    TOP_N_RECOMMENDATIONS = 10

    # Secure cookies on Vercel HTTPS; keep HTTP working locally
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'
    SESSION_COOKIE_SECURE = bool(os.environ.get('VERCEL'))

    # Debug mode defaults to False on Vercel, True locally unless overridden
    _default_debug = 'False' if os.environ.get('VERCEL') else 'True'
    DEBUG = os.environ.get('DEBUG', _default_debug).lower() in ('true', '1', 'yes')