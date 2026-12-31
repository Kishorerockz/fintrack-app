from flask import Blueprint, request, jsonify, session, send_file, current_app
from datetime import datetime, timedelta
from collections import Counter
from dateutil.relativedelta import relativedelta
import io
import csv
import threading
from utils import (user_now, get_db_connection, sql, is_using_postgres, get_current_user, DATABASE_URL, 
    get_current_date_sql, get_date_extractor_sql, get_interval_sql,
    get_date_format_sql, fetch_val, db_bool, execute_query,
    resolve_date_filter, login_required, get_db_type
)
from app_extensions import limiter, cache
from services.ai import generate_smart_notifications
from services.loans import LOAN_LEFT
from services.money import UserMoney
from services.net_worth import record_net_worth
from services.pdf_report import PdfReport
from routes.transactions import PERIOD_NAMES, find_transactions

dashboard_bp = Blueprint('dashboard', __name__)


def get_dashboard_expenses(user_id, combined_filter, date_extractor):
    expenses_raw = execute_query(sql(f"SELECT id, amount, category, note, date, day_of_week, is_essential FROM expenses {combined_filter} ORDER BY date DESC"), (user_id,), fetch_all=True)
    expenses = []
    if expenses_raw:
        for e in expenses_raw:
            item = dict(e) if isinstance(e, dict) else {'id': e[0], 'amount': e[1], 'category': e[2], 'note': e[3], 'date': str(e[4]), 'day_of_week': e[5], 'is_essential': e[6]}
            if 'date' in item: item['date'] = str(item['date'])
            expenses.append(item)
            
    # Optimized: Combined 5 queries into 1
    stats_query = sql(f"""
        SELECT 
            SUM(amount) as spent,
            MAX(amount) as highest,
            COUNT(DISTINCT {date_extractor}) as days_count,
            SUM(CASE WHEN is_essential = ? THEN amount ELSE 0 END) as essential,
            SUM(CASE WHEN is_essential = ? THEN amount ELSE 0 END) as non_essential
        FROM expenses {combined_filter}
    """)
    # combined_filter contains 'WHERE user_id = ?', placeholders are: essential, non_essential, user_id
    stats_res = execute_query(stats_query, (db_bool(True), db_bool(False), user_id), fetch_one=True)
    
    spent = stats_res.get('spent') or 0 if stats_res else 0
    highest = stats_res.get('highest') or 0 if stats_res else 0
    days_count = stats_res.get('days_count') or 1 if stats_res else 1
    essential = stats_res.get('essential') or 0 if stats_res else 0
    non_essential = stats_res.get('non_essential') or 0 if stats_res else 0
    
    b = execute_query(sql("SELECT amount FROM budgets WHERE user_id = ?"), (user_id,), fetch_one=True)
    budget = fetch_val(b) or 0
    
    cats = execute_query(sql(f"SELECT category FROM expenses {combined_filter}"), (user_id,), fetch_all=True)
    categories = [r['category'] if isinstance(r, dict) else r[0] for r in (cats or [])]
    most_frequent = Counter(categories).most_common(1)[0][0] if categories else None
    
    avg_daily = round(spent / max(days_count, 1), 2)
    
    cat_data = execute_query(sql(f"SELECT category, SUM(amount) as s FROM expenses {combined_filter} GROUP BY category"), (user_id,), fetch_all=True)
    category_breakdown = { (r['category'] if isinstance(r, dict) else r[0]): round(r['s'] if isinstance(r, dict) else r[1], 2) for r in (cat_data or []) }
    
    return {
        'expenses': expenses, 'spent': spent, 'budget': budget, 'highest_expense': highest,
        'most_frequent': most_frequent, 'avg_daily_spending': avg_daily, 'category_breakdown': category_breakdown,
        'essential_spending': essential, 'non_essential_spending': non_essential
    }

