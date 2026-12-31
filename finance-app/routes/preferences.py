from flask import Blueprint, request, jsonify, session
from utils import (
    get_db_connection, sql, is_using_postgres, get_current_user,
    get_db_type, POSTGRES_AVAILABLE, sanitize_input, db_bool, fetch_val,
    execute_query, get_boolean_sql, login_required, jwt_required, AmountError
)
from services.secrets import encrypt
import traceback
from services.categories import STANDARD_CATEGORIES

preferences_bp = Blueprint('preferences', __name__)

# Number settings, with the smallest and largest value allowed
NUMBER_PREFERENCES = {
    'budget_threshold': (1, 100), 'auto_logout_minutes': (0, 1440), 'ai_chat_history_days': (0, 3650),
    'items_per_page': (5, 100), 'bill_reminder_days': (0, 60), 'fiscal_year_start': (1, 12)
}

def _number_preference(field, value):
    low, high = NUMBER_PREFERENCES[field]
    try:
        number = int(value)
    except (TypeError, ValueError, OverflowError):
        number = None
    if number is None or not low <= number <= high:
        raise AmountError(f"{field.replace('_', ' ').capitalize()} must be a number from {low} to {high}")
    return number

@preferences_bp.route("/api/user/change_language", methods=["POST"])
@login_required
def change_language():
    data = request.json
    session['language'] = data.get('language', 'en')
    return jsonify({'success': True})

@preferences_bp.route("/api/user/preferences", methods=["GET"])
@jwt_required
def get_preferences():
    """Get user preferences"""
    try:
        user_id = request.user_id
        
        # Fetch all preference columns from users table
        result = execute_query("""
            SELECT currency, date_format, number_format, timezone,
                   notifications_enabled, budget_alerts, budget_threshold, email_notifications,
                   fiscal_year_start, week_start_day, default_budget_period, auto_logout_minutes,
                   ai_response_language, ai_chat_history_days, ai_suggestions_enabled,
                   default_page, chart_type, items_per_page, compact_view,
                   default_payment_method, require_notes, default_category,
                   font_size, high_contrast, reduce_animations, private_mode,
                   smart_alerts, bill_reminder_days
            FROM users WHERE id = ?
        """, (user_id,), fetch_one=True)
        
        if not result:
            return jsonify({'error': 'User not found'}), 404
        
        # Convert result to dictionary (execute_query already returns dict)
        preferences = {
            'currency': result.get('currency', 'USD'),
            'date_format': result.get('date_format', 'D MMM YYYY'),
            'number_format': result.get('number_format', 'auto'),
            'timezone': result.get('timezone', 'UTC'),
            'notifications_enabled': bool(result.get('notifications_enabled', True)),
            'budget_alerts': bool(result.get('budget_alerts', True)),
            'budget_threshold': result.get('budget_threshold', 80),
            'email_notifications': bool(result.get('email_notifications', True)),
            'fiscal_year_start': result.get('fiscal_year_start', 1),
            'week_start_day': result.get('week_start_day', 'Sunday'),
            'default_budget_period': result.get('default_budget_period', 'monthly'),
            'auto_logout_minutes': result.get('auto_logout_minutes', 30),
            'ai_response_language': result.get('ai_response_language', 'english'),
            'ai_chat_history_days': result.get('ai_chat_history_days', 30),
            'ai_suggestions_enabled': bool(result.get('ai_suggestions_enabled', True)),
            'default_page': result.get('default_page', 'dashboard'),
            'chart_type': result.get('chart_type', 'bar'),
            'items_per_page': result.get('items_per_page', 10),
            'compact_view': bool(result.get('compact_view', False)),
            'default_payment_method': result.get('default_payment_method', 'cash'),
            'require_notes': bool(result.get('require_notes', False)),
            'default_category': result.get('default_category', 'Other'),
            'font_size': result.get('font_size', 'medium'),
            'high_contrast': bool(result.get('high_contrast', False)),
            'reduce_animations': bool(result.get('reduce_animations', False)),
            'private_mode': bool(result.get('private_mode', False)),
            'smart_alerts': bool(result.get('smart_alerts', True)),
            'bill_reminder_days': result.get('bill_reminder_days', 7)
        }
        
        return jsonify(preferences), 200
        
    except Exception as e:
        print(f"Get preferences error: {e}")
        traceback.print_exc()
        return jsonify({'error': 'Failed to fetch preferences'}), 500

@preferences_bp.route("/api/user/preferences", methods=["POST"])
@jwt_required
def save_preferences():
    """Save user preferences"""
    try:
        user_id = request.user_id
        data = request.json
        
        if not data:
            return jsonify({'error': 'No preferences data provided'}), 400
        
        # Build UPDATE query dynamically based on provided fields
        allowed_fields = {
            'currency', 'date_format', 'number_format', 'timezone',
            'notifications_enabled', 'budget_alerts', 'budget_threshold', 'email_notifications',
            'fiscal_year_start', 'week_start_day', 'default_budget_period', 'auto_logout_minutes',
            'ai_response_language', 'ai_chat_history_days', 'ai_suggestions_enabled',
            'default_page', 'chart_type', 'items_per_page', 'compact_view',
            'default_payment_method', 'require_notes', 'default_category',
            'font_size', 'high_contrast', 'reduce_animations', 'private_mode',
            'smart_alerts', 'bill_reminder_days'
        }
        
        updates = []
        values = []
        
        for field, value in data.items():
            if field in allowed_fields:
                updates.append(f"{field} = ?")
                if field in {'private_mode', 'smart_alerts'}:
                    values.append(1 if value else 0)
                elif isinstance(value, bool) or field in {
                    'notifications_enabled', 'budget_alerts', 'email_notifications',
                    'ai_suggestions_enabled', 'compact_view', 'require_notes',
                    'high_contrast', 'reduce_animations', 'is_2fa_enabled'
                }:
                    values.append(db_bool(value))
                elif field in NUMBER_PREFERENCES:
                    values.append(_number_preference(field, value))
                else:
                    values.append(value)
        
        if not updates:
            return jsonify({'error': 'No valid preferences to update'}), 400
        
        values.append(user_id)  # Add user_id for WHERE clause
        
        query = f"UPDATE users SET {', '.join(updates)} WHERE id = ?"
        execute_query(query, values, commit=True)
        
        return jsonify({
            'success': True,
            'message': 'Preferences saved successfully'
        }), 200
        
    except AmountError:
        raise
    except Exception as e:
        print(f"Save preferences error: {e}")
        traceback.print_exc()
        return jsonify({'error': 'Failed to save preferences'}), 500

