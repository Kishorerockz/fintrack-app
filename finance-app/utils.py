import os
from flask import has_app_context, has_request_context, request, jsonify, session, g
import jwt
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
from dateutil.relativedelta import relativedelta
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from email_validator import validate_email, EmailNotValidError
from dotenv import load_dotenv
import sqlite3
import re
import math
import uuid
import random
import logging
from logging.handlers import RotatingFileHandler
import requests
from services.mailer import (  # Other modules import these from here
    send_code_email, send_email, send_email_with_reason, send_password_reset_email, send_verification_email
)

def configure_logging(app):
    """Configure structured logging for the application"""
    # Set up logging format
    formatter = logging.Formatter(
        '%(asctime)s %(levelname)s: %(message)s [in %(pathname)s:%(lineno)d]'
    )

    # Console handler (standard for cloud platforms like Render)
    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.INFO)

    # Remove existing handlers to avoid duplicates
    del app.logger.handlers[:]
    
    # Add handlers to app logger
    app.logger.addHandler(console_handler)
    
    # Optional file logging if in persistent environment
    try:
        if not os.path.exists('logs'):
            os.makedirs('logs')
        file_handler = RotatingFileHandler('logs/app.log', maxBytes=10485760, backupCount=10)
        file_handler.setFormatter(formatter)
        file_handler.setLevel(logging.INFO)
        app.logger.addHandler(file_handler)
    except Exception:
        # Silently fail if filesystem is read-only
        pass

    app.logger.setLevel(logging.INFO)
    app.logger.info('Application startup')

# PostgreSQL support (only import if available)
# Load environment variables
load_dotenv()

# Configuration
SECRET_KEY = os.getenv("SECRET_KEY")
if not SECRET_KEY:
    raise ValueError("No SECRET_KEY set. Security risk if fallback is used.")
# PostgreSQL support
DATABASE_URL = os.getenv("DATABASE_URL")
POSTGRES_AVAILABLE = False
try:
    import psycopg2
    POSTGRES_AVAILABLE = True
except ImportError:
    pass

# Decided by the settings alone. If the database can't be reached, that is an error: using another
# one instead would hide everybody's data and lose whatever is saved meanwhile.
USING_POSTGRES = POSTGRES_AVAILABLE and (DATABASE_URL or '').startswith(('postgres://', 'postgresql://'))

def is_using_postgres():
    return USING_POSTGRES

class DatabaseUnavailable(RuntimeError):
    """The database can't be reached right now. The app answers 503."""

# JWT Configuration
JWT_SECRET_KEY = os.getenv('JWT_SECRET_KEY', SECRET_KEY)
JWT_ACCESS_TOKEN_EXPIRES = timedelta(seconds=int(os.getenv('JWT_ACCESS_TOKEN_EXPIRES', '3600')))
JWT_REFRESH_TOKEN_EXPIRES = timedelta(seconds=int(os.getenv('JWT_REFRESH_TOKEN_EXPIRES', '2592000')))
JWT_ALGORITHM = 'HS256'

# --- JWT Helper Functions ---
def new_session_id():
    """Id shared by the access and refresh tokens of one login, so logout can end just that login"""
    return uuid.uuid4().hex

def get_token_version(user_id):
    row = execute_query("SELECT token_version FROM users WHERE id = ?", (user_id,), fetch_one=True)
    return (row['token_version'] or 0) if row else 0

def generate_access_token(user_id, username, email, session_id=None):
    """Generate JWT access token"""
    payload = {
        'user_id': user_id,
        'tv': get_token_version(user_id),
        'sid': session_id,
        'username': username,
        'email': email,
        'type': 'access',
        'exp': datetime.utcnow() + JWT_ACCESS_TOKEN_EXPIRES,
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)

def generate_refresh_token(user_id, session_id=None):
    """Generate JWT refresh token"""
    payload = {
        'user_id': user_id,
        'tv': get_token_version(user_id),
        'sid': session_id,
        'type': 'refresh',
        'exp': datetime.utcnow() + JWT_REFRESH_TOKEN_EXPIRES,
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, JWT_SECRET_KEY, algorithm=JWT_ALGORITHM)

