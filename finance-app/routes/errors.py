from flask import Blueprint, jsonify, current_app, send_from_directory, request
import os
from werkzeug.exceptions import HTTPException
import traceback
import logging
import sqlite3

errors_bp = Blueprint('errors', __name__)
logger = logging.getLogger(__name__)

try:
    from psycopg2 import DataError, errors as pg_errors
    BAD_VALUE_ERRORS = (DataError, pg_errors.NotNullViolation, sqlite3.InterfaceError, sqlite3.ProgrammingError)
except ImportError:
    BAD_VALUE_ERRORS = (sqlite3.InterfaceError, sqlite3.ProgrammingError)

# --- Custom Exception Classes ---

class APIError(Exception):
    """Base class for API errors"""
    status_code = 500
    
    def __init__(self, message, status_code=None, payload=None):
        super().__init__()
        self.message = message
        if status_code is not None:
            self.status_code = status_code
        self.payload = payload
    
    def to_dict(self):
        rv = dict(self.payload or ())
        rv['error'] = self.message
        rv['success'] = False
        return rv

class ValidationError(APIError):
    """Validation error (400)"""
    status_code = 400

class UnauthorizedError(APIError):
    """Unauthorized error (401)"""
    status_code = 401

class ForbiddenError(APIError):
    """Forbidden error (403)"""
    status_code = 403

class NotFoundError(APIError):
    """Not found error (404)"""
    status_code = 404

class ConflictError(APIError):
    """Conflict error (409)"""
    status_code = 409

class RateLimitError(APIError):
    """Rate limit exceeded (429)"""
    status_code = 429

# --- Global Error Handlers ---

@errors_bp.app_errorhandler(APIError)
def handle_api_error(error):
    """Handle custom API errors"""
    logger.error(f"API Error: {error.message}")
    response = jsonify(error.to_dict())
    response.status_code = error.status_code
    return response

@errors_bp.app_errorhandler(HTTPException)
def handle_http_exception(error):
    """Handle standard Flask/Werkzeug HTTP exceptions"""
    logger.error(f"HTTP Exception: {error.description}")
    return jsonify({
        'success': False,
        'error': error.name,
        'message': error.description
    }), error.code

@errors_bp.app_errorhandler(Exception)
def handle_unexpected_error(error):
    """Catch-all for any unhandled exceptions"""
    logger.error(f"Unexpected error: {str(error)}")
    logger.error(traceback.format_exc())
    # A value of the wrong kind that got past the checks: the request is at fault, not the site
    if isinstance(error, BAD_VALUE_ERRORS):
        message, status = "Some of the details can't be saved. Check them and try again.", 400
    else:
        message, status = 'Something went wrong. Please try again.', 500
    return jsonify({'success': False, 'error': message, 'message': message}), status

# Pages of the React app (see src/App.jsx). Any other address still shows the app's
# "page not found" screen, but with a 404 status so search engines don't index it.
FRONTEND_PAGES = {
    'open', 'more', 'login', 'register', 'forgot-password', 'verify-email', 'privacy', 'terms', 'contact', 'get-app',
    'dashboard', 'analytics', 'transactions', 'add_expense', 'income', 'accounts', 'budget',
    'category-budgets', 'budget-goals', 'debt-manager', 'subscriptions', 'investments', 'net-worth', 'phone-payments',
    'achievements', 'shared-workspaces', 'splits', 'bank-sync', 'csv-import', 'ai-insights',
    'help', 'settings', 'profile', 'edit_profile', 'installments', 'recurring-expenses', 'savings'
}
FRONTEND_PAGE_PREFIXES = ('reset-password/', 'edit_expense/', 'shared-workspaces/')

def is_frontend_page(path):
    path = path.strip('/')
    return path == '' or path in FRONTEND_PAGES or path.startswith(FRONTEND_PAGE_PREFIXES)

@errors_bp.app_errorhandler(404)
def not_found_error(error):
    # For browser refreshes on SPA routes (non-API), serve index.html
    if not request.path.startswith('/api/'):
        static_folder = current_app.static_folder or 'static'
        index_path = os.path.join(static_folder, 'index.html')
        if os.path.exists(index_path):
            page = send_from_directory(static_folder, 'index.html')
            return page, 200 if is_frontend_page(request.path) else 404

    return jsonify({
        'success': False,
        'error': 'Not Found',
        'message': 'The requested resource was not found'
    }), 404

@errors_bp.app_errorhandler(429)
def ratelimit_handler(error):
    return jsonify({
        'success': False,
        'error': 'Too many tries. Wait a minute and try again.',
        'message': 'Too many tries. Wait a minute and try again.'
    }), 429
