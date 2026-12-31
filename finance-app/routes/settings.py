from flask import Blueprint, Response, request, jsonify, session, current_app
from utils import (
    get_db_connection, sql, is_using_postgres, get_current_user, DATABASE_URL,
    fetch_exchange_rates, CURRENCY_SYMBOLS, EXCHANGE_RATES_FALLBACK as EXCHANGE_RATES,
    login_required, execute_query, execute_transaction, parse_amount
)
from services.photos import MAX_PHOTO_BYTES, save_photo, shrink_photo
import requests
from datetime import datetime, timedelta

settings_bp = Blueprint('settings', __name__)

# Exchange Rate Helper Functions moved to utils.py


@settings_bp.route("/api/currencies", methods=["GET"])
@login_required
def get_currencies():
    """Get list of supported currencies with symbols"""
    currencies = []
    for code, rate in EXCHANGE_RATES.items():
        currencies.append({
            'code': code,
            'symbol': CURRENCY_SYMBOLS.get(code, code),
            'rate_to_usd': rate
        })
    
    # Sort by code
    currencies.sort(key=lambda x: x['code'])
    
    return jsonify({'currencies': currencies})


@settings_bp.route("/api/convert-currency", methods=["POST"])
@login_required
def convert_currency():
    """Convert amount between currencies"""
    data = request.json
    amount = data.get('amount')
    from_currency = (data.get('from_currency') or 'USD').upper()
    to_currency = (data.get('to_currency') or 'USD').upper()
    
    if amount is None:
        return jsonify({'error': 'Amount is required'}), 400
    
    if from_currency not in EXCHANGE_RATES or to_currency not in EXCHANGE_RATES:
        return jsonify({'error': 'Unsupported currency'}), 400
    
    amount = parse_amount(amount, allow_zero=True)
    # Today's rate, or the built-in one when it can't be fetched
    rate = (fetch_exchange_rates(from_currency) or {}).get(to_currency) if from_currency != to_currency else 1
    rate = float(rate or EXCHANGE_RATES[to_currency] / EXCHANGE_RATES[from_currency])
    
    return jsonify({
        'original_amount': amount,
        'from_currency': from_currency,
        'to_currency': to_currency,
        'converted_amount': round(amount * rate, 2),
        'exchange_rate': round(rate, 6),
        'from_symbol': CURRENCY_SYMBOLS.get(from_currency, from_currency),
        'to_symbol': CURRENCY_SYMBOLS.get(to_currency, to_currency)
    })


@settings_bp.route("/api/expenses/convert", methods=["POST"])
@login_required
def convert_expenses_currency():
    """Convert all expenses to a different currency for display"""
    data = request.json
    target_currency = data.get('target_currency', 'USD').upper()
    user_id = request.user_id
    
    if target_currency not in EXCHANGE_RATES:
        return jsonify({'error': 'Unsupported currency'}), 400
    
    conn = get_db_connection()
    c = conn.cursor()
    
    # Get user's base currency
    c.execute(sql("SELECT currency FROM users WHERE id = ?"), (user_id,))
    user_row = c.fetchone()
    base_currency = (user_row[0] if user_row else 'USD') or 'USD'
    
    # Get expenses
    c.execute(sql("""
        SELECT id, amount, category, note, date 
        FROM expenses 
        WHERE user_id = ? 
        ORDER BY date DESC
    """), (user_id,))
    
    expenses = c.fetchall()
    conn.close()
    
    # Convert each expense
    conversion_rate = EXCHANGE_RATES[target_currency] / EXCHANGE_RATES[base_currency]
    
    converted_expenses = [{
        'id': e[0],
        'original_amount': e[1],
        'converted_amount': round(e[1] * conversion_rate, 2),
        'category': e[2],
        'note': e[3],
        'date': e[4],
        'base_currency': base_currency,
        'target_currency': target_currency
    } for e in expenses]
    
    total_original = sum(e[1] for e in expenses)
    total_converted = round(total_original * conversion_rate, 2)
    
    return jsonify({
        'expenses': converted_expenses,
        'total_original': total_original,
        'total_converted': total_converted,
        'base_currency': base_currency,
        'target_currency': target_currency,
        'conversion_rate': round(conversion_rate, 6),
        'base_symbol': CURRENCY_SYMBOLS.get(base_currency, base_currency),
        'target_symbol': CURRENCY_SYMBOLS.get(target_currency, target_currency)
    })


# Profile Picture Endpoints
@settings_bp.route("/api/user/profile-pic", methods=["POST"])
@login_required
def upload_profile_pic():
    if 'file' not in request.files:
        return jsonify({'success': False, 'message': 'No file part'}), 400
    file = request.files['file']
    if file.filename == '':
        return jsonify({'success': False, 'message': 'No selected file'}), 400
        
    data = file.read(MAX_PHOTO_BYTES + 1)
    if len(data) > MAX_PHOTO_BYTES:
        return jsonify({'success': False, 'message': 'Choose a photo smaller than 10 MB'}), 400
    try:
        image = shrink_photo(data)
    except Exception:
        return jsonify({'success': False, 'message': "This file isn't a photo we can read. Try a JPG or PNG."}), 400

    url = save_photo(request.user_id, image)
    return jsonify({'success': True, 'message': 'Profile picture updated', 'profile_pic': url})

@settings_bp.route("/api/profile-photos/<token>", methods=["GET"])
def get_profile_photo(token):
    row = execute_query("SELECT image FROM profile_photos WHERE token = ?", (token,), fetch_one=True)
    if not row:
        return jsonify({'error': 'Not found'}), 404
    response = Response(bytes(row['image']), mimetype='image/jpeg')
    response.headers['Cache-Control'] = 'private, max-age=31536000, immutable'
    return response

@settings_bp.route("/api/user/profile-pic", methods=["DELETE"])
@login_required
def delete_profile_pic():
    user_id = request.user_id
    execute_transaction([
        ("DELETE FROM profile_photos WHERE user_id = ?", (user_id,)),
        ("UPDATE users SET profile_pic = NULL WHERE id = ?", (user_id,)),
    ])
    return jsonify({'success': True, 'message': 'Profile picture removed'})
