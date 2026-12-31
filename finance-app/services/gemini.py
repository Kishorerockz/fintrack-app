import os

from services.secrets import decrypt
from utils import execute_query

# Google retires models after a while. GEMINI_MODEL changes it without a new version of the site.
GEMINI_MODEL = os.getenv('GEMINI_MODEL') or 'gemini-3.5-flash-lite'


def get_gemini_key(user_id):
    """The user's own key, or the site's key"""
    row = execute_query("SELECT gemini_api_key FROM users WHERE id = ?", (user_id,), fetch_one=True)
    return (row and decrypt(row['gemini_api_key'])) or os.getenv('GEMINI_API_KEY')


def is_rate_limited(error):
    text = str(error)
    return '429' in text or 'RESOURCE_EXHAUSTED' in text or 'quota' in text.lower()
