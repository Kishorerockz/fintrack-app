from flask import Blueprint, jsonify, request
from utils import login_required, get_db_connection, sql, is_using_postgres, get_current_user
from services.forecast import generate_cashflow_forecast

forecast_bp = Blueprint('forecast', __name__)

@forecast_bp.route("/api/forecast/cashflow", methods=["GET"])
@login_required
def get_cashflow_forecast():
    """
    Predicts the user's daily balance for the next 30 days based on:
    1. Average daily discretionary spending over the last 30 days.
    2. Scheduled upcoming recurring bills (emis, insurance, recurring_expenses).
    3. Current estimated surplus = monthly income - this month's expenses + savings.
    """
    projection, running_balance_start, avg_daily_spend = generate_cashflow_forecast(request.user_id)
    return jsonify({
        'success': True,
        'forecast': projection,
        'estimated_monthly_surplus': round(running_balance_start, 2),
        'avg_daily_spend': round(avg_daily_spend, 2)
    })

