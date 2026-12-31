from dateutil.relativedelta import relativedelta
from utils import user_now, execute_query, db_bool, to_date
from datetime import datetime, timedelta

def get_fixed_outflows_details(user_id, start_date_str, end_date_str, include_overdue=False):
    """
    Fetch upcoming fixed outflows (EMIs, Insurances, Recurring Expenses) 
    between start_date and end_date.
    Returns a list of detailed dictionaries. include_overdue adds EMIs and bills with an earlier date that nobody marked as paid.
    """
    outflows = []
    unpaid_from = '1900-01-01' if include_overdue else start_date_str
    
    emis = execute_query("""
        SELECT id, product_name as name, monthly_installment as amount, next_due_date as due_date 
        FROM emis
        WHERE user_id = ? AND remaining_tenure > 0 AND next_due_date >= ? AND next_due_date <= ?
    """, (user_id, unpaid_from, end_date_str), fetch_all=True) or []
    for e in emis:
        outflows.append({'type': 'emi', **e})
        
    ins = execute_query("""
        SELECT id, company as name, premium_amount as amount, due_date 
        FROM insurances
        WHERE user_id = ? AND status = 'active' AND due_date >= ? AND due_date <= ?
    """, (user_id, start_date_str, end_date_str), fetch_all=True) or []
    for i in ins:
        outflows.append({'type': 'insurance', **i})
        
    rec = execute_query("""
        SELECT id, name, amount, next_due_date as due_date, frequency, end_date
        FROM recurring_expenses
        WHERE user_id = ? AND is_active = ? AND next_due_date >= ? AND next_due_date <= ?
    """, (user_id, db_bool(True), unpaid_from, end_date_str), fetch_all=True) or []
    for r in rec:
        outflows.append({'type': 'recurring', **r})
        
    # PostgreSQL returns date objects here, SQLite returns strings
    for o in outflows:
        o['due_date'] = to_date(o['due_date'])
    outflows.sort(key=lambda x: x['due_date'])
    return outflows

def _due_dates(outflow, last_day):
    """Every date a bill falls due up to last_day. Daily and weekly bills repeat within the forecast."""
    step = {
        'daily': relativedelta(days=1), 'weekly': relativedelta(weeks=1), 'yearly': relativedelta(years=1)
    }.get(outflow.get('frequency'), relativedelta(months=1))
    if outflow.get('end_date'):
        last_day = min(last_day, to_date(outflow['end_date']))

    due = outflow['due_date']
    dates = [due]
    while outflow['type'] == 'recurring' and due + step <= last_day:
        due += step
        dates.append(due)
    return dates

def generate_cashflow_forecast(user_id):
    """
    Predicts the user's daily balance for the next 30 days based on:
    1. Average daily discretionary spending over the last 30 days.
    2. Scheduled upcoming recurring bills (emis, insurance, recurring_expenses).
    3. The balance of the user's accounts. Without any: monthly income - this month's expenses + savings.
    """
    today = user_now()
    thirty_days_ago = (today - timedelta(days=30)).strftime('%Y-%m-%d')
    current_month_start = today.replace(day=1).strftime('%Y-%m-%d')
    next_30_days = (today + timedelta(days=30)).strftime('%Y-%m-%d')
    today_str = today.strftime('%Y-%m-%d')

    # 1. Average daily discretionary spend (last 30 days, excluding fixed bills)
    spend_data = execute_query("""
        SELECT COALESCE(SUM(amount), 0) as total_spend
        FROM expenses
        WHERE user_id = ? AND date >= ?
          AND category NOT IN ('Rent', 'Bills', 'Insurance', 'EMI')
    """, (user_id, thirty_days_ago), fetch_one=True)
    total_30d_spend = float((spend_data or {}).get('total_spend', 0) or 0)
    avg_daily_spend = total_30d_spend / 30.0

    # 2a. Monthly income from the profile, or what was logged this month if that is more
    user_row = execute_query(
        "SELECT monthly_income FROM users WHERE id = ?",
        (user_id,), fetch_one=True
    )
    profile_income = float((user_row or {}).get('monthly_income', 0) or 0)

    # Income logged this month counts too, in case it is higher or the profile has none
    income_row = execute_query(
        "SELECT COALESCE(SUM(amount), 0) as total FROM incomes WHERE user_id = ? AND SUBSTR(CAST(date AS TEXT), 1, 7) = ?",
        (user_id, today.strftime('%Y-%m')), fetch_one=True
    )
    income = max(profile_income, float((income_row or {}).get('total', 0) or 0))

    # 2b. This month's total expenses
    expense_row = execute_query(
        "SELECT COALESCE(SUM(amount), 0) as total FROM expenses WHERE user_id = ? AND date >= ?",
        (user_id, current_month_start), fetch_one=True
    )
    expenses = float((expense_row or {}).get('total', 0) or 0)

    # 2c. Total savings balance
    savings_row = execute_query(
        "SELECT COALESCE(SUM(amount), 0) as total FROM savings WHERE user_id = ?",
        (user_id,), fetch_one=True
    )
    savings = float((savings_row or {}).get('total', 0) or 0)

    # What is really in the user's accounts, or an estimate for people who didn't fill any in
    accounts = execute_query("SELECT balance FROM accounts WHERE user_id = ?", (user_id,), fetch_all=True) or []
    if any(account['balance'] for account in accounts):
        running_balance_start = sum(float(account['balance'] or 0) for account in accounts)
    else:
        running_balance_start = (income - expenses) + savings

    # 3. Upcoming fixed outflows in the next 30 days
    outflows = get_fixed_outflows_details(user_id, today_str, next_30_days)
    fixed_expenses = {}  # {date_str: total_amount}
    for o in outflows:
        if o['amount']:
            for due in _due_dates(o, (today + timedelta(days=30)).date()):
                d = due.isoformat()
                fixed_expenses[d] = fixed_expenses.get(d, 0) + float(o['amount'])

    # 4. Generate 30-day projection
    projection = []
    running_balance = running_balance_start

    for i in range(31):
        proj_date = today + timedelta(days=i)
        date_str = proj_date.strftime('%Y-%m-%d')

        daily_outflows = avg_daily_spend
        if date_str in fixed_expenses:
            daily_outflows += fixed_expenses[date_str]

        running_balance -= daily_outflows

        projection.append({
            'date': date_str,
            'display_date': proj_date.strftime('%b %d'),
            'projected_balance': round(running_balance, 2),
            'daily_outflow': round(daily_outflows, 2),
            'has_bills': date_str in fixed_expenses
        })

    return projection, running_balance_start, avg_daily_spend
