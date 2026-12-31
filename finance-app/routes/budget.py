from flask import Blueprint, request, jsonify
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from utils import user_now, sql, login_required, execute_query, fetch_val, parse_amount

budget_bp = Blueprint('budget', __name__)

# Global Budget Endpoints
@budget_bp.route("/api/budget", methods=["GET", "POST"])
@login_required
def budget():
    user_id = request.user_id

    if request.method == "POST":
        data = request.json
        amount = data.get('amount')
        
        if amount is None:
            return jsonify({'success': False, 'message': 'Amount is required'}), 400
        amount = parse_amount(amount, allow_zero=True)
            
        # Update or Insert budget
        existing = execute_query(sql("SELECT id FROM budgets WHERE user_id = ?"), (user_id,), fetch_one=True)
        
        if existing:
            execute_query(sql("UPDATE budgets SET amount = ? WHERE user_id = ?"), (amount, user_id), commit=True)
        else:
            execute_query(sql("INSERT INTO budgets (amount, user_id) VALUES (?, ?)"), (amount, user_id), commit=True)
            
        return jsonify({'success': True, 'message': 'Budget updated successfully'})

    # GET
    row = execute_query(sql("SELECT amount FROM budgets WHERE user_id = ?"), (user_id,), fetch_one=True)
    amount = fetch_val(row) if row else 0
    return jsonify({'amount': amount})


def _budget_period(period):
    period = (period or '').lower()
    return period if period in ('daily', 'weekly', 'yearly') else 'monthly'


def _period_dates(period):
    """Start (inclusive) and end (exclusive) of the current budget period"""
    today = user_now().date()
    if period == 'daily':
        return today, today + timedelta(days=1)
    if period == 'weekly':
        start = today - timedelta(days=today.weekday())
        return start, start + timedelta(weeks=1)
    if period == 'yearly':
        start = today.replace(month=1, day=1)
        return start, start + relativedelta(years=1)
    start = today.replace(day=1)
    return start, start + relativedelta(months=1)


# Category Budgets Endpoints
@budget_bp.route("/api/category-budgets", methods=["GET", "POST"])
@login_required
def category_budgets_api():
    user_id = request.user_id
    
    if request.method == "POST":
        data = request.json
        category = data.get('category')
        amount = data.get('amount')
        period = data.get('period', 'monthly')
        
        if not category or not amount:
            return jsonify({'success': False, 'message': 'Category and amount required'}), 400
        amount = parse_amount(amount)
        
        existing = execute_query(sql("SELECT id FROM category_budgets WHERE user_id = ? AND category = ?"), 
                 (user_id, category), fetch_one=True)
        
        if existing:
            execute_query(sql("""
                UPDATE category_budgets 
                SET amount = ?, period = ?, updated_at = ?
                WHERE user_id = ? AND category = ?
            """), (amount, period, datetime.now().isoformat(), user_id, category), commit=True)
        else:
            execute_query(sql("""
                INSERT INTO category_budgets (user_id, category, amount, period)
                VALUES (?, ?, ?, ?)
            """), (user_id, category, amount, period), commit=True)
        
        return jsonify({'success': True, 'message': 'Category budget set successfully'})
    
    # GET request
    budgets_raw = execute_query(sql("""
        SELECT id, category, amount, period, created_at, updated_at
        FROM category_budgets WHERE user_id = ?
    """), (user_id,), fetch_all=True) or []
    
    # Current spending per category, for each budget period in use
    periods = {_budget_period(b['period']) for b in budgets_raw}
    spending = {}
    for period in periods:
        start, end = _period_dates(period)
        rows = execute_query(sql("""
            SELECT category, COALESCE(SUM(amount), 0) as total_spent
            FROM expenses
            WHERE user_id = ? AND date >= ? AND date < ?
            GROUP BY category
        """), (user_id, start.isoformat(), end.isoformat()), fetch_all=True) or []
        for r in rows:
            spending[(period, r['category'])] = r['total_spent']
    
    budgets = []
    for b in budgets_raw:
        if isinstance(b, dict):
            bid, category, budget_amount, period, created_at, updated_at = b['id'], b['category'], b['amount'], b['period'], b['created_at'], b['updated_at']
        else:
            bid, category, budget_amount, period, created_at, updated_at = b[0], b[1], b[2], b[3], b[4], b[5]
        
        spent = spending.get((_budget_period(period), category), 0)
        remaining = budget_amount - spent
        percentage = (spent / budget_amount * 100) if budget_amount > 0 else 0
        
        budgets.append({
            'id': bid,
            'category': category,
            'amount': budget_amount,
            'period': period,
            'spent': spent,
            'remaining_amount': remaining,
            'percentage': round(percentage, 1),
            'status': 'exceeded' if spent > budget_amount else 'warning' if percentage > 75 else 'good',
            'created_at': created_at,
            'updated_at': updated_at
        })
    
    return jsonify({'budgets': budgets})


@budget_bp.route("/api/category-budgets/<int:budget_id>", methods=["DELETE"])
@login_required
def delete_category_budget(budget_id):
    user_id = request.user_id
    execute_query(sql("DELETE FROM category_budgets WHERE id = ? AND user_id = ?"), 
             (budget_id, user_id), commit=True)
    return jsonify({'success': True, 'message': 'Category budget deleted'})


# AI Actions (Budget related)
@budget_bp.route("/api/ai-actions/auto-budget", methods=["POST"])
@login_required
def auto_budget_from_ai():
    """Automatically set budget based on AI recommendations"""
    user_id = request.user_id
    data = request.json
    recommended_budget = data.get('amount')
    
    if not recommended_budget:
        return jsonify({'success': False, 'message': 'Amount required'}), 400
    recommended_budget = parse_amount(recommended_budget)
    
    execute_query(sql("DELETE FROM budgets WHERE user_id = ?"), (user_id,), commit=True)
    execute_query(sql("INSERT INTO budgets (amount, user_id) VALUES (?, ?)"), 
             (recommended_budget, user_id), commit=True)
    
    return jsonify({
        'success': True,
        'message': 'Budget updated'
    })
