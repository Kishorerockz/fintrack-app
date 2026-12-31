"""Secrets that must be readable again later, such as a user's Gemini key, are encrypted in the database"""
import base64
import hashlib
import logging
import os

from cryptography.fernet import Fernet, InvalidToken

from utils import execute_query

logger = logging.getLogger(__name__)

PREFIX = 'enc:'  # Tells an encrypted value from an old plain one


def _cipher():
    # DATA_ENCRYPTION_KEY is optional. Changing the secret in use makes saved keys unreadable.
    secret = os.getenv('DATA_ENCRYPTION_KEY') or os.environ['SECRET_KEY']
    return Fernet(base64.urlsafe_b64encode(hashlib.sha256(b'fintrack-secrets:' + secret.encode()).digest()))


def encrypt(value):
    return PREFIX + _cipher().encrypt(value.encode()).decode()


def decrypt(value):
    """The plain value, or None when there is none or it can't be read any more"""
    if not value or not value.startswith(PREFIX):
        return value or None
    try:
        return _cipher().decrypt(value[len(PREFIX):].encode()).decode()
    except InvalidToken:
        logger.error('A saved secret could not be decrypted. Was SECRET_KEY changed?')
        return None


def encrypt_old_secrets():
    """Encrypt the values saved before they were encrypted. Runs at startup and skips finished ones."""
    for table, column in (('users', 'gemini_api_key'), ('plaid_items', 'access_token')):
        rows = execute_query(
            f"SELECT id, {column} AS secret FROM {table} WHERE {column} IS NOT NULL AND {column} != ''", fetch_all=True) or []
        for row in rows:
            if not row['secret'].startswith(PREFIX):
                # The old value is checked too, so a key saved in the meantime is not overwritten
                execute_query(f"UPDATE {table} SET {column} = ? WHERE id = ? AND {column} = ?",
                              (encrypt(row['secret']), row['id'], row['secret']), commit=True)
