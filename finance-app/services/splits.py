"""Money that comes back for a split expense. Once it is back, the expense only counts the user's own share."""
from datetime import datetime, timedelta

from services.accounts import change_balance
from utils import db_bool, row_lock, to_date

DAYS_APART = 3  # The bank's message about the money and the tap on "I got it" can be some days apart


def still_owed(run, expense_id):
    """What others still have to pay back for an expense"""
    row = run("SELECT COALESCE(SUM(amount), 0) AS total FROM expense_splits WHERE expense_id = ? AND is_settled = ?",
              (expense_id, db_bool(False)), fetch_one=True)
    return float(row['total'])


def settle(run, split_id, user_id):
    """Close a split and take it off the expense. Does nothing if it is closed already."""
    split = run("SELECT expense_id, amount, is_settled FROM expense_splits WHERE id = ?" + row_lock(), (split_id,), fetch_one=True)
    if not split or split['is_settled']:
        return
    expense = run("SELECT amount, account_id FROM expenses WHERE id = ? AND user_id = ?" + row_lock(),
                  (split['expense_id'], user_id), fetch_one=True)
    back = min(float(split['amount']), float(expense['amount'] or 0))
    run("UPDATE expenses SET amount = ? WHERE id = ?", (round(float(expense['amount'] or 0) - back, 2), split['expense_id']))

    # The user's phone may have saved the same money as income already, and added it to an account
    since = (datetime.utcnow() - timedelta(days=DAYS_APART)).date().isoformat()
    income = run("""
        SELECT i.id FROM incomes i WHERE i.user_id = ? AND ABS(i.amount - ?) < 0.005 AND i.date >= ? AND EXISTS (
            SELECT 1 FROM phone_payments p WHERE p.user_id = i.user_id AND p.kind = 'income' AND p.record_id = i.id)
        ORDER BY i.date DESC, i.id DESC
    """, (user_id, float(split['amount']), since), fetch_one=True)
    if income:
        run("DELETE FROM incomes WHERE id = ?", (income['id'],))
    else:
        change_balance(run, expense['account_id'], user_id, back)
    run("UPDATE expense_splits SET is_settled = ?, settled_at = ?, money_back = ? WHERE id = ?",
        (db_bool(True), datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S'), 'phone' if income else 'counted', split_id))


def match_returned_money(run, user_id, amount, day):
    """True if money the phone reports is a split that was settled by hand, so it must not count again as income"""
    split = run("""
        SELECT s.id FROM expense_splits s JOIN expenses e ON e.id = s.expense_id
        WHERE e.user_id = ? AND s.money_back = 'counted' AND ABS(s.amount - ?) < 0.005 AND s.settled_at >= ?
        ORDER BY s.settled_at
    """, (user_id, amount, (to_date(day) - timedelta(days=DAYS_APART)).isoformat()), fetch_one=True)
    if split:
        run("UPDATE expense_splits SET money_back = 'phone' WHERE id = ?", (split['id'],))
    return bool(split)