def get_dashboard_notifications(user_id):
    notif_rows = execute_query(sql("SELECT id, title, message, type, priority, is_read, action_url, action_label, created_at FROM notifications WHERE user_id = ? AND is_read = ? ORDER BY created_at DESC LIMIT 5"), (user_id, db_bool(False)), fetch_all=True)
    
    notifications = []
    if notif_rows:
        for row in notif_rows:
            notif = dict(row) if isinstance(row, dict) else {
                'id': row[0], 'title': row[1], 'message': row[2], 'type': row[3], 'priority': row[4], 
                'is_read': bool(row[5]), 'action_url': row[6], 'action_label': row[7], 'created_at': row[8]
            }
            n_type = notif.get('type', 'info')
            if n_type == 'danger': notif['icon'] = '🚨'
            elif n_type == 'warning': notif['icon'] = '⚠️'
            elif n_type == 'success': notif['icon'] = '✅'
            else: notif['icon'] = '💡'
            notifications.append(notif)
    return notifications

def get_dashboard_debt(user_id):
    loans_data = execute_query(sql(f"SELECT type, {LOAN_LEFT} AS amount FROM loans WHERE user_id = ? AND status = 'Active'"), (user_id,), fetch_all=True)
    money_owed_to_me = 0
    money_i_owe = 0
    if loans_data:
        for loan in loans_data:
            loan_type, amount = loan['type'], loan['amount'] or 0
            if loan_type and 'lent' in loan_type.lower(): money_owed_to_me += amount
            else: money_i_owe += amount

    result = execute_query(sql("SELECT SUM(monthly_installment * remaining_tenure) as e, SUM(CASE WHEN remaining_tenure > 0 THEN monthly_installment ELSE 0 END) as m FROM emis WHERE user_id = ?"), (user_id,), fetch_one=True)
    
    if result:
        e_val = result.get('e') if isinstance(result, dict) else result[0]
        total_emi_debt = e_val or 0
        m_val = result.get('m') if isinstance(result, dict) else result[1]
        upcoming_emis = m_val or 0
    else:
        total_emi_debt = 0
        upcoming_emis = 0
    
    total_debt = money_i_owe + total_emi_debt
    net_liability = total_debt - money_owed_to_me
    
    return {
        'total_debt': total_debt,
        'net_liability': net_liability,
        'money_owed_to_me': money_owed_to_me,
        'money_i_owe': money_i_owe,
        'upcoming_emis': upcoming_emis
    }

def _month_start(months_ago=0):
    return user_now().date().replace(day=1) - relativedelta(months=months_ago)

def _same_day_last_month(days_later=0):
    """So a month that has just begun isn't compared with a whole one"""
    return user_now().date() - relativedelta(months=1) + timedelta(days=days_later)

def get_dashboard_savings(user_id):
    result = execute_query(sql("""
        SELECT SUM(amount) as total, SUM(CASE WHEN date >= ? THEN amount ELSE 0 END) as this_month
        FROM savings WHERE user_id = ?
    """), (_month_start().isoformat(), user_id), fetch_one=True) or {}
    return {'total_savings': result.get('total') or 0, 'month_savings': result.get('this_month') or 0}

# incomes.date is text, but may be a timestamp in older databases
INCOME_DAY = "SUBSTR(CAST(date AS TEXT), 1, 10)"

def _income_between(user_id, start=None, end=None):
    """Total logged income between two dates (inclusive). None means no limit."""
    result = execute_query(sql(f"""
        SELECT SUM(amount) as total FROM incomes
        WHERE user_id = ? AND {INCOME_DAY} >= ? AND {INCOME_DAY} <= ?
    """), (user_id, start.isoformat() if start else '', end.isoformat() if end else '9999-12-31'), fetch_one=True) or {}
    return result.get('total') or 0

def get_dashboard_income(user_id, date_filter):
    """Income logged by the user, for the same periods as resolve_date_filter"""
    today = user_now().date()
    this_month = (_month_start(), _month_start(-1) - timedelta(days=1))
    last_month = (_month_start(1), _month_start() - timedelta(days=1))
    last_month_so_far = (_month_start(1), _same_day_last_month())
    periods = {
        'today': (today, today),
        'week': (today - timedelta(days=6), None),
        'month': this_month,
        'last_month': last_month,
        'year': (today - relativedelta(years=1), None)
    }
    return {
        'income': _income_between(user_id, *periods.get(date_filter, (None, None))),
        'month_income': _income_between(user_id, *this_month),
        'last_month_income': _income_between(user_id, *last_month_so_far)
    }

