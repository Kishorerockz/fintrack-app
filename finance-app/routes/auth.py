from flask import Blueprint, request, jsonify, session, current_app
from services.mailer import can_send_email, send_in_background
from app_extensions import bcrypt, limiter
from utils import (
    find_user, get_db_connection, sql, sanitize_input, 
    generate_access_token, generate_refresh_token, verify_jwt_token,
    generate_verification_token, generate_reset_token, generate_2fa_token, verify_token,
    send_verification_email, send_password_reset_email, send_code_email, find_user_by_email, verify_reset_token,
    jwt_required, get_current_user, is_using_postgres, get_db_type, login_required,
    execute_query, validate_username, validate_password, validate_email_address,
    execute_transaction, new_session_id, set_password, mark_email_owned, revoke_session, parse_profile,
    JWT_ACCESS_TOKEN_EXPIRES, JWT_REFRESH_TOKEN_EXPIRES
)
import os
import secrets
import time
import sqlite3
import logging
import traceback
# Handle optional PostgreSQL import
try:
    import psycopg2
except ImportError:
    pass
from datetime import datetime, timedelta
from functools import lru_cache
import uuid
import pyotp
import qrcode
import base64
from io import BytesIO
from google.oauth2 import id_token
from google.auth.transport import requests as google_requests
from services.backup_codes import backup_codes_left, new_backup_codes, use_backup_code

auth_bp = Blueprint('auth', __name__)

# Verification codes cache (in-memory)
verification_codes_cache = {}

def two_factor_challenge(user_id):
    """Login response for 2FA users: no session or access token until the code is verified"""
    return jsonify({
        'success': True,
        'requires_2fa': True,
        'temp_token': generate_2fa_token(user_id),
        'message': 'Two-factor authentication code required'
    })

def _identity_rate_limit_key():
    """Rate limit by targeted account, so one person cannot be flooded with codes"""
    data = request.get_json(silent=True)
    identifier = data.get('identifier') if isinstance(data, dict) else None
    return f"verify-identity:{str(identifier or '').strip().lower()[:100]}"

@lru_cache(maxsize=1)
def _unknown_user_hash():
    """Checked when no account matches, so the answer takes as long as for a wrong password"""
    return bcrypt.generate_password_hash(secrets.token_hex(16)).decode('utf-8')

@auth_bp.route("/api/login", methods=["POST"])
@limiter.limit("5 per minute")
def login():
    data = request.json
    
    # Input validation
    if not data:
        return jsonify({'success': False, 'message': 'No data provided'}), 400
    
    username_or_email = sanitize_input(data.get('username') or data.get('email', ''), max_length=100)
    password = data.get('password', '')
    
    if not username_or_email or not password:
        return jsonify({'success': False, 'message': 'Username/Email and password are required'}), 400

    try:
        # Check username OR email and fetch preferences in one go
        user = find_user(username_or_email, 'id, username, full_name, password, email, profile_pic, default_page, is_2fa_enabled')

        # Always check a password, even without an account
        password_matches = bcrypt.check_password_hash(
            (user and user['password']) or _unknown_user_hash(), password
        )

        if user and password_matches:
            # execute_query returns dict, simplifying mapping
            user_id = user['id']
            user_username = user['username']
            user_full_name = user['full_name']
            user_email = user['email']
            user_profile_pic = user['profile_pic']
            default_page = user['default_page'] or 'dashboard'
            
            if user['is_2fa_enabled']:
                return two_factor_challenge(user_id)

            # Create session for backwards compatibility
            session.permanent = True
            session['user_id'] = user_id
            session['username'] = user_username
            session['full_name'] = user_full_name if user_full_name else user_username
            session['email'] = user_email
            session['profile_pic'] = user_profile_pic
            
            # Generate JWT tokens
            session_id = new_session_id()
            access_token = generate_access_token(user_id, user_username, user_email, session_id)
            refresh_token = generate_refresh_token(user_id, session_id)
            
            return jsonify({
                'success': True,
                'user': {
                    'id': user_id,
                    'username': user_username,
                    'full_name': user_full_name if user_full_name else user_username,
                    'email': user_email,
                    'profile_pic': user_profile_pic,
                    'default_page': default_page
                },
                'access_token': access_token,
                'refresh_token': refresh_token,
                'token_type': 'Bearer',
                'expires_in': int(JWT_ACCESS_TOKEN_EXPIRES.total_seconds()) if hasattr(JWT_ACCESS_TOKEN_EXPIRES, 'total_seconds') else JWT_ACCESS_TOKEN_EXPIRES
            })

        # Same answer either way, so nobody can find out which usernames or emails have an account
        return jsonify({'success': False, 'message': 'Wrong username or password'}), 400
    except Exception as e:
        print(f"Login error: {e}")
        logging.error("Login exception:", exc_info=True)
        return jsonify({'success': False, 'message': 'An error occurred during login'}), 500

