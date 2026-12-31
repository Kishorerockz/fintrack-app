from datetime import datetime, timedelta

from services.loans import LOAN_LEFT
from utils import user_now, execute_query, sql

HISTORY_DAYS = 30


def calculate_net_worth_summary(user_id):
    """
    Calculate total assets and liabilities in a single query for performance.

    Assets: Account Balances + Savings kept outside those accounts + Investments + Active Lent Loans
    Liabilities: Active Borrowed Loans + Remaining EMI Balances + Overdrawn Accounts (e.g. credit cards)
    """
    query = sql(f"""
        SELECT
            (SELECT SUM(balance) FROM accounts WHERE user_id = ? AND balance > 0) as accounts,
            (SELECT -SUM(balance) FROM accounts WHERE user_id = ? AND balance < 0) as overdrawn,
            (SELECT SUM(amount) FROM savings WHERE user_id = ?
                AND (account_id IS NULL OR account_id NOT IN (SELECT id FROM accounts WHERE user_id = ?))) as savings,
            (SELECT SUM(current_price * quantity) FROM investments WHERE user_id = ?) as investments,
            (SELECT SUM({LOAN_LEFT}) FROM loans WHERE user_id = ? AND type IN ('Lent', 'lent') AND status IN ('Active', 'active')) as lent,
            (SELECT SUM({LOAN_LEFT}) FROM loans WHERE user_id = ? AND type IN ('Borrowed', 'borrowed') AND status IN ('Active', 'active')) as borrowed,
            (SELECT SUM(monthly_installment * remaining_tenure) FROM emis WHERE user_id = ?) as emis
    """)

    totals = execute_query(query, (user_id,) * 8, fetch_one=True) or {}
    value = lambda name: float(totals.get(name) or 0.0)

    assets = value('accounts') + value('savings') + value('investments') + value('lent')
    liabilities = value('borrowed') + value('emis') + value('overdrawn')
    return assets, liabilities


def record_net_worth(user_id):
    """Save today's net worth, so the trend shows what really happened. Returns (assets, liabilities)."""
    assets, liabilities = calculate_net_worth_summary(user_id)
    execute_query(sql("""
        INSERT INTO net_worth_history (user_id, date, net_worth) VALUES (?, ?, ?)
        ON CONFLICT (user_id, date) DO UPDATE SET net_worth = excluded.net_worth
    """), (user_id, user_now().strftime('%Y-%m-%d'), round(assets - liabilities, 2)), commit=True)
    return assets, liabilities


def get_net_worth_history(user_id):
    """One entry per day for the last 30 days. Days without a saved value have net_worth None."""
    today = user_now()
    days = [(today - timedelta(days=i)).strftime('%Y-%m-%d') for i in range(HISTORY_DAYS - 1, -1, -1)]
    rows = execute_query(
        sql("SELECT date, net_worth FROM net_worth_history WHERE user_id = ? AND date >= ?"),
        (user_id, days[0]), fetch_all=True
    ) or []
    saved = {row['date']: row['net_worth'] for row in rows}
    return [{'date': day, 'net_worth': saved.get(day)} for day in days]