def get_dashboard_trends(user_id, date_extractor):
    """Daily spending and income for this month and the 12 before it, enough for the year charts"""
    start = _month_start(12).isoformat()

    def as_trend(rows):
        return {'dates': [str(r['day']) for r in rows or []], 'amounts': [round(r['s'], 2) for r in rows or []]}

    spending = execute_query(sql(f"""
        SELECT {date_extractor} as day, SUM(amount) as s FROM expenses
        WHERE user_id = ? AND date >= ? GROUP BY {date_extractor} ORDER BY day
    """), (user_id, start), fetch_all=True)
    income = execute_query(sql(f"""
        SELECT {INCOME_DAY} as day, SUM(amount) as s FROM incomes
        WHERE user_id = ? AND {INCOME_DAY} >= ? GROUP BY {INCOME_DAY} ORDER BY day
    """), (user_id, start), fetch_all=True)
    return {'spending_trend': as_trend(spending), 'income_trend': as_trend(income)}

def get_dashboard_comparison(user_id):
    """Spending of this calendar month, and of the one before it up to the same day"""
    this_month = _month_start().isoformat()
    res = execute_query(sql("""
        SELECT
            SUM(CASE WHEN date >= ? AND date < ? THEN amount ELSE 0 END) as cur_month,
            SUM(CASE WHEN date >= ? AND date < ? THEN amount ELSE 0 END) as last_month
        FROM expenses
        WHERE user_id = ?
    """), (this_month, _month_start(-1).isoformat(), _month_start(1).isoformat(), _same_day_last_month(1).isoformat(), user_id), fetch_one=True) or {}
    return {'month_spent': res.get('cur_month') or 0, 'last_month_spent': res.get('last_month') or 0}

@dashboard_bp.route("/api/dashboard", methods=["GET"])
@login_required
@limiter.limit("300 per hour")
def dashboard():
    user_id = request.user_id
    date_filter = request.args.get('filter', 'all')
    combined_filter, _, date_extractor = resolve_date_filter(date_filter)
    
    expenses_data = get_dashboard_expenses(user_id, combined_filter, date_extractor)
    notifications_data = get_dashboard_notifications(user_id)
    debt_data = get_dashboard_debt(user_id)
    savings_data = get_dashboard_savings(user_id)
    comparison_data = get_dashboard_comparison(user_id)
    income_data = get_dashboard_income(user_id, date_filter)
    trend_data = get_dashboard_trends(user_id, date_extractor)

    # Keeps the net worth trend filled in on days the user doesn't open that page
    try:
        record_net_worth(user_id)
    except Exception as e:
        current_app.logger.warning(f"Could not save net worth: {e}")
    
    return jsonify({
        **expenses_data,
        'notifications': notifications_data,
        **debt_data,
        **savings_data,
        **income_data,
        **trend_data,
        **comparison_data
    })

# Smart Notifications Endpoints
@dashboard_bp.route("/api/notifications", methods=["GET"])
@login_required
def notifications_api():
    user_id = request.user_id
    
    # Generate fresh notifications in background to avoid blocking response
    threading.Thread(target=generate_smart_notifications, args=(user_id,)).start()
    
    # Get unread notifications
    show_all = request.args.get('all', 'false').lower() == 'true'
    
    if show_all:
        notif_rows = execute_query(sql("""
            SELECT id, title, message, type, priority, is_read, 
                   action_url, action_label, created_at
            FROM notifications
            WHERE user_id = ?
            ORDER BY created_at DESC
            LIMIT 50
        """), (user_id,), fetch_all=True)
    else:
        notif_rows = execute_query(sql("""
            SELECT id, title, message, type, priority, is_read, 
                   action_url, action_label, created_at
            FROM notifications
            WHERE user_id = ? AND is_read = FALSE
            ORDER BY created_at DESC
            LIMIT 20
        """), (user_id,), fetch_all=True)
    
    notifications = []
    if notif_rows:
        for row in notif_rows:
            if isinstance(row, dict):
                notifications.append(dict(row))
            else:
                notifications.append({
                    'id': row[0],
                    'title': row[1],
                    'message': row[2],
                    'type': row[3],
                    'priority': row[4],
                    'is_read': bool(row[5]),
                    'action_url': row[6],
                    'action_label': row[7],
                    'created_at': row[8]
                })
    
    # Count unread
    result = execute_query(sql("SELECT COUNT(*) FROM notifications WHERE user_id = ? AND is_read = FALSE"), (user_id,), fetch_one=True)
    unread_count = fetch_val(result) if result else 0
    
    return jsonify({
        'notifications': notifications,
        'unread_count': unread_count
    })