def verify_google_token(token):
    google_client_id = os.getenv('VITE_GOOGLE_CLIENT_ID', "754539334497-b6nuc63vu1r47u7h2rpoqsdkqijvmfji.apps.googleusercontent.com")
    return id_token.verify_oauth2_token(token, google_requests.Request(), google_client_id, clock_skew_in_seconds=15)

def identity_problem(user, data):
    """
    Check it is really the account's owner before something that can't be undone: by password, or by
    signing in with Google again, since Google users never chose a password. Returns a message, or None if fine.
    """
    if data.get('google_token'):
        try:
            info = verify_google_token(data['google_token'])
        except ValueError:
            return 'Google sign-in failed. Please try again.'
        if not user['google_id'] or info.get('sub') != user['google_id']:
            return "That Google account isn't linked to this account"
        # An old token could have been copied from an earlier login
        if time.time() - info.get('iat', 0) > 300:
            return 'Please sign in with Google again'
        return None
    if not bcrypt.check_password_hash(user['password'], data.get('password') or ''):
        return 'Incorrect password'
    return None

@auth_bp.route("/api/auth/google", methods=["POST"])
@limiter.limit("5 per minute")
def google_auth():
    """Handle Google Sign-In/Sign-Up"""
    data = request.json
    token = data.get('token')
    
    if not token:
        return jsonify({'success': False, 'message': 'Token is required'}), 400
        
    try:
        # Verify the token
        id_info = verify_google_token(token)
        
        # Google also signs in addresses it hasn't confirmed; those don't prove who owns the email
        if not id_info.get('email_verified'):
            return jsonify({'success': False, 'message': 'Please verify your email with Google first'}), 403

        email = id_info['email']
        name = id_info.get('name', '')
        picture = id_info.get('picture', '')
        
        # Check if user exists
        user = find_user_by_email(email, 'id, username, full_name, profile_pic, is_2fa_enabled, email_verified, owner_confirmed, google_id')
        
        # New variable for Google ID if from id_info
        google_id_val = id_info['sub']
        password_removed = False
        
        if user:
            # User exists - Log them in
            user_id = user['id']
            if user['is_2fa_enabled']:
                return two_factor_challenge(user_id)

            username = user['username']
            full_name = user['full_name']
            current_pic = user['profile_pic']
            default_page = user.get('default_page', 'dashboard') or 'dashboard'
            
            # If profile_pic is missing and we have one from Google, update it
            if not current_pic and picture:
                execute_query(sql("UPDATE users SET profile_pic = ? WHERE id = ?"), (picture, user_id), commit=True)
                current_pic = picture
            
            # Unless whoever knows the password proved this email is theirs, it may be a stranger's.
            # Google has proved who owns it now: drop the password and end its logins.
            if not user['email_verified'] or not (user['owner_confirmed'] or user['google_id']):
                set_password(user_id, bcrypt.generate_password_hash(secrets.token_urlsafe(32)).decode('utf-8'))
                mark_email_owned(user_id)
                password_removed = True
            
        else:
            # New user - Create account
            # Generate a unique username from email prefix + random string
            base_username = email.split('@')[0]
            random_suffix = str(uuid.uuid4())[:4]
            username = f"{base_username}_{random_suffix}"
            
            # Create a random strong password
            random_password = str(uuid.uuid4())
            hashed_password = bcrypt.generate_password_hash(random_password).decode('utf-8')
            
            # Create account
            user_id = execute_query(
                sql("INSERT INTO users (username, email, password, full_name, email_verified, profile_pic) VALUES (?, ?, ?, ?, ?, ?)"),
                (username, email, hashed_password, name, True, picture),
                commit=True,
                return_id=True
            )
            full_name = name
            current_pic = picture
            default_page = 'dashboard'
            
        # Create session
        session.permanent = True
        session['user_id'] = user_id
        session['username'] = username
        session['full_name'] = full_name
        session['profile_pic'] = current_pic
        
        # Link Google ID
        execute_query(sql("UPDATE users SET google_id = ? WHERE id = ?"), (google_id_val, user_id), commit=True)
        
        # Generate JWT
        session_id = new_session_id()
        access_token = generate_access_token(user_id, username, email, session_id)
        refresh_token = generate_refresh_token(user_id, session_id)
        
        return jsonify({
            'success': True,
            'access_token': access_token,
            'refresh_token': refresh_token,
            'password_removed': password_removed,
            'user': {
                'id': user_id,
                'email': email,
                'username': username,
                'full_name': full_name,
                'profile_pic': current_pic,
                'default_page': default_page
            }
        })
        
    except ValueError as e:
        print(f"Token verification failed: {e}")
        return jsonify({'success': False, 'message': 'Invalid Google token'}), 401
    except Exception as e:
        print(f"Google auth error: {e}")
        return jsonify({'success': False, 'message': 'An error occurred during Google Sign-In'}), 500