def verify_jwt_token(token, token_type='access'):
    """Verify and decode JWT token, and check that its login has not been ended since"""
    try:
        payload = jwt.decode(token, JWT_SECRET_KEY, algorithms=[JWT_ALGORITHM])
    except jwt.InvalidTokenError:
        return None
    if payload.get('type') != token_type or not is_login_active(payload):
        return None
    return payload

def is_login_active(payload):
    """False once the password was changed, the user logged out, or the account is gone"""
    row = execute_query("""
        SELECT token_version,
               (SELECT COUNT(*) FROM revoked_sessions WHERE session_id = ?) AS revoked
        FROM users WHERE id = ?
    """, (payload.get('sid') or '', payload['user_id']), fetch_one=True)
    if not row or row['revoked']:
        return False
    # Tokens issued before versions existed count as version 0
    return payload.get('tv', 0) == (row['token_version'] or 0)

def mark_email_owned(user_id):
    """The person who knows this account's password has shown that its email is theirs"""
    execute_query("UPDATE users SET email_verified = ?, owner_confirmed = ? WHERE id = ?",
                  (db_bool(True), db_bool(True), user_id), commit=True)

def set_password(user_id, password_hash):
    """Store a new password and end every login made with the old one"""
    execute_query(
        "UPDATE users SET password = ?, token_version = COALESCE(token_version, 0) + 1 WHERE id = ?",
        (password_hash, user_id), commit=True
    )

def revoke_session(payload):
    """End one login. Rows are kept only as long as its refresh token could still be used."""
    if not payload.get('sid'):
        return
    now = datetime.utcnow()
    execute_query("DELETE FROM revoked_sessions WHERE expires_at < ?", (now.isoformat(),), commit=True)
    execute_query(
        "INSERT INTO revoked_sessions (session_id, user_id, expires_at) VALUES (?, ?, ?)",
        (payload['sid'], payload['user_id'], (now + JWT_REFRESH_TOKEN_EXPIRES).isoformat()), commit=True
    )

