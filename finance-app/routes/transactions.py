from datetime import date, timedelta

from dateutil.relativedelta import relativedelta
from flask import Blueprint, request, jsonify

from utils import user_now, login_required, execute_query, sql

transactions_bp = Blueprint('transactions', __name__)

COMBINED_TRANSACTIONS = """
    SELECT
        id,
        amount,
        SUBSTR(CAST(date AS TEXT), 1, 10) as date,
        COALESCE(note, '') as note,
        'income' as tx_type,
        source as title,
        'Income' as category,
        '' as source
    FROM incomes
    WHERE user_id = ?

    UNION ALL

    SELECT
        id,
        amount,
        SUBSTR(CAST(date AS TEXT), 1, 10) as date,
        COALESCE(note, '') as note,
        'expense' as tx_type,
        category as title,
        category,
        COALESCE(payment_method, '') as source
    FROM expenses
    WHERE user_id = ?
"""

def _period_dates(period):
    """First and last day of a period, or None for all time"""
    today = user_now().date()
    month_start = today.replace(day=1)
    return {
        'today': (today, today),
        'week': (today - timedelta(days=6), today),
        'month': (month_start, month_start + relativedelta(months=1, days=-1)),
        'last_month': (month_start - relativedelta(months=1), month_start - timedelta(days=1)),
    }.get(period)

PERIOD_NAMES = {'today': 'Today', 'week': 'Last 7 days', 'month': 'This month', 'last_month': 'Last month'}

def find_transactions(user_id, tx_type=None, period=None, search='', limit=None, offset=0):
    """Income and expenses together, newest first, and how many match. Without a limit, all of them."""
    conditions, params = ['1 = 1'], [user_id, user_id]
    dates, search = _period_dates(period), search.strip().lower()
    if tx_type in ('income', 'expense'):
        conditions.append('tx_type = ?')
        params.append(tx_type)
    if dates:
        conditions.append('date >= ? AND date <= ?')
        params.extend(day.isoformat() for day in dates)
    if search:
        conditions.append('(LOWER(title) LIKE ? OR LOWER(note) LIKE ? OR LOWER(source) LIKE ?)')
        params.extend([f'%{search}%'] * 3)
    matching = f"FROM ({COMBINED_TRANSACTIONS}) combined_transactions WHERE {' AND '.join(conditions)}"

    total = execute_query(sql(f"SELECT COUNT(*) AS total {matching}"), tuple(params), fetch_one=True)['total']
    page, page_params = (' LIMIT ? OFFSET ?', (limit, offset)) if limit else ('', ())
    transactions = execute_query(sql(f"SELECT * {matching} ORDER BY date DESC, id DESC{page}"), (*params, *page_params), fetch_all=True) or []
    for tx in transactions:
        tx['amount'] = float(tx['amount'] or 0)
    return transactions, total

@transactions_bp.route('/api/transactions', methods=['GET'])
@login_required
def get_transactions():
    """Optional filters: type, period, search"""
    try:
        limit = max(1, min(request.args.get('limit', 50, type=int), 200))  # Max 200 per page
        offset = max(0, request.args.get('offset', 0, type=int))
        transactions, total = find_transactions(request.user_id, request.args.get('type'), request.args.get('period'),
                                                request.args.get('search', ''), limit, offset)
        return jsonify({
            'success': True, 'transactions': transactions, 'total': total, 'limit': limit, 'offset': offset
        })
    except Exception as e:
        print(f"Error fetching transactions: {e}")
        return jsonify({'success': False, 'message': 'Failed to fetch transactions'}), 500