@auth_bp.route("/api/register", methods=["POST"])
@limiter.limit("20 per hour")
def register():
    data = request.json
    
    # Input validation
    if not data:
        return jsonify({'success': False, 'message': 'No data provided'}), 400
    
    username = sanitize_input(data.get('username', ''), max_length=20)
    email = sanitize_input(data.get('email', ''), max_length=100)
    password = data.get('password', '')
    full_name = sanitize_input(data.get('full_name', username), max_length=100)
    
    currency = sanitize_input(data.get('currency', 'INR'), max_length=10)
    
    # Validate input
    valid, error_msg = validate_username(username)
    if not valid:
        return jsonify({'success': False, 'message': error_msg}), 400
    
    valid, error_msg = validate_email_address(email)
    if not valid:
        return jsonify({'success': False, 'message': f'Invalid email: {error_msg}'}), 400
    
    valid, error_msg = validate_password(password)
    if not valid:
        return jsonify({'success': False, 'message': error_msg}), 400
    
    try:
        # Check if username exists
        existing_user = execute_query(
            "SELECT id FROM users WHERE LOWER(username) = LOWER(?)",
            (username,),
            fetch_one=True
        )
        if existing_user:
            return jsonify({'success': False, 'message': 'Username already exists'}), 409
            
        # Check if email exists
        existing_email = find_user_by_email(email, 'id')
        if existing_email:
            return jsonify({'success': False, 'message': 'Email already exists'}), 409
            
        # Hash password
        hashed_password = bcrypt.generate_password_hash(password).decode('utf-8')
        
        # Insert user
        user_id = execute_query(
            sql("INSERT INTO users (username, email, password, full_name, currency) VALUES (?, ?, ?, ?, ?)"),
            (username, email, hashed_password, full_name, currency),
            commit=True,
            return_id=True
        )
        
        # The account works right away. Confirming the email makes password resets reach the right person.
        send_in_background(send_verification_email, email, username, generate_verification_token(user_id, email))
        
        return jsonify({
            'success': True, 
            'message': 'Account created successfully!'
        })
    except (sqlite3.IntegrityError, psycopg2.IntegrityError) as e:
        return jsonify({'success': False, 'message': 'Username or email already exists'}), 409
    except Exception as e:
        print(f"Registration error: {e}")
        try:
            with open('logs/auth_error.log', 'a') as f:
                f.write(f"\n--- Registration Error {datetime.now()} ---\n")
                f.write(traceback.format_exc())
                f.write(f"Error: {str(e)}\n")
        except:
            pass
        return jsonify({'success': False, 'message': 'An error occurred during registration'}), 500

@auth_bp.route("/api/auth/verify-email", methods=["POST"])
@login_required
def verify_email_endpoint():
    """
    Confirm an email with the link sent to it. Only while logged in: the link alone would let the owner
    of the address approve an account that a stranger made with it.
    """
    token = (request.json or {}).get('token')
    
    if not token:
        return jsonify({'success': False, 'message': 'Verification token is required'}), 400
    
    payload = verify_token(token, 'email_verification')
    if not payload:
        return jsonify({'success': False, 'message': 'This link has expired. Ask for a new one on your dashboard.'}), 400
    
    try:
        user = execute_query("SELECT email FROM users WHERE id = ?", (request.user_id,), fetch_one=True)
        if payload['user_id'] != request.user_id or payload['email'].lower() != (user['email'] or '').lower():
            return jsonify({'success': False, 'message': 'This link belongs to another account. Log in to that one and open it again.'}), 403
        mark_email_owned(request.user_id)

        return jsonify({'success': True, 'message': 'Your email is confirmed'})
    except Exception as e:
        print(f"Email verification error: {e}")
        return jsonify({'success': False, 'message': 'An error occurred during verification'}), 500