def jwt_required(f):
    """JWT authentication decorator"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Check for JWT token in Authorization header
        auth_header = request.headers.get('Authorization')
        
        if auth_header and auth_header.startswith('Bearer '):
            token = auth_header.split(' ')[1]
            payload = verify_jwt_token(token, 'access')
            
            if payload:
                # Add user info to request context
                request.user_id = payload['user_id']
                request.username = payload['username']
                request.email = payload.get('email')
                return f(*args, **kwargs)
        
        return jsonify({'error': 'Unauthorized', 'message': 'Valid authentication required'}), 401
    return decorated_function

def get_current_user():
    """Get current user from JWT only"""
    auth_header = request.headers.get('Authorization')
    if auth_header and auth_header.startswith('Bearer '):
        token = auth_header.split(' ')[1]
        payload = verify_jwt_token(token, 'access')
        if payload:
            return {
                'user_id': payload['user_id'],
                'username': payload['username'],
                'email': payload.get('email')
            }
    
    return None

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        # Try to get user from JWT or session
        user = get_current_user()
        if not user:
            return jsonify({'error': 'Unauthorized', 'message': 'Authentication required'}), 401
        
        # Ensure request object has user details (compatible with jwt_required)
        if not hasattr(request, 'user_id'):
            request.user_id = user['user_id']
        if not hasattr(request, 'username'):
            request.username = user['username']
        if not hasattr(request, 'email'):
            request.email = user.get('email')
            
        return f(*args, **kwargs)
    return decorated_function

# --- Token Generators (Verification/Reset) ---
def generate_verification_token(user_id, email):
    """Generate email verification token (24 hours expiry)"""
    payload = {
        'user_id': user_id,
        'email': email,
        'type': 'email_verification',
        'exp': datetime.utcnow() + timedelta(hours=24)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')

def _password_version(user_id):
    """Changes with every new password"""
    user = execute_query("SELECT token_version FROM users WHERE id = ?", (user_id,), fetch_one=True)
    return (user['token_version'] or 0) if user else None

def generate_reset_token(user_id, email):
    """Token for a password reset link. It works for 1 hour, or until the password changes."""
    payload = {
        'user_id': user_id,
        'email': email,
        'password_version': _password_version(user_id),
        'type': 'password_reset',
        'exp': datetime.utcnow() + timedelta(hours=1)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')

def generate_2fa_token(user_id):
    """Generate the short-lived token that links a password login to its 2FA step"""
    payload = {
        'user_id': user_id,
        'type': '2fa_pending',
        'exp': datetime.utcnow() + timedelta(minutes=5)
    }
    return jwt.encode(payload, SECRET_KEY, algorithm='HS256')

def verify_reset_token(token):
    """The payload of a password reset link that can still be used, or None"""
    payload = verify_token(token, 'password_reset')
    if not payload:
        return None
    version = _password_version(payload['user_id'])
    return payload if version is not None and payload.get('password_version') == version else None

def find_user_by_email(email, columns):
    """Emails are the same with other capital letters. An exact match goes first."""
    return execute_query(
        f"SELECT {columns} FROM users WHERE LOWER(email) = LOWER(?) ORDER BY CASE WHEN email = ? THEN 0 ELSE 1 END, id LIMIT 1",
        (email, email), fetch_one=True
    )

def find_user(name_or_email, columns):
    """
    A user by username or email. Capital letters don't matter, an exact match goes first.
    None if nobody matches, or if two old usernames differ only in capital letters and neither was typed exactly.
    """
    matches = execute_query(
        f"""SELECT {columns}, CASE WHEN username = ? THEN 0 WHEN email = ? THEN 1 ELSE 2 END AS match_rank
            FROM users WHERE LOWER(username) = LOWER(?) OR LOWER(email) = LOWER(?) ORDER BY match_rank, id LIMIT 2""",
        (name_or_email,) * 4, fetch_all=True
    ) or []
    if not matches or (len(matches) > 1 and matches[0]['match_rank'] == 2 and '@' not in name_or_email):
        return None
    matches[0].pop('match_rank')
    return matches[0]

def verify_token(token, token_type):
    """Verify and decode utility tokens"""
    try:
        payload = jwt.decode(token, SECRET_KEY, algorithms=['HS256'])
        if payload.get('type') != token_type:
            return None
        return payload
    except jwt.ExpiredSignatureError:
        return None
    except jwt.InvalidTokenError:
        return None

# --- Database Helper Functions ---
def get_db_connection():
    """Get database connection (PostgreSQL or SQLite), reused within a request"""
    # Try to reuse from Flask g if in request context
    try:
        from flask import g
        if g and hasattr(g, 'db') and g.db:
            return g.db
    except (RuntimeError, AttributeError):
        pass

    if is_using_postgres():
        try:
            if has_app_context():
                from app_extensions import db
                return db.engine.raw_connection()  # Pooled, and checked before use
            return psycopg2.connect(DATABASE_URL, connect_timeout=10)
        except Exception as e:
            logging.error(f"Database connection failed: {e}")
            raise DatabaseUnavailable('The database cannot be reached') from e

    # SQLite, for development and tests
    try:
        db_path = 'finance.db'
        if DATABASE_URL and 'sqlite:///' in DATABASE_URL:
            db_path = DATABASE_URL.replace('sqlite:///', '')
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        return conn
    except Exception as e:
        print(f"SQLite connection failed: {e}")
        return None

def release_db_connection(conn):
    """Release a database connection back to the pool or close it"""
    if conn is None:
        return
        
    try:
        conn.close()
    except Exception:
        pass

def sql(query):
    """Convert SQL query placeholders for PostgreSQL if needed"""
    if is_using_postgres():
        return query.replace('?', '%s')
    return query

def get_db_type():
    """Get the current database type ('postgres' or 'sqlite')"""
    return 'postgres' if is_using_postgres() else 'sqlite'

# The user's timezone for work without a request, such as phone notifications
background_zone = ContextVar('background_zone', default=None)

def user_now():
    """The time where the user is. The server runs on UTC, so without this "today" is
    still yesterday in India until 5:30 in the morning."""
    zone = request.headers.get('X-Timezone') if has_request_context() else background_zone.get()
    if zone:
        try:
            return datetime.now(ZoneInfo(zone)).replace(tzinfo=None)
        except (ValueError, OSError, ZoneInfoNotFoundError):
            pass  # Not a zone we know
    return datetime.now()

def get_current_date_sql():
    """Get the SQL for the user's current date based on DB type"""
    today = user_now().date().isoformat()
    return f"DATE '{today}'" if is_using_postgres() else f"date('{today}')"

