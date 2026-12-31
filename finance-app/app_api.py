from flask import Flask, request, jsonify, session, send_file, send_from_directory, g, abort
from flask_cors import CORS
from flask_jwt_extended import JWTManager
# from flask_bcrypt import Bcrypt # Moved to extensions
# from flask_limiter import Limiter # Moved to extensions
# from flask_limiter.util import get_remote_address # Moved to extensions
from werkzeug.security import check_password_hash, generate_password_hash
import sqlite3
from collections import Counter
import threading
import time
from datetime import datetime, date, time as dt_time, timedelta
from dateutil.relativedelta import relativedelta


import base64
import hashlib
import re
from functools import lru_cache, wraps
import os
import logging
import traceback
import json
import io
import csv
import zipfile
from dotenv import load_dotenv



# New Imports
from app_extensions import bcrypt, limiter, compress, db, cache
from utils import (
    get_db_connection, sql, sanitize_input, 
    generate_access_token, generate_refresh_token, verify_jwt_token, 
    generate_verification_token, generate_reset_token, verify_token,
    validate_username, validate_password, validate_email_address,
    send_verification_email, send_password_reset_email, send_email, send_email_with_reason,
    AmountError, DatabaseUnavailable, jwt_required, login_required, get_current_user, execute_query, release_db_connection,
    get_db_type, DATABASE_URL, POSTGRES_AVAILABLE, is_using_postgres, configure_logging
)
# Blueprints
# Blueprints
from routes.auth import auth_bp
from routes.expenses import expenses_bp
from routes.budget import budget_bp
from routes.dashboard import dashboard_bp
from routes.ai import ai_bp
from routes.settings import settings_bp
from routes.errors import errors_bp
from routes.gamification import gamification_bp
from routes.investments import investments_bp
from routes.workspaces import workspaces_bp
from routes.splits import splits_bp
from routes.financials import financials_bp
from routes.reports import reports_bp
from routes.push import push_bp
from services import push
from routes.subscriptions import subscriptions_bp
from routes.preferences import preferences_bp
from routes.export import export_bp
from routes.exchange import exchange_bp
from routes.profile import profile_bp
from routes.search import search_bp
from routes.support import support_bp
from routes.income import income_bp
from routes.accounts import accounts_bp
from routes.transactions import transactions_bp
from routes.forecast import forecast_bp
from routes.phone import phone_bp

# Services
from services.request_check import check_json_request
from services.secrets import encrypt_old_secrets
from services.photos import move_old_photos
from services.database import init_db


# PostgreSQL support (only import if available)
try:
    import psycopg2
    from psycopg2.extras import RealDictCursor
    # POSTGRES_AVAILABLE handled in utils now
except ImportError:
    pass

from urllib.parse import urlparse

# Load environment variables
load_dotenv()

# In-memory storage for verification codes (until database migration)
verification_codes_cache = {}

from flask.json.provider import DefaultJSONProvider
import decimal

app = Flask(__name__, static_folder='static', static_url_path='')

class CustomJSONProvider(DefaultJSONProvider):
    def default(self, obj):
        if isinstance(obj, (datetime, date, dt_time)):
            return obj.isoformat()
        if isinstance(obj, decimal.Decimal):
            return str(obj)
        return super().default(obj)

app.json = CustomJSONProvider(app)

# Configuration from environment variables
secret_key = os.getenv('SECRET_KEY')
if not secret_key:
    raise ValueError("No SECRET_KEY set for Flask application. Did you forget to set it in .env?")