@auth_bp.route("/api/auth/resend-verification", methods=["POST"])
@limiter.limit("3 per 15 minutes")
def resend_verification_endpoint():
    data = request.json
    if not data or not data.get('email'):
        return jsonify({'success': False, 'message': 'Email is required'}), 400
    
    email = sanitize_input(data.get('email'), max_length=100)
    
    try:
        if not can_send_email():
            return jsonify({'success': False, 'message': "Emails can't be sent right now. Please try again later."}), 503
        user = find_user_by_email(email, 'id, username, email, email_verified')
        if user and not user['email_verified']:
            token = generate_verification_token(user['id'], user['email'])
            send_in_background(send_verification_email, user['email'], user['username'], token)

        # Same answer whether or not the account exists
        return jsonify({'success': True, 'message': 'If the email needs verifying, a verification link has been sent.'})
    except Exception as e:
        print(f"Resend verification error: {e}")
        return jsonify({'success': False, 'message': 'An error occurred'}), 500

@auth_bp.route("/api/auth/request-password-reset", methods=["POST"])
@limiter.limit("5 per hour")
def request_password_reset_endpoint():
    data = request.json
    if not data or not data.get('email'):
        return jsonify({'success': False, 'message': 'Email is required'}), 400
    
    email = sanitize_input(data.get('email'), max_length=100)
    
    try:
        # Checked before looking for the account, so the answer says nothing about who has one
        if not can_send_email():
            return jsonify({
                'success': False,
                'message': "We can't send emails right now, so we can't reset your password. "
                           'If your email is a Google account, you can log in with Google instead.'
            }), 503

        user = find_user_by_email(email, 'id, username, email')
        
        if user:
            reset_token = generate_reset_token(user['id'], user['email'])
            success, error_msg = send_password_reset_email(user['email'], user['username'], reset_token)
            if not success:
                logging.error(f"Failed to send password reset email for user {user['id']}: {error_msg}")

        # Same answer whether or not the account exists
        return jsonify({'success': True, 'message': 'If the email exists, a password reset link has been sent.'})
    except Exception as e:
        print(f"Password reset request error: {e}")
        return jsonify({'success': False, 'message': 'An error occurred'}), 500

@auth_bp.route("/api/forgotpassword", methods=["POST"])
@limiter.limit("5 per hour")
def forgot_password_api():
    return request_password_reset_endpoint()

@auth_bp.route("/api/resetpassword/<token>", methods=["PUT"])
@limiter.limit("10 per hour")
def reset_password_api(token):
    data = request.json or {}
    if not data or not data.get('password'):
        return jsonify({'success': False, 'message': 'New password is required'}), 400
    
    new_password = data.get('password')
    
    payload = verify_reset_token(token)
    if not payload:
        return jsonify({
            'success': False, 'expired': True,
            'message': 'This link has expired or was already used. Ask for a new one.'
        }), 400
    
    valid, error_msg = validate_password(new_password)
    if not valid:
        return jsonify({'success': False, 'message': error_msg}), 400
    
    try:
        user_id = payload['user_id']
        hashed_password = bcrypt.generate_password_hash(new_password).decode('utf-8')
        
        set_password(user_id, hashed_password)
        # The link was sent to this email, so using it proves they own it
        mark_email_owned(user_id)
        
        return jsonify({'success': True, 'message': 'Password reset successfully!'})
    except Exception as e:
        print(f"Password reset error: {e}")
        return jsonify({'success': False, 'message': 'An error occurred during password reset'}), 500

@auth_bp.route("/api/logout", methods=["POST"])
def logout():
    session.clear()
    auth_header = request.headers.get('Authorization', '')
    payload = verify_jwt_token(auth_header[7:]) if auth_header.startswith('Bearer ') else None
    # The short-lived token may have run out, but the login it belongs to must still end
    renewal = (request.get_json(silent=True) or {}).get('refresh_token')
    payload = payload or (verify_jwt_token(renewal, 'refresh') if isinstance(renewal, str) else None)
    if payload:
        revoke_session(payload)
    return jsonify({'success': True, 'message': 'Logged out successfully'})