@dashboard_bp.route("/api/notifications/<int:notification_id>/read", methods=["PUT"])
@login_required
def mark_notification_read(notification_id):
    user_id = request.user_id
    execute_query(sql("UPDATE notifications SET is_read = TRUE WHERE id = ? AND user_id = ?"), 
             (notification_id, user_id), commit=True)
    
    return jsonify({'success': True})

@dashboard_bp.route("/api/notifications/read-all", methods=["PUT"])
@login_required
def mark_all_notifications_read():
    user_id = request.user_id
    execute_query(sql("UPDATE notifications SET is_read = TRUE WHERE user_id = ?"), (user_id,), commit=True)
    
    return jsonify({'success': True, 'message': 'All notifications marked as read'})

# Export Endpoints
EXPORT_PERIODS = {
    'today': 'Today', 'week': 'Last 7 days', 'month': 'This month', 'last_month': 'Last month', 'year': 'Last 12 months'
}

def _expense_report(user_id, date_filter):
    """The expenses of a period and the totals above them, as [(label, stored amount)]"""
    where_period, _, _ = resolve_date_filter(date_filter)
    expenses = execute_query(
        f"SELECT amount, category, note, date FROM expenses {where_period} ORDER BY date DESC, id DESC", (user_id,), fetch_all=True) or []
    spent = sum(e['amount'] or 0 for e in expenses)
    totals = [('Total spent', spent)]
    if date_filter in ('month', 'last_month'):  # The budget is for one month
        budget = execute_query("SELECT amount FROM budgets WHERE user_id = ? ORDER BY id DESC LIMIT 1", (user_id,), fetch_one=True)
        if budget and budget['amount']:
            totals = [('Monthly budget', budget['amount']), *totals, ('Remaining', budget['amount'] - spent)]
    return expenses, totals

def _export_name(date_filter, extension):
    period = date_filter if date_filter in EXPORT_PERIODS else 'all'
    return f'expenses_{period}_{user_now():%Y%m%d}.{extension}'

def _transaction_report():
    """What the Transactions page shows, with its filters: (details, rows, totals). None for the other exports."""
    if 'type' not in request.args:
        return None
    tx_type, period, search = request.args['type'], request.args.get('filter', 'all'), request.args.get('search', '').strip()
    transactions = find_transactions(request.user_id, tx_type, period, search)[0]
    details = [('Period', PERIOD_NAMES.get(period, 'All time')), ('Created on', user_now().strftime('%Y-%m-%d %H:%M'))]
    if search:
        details.append(('Search', search))
    totals = [(label, sum(tx['amount'] for tx in transactions if tx['tx_type'] == kind))
              for kind, label in (('income', 'Total income'), ('expense', 'Total spent')) if tx_type in (kind, 'all')]
    return details, transactions, totals

@dashboard_bp.route("/api/export/csv", methods=["GET"])
@login_required
def export_csv():
    date_filter = request.args.get('filter', 'all')
    report = _transaction_report()
    if report:
        details, transactions, totals = report
        money, output = UserMoney(request.user_id), io.StringIO()
        writer = csv.writer(output)
        writer.writerow(['FinTrack transactions'])
        writer.writerows([*details, *[(f'{label} ({money.currency})', money.convert(amount)) for label, amount in totals], []])
        writer.writerow(['Date', 'Type', 'Category or source', 'Note', 'Paid with', f'Amount ({money.currency})'])
        writer.writerows((tx['date'], tx['tx_type'].capitalize(), tx['title'], tx['note'], tx['source'],
                          money.convert(tx['amount'])) for tx in transactions)
        return send_file(io.BytesIO(output.getvalue().encode('utf-8-sig')), mimetype='text/csv', as_attachment=True,
                         download_name=f'transactions_{user_now():%Y%m%d}.csv')
    expenses, totals = _expense_report(request.user_id, date_filter)
    money = UserMoney(request.user_id)

    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['FinTrack expenses'])
    writer.writerow(['Created on', user_now().strftime('%Y-%m-%d %H:%M')])
    writer.writerow(['Period', EXPORT_PERIODS.get(date_filter, 'All time')])
    for label, amount in totals:
        writer.writerow([f'{label} ({money.currency})', money.convert(amount)])
    writer.writerow([])
    writer.writerow([f'Amount ({money.currency})', 'Category', 'Note', 'Date'])
    for expense in expenses:
        writer.writerow([money.convert(expense['amount']), expense['category'], expense['note'], str(expense['date'])[:10]])

    return send_file(
        io.BytesIO(output.getvalue().encode('utf-8-sig')),  # With the mark that makes Excel show Tamil and Hindi
        mimetype='text/csv',
        as_attachment=True,
        download_name=_export_name(date_filter, 'csv')
    )