@preferences_bp.route("/api/user/preferences/reset", methods=["POST"])
@jwt_required
def reset_preferences():
    """Reset preferences to default values"""
    try:
        user_id = request.user_id
        conn = get_db_connection()
        c = conn.cursor()
        
        
        # Reset all preferences to defaults
        execute_query("""
            UPDATE users SET
                currency = 'INR',
                date_format = 'D MMM YYYY',
                number_format = 'auto',
                timezone = 'UTC',
                notifications_enabled = ?,
                budget_alerts = ?,
                budget_threshold = 80,
                email_notifications = ?,
                fiscal_year_start = 1,
                week_start_day = 'Sunday',
                default_budget_period = 'monthly',
                auto_logout_minutes = 30,
                ai_response_language = 'english',
                ai_chat_history_days = 30,
                ai_suggestions_enabled = ?,
                default_page = 'dashboard',
                chart_type = 'bar',
                items_per_page = 10,
                compact_view = ?,
                default_payment_method = 'cash',
                require_notes = ?,
                default_category = 'Other',
                font_size = 'medium',
                high_contrast = ?,
                reduce_animations = ?,
                private_mode = ?,
                smart_alerts = ?,
                bill_reminder_days = 7
            WHERE id = ?
        """, (
            db_bool(True), db_bool(True), db_bool(True), db_bool(True), 
            db_bool(False), db_bool(False), db_bool(False), db_bool(False), 0, 1, user_id
        ), commit=True)
        
        return jsonify({
            'success': True,
            'message': 'Preferences reset to defaults'
        }), 200
        
    except Exception as e:
        print(f"Reset preferences error: {e}")
        traceback.print_exc()
        return jsonify({'error': 'Failed to reset preferences'}), 500

@preferences_bp.route('/api/user/api-key', methods=['GET'])
@login_required
def get_api_key_status():
    try:
        user_id = request.user_id
        result = execute_query("SELECT gemini_api_key FROM users WHERE id = ?", (user_id,), fetch_one=True)
        
        key_val = fetch_val(result)
        has_key = key_val is not None and len(str(key_val)) > 0
        return jsonify({'has_key': has_key})
    except Exception as e:
        print(f"Error fetching API key status: {e}")
        return jsonify({'has_key': False})

@preferences_bp.route('/api/user/api-key', methods=['POST'])
@login_required
def save_api_key():
    user_id = request.user_id
    data = request.json
    api_key = (data.get('api_key') or '').strip()
    
    if not api_key:
        return jsonify({'error': 'API key is required'}), 400
    
    execute_query("UPDATE users SET gemini_api_key = ? WHERE id = ?", (encrypt(api_key), user_id), commit=True)
    
    return jsonify({'message': 'API key saved successfully'})

@preferences_bp.route('/api/user/categories', methods=['GET'])
@jwt_required
def get_categories():
    user_id = request.user_id
    
    # Get custom categories from table
    custom_results = execute_query(
        "SELECT id, name, type FROM custom_categories WHERE user_id = ? ORDER BY name ASC",
        (user_id,),
        fetch_all=True
    )
    
    return jsonify({
        'standard': STANDARD_CATEGORIES,
        'custom': custom_results if custom_results else []
    }), 200

@preferences_bp.route('/api/user/categories', methods=['POST'])
@jwt_required
def add_category():
    user_id = request.user_id
    data = request.json
    name = (data.get('name') or '').strip()
    cat_type = data.get('type') or 'expense'
    
    if not name:
        return jsonify({'error': 'Category name is required'}), 400
        
    # Check for duplicates (case insensitive)
    existing = execute_query(
        "SELECT id FROM custom_categories WHERE user_id = ? AND LOWER(name) = LOWER(?)",
        (user_id, name), fetch_one=True
    )
    
    if existing:
        return jsonify({'error': 'Category already exists'}), 400
        
    execute_query(
        "INSERT INTO custom_categories (user_id, name, type) VALUES (?, ?, ?)",
        (user_id, name, cat_type), commit=True
    )
    
    return jsonify({'success': True, 'message': 'Category added successfully'}), 201

@preferences_bp.route('/api/user/categories/<int:category_id>', methods=['DELETE'])
@jwt_required
def delete_category(category_id):
    user_id = request.user_id
    
    # Verify ownership
    category = execute_query(
        "SELECT id FROM custom_categories WHERE id = ? AND user_id = ?",
        (category_id, user_id), fetch_one=True
    )
    
    if not category:
        return jsonify({'error': 'Category not found or access denied'}), 404
        
    execute_query("DELETE FROM custom_categories WHERE id = ?", (category_id,), commit=True)
    
    return jsonify({'success': True, 'message': 'Category deleted successfully'}), 200
