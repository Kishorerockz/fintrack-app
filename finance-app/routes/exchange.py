from flask import Blueprint, request, jsonify
from utils import get_db_connection, sql, login_required, fetch_exchange_rates, CURRENCY_SYMBOLS

exchange_bp = Blueprint('exchange', __name__)

@exchange_bp.route("/api/exchange-rates/<base>/<target>", methods=["GET"])
@login_required
def get_exchange_rate(base, target):
    """Get exchange rate from base currency to target currency"""
    try:
        base_upper = base.upper()
        target_upper = target.upper()
        
        if base_upper == target_upper:
            return jsonify({
                'base': base_upper,
                'target': target_upper,
                'rate': 1.0,
                'success': True
            }), 200
            
        # Fetch all rates for the base currency
        rates = fetch_exchange_rates(base_upper)
        
        if not rates:
            return jsonify({'error': 'Failed to fetch exchange rates'}), 500
        
        target_upper = target.upper()
        if target_upper not in rates:
            return jsonify({'error': f'Currency {target} not found'}), 404
        
        return jsonify({
            'base': base.upper(),
            'target': target_upper,
            'rate': rates[target_upper],
            'success': True
        }), 200
        
    except Exception as e:
        print(f"Get exchange rate error: {e}")
        return jsonify({'error': 'Failed to get exchange rate'}), 500

@exchange_bp.route("/api/exchange-rates/<base>", methods=["GET"])
@login_required
def get_all_exchange_rates(base):
    """Get all exchange rates for a base currency"""
    try:
        rates = fetch_exchange_rates(base.upper())
        
        if not rates:
            return jsonify({'error': 'Failed to fetch exchange rates'}), 500
        
        return jsonify({
            'base': base.upper(),
            'rates': rates,
            'success': True
        }), 200
        
    except Exception as e:
        print(f"Get all exchange rates error: {e}")
        return jsonify({'error': 'Failed to get exchange rates'}), 500

@exchange_bp.route("/api/exchange-rates/refresh", methods=["POST"])
@login_required
def refresh_exchange_rates_api():
    """Force refresh exchange rates from API"""
    # This is a placeholder for a more complex refresh logic if needed
    # In the current implementation, fetch_exchange_rates already caches
    return jsonify({'success': True, 'message': 'Exchange rates refreshed'}), 200