@dashboard_bp.route("/api/export/pdf", methods=["GET"])
@login_required
def export_pdf():
    date_filter = request.args.get('filter', 'all')
    report = _transaction_report()
    if report:
        details, transactions, totals = report
        pdf = PdfReport('Transactions', details)
        money = pdf.money(UserMoney(request.user_id))
        pdf.rows(['Summary', 'Amount'], [(label, money(amount)) for label, amount in totals], (50, 50), ('LEFT', 'RIGHT'))
        pdf.ln(6)
        if transactions:
            pdf.rows(['Date', 'Type', 'Category or source', 'Note', 'Amount'],
                     [(tx['date'], tx['tx_type'].capitalize(), tx['title'], tx['note'], money(tx['amount'])) for tx in transactions],
                     (24, 20, 38, 62, 34), ('LEFT', 'LEFT', 'LEFT', 'LEFT', 'RIGHT'))
        else:
            pdf.paragraph('Nothing matches.')
        return send_file(io.BytesIO(pdf.output()), mimetype='application/pdf', as_attachment=True,
                         download_name=f'transactions_{user_now():%Y%m%d}.pdf')
    expenses, totals = _expense_report(request.user_id, date_filter)

    pdf = PdfReport('Expenses', [('Period', EXPORT_PERIODS.get(date_filter, 'All time')), ('Created on', user_now().strftime('%Y-%m-%d %H:%M'))])
    money = pdf.money(UserMoney(request.user_id))
    pdf.rows(['Summary', 'Amount'], [(label, money(amount)) for label, amount in totals], (50, 50), ('LEFT', 'RIGHT'))
    pdf.ln(6)
    if expenses:
        pdf.rows(['Date', 'Category', 'Note', 'Amount'],
                 [(str(e['date'])[:10], e['category'], e['note'], money(e['amount'])) for e in expenses],
                 (24, 34, 86, 34), ('LEFT', 'LEFT', 'LEFT', 'RIGHT'))
    else:
        pdf.paragraph('No expenses in this period.')

    return send_file(
        io.BytesIO(pdf.output()),
        mimetype='application/pdf',
        as_attachment=True,
        download_name=_export_name(date_filter, 'pdf')
    )

@dashboard_bp.route('/api/user/account-stats', methods=['GET'])
@login_required
def get_account_stats():
    user_id = request.user_id
    
    result = execute_query(sql("SELECT profile_created FROM users WHERE id = ?"), (user_id,), fetch_one=True)
    profile_created = fetch_val(result) if result else None
    
    result = execute_query(sql("SELECT COUNT(*) FROM expenses WHERE user_id = ?"), (user_id,), fetch_one=True)
    total_expenses = fetch_val(result) if result else 0
    
    result = execute_query(sql("SELECT COUNT(*) FROM loans WHERE user_id = ?"), (user_id,), fetch_one=True)
    total_loans = fetch_val(result) if result else 0

    result = execute_query(sql("SELECT COUNT(*) FROM savings WHERE user_id = ?"), (user_id,), fetch_one=True)
    total_savings_entries = fetch_val(result) if result else 0
    
    return jsonify({
        'account_created': profile_created,
        'total_expenses': total_expenses,
        'total_loans': total_loans,
        'total_savings_entries': total_savings_entries
    })