def get_date_extractor_sql(column='date'):
    """Get the SQL to extract date part from a column/string"""
    # If column is already the name of the column, use it.
    # If column is a string like 'date', it might need cast in Postgres
    if USING_POSTGRES:
        return f"{column}::DATE"
    return f"date({column})"

def get_interval_sql(interval_str):
    """Convert interval like '7 days' to dialect specific SQL"""
    if USING_POSTGRES:
        return f"INTERVAL '{interval_str}'"
    # SQLite uses syntax like '-7 days' in date() function
    return f"'{interval_str}'"

def get_date_format_sql(column, format_type='YYYY-MM'):
    """Get the SQL for date formatting based on DB type"""
    if USING_POSTGRES:
        # Only cast simple column names to DATE; complex expressions (containing
        # CURRENT_DATE, arithmetic, etc.) are already date-typed and don't need casting.
        # Wrapping in parens prevents operator precedence issues.
        if column in ('date', 'created_at', 'next_due_date', 'start_date', 'deadline'):
            col_cast = f"({column})::DATE"
        else:
            # Expressions like "CURRENT_DATE - INTERVAL '1 month'" are already date-type
            col_cast = column
        if format_type == 'YYYY-MM':
            return f"TO_CHAR({col_cast}, 'YYYY-MM')"
        elif format_type == 'MM':
            return f"TO_CHAR({col_cast}, 'MM')"
        elif format_type == 'YYYY':
            return f"TO_CHAR({col_cast}, 'YYYY')"
    else:
        if format_type == 'YYYY-MM':
            return f"strftime('%Y-%m', {column})"
        elif format_type == 'MM':
            return f"strftime('%m', {column})"
        elif format_type == 'YYYY':
            return f"strftime('%Y', {column})"
    return column

def get_boolean_sql(value):
    """Get the SQL for boolean values based on DB type"""
    if USING_POSTGRES:
        return "TRUE" if value else "FALSE"
    return "1" if value else "0"

def db_bool(value):
    """Get the parameter value for boolean based on DB type"""
    if USING_POSTGRES:
        return True if value else False
    return 1 if value else 0

def to_date(value):
    """Convert a DB value or ISO string (with or without a time part) to a date. Raises ValueError."""
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    return datetime.strptime(str(value)[:10], '%Y-%m-%d').date()

def fetch_val(row):
    """Safely get the first value of a row for both SQLite and Postgres"""
    if not row:
        return None
    if isinstance(row, dict):
        vals = list(row.values())
        return vals[0] if vals else None
    try:
        return row[0]
    except (IndexError, TypeError):
        return None

def get_date_add_sql(column, interval_str):
    """Get SQL for adding interval to a date column"""
    if USING_POSTGRES:
        return f"({column}::DATE + {get_interval_sql(interval_str)})"
    # SQLite: date(column, '+7 days')
    return f"date({column}, '+{interval_str}')"

