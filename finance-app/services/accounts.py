from utils import AmountError, execute_query


class AccountError(AmountError):
    """An account that doesn't exist or belongs to someone else. The app answers 400 with its message."""


def own_account_id(value, user_id):
    """The id of one of the user's accounts, or None if no account was chosen"""
    if value in (None, ''):
        return None
    try:
        account_id = int(value)
    except (TypeError, ValueError):
        raise AccountError('Choose one of your accounts') from None
    if not execute_query("SELECT id FROM accounts WHERE id = ? AND user_id = ?", (account_id, user_id), fetch_one=True):
        raise AccountError('Choose one of your accounts')
    return account_id


def change_balance(run, account_id, user_id, amount):
    """Add amount to an account's balance (negative takes money out). run comes from utils.transaction."""
    if account_id:
        run("UPDATE accounts SET balance = COALESCE(balance, 0) + ? WHERE id = ? AND user_id = ?",
            (amount, account_id, user_id))
