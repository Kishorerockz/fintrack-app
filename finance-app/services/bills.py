"""Bills and EMIs marked as paid. The bank's message about the same payment arrives through the user's
phone, before or after, so the two are matched here and counted once."""
from datetime import timedelta

from services.accounts import change_balance
from utils import db_bool, to_date

DAYS_APART = 3  # A payment can take a few days to be marked or to show up

BILL_NOTES = ('[Recurring] %', 'EMI: %')
IS_BILL = "(e.note LIKE ? OR e.note LIKE ?)"
FROM_PHONE = """EXISTS (SELECT 1 FROM phone_payments p
                WHERE p.user_id = e.user_id AND p.kind = 'expense' AND p.record_id = e.id)"""


def _find(run, user_id, amount, day, condition):
    """An expense of the same amount within a few days, the most recent first"""
    day = to_date(day)
    return run(f"""
        SELECT e.id, e.note, e.account_id FROM expenses e
        WHERE e.user_id = ? AND ABS(e.amount - ?) < ? AND e.date >= ? AND e.date < ? AND {condition}
        ORDER BY e.date DESC, e.id DESC
    """, (user_id, amount, max(0.005, amount / 1e6), (day - timedelta(days=DAYS_APART)).isoformat(),
          (day + timedelta(days=DAYS_APART + 1)).isoformat(), *BILL_NOTES), fetch_one=True)


def find_paid_bill(run, user_id, amount, day):
    """The expense of a bill already marked as paid, that no phone message has reported yet"""
    return _find(run, user_id, amount, day, f"{IS_BILL} AND NOT {FROM_PHONE}")


def record_bill_payment(run, user_id, *, amount, category, note, account_id, today, is_essential=False):
    """
    Save a bill's payment as an expense. Returns (expense id, name of the phone payment used, or None):
    if the phone already reported this payment, that expense becomes the bill's.
    """
    reported = _find(run, user_id, float(amount), today, f"NOT {IS_BILL} AND {FROM_PHONE}")
    if reported:
        run("UPDATE expenses SET category = ?, note = ?, is_essential = ?, account_id = COALESCE(account_id, ?) WHERE id = ?",
            (category, note, db_bool(is_essential), account_id, reported['id']))
        if not reported['account_id']:
            change_balance(run, account_id, user_id, -float(amount))
        return reported['id'], reported['note'] or 'no name'
    expense_id = run("""
        INSERT INTO expenses (amount, category, note, date, day_of_week, is_essential, account_id, user_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, (amount, category, note, today.isoformat(), today.strftime('%A'), db_bool(is_essential), account_id, user_id), return_id=True)
    change_balance(run, account_id, user_id, -float(amount))
    return expense_id, None