@auth_bp.route("/api/auth/refresh", methods=["POST"])
def refresh_token_endpoint():
    data = request.json
    if not data or not data.get('refresh_token'):
        return jsonify({'success': False, 'message': 'Refresh token is required'}), 400
    
    refresh_token = data.get('refresh_token')
    
    payload = verify_jwt_token(refresh_token, 'refresh')
    if not payload:
        return jsonify({'success': False, 'message': 'Invalid or expired refresh token'}), 401
    
    user_id = payload['user_id']
    
    try:
        user = execute_query(
            sql("SELECT username, email FROM users WHERE id = ?"),
            (user_id,),
            fetch_one=True
        )
        
        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404
        
        username = user['username']
        email = user['email']
        
        access_token = generate_access_token(user_id, username, email, payload.get('sid'))
        
        expires_in = int(JWT_ACCESS_TOKEN_EXPIRES.total_seconds()) if hasattr(JWT_ACCESS_TOKEN_EXPIRES, 'total_seconds') else JWT_ACCESS_TOKEN_EXPIRES
        
        return jsonify({
            'success': True,
            'access_token': access_token,
            'token_type': 'Bearer',
            'expires_in': expires_in
        })
    except Exception as e:
        print(f"Token refresh error: {e}")
        return jsonify({'success': False, 'message': 'Failed to refresh token'}), 500

@auth_bp.route("/api/check_auth")
def check_auth():
    """Verify the validity of the JWT and return user info"""
    start_time = time.time()
    from flask import current_app
    auth_header = request.headers.get("Authorization")
    if not auth_header or not auth_header.startswith("Bearer "):
        return jsonify({"authenticated": False}), 200

    token = auth_header.split(" ")[1]
    
    # P7: Use utility helper for consistent validation
    # P3.1: verify_jwt_token handles payload extraction and error handling
    payload = verify_jwt_token(token)
    if not payload:
        return jsonify({"authenticated": False}), 200
        
    user_id = payload.get("user_id")
    if not user_id:
        return jsonify({"authenticated": False}), 200

    # Use execute_query for portability and safe connection management
    # Note: In most 'checks', returning user_id is enough. 
    # But if the frontend expects profile info here, we keep it but optimize it.
    # However, for pure latency, we should consider if this is needed.
    # Since we just fixed connection logic, this should be sub-ms now.
    user_row = execute_query(
        sql("SELECT id, username, full_name, email, profile_pic, default_page FROM users WHERE id = ?"),
        (user_id,),
        fetch_one=True
    )
    
    duration = (time.time() - start_time) * 1000
    current_app.logger.info(f"check_auth latency: {duration:.2f}ms")

    if user_row:
        # execute_query returns dict, simplifying mapping
        return jsonify({
            "authenticated": True,
            "user": {
                'id': user_row['id'],
                'username': user_row['username'],
                'full_name': user_row['full_name'] or user_row['username'],
                'email': user_row['email'],
                'profile_pic': user_row['profile_pic'],
                'default_page': user_row['default_page'] or 'dashboard'
            },
            "latency_ms": round(duration, 2)
        })
        
    return jsonify({"authenticated": False}), 200

@auth_bp.route("/api/auth/change-password", methods=["PUT"])
@login_required
def change_password():
    data = request.json
    current_password = data.get('current_password')
    new_password = data.get('new_password')
    
    if not current_password or not new_password:
        return jsonify({'success': False, 'message': 'Current and new passwords are required'}), 400

    valid, error_msg = validate_password(new_password)
    if not valid:
        return jsonify({'success': False, 'message': error_msg}), 400

    user_id = request.user_id
    try:
        user = execute_query(
            sql("SELECT username, email, password FROM users WHERE id = ?"),
            (user_id,),
            fetch_one=True
        )
        
        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404
            
        stored_password = user['password']
        
        if not bcrypt.check_password_hash(stored_password, current_password):
            return jsonify({'success': False, 'message': 'Incorrect current password'}), 400
            
        hashed_password = bcrypt.generate_password_hash(new_password).decode('utf-8')
        
        set_password(user_id, hashed_password)

        # Other devices are logged out; this one gets a fresh login
        session_id = new_session_id()
        return jsonify({
            'success': True,
            'message': 'Password updated successfully',
            'access_token': generate_access_token(user_id, user['username'], user['email'], session_id),
            'refresh_token': generate_refresh_token(user_id, session_id)
        })
    except Exception as e:
        print(f"Error changing password: {e}")
        return jsonify({'success': False, 'message': 'An error occurred while updating password'}), 500

@auth_bp.route("/api/verify-identity", methods=["POST"])
@limiter.limit("20 per hour")
@limiter.limit("3 per hour", key_func=_identity_rate_limit_key)
def verify_identity():
    data = request.json
    if not data:
        return jsonify({'success': False, 'message': 'No data provided'}), 400
    
    identifier = sanitize_input(data.get('identifier', ''), max_length=100)
    
    if not identifier:
        return jsonify({'success': False, 'message': 'Username or email is required'}), 400
    
    try:
        user = find_user(identifier, 'id, username, email')
        
        if user:
            user_id = user['id']
            username = user['username']
            user_email = user['email']
            
            verification_code = str(secrets.randbelow(900000) + 100000)
            
            expires_at = datetime.now() + timedelta(minutes=15)
            verification_codes_cache[identifier.lower()] = {
                'code': verification_code,
                'expires_at': expires_at,
                'user_id': user_id,
                'email': user_email
            }
            
            if not send_code_email(user_email, username, verification_code):
                logging.error(f"Failed to send verification code for user {user_id}")

        # Same answer whether or not the account exists, and never the account's email
        return jsonify({
            'success': True,
            'message': 'If the account exists, a verification code has been sent to its email.'
        })
    except Exception as e:
        print(f"Verify identity error: {e}")
        return jsonify({'success': False, 'message': 'An error occurred'}), 500