app.secret_key = secret_key
app.config['SESSION_TYPE'] = 'filesystem'
app.config['SESSION_COOKIE_SAMESITE'] = 'Lax'
app.config['SESSION_COOKIE_SECURE'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['PERMANENT_SESSION_LIFETIME'] = 86400  # 24 hours

# JWT Configuration (flask-jwt-extended)
app.config['JWT_SECRET_KEY'] = os.getenv('JWT_SECRET_KEY', secret_key)
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(minutes=15)
app.config['JWT_REFRESH_TOKEN_EXPIRES'] = timedelta(days=7)
jwt_manager = JWTManager(app)

# Token blocklist checker
@jwt_manager.token_in_blocklist_loader
def check_if_token_revoked(jwt_header, jwt_payload):
    jti = jwt_payload.get('jti')
    if not jti:
        return False
    token = execute_query(
        sql("SELECT id FROM blacklisted_tokens WHERE jti = ?"),
        (jti,),
        fetch_one=True
    )
    return token is not None

# Database configuration
db_absolute_path = os.path.join(os.path.abspath(os.path.dirname(__file__)), 'finance.db')

if is_using_postgres():
    db_url = os.getenv('DATABASE_URL', f'sqlite:///{db_absolute_path}')
    if db_url.startswith('postgres://'):
        db_url = db_url.replace('postgres://', 'postgresql://', 1)
else:
    db_url = f'sqlite:///{db_absolute_path}'
    
app.config['SQLALCHEMY_DATABASE_URI'] = db_url
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False

# Optimized pooling for production
if is_using_postgres():
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
        'pool_size': 10,
        'max_overflow': 20,
        'pool_recycle': 300,
        'pool_pre_ping': True,
        'connect_args': {'connect_timeout': 10}
    }
else:
    # Minimal options for SQLite
    app.config['SQLALCHEMY_ENGINE_OPTIONS'] = {
        'pool_pre_ping': True
    }

# Enable CORS (for local development only)
allowed_origins = os.getenv('ALLOWED_ORIGINS', 'http://localhost:5173').split(',')
CORS(app, supports_credentials=True, origins=allowed_origins)

# Initialize Extensions
db.init_app(app)
bcrypt.init_app(app)
limiter.init_app(app)
compress.init_app(app)
cache.init_app(app, config={'CACHE_TYPE': 'SimpleCache'})
@app.before_request
def before_request():
    """Request-level initialization"""
    # Performance tracking
    g.start_time = time.time()
    check_json_request()

@app.teardown_request
def teardown_request(exception):
    """Close the database connection after the request finishes"""
    db_conn = getattr(g, 'db', None)
    if db_conn is not None:
        release_db_connection(db_conn)

# Register Blueprints
# Register Blueprints
app.register_blueprint(auth_bp)
app.register_blueprint(expenses_bp)
app.register_blueprint(budget_bp)
app.register_blueprint(dashboard_bp)
app.register_blueprint(ai_bp)
app.register_blueprint(settings_bp)
app.register_blueprint(errors_bp)
app.register_blueprint(gamification_bp)
app.register_blueprint(investments_bp)
app.register_blueprint(workspaces_bp)
app.register_blueprint(splits_bp)
app.register_blueprint(financials_bp)
app.register_blueprint(reports_bp)
app.register_blueprint(push_bp)
app.register_blueprint(subscriptions_bp)
app.register_blueprint(preferences_bp)
app.register_blueprint(export_bp)
app.register_blueprint(exchange_bp)
app.register_blueprint(profile_bp)
app.register_blueprint(search_bp)
app.register_blueprint(support_bp)
app.register_blueprint(income_bp)
app.register_blueprint(accounts_bp)
app.register_blueprint(transactions_bp)
app.register_blueprint(forecast_bp)
app.register_blueprint(phone_bp)

# Email configuration (Handled in utils)

# JWT Configuration (Handled in utils)

@app.errorhandler(AmountError)
def handle_amount_error(error):
    return jsonify({'success': False, 'message': str(error), 'error': str(error)}), 400

@lru_cache(maxsize=1)
def content_security_policy():
    """
    What a page may load: FinTrack's own files, Google login, fonts, and pictures from anywhere (profile photos).
    The page has one small script of its own, allowed by its fingerprint, so a script put in by someone else doesn't run.
    """
    try:
        with open(os.path.join(app.static_folder, 'index.html'), encoding='utf-8') as page:
            scripts = re.findall(r'<script>(.*?)</script>', page.read(), re.DOTALL)
    except OSError:
        scripts = []
    allowed = ' '.join(f"'sha256-{base64.b64encode(hashlib.sha256(script.encode()).digest()).decode()}'" for script in scripts)
    return (
        "default-src 'self'; "
        f"script-src 'self' {allowed} https://accounts.google.com; "
        "connect-src 'self' https://accounts.google.com; "
        "style-src 'self' 'unsafe-inline' https://fonts.googleapis.com https://accounts.google.com; "
        "font-src 'self' https://fonts.gstatic.com; "
        "frame-src 'self' https://accounts.google.com; "
        "img-src 'self' data: blob: https:; "
        "object-src 'none'; base-uri 'self'; form-action 'self'"
    )