def resolve_date_filter(date_filter):
    """The WHERE clause for a period of the dashboard and its exports"""
    today = user_now().date()
    month = today.replace(day=1)
    next_month = (month + timedelta(days=31)).replace(day=1)
    last_month = (month - timedelta(days=1)).replace(day=1)
    periods = {
        'today': (today, today + timedelta(days=1), 1),
        'week': (today - timedelta(days=6), None, 7),
        'month': (month, next_month, 31),
        'last_month': (last_month, month, 31),
        'year': (today - relativedelta(years=1), None, 365),
    }
    start, end, trend_limit = periods.get(date_filter, (None, None, 30))
    condition = 'WHERE user_id = ?'
    if start:
        condition += f" AND date >= '{start.isoformat()}'"
    if end:
        condition += f" AND date < '{end.isoformat()}'"
    return condition, trend_limit, get_date_extractor_sql()

def execute_batch(query, params_list, commit=True):
    """Execute the same query with multiple parameter sets in a single transaction"""
    conn = None
    reuse_conn = False
    try:
        if g and 'db' in g:
            conn = g.db
            reuse_conn = True
    except (RuntimeError, AttributeError):
        pass

    if not conn:
        conn = get_db_connection()
    if conn is None:
        raise Exception("Could not establish database connection")
        
    cursor = None
    try:
        final_query = sql(query)
        cursor = conn.cursor()
        cursor.executemany(final_query, params_list)
        if commit:
            conn.commit()
        return cursor.rowcount
    except Exception as e:
        if conn:
            conn.rollback()
        raise e
    finally:
        if cursor:
            cursor.close()
        if conn and not reuse_conn:
            conn.close()

def execute_transaction(statements):
    """Run several (query, params) statements so that either all of them apply or none do"""
    conn = getattr(g, 'db', None) if g else None
    reuse_conn = conn is not None
    conn = conn or get_db_connection()
    if conn is None:
        raise RuntimeError("Could not establish database connection")

    try:
        cursor = conn.cursor()
        for query, params in statements:
            cursor.execute(sql(query), params)
        conn.commit()
        cursor.close()
    except Exception:
        conn.rollback()
        raise
    finally:
        if not reuse_conn:
            release_db_connection(conn)

@contextmanager
def transaction():
    """
    Run queries that either all apply or, if anything fails, all don't:

        with transaction() as run:
            row = run("SELECT ...", (1,), fetch_one=True)
            new_id = run("INSERT ...", (2,), return_id=True)
    """
    conn = getattr(g, 'db', None) if g else None
    reuse_conn = conn is not None
    conn = conn or get_db_connection()
    if conn is None:
        raise RuntimeError("Could not establish database connection")
    cursor = conn.cursor()

    def run(query, params=(), fetch_one=False, return_id=False):
        if return_id and is_using_postgres():
            query += " RETURNING id"
        cursor.execute(sql(query), params)
        if fetch_one:
            row = cursor.fetchone()
            return dict(zip([column[0] for column in cursor.description], row)) if row else None
        if return_id:
            return cursor.fetchone()[0] if is_using_postgres() else cursor.lastrowid
        return cursor.rowcount

    try:
        yield run
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        cursor.close()
        if not reuse_conn:
            release_db_connection(conn)

def row_lock():
    """Add to a SELECT in a transaction so that two requests can't change the same row at once"""
    return ' FOR UPDATE' if is_using_postgres() else ''

