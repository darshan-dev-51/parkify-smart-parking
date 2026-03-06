import os
from datetime import timedelta

BASE_DIR = os.path.abspath(os.path.dirname(__file__))


class Config:
    # Security
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'parkify-super-secret-key-2024-change-in-prod'

    # Database — SQLite for dev, swap DATABASE_URL for Postgres/MySQL on Render
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///' + os.path.join(BASE_DIR, 'database.db')
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Session
    PERMANENT_SESSION_LIFETIME = timedelta(days=7)
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'

    # Parking rates (₹/hr)
    RATE_CAR  = int(os.environ.get('RATE_CAR',  30))
    RATE_BIKE = int(os.environ.get('RATE_BIKE', 15))
    RATE_SUV  = int(os.environ.get('RATE_SUV',  50))

    # Admin registration key
    ADMIN_ACCESS_KEY = os.environ.get('ADMIN_ACCESS_KEY', 'parkify@admin')

    # Default admin credentials (seeded on first run)
    DEFAULT_ADMIN_EMAIL    = 'admin@parkify.com'
    DEFAULT_ADMIN_PASSWORD = 'admin123'
    DEFAULT_ADMIN_NAME     = 'System Admin'

    # Razorpay Keys (TEST MODE)
    RAZORPAY_KEY_ID = "rzp_test_SHcaVT3lJa0j5x"
    RAZORPAY_KEY_SECRET = "EVrJzTkZYexxrFFx3tmuInVj"


class DevelopmentConfig(Config):
    DEBUG = True


class ProductionConfig(Config):
    DEBUG = False
    # Fix postgres:// → postgresql:// for SQLAlchemy 1.4+
    db_url = os.environ.get('DATABASE_URL', '')
    if db_url.startswith('postgres://'):
        SQLALCHEMY_DATABASE_URI = db_url.replace('postgres://', 'postgresql://', 1)


config = {
    'development': DevelopmentConfig,
    'production':  ProductionConfig,
    'default':     DevelopmentConfig,
}