@auth_bp.route("/api/reset-password-code", methods=["POST"]) # Changed execution path slightly to differentiate
@limiter.limit("3 per hour")
def reset_password_with_code():
    """Reset user password after verifying code"""
    data = request.json
    
    if not data:
        return jsonify({'success': False, 'message': 'No data provided'}), 400
    
    identifier = sanitize_input(data.get('identifier', ''), max_length=100)
    verification_code = data.get('verification_code', '')
    new_password = data.get('new_password', '')
    
    if not identifier or not verification_code or not new_password:
        return jsonify({'success': False, 'message': 'All fields are required'}), 400
    
    valid, error_msg = validate_password(new_password)
    if not valid:
        return jsonify({'success': False, 'message': error_msg}), 400
    
    try:
        now = datetime.now()
        expired_keys = [k for k, v in verification_codes_cache.items() if v['expires_at'] < now]
        for k in expired_keys:
            del verification_codes_cache[k]
        
        cache_key = identifier.lower()
        if cache_key not in verification_codes_cache:
            return jsonify({'success': False, 'message': 'Invalid or expired verification code'}), 400
        
        cached_data = verification_codes_cache[cache_key]
        
        if cached_data['code'] != verification_code:
            return jsonify({'success': False, 'message': 'Invalid or expired verification code'}), 400
        
        hashed_password = bcrypt.generate_password_hash(new_password).decode('utf-8')
        
        set_password(cached_data['user_id'], hashed_password)
        mark_email_owned(cached_data['user_id'])
        
        del verification_codes_cache[cache_key]
        
        return jsonify({
            'success': True,
            'message': 'Password reset successfully'
        })
    except Exception as e:
        print(f"Reset password error: {e}")
        return jsonify({'success': False, 'message': 'An error occurred during password reset'}), 500

def delete_user_data(user_id):
    """Delete the user and everything stored about them, in one transaction"""
    if is_using_postgres():
        rows = execute_query("""
            SELECT c.table_name FROM information_schema.columns c
            JOIN information_schema.tables t
              ON t.table_schema = c.table_schema AND t.table_name = c.table_name
            WHERE c.table_schema = current_schema() AND t.table_type = 'BASE TABLE'
              AND c.column_name = 'user_id' AND c.data_type IN ('integer', 'bigint')
        """, fetch_all=True)
        tables = [r['table_name'] for r in rows]
    else:
        rows = execute_query("SELECT name FROM sqlite_master WHERE type = 'table'", fetch_all=True)
        tables = [
            r['name'] for r in rows
            if any(c['name'] == 'user_id' for c in execute_query(f"PRAGMA table_info({r['name']})", fetch_all=True))
        ]

    own_workspaces = "(SELECT id FROM workspaces WHERE owner_id = ?)"
    execute_transaction([
        # Rows that point at the user's rows go first
        ("DELETE FROM expense_splits WHERE owed_by_user_id = ? OR expense_id IN (SELECT id FROM expenses WHERE user_id = ?)",
         (user_id, user_id)),
        # Other members keep the expenses they added to the user's workspaces, as personal expenses
        (f"UPDATE expenses SET workspace_id = NULL WHERE workspace_id IN {own_workspaces}", (user_id,)),
        (f"DELETE FROM workspace_members WHERE workspace_id IN {own_workspaces}", (user_id,)),
        ("UPDATE workspace_members SET invited_by = NULL WHERE invited_by = ?", (user_id,)),
        ("DELETE FROM workspaces WHERE owner_id = ?", (user_id,)),
        *((f'DELETE FROM "{table}" WHERE user_id = ?', (user_id,)) for table in tables),
        ("DELETE FROM users WHERE id = ?", (user_id,)),
    ])