def execute_query(query, params=None, fetch_one=False, fetch_all=False, commit=False, return_id=False):
    """Execute a database query with automatic connection handling and reuse"""
    # Try to reuse connection from Flask g object if in request context
    conn = None
    reuse_conn = False
    try:
        if g and 'db' in g:
            conn = g.db
            reuse_conn = True
    except (RuntimeError, AttributeError):
        pass # Not in request context

    if not conn:
        conn = get_db_connection()
        reuse_conn = False
        
    if not conn:
        # Avoid crashing if get_db_connection returned None
        db_type = 'Postgres' if is_using_postgres() else 'SQLite'
        raise RuntimeError(f"Database connection failed. Connection mode: {db_type}")

    try:
        if is_using_postgres():
            # PostgreSQL - Use DictCursor for both name and index access (best compatibility)
            from psycopg2.extras import DictCursor
            cursor = conn.cursor(cursor_factory=DictCursor)
            
            # UNAMBIGUOUS NORMALIZATION:
            # 1. Temporarily hide all placeholders (? and %s) using a unique token
            # This handles cases where query was already processed by sql() vs partially
            pg_query = query.replace('%s', '@@@PGPH@@@').replace('?', '@@@PGPH@@@')
            
            # 2. Escape all literal '%' signs in the query safely
            pg_query = pg_query.replace('%', '%%')
            
            # 3. Restore hidden placeholders to the PostgreSQL %s format
            pg_query = pg_query.replace('@@@PGPH@@@', '%s')
            
            # If return_id is True, we append RETURNING id to the query if it's an INSERT
            if return_id and "INSERT INTO" in pg_query.upper() and "RETURNING" not in pg_query.upper():
                pg_query += " RETURNING id"
                
            cursor.execute(pg_query, params or ())
        else:
            # SQLite - Ensure query uses ? placeholders
            cursor = conn.cursor()
            sqlite_query = query.replace('%s', '?')
            cursor.execute(sqlite_query, params or ())
        
        if commit:
            conn.commit()
        
        if fetch_one:
            result = cursor.fetchone()
            cursor.close()
            return dict(result) if result else None
        elif fetch_all:
            result = cursor.fetchall()
            cursor.close()
            return [dict(row) for row in result]
        elif return_id:
            if is_using_postgres():
                result = cursor.fetchone()
                val = result[0] if result else None
            else:
                val = cursor.lastrowid
            cursor.close()
            return val
        else:
            cursor.close()
            return None
    except Exception as e:
        if conn:
            try:
                conn.rollback()
            except: pass
        # Log context for production 500 errors
        try:
            from flask import current_app
            if current_app:
                log_query = pg_query if 'pg_query' in locals() else query
                log_params = "[REDACTED]" if any(k in log_query.lower() for k in ['password', 'token', 'secret', 'key']) else str(params)
                current_app.logger.error(f"Database Error: {str(e)}\nQuery: {log_query}\nParams: {log_params}")
        except: pass
        raise e
    finally:
        if conn and not reuse_conn:
            release_db_connection(conn)

# --- Input Validation ---
def sanitize_input(text, max_length=500):
    """Sanitize text input to prevent injection attacks"""
    if text is None:
        return ""
    if not isinstance(text, str):
        return str(text)
    # Remove any null bytes
    text = text.replace('\x00', '')
    # Remove potentially dangerous HTML tags (basic)
    text = re.sub(r'<[^>]*>', '', text)
    # Limit length
    return text[:max_length].strip()

def validate_username(username):
    """Validate username: 3-20 chars, alphanumeric and underscore only"""
    if not username or len(username) < 3 or len(username) > 20:
        return False, "Username must be 3-20 characters long"
    if not re.match(r'^[a-zA-Z0-9_]+$', username):
        return False, "Username can only contain letters, numbers, and underscores"
    return True, ""

def validate_password(password):
    """Validate password: min 8 chars, must contain letter and number"""
    if not password or len(password) < 8:
        return False, "Password must be at least 8 characters long"
    if not re.search(r'[a-zA-Z]', password):
        return False, "Password must contain at least one letter"
    if not re.search(r'[0-9]', password):
        return False, "Password must contain at least one number"
    return True, ""

MAX_AMOUNT = 10_000_000_000  # 1,000 crore

class AmountError(ValueError):
    """A money value that can't be used. The app answers 400 with its message."""

class ProfileError(AmountError):
    """A profile field that can't be used"""

def parse_amount(value, allow_zero=False, field='Amount'):
    """Money value as a float. Raises AmountError with a message for the user if it isn't usable."""
    try:
        if isinstance(value, bool):
            raise ValueError
        amount = float(value)
    except (TypeError, ValueError):
        raise AmountError(f'{field} must be a number') from None
    if not math.isfinite(amount) or amount > MAX_AMOUNT:
        raise AmountError(f'{field} is not a valid amount' if not math.isfinite(amount) else f'{field} is too large')
    if amount < 0 or (amount == 0 and not allow_zero):
        raise AmountError(f"{field} {'cannot be negative' if allow_zero else 'must be more than 0'}")
    return amount