# Security Headers
@app.after_request
def add_security_headers(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'SAMEORIGIN'
    response.headers['X-XSS-Protection'] = '1; mode=block'
    response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
    response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
    response.headers['Permissions-Policy'] = 'camera=(self), microphone=(self), geolocation=()'
    response.headers['Content-Security-Policy'] = content_security_policy()
    # The names of these files change with their content, so browsers can keep them for good.
    # Set here because Flask's own static route answers before serve_frontend does.
    if request.path.startswith('/assets/') and response.status_code in (200, 304):
        response.headers['Cache-Control'] = 'public, max-age=31536000, immutable'
    return response

# JWT Helper Functions


# Exchange Rate Helper Functions

# Database connection helper


# Database initialization is now handled by services.database
# We only call it once here. Gunicorn workers will execute this on import.
# Note: For even better performance, this could be moved to before_first_request or a separate migration script.
_database_ready = False
_database_lock = threading.Lock()
_next_database_try = 0

def prepare_database():
    """Create or update the tables. Without a connection, it is tried again when someone visits."""
    global _database_ready
    try:
        init_db()
        move_old_photos()
        encrypt_old_secrets()
    except DatabaseUnavailable as e:
        app.logger.error(f"The database can't be reached yet: {e}")
        return
    except Exception as e:
        app.logger.error(f"Failed to initialize database: {repr(e)}")
    _database_ready = True

prepare_database()

@app.before_request
def wait_for_database():
    global _next_database_try
    if _database_ready or not request.path.startswith('/api/'):
        return
    with _database_lock:
        if not _database_ready and time.time() >= _next_database_try:
            prepare_database()
            _next_database_try = time.time() + 5
    if not _database_ready:
        raise DatabaseUnavailable('The database cannot be reached')

@app.before_request
def start_phone_notifications():
    if _database_ready and not app.testing:
        push.start(app)

@app.errorhandler(DatabaseUnavailable)
def handle_database_unavailable(error):
    message = "FinTrack can't reach its data right now. Nothing is lost. Please try again in a minute."
    return jsonify({'success': False, 'message': message, 'error': message}), 503

# Health check endpoint
@app.route("/api/health", methods=["GET"])
def health_check():
    """Health check endpoint for monitoring"""
    try:
        conn = get_db_connection()
        conn.close()
        return jsonify({
            'status': 'healthy',
            'database': 'connected',
            'timestamp': datetime.now().isoformat()
        }), 200
    except Exception as e:
        app.logger.error(f"Health check failed: {e}")
        return jsonify({
            'status': 'unhealthy',
            'error': 'The database cannot be reached',
            'timestamp': datetime.now().isoformat()
        }), 500


# ============================================
# Multi-Currency Support (Power Feature)
# ============================================

# Static exchange rates (fallback) - updated periodically
# Serve React frontend
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_frontend(path):
    # Don't serve frontend for API routes
    if path and path.startswith('api/'):
        return jsonify({'error': 'Not found'}), 404
    
    # Check if it's a static file (has extension)
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    
    if path:
        abort(404)  # The 404 handler answers app pages with index.html

    if os.path.exists(os.path.join(app.static_folder, 'index.html')):
        return send_from_directory(app.static_folder, 'index.html')
    return jsonify({'error': 'Frontend not found', 'static_folder': app.static_folder}), 404

# Note: Database initialization is already handled above line 166.
# init_db() removed from here to prevent duplicate execution during Gunicorn module load.

if __name__ == "__main__":
    # In local development only. Production uses Gunicorn.
    is_prod = os.getenv('FLASK_ENV') == 'production'
    app.run(debug=not is_prod, host='0.0.0.0', port=5000)

