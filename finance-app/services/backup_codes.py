"""Codes that replace the authenticator app once each, for people who lost their phone"""
import hashlib
import hmac
import json
import os
import re
import secrets

from utils import execute_query, row_lock, transaction

HOW_MANY = 10
LETTERS = '23456789abcdefghjkmnpqrstuvwxyz'  # Without characters that look alike


def _normal(code):
    return re.sub(r'[^a-z0-9]', '', str(code).lower())


def _hash(code):
    return hmac.new(os.environ['SECRET_KEY'].encode(), b'backup-code:' + _normal(code).encode(), hashlib.sha256).hexdigest()


def _saved(user):
    return json.loads(user['backup_codes']) if user and user['backup_codes'] else []


def new_backup_codes(user_id):
    """Replace the user's codes. This is the only time they can be read: the database keeps hashes."""
    codes = ['-'.join(''.join(secrets.choice(LETTERS) for _ in range(5)) for _ in range(2)) for _ in range(HOW_MANY)]
    execute_query("UPDATE users SET backup_codes = ? WHERE id = ?", (json.dumps([_hash(c) for c in codes]), user_id), commit=True)
    return codes


def use_backup_code(user_id, code):
    """True if the code is one of the user's. It can't be used again."""
    if not _normal(code):
        return False
    with transaction() as run:
        saved = _saved(run("SELECT backup_codes FROM users WHERE id = ?" + row_lock(), (user_id,), fetch_one=True))
        used = _hash(code)
        if used not in saved:
            return False
        saved.remove(used)
        run("UPDATE users SET backup_codes = ? WHERE id = ?", (json.dumps(saved), user_id))
    return True


def backup_codes_left(user_id):
    return len(_saved(execute_query("SELECT backup_codes FROM users WHERE id = ?", (user_id,), fetch_one=True)))