def parse_text(value, field):
    """Text that must be filled in, without spaces around it"""
    text = value.strip() if isinstance(value, str) else ''
    if not text:
        raise AmountError(f'{field} is required')
    return text

def parse_balance(value, field='Balance'):
    """An account balance. Unlike other amounts it may be below zero, e.g. on a credit card."""
    if value in (None, ''):
        return 0.0
    try:
        negative = float(value) < 0
    except (TypeError, ValueError):
        raise AmountError(f'{field} must be a number') from None
    amount = parse_amount(-float(value) if negative else value, allow_zero=True, field=field)
    return round(-amount if negative else amount, 2)

def parse_day(value, field='Date'):
    """A date as YYYY-MM-DD"""
    try:
        day = to_date(value)
    except (TypeError, ValueError):
        raise AmountError(f'{field} is not valid. Use YYYY-MM-DD.') from None
    if not 2000 <= day.year <= 2100:
        raise AmountError(f'{field} must be after the year 2000')
    return day.isoformat()

def parse_past_day(value):
    """The date of an expense or income, as a date. Up to a year ahead is fine for payments already planned."""
    day = to_date(parse_day(value))
    if day > user_now().date() + timedelta(days=366):
        raise AmountError('This date is more than a year away. Please check the year.')
    return day

def parse_profile(data):
    """Profile fields ready to save. Age and income are optional, so blank ones are fine."""
    age = data.get('age')
    if age in (None, ''):
        age = None
    else:
        try:
            age = int(str(age))
        except ValueError:
            raise ProfileError('Age must be a whole number') from None
        if not 1 <= age <= 120:
            raise ProfileError('Age must be between 1 and 120')
    income = data.get('monthly_income')
    income = 0 if income in (None, '') else parse_amount(income, allow_zero=True, field='Monthly income')
    return data.get('full_name'), age, data.get('occupation'), income

def validate_email_address(email):
    """Validate email format"""
    try:
        # Skip DNS check in development/local
        validate_email(email, check_deliverability=False)
        return True, ""
    except EmailNotValidError as e:
        return False, str(e)

# --- Exchange Rate Utilities ---

# Static exchange rates (fallback) - updated periodically
EXCHANGE_RATES_FALLBACK = {
    'USD': 1.0,
    'EUR': 0.92,
    'GBP': 0.79,
    'INR': 83.12,
    'JPY': 149.50,
    'CAD': 1.36,
    'AUD': 1.53,
    'CNY': 7.24,
    'CHF': 0.88,
    'MXN': 17.15,
    'BRL': 4.97,
    'KRW': 1320.0,
    'SGD': 1.34,
    'HKD': 7.82,
    'NOK': 10.65,
    'SEK': 10.42,
    'DKK': 6.87,
    'NZD': 1.64,
    'ZAR': 18.42,
    'RUB': 91.50,
    'TRY': 32.15,
    'AED': 3.67,
    'SAR': 3.75,
    'THB': 35.50,
    'MYR': 4.72,
    'PHP': 56.20,
    'IDR': 15750.0,
    'VND': 24500.0,
    'PKR': 278.50,
    'BDT': 110.0,
    'NGN': 1550.0,
    'EGP': 30.90,
    'PLN': 4.05,
    'CZK': 22.85,
    'HUF': 358.0,
    'ILS': 3.70,
    'CLP': 890.0,
    'COP': 3950.0,
    'PEN': 3.75,
    'ARS': 870.0
}