@auth_bp.route("/api/user/delete-account", methods=["DELETE"])
@login_required
def delete_account():
    user_id = request.user_id
    data = request.json or {}
    if not data.get('password') and not data.get('google_token'):
        return jsonify({'success': False, 'message': 'Password is required to delete account'}), 400
        
    try:
        user = execute_query("SELECT password, google_id FROM users WHERE id = ?", (user_id,), fetch_one=True)
        if not user:
            return jsonify({'success': False, 'message': 'User not found'}), 404
            
        problem = identity_problem(user, data)
        if problem:
            return jsonify({'success': False, 'message': problem}), 400
            
        delete_user_data(user_id)
            
        # Clear session
        session.clear()
        return jsonify({'success': True, 'message': 'Account deleted successfully'})
        
    except Exception as e:
        print(f"Error deleting account: {e}")
        return jsonify({'success': False, 'message': 'Failed to delete account'}), 500

@auth_bp.route("/api/profile", methods=["GET"])
@login_required
def get_user_profile():
    user_id = request.user_id
    
    # Select all fields
    fields = "id, username, email, full_name, age, occupation, monthly_income, profile_pic, profile_created, is_2fa_enabled, google_id, email_verified"
    
    user = execute_query(
        sql(f"SELECT {fields} FROM users WHERE id=%s"),
        (user_id,),
        fetch_one=True
    )
    
    if not user:
        return jsonify({'success': False, 'message': 'User not found'}), 404
        
    # execute_query returns dict
    user['is_2fa_enabled'] = bool(user['is_2fa_enabled'])
    user['backup_codes_left'] = backup_codes_left(user_id)
    user['google_linked'] = bool(user.pop('google_id'))
    user['email_verified'] = bool(user['email_verified'])
    return jsonify(user)

@auth_bp.route("/api/profile", methods=["PUT"])
@login_required
def update_user_profile():
    user_id = request.user_id
    data = request.json
    
    full_name, age, occupation, monthly_income = parse_profile(data)
    
    # Note: Email update is not allowed here for security/verification reasons
    
    try:
        execute_query(sql("""
            UPDATE users 
            SET full_name=%s, age=%s, occupation=%s, monthly_income=%s
            WHERE id=%s
        """), (full_name, age, occupation, monthly_income, user_id), commit=True)
            
        # Update session if needed
        if full_name:
            session['full_name'] = full_name
            
        return jsonify({'success': True, 'message': 'Profile updated successfully'})
    except Exception:
        logging.error("Profile update failed:", exc_info=True)
        return jsonify({'success': False, 'message': 'Failed to update profile'}), 500

@auth_bp.route("/api/auth/setup-2fa", methods=["POST"])
@login_required
def setup_2fa():
    user_id = request.user_id
    
    user = execute_query(sql("SELECT email, is_2fa_enabled FROM users WHERE id=%s"), (user_id,), fetch_one=True)
    if not user:
        return jsonify({'success': False, 'message': 'User not found'}), 404
    # Replacing an active secret would lock the user out and skip the password check on disable
    if user['is_2fa_enabled']:
        return jsonify({'success': False, 'message': '2FA is already enabled'}), 400
    user_email = user['email']
    
    # Generate new secret
    secret = pyotp.random_base32()
    
    # Generate QR Code URI
    totp_uri = pyotp.totp.TOTP(secret).provisioning_uri(
        name=user_email,
        issuer_name="FinTrack App"
    )
    
    # Generate QR Code image
    qr = qrcode.QRCode(version=1, box_size=10, border=5)
    qr.add_data(totp_uri)
    qr.make(fit=True)
    img = qr.make_image(fill_color="black", back_color="white")
    
    buffered = BytesIO()
    img.save(buffered, format="PNG")
    img_str = base64.b64encode(buffered.getvalue()).decode()
    
    execute_query(sql("UPDATE users SET totp_secret=%s WHERE id=%s"), (secret, user_id), commit=True)
    
    return jsonify({
        'success': True,
        'secret': secret,
        'qr_code': f"data:image/png;base64,{img_str}"
    })

@auth_bp.route("/api/auth/enable-2fa", methods=["POST"])
@auth_bp.route("/api/auth/2fa/verify", methods=["POST"])
@login_required
def verify_2fa_code():
    user_id = request.user_id
    data = request.json
    code = data.get('code')
    
    if not code:
        return jsonify({'success': False, 'message': 'Verification code required'}), 400
        
    user = execute_query(sql("SELECT totp_secret FROM users WHERE id=%s"), (user_id,), fetch_one=True)
    if not user:
        return jsonify({'success': False, 'message': 'User not found'}), 404
        
    secret = user['totp_secret']
    if not secret:
        return jsonify({'success': False, 'message': '2FA not setup'}), 400
        
    totp = pyotp.TOTP(secret)
    if totp.verify(code):
        execute_query(sql("UPDATE users SET is_2fa_enabled=%s WHERE id=%s"), (True, user_id), commit=True)
        return jsonify({'success': True, 'message': '2FA enabled successfully', 'backup_codes': new_backup_codes(user_id)})
    else:
        return jsonify({'success': False, 'message': 'Invalid verification code'}), 400