CURRENCY_SYMBOLS = {
    'USD': '$', 'EUR': '€', 'GBP': '£', 'INR': '₹', 'JPY': '¥',
    'CAD': 'C$', 'AUD': 'A$', 'CNY': '¥', 'CHF': 'Fr', 'MXN': '$',
    'BRL': 'R$', 'KRW': '₩', 'SGD': 'S$', 'HKD': 'HK$', 'NOK': 'kr',
    'SEK': 'kr', 'DKK': 'kr', 'NZD': 'NZ$', 'ZAR': 'R', 'RUB': '₽',
    'TRY': '₺', 'AED': 'د.إ', 'SAR': '﷼', 'THB': '฿', 'MYR': 'RM',
    'PHP': '₱', 'IDR': 'Rp', 'VND': '₫', 'PKR': '₨', 'BDT': '৳',
    'NGN': '₦', 'EGP': '£', 'PLN': 'zł', 'CZK': 'Kč', 'HUF': 'Ft',
    'ILS': '₪', 'CLP': '$', 'COP': '$', 'PEN': 'S/', 'ARS': '$'
}

def fetch_exchange_rates(base_currency='USD'):
    """
    Fetch exchange rates from ExchangeRate-API and cache in database
    Returns: dict of currency rates or None if failed
    """
    # Fallback static rates for severe failure
    FINAL_FALLBACK = {
        'INR': {'USD': 0.012, 'EUR': 0.011, 'GBP': 0.0095, 'JPY': 1.75, 'CNY': 0.085, 'AUD': 0.018, 'CAD': 0.016},
        'USD': {'INR': 83.0, 'EUR': 0.92, 'GBP': 0.79, 'JPY': 145.0, 'CNY': 7.1, 'AUD': 1.5, 'CAD': 1.35},
        'EUR': {'INR': 90.0, 'USD': 1.09, 'GBP': 0.86, 'JPY': 158.0, 'CNY': 7.7, 'AUD': 1.63, 'CAD': 1.47}
    }
    
    try:
        # Check cache via execute_query
        rows = execute_query(
            sql("SELECT target_currency, rate, last_updated FROM exchange_rates WHERE base_currency = %s"),
            (base_currency,),
            fetch_all=True
        )
        
        cached_rates = {}
        refresh_needed = True
        
        if rows:
            for row in rows:
                target = row['target_currency']
                rate = row['rate']
                updated = row['last_updated']
                
                cached_rates[target] = rate
                
                try:
                    if isinstance(updated, str):
                        last = datetime.fromisoformat(updated.split('.')[0].replace('Z', ''))
                    else:
                        last = updated
                    
                    if datetime.now() - last < timedelta(hours=24):
                        refresh_needed = False
                except:
                    pass
            
            if cached_rates and not refresh_needed:
                return cached_rates
        else:
            refresh_needed = True
    except Exception:
        pass # Table might not exist or other DB issue
            
    try:
        # API Fetch
        url = f"https://api.exchangerate-api.com/v4/latest/{base_currency}"
        response = requests.get(url, timeout=5)
        
        if response.status_code == 200:
            data = response.json()
            rates = data.get('rates', {})
            
            # Cache them via execute_query
            for target, rate in rates.items():
                try:
                    now_str = datetime.now().isoformat()
                    if is_using_postgres():
                        execute_query(sql("""
                            INSERT INTO exchange_rates (base_currency, target_currency, rate, last_updated)
                            VALUES (%s, %s, %s, %s)
                            ON CONFLICT(base_currency, target_currency) 
                            DO UPDATE SET rate = EXCLUDED.rate, last_updated = EXCLUDED.last_updated
                        """), (base_currency, target, rate, datetime.now()), commit=True)
                    else:
                        execute_query(sql("INSERT OR REPLACE INTO exchange_rates (base_currency, target_currency, rate, last_updated) VALUES (%s,%s,%s,%s)"),
                                  (base_currency, target, rate, now_str), commit=True)
                except:
                    continue
            
            return rates
            
        return cached_rates if cached_rates else FINAL_FALLBACK.get(base_currency, EXCHANGE_RATES_FALLBACK)
        
    except Exception as e:
        print(f"fetch_exchange_rates error: {e}")
        return FINAL_FALLBACK.get(base_currency, EXCHANGE_RATES_FALLBACK)