@auth_bp.route("/api/auth/disable-2fa", methods=["POST"])
@login_required
def disable_2fa():
    user_id = request.user_id
    data = request.json or {}
    if not data.get('password') and not data.get('google_token'):
        return jsonify({'success': False, 'message': 'Password required to disable 2FA'}), 400
        
    user = execute_query("SELECT password, google_id FROM users WHERE id = ?", (user_id,), fetch_one=True)
    if not user:
        return jsonify({'success': False, 'message': 'User not found'}), 404
        
    problem = identity_problem(user, data)
    if problem:
        # 400, not 401: the session is still valid and the client logs out on 401
        return jsonify({'success': False, 'message': problem}), 400
    
    execute_query(sql("UPDATE users SET is_2fa_enabled=%s, totp_secret=NULL, backup_codes=NULL WHERE id=%s"), (False, user_id), commit=True)
    
    return jsonify({'success': True, 'message': '2FA disabled successfully'})

@auth_bp.route("/api/auth/backup-codes", methods=["POST"])
@limiter.limit("10 per hour")
@login_required
def create_backup_codes():
    """New codes for logging in without the phone. The old ones stop working."""
    user = execute_query("SELECT password, google_id, is_2fa_enabled FROM users WHERE id = ?", (request.user_id,), fetch_one=True)
    if not user or not user['is_2fa_enabled']:
        return jsonify({'success': False, 'message': 'Set up 2FA first'}), 400
    problem = identity_problem(user, request.json or {})
    if problem:
        return jsonify({'success': False, 'message': problem}), 400
    return jsonify({'success': True, 'backup_codes': new_backup_codes(request.user_id)})
    
@auth_bp.route("/api/auth/verify-2fa", methods=["POST"])
@limiter.limit("5 per minute")
def verify_2fa():
    data = request.json
    temp_token = data.get('temp_token')
    code = data.get('code')
    
    if not temp_token or not code:
        return jsonify({'success': False, 'message': 'Token and code required'}), 400
        
    # Only accept tokens issued by a login, not reset/verification tokens signed with the same key
    payload = verify_token(temp_token, '2fa_pending')
    if not payload:
        return jsonify({'success': False, 'message': 'Login session expired. Please log in again.'}), 401
    user_id = payload['user_id']
        
    user = execute_query(
        sql("SELECT id, username, full_name, email, profile_pic, default_page, totp_secret, is_2fa_enabled FROM users WHERE id=%s"),
        (user_id,),
        fetch_one=True
    )
    
    if not user:
        return jsonify({'success': False, 'message': 'User not found'}), 404
        
    secret = user['totp_secret']
    if not secret or not user['is_2fa_enabled']:
        return jsonify({'success': False, 'message': '2FA is not enabled for this user'}), 400
        
    code = str(code).strip()
    if pyotp.TOTP(secret).verify(code) or use_backup_code(user_id, code):
        user_username = user['username']
        user_full_name = user['full_name']
        user_email = user['email']
        user_profile_pic = user['profile_pic']
        default_page = user['default_page'] or 'dashboard'
        
        session.permanent = True
        session['user_id'] = user_id
        session['username'] = user_username
        session['full_name'] = user_full_name if user_full_name else user_username
        session['email'] = user_email
        session['profile_pic'] = user_profile_pic
        
        session_id = new_session_id()
        access_token = generate_access_token(user_id, user_username, user_email, session_id)
        refresh_token = generate_refresh_token(user_id, session_id)
        
        return jsonify({
            'success': True,
            'user': {
                'id': user_id,
                'username': user_username,
                'full_name': user_full_name if user_full_name else user_username,
                'email': user_email,
                'profile_pic': user_profile_pic,
                'default_page': default_page
            },
            'access_token': access_token,
            'refresh_token': refresh_token,
            'token_type': 'Bearer',
            'expires_in': int(JWT_ACCESS_TOKEN_EXPIRES.total_seconds()) if hasattr(JWT_ACCESS_TOKEN_EXPIRES, 'total_seconds') else JWT_ACCESS_TOKEN_EXPIRES
        })
    else:
        return jsonify({'success': False, 'message': 'Invalid 2FA code'}), 401
