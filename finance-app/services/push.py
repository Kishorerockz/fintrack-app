"""
Notifications on phones and computers while FinTrack is closed (Web Push).
The browser gives each device an address at Google, Apple, Mozilla or Microsoft. Messages for it are encrypted
for that device and signed with the site's own key, which is made here once and kept in the database.
"""
import base64
import json
import logging
import os
import re
import secrets as random_secrets
import threading
import time
from datetime import datetime
from urllib.parse import urlsplit
from zoneinfo import ZoneInfo

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec
from pywebpush import WebPushException, webpush

from services import alert_log
from services.mailer import SITE_URL
from services.secrets import decrypt, encrypt
from utils import background_zone, execute_query

logger = logging.getLogger(__name__)

EVERY = 10 * 60  # Seconds between two checks
DAYTIME = range(8, 22)  # Nobody wants to be woken up by a bill
MOST_AT_ONCE = 3
DAY = 24 * 3600

# The site sends requests to these addresses, so only the browsers' own services are allowed
PUSH_SERVICES = re.compile(r'(^|\.)(fcm\.googleapis\.com|push\.services\.mozilla\.com|push\.apple\.com|notify\.windows\.com)$')

with open(os.path.join(os.path.dirname(__file__), 'alert_texts.json'), encoding='utf-8') as file:
    TEXTS = json.load(file)  # Made from src/i18n by scripts/alert-texts.mjs


def _base64(data):
    return base64.urlsafe_b64encode(data).rstrip(b'=').decode()


def _private_key():
    row = execute_query("SELECT value FROM site_values WHERE name = 'push_key'", fetch_one=True)
    key = row and decrypt(row['value'])
    if key:
        return key
    if row:  # SECRET_KEY was changed. The devices only accept the old key, so they have to be connected again.
        execute_query("DELETE FROM push_subscriptions", commit=True)
        execute_query("DELETE FROM site_values WHERE name = 'push_key' AND value = ?", (row['value'],), commit=True)
    number = ec.generate_private_key(ec.SECP256R1()).private_numbers().private_value
    execute_query("INSERT INTO site_values (name, value) VALUES ('push_key', ?) ON CONFLICT DO NOTHING",
                  (encrypt(_base64(number.to_bytes(32, 'big'))),), commit=True)
    # Another process may have been first
    return decrypt(execute_query("SELECT value FROM site_values WHERE name = 'push_key'", fetch_one=True)['value'])


def public_key():
    number = int.from_bytes(base64.urlsafe_b64decode(_private_key() + '='), 'big')
    point = ec.derive_private_key(number, ec.SECP256R1()).public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    return _base64(point)


def is_push_address(endpoint):
    try:
        parts = urlsplit(endpoint)
        return parts.scheme == 'https' and parts.port in (None, 443) and not parts.username and bool(PUSH_SERVICES.search(parts.hostname or ''))
    except ValueError:
        return False


def add_device(user_id, endpoint, p256dh, auth, language, timezone):
    execute_query("""
        INSERT INTO push_subscriptions (user_id, endpoint, p256dh, auth, language, timezone, created_at) VALUES (?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT (endpoint) DO UPDATE SET user_id = excluded.user_id, p256dh = excluded.p256dh, auth = excluded.auth,
            language = excluded.language, timezone = excluded.timezone
    """, (user_id, endpoint, p256dh, auth, language, timezone, time.time()), commit=True)


def remove_device(user_id, endpoint):
    execute_query("DELETE FROM push_subscriptions WHERE user_id = ? AND endpoint = ?", (user_id, endpoint), commit=True)


def devices(user_id):
    return execute_query("SELECT * FROM push_subscriptions WHERE user_id = ?", (user_id,), fetch_all=True)


def _in_language(alert, language):
    texts = TEXTS.get(language, {})

    def fill(text, values):
        return re.sub(r'\{(\d)\}', lambda gap: str(values[int(gap[1])]), texts.get(text, text))
    title = texts.get(alert['title'], alert['title'])
    return title, ' '.join(fill(s['text'], s['values']) for s in alert['sentences']) if alert.get('sentences') else alert['message']


def send(device, title, body, url, tag):
    """True if the push service took the message. Devices that are gone are forgotten."""
    try:
        webpush(
            {'endpoint': device['endpoint'], 'keys': {'p256dh': device['p256dh'], 'auth': device['auth']}},
            json.dumps({'title': title, 'body': body, 'url': url, 'tag': tag}),
            vapid_private_key=_private_key(), vapid_claims={'sub': SITE_URL}, ttl=DAY, timeout=10)
        return True
    except WebPushException as error:
        status = getattr(error.response, 'status_code', None)
        if status in (403, 404, 410):
            execute_query("DELETE FROM push_subscriptions WHERE id = ?", (device['id'],), commit=True)
        logger.warning('A phone notification was refused with %s', status)
    except Exception as error:
        logger.warning('A phone notification could not be sent: %s', type(error).__name__)
    return False


def _zone(name):
    try:
        return ZoneInfo(name or 'UTC')
    except Exception:
        return ZoneInfo('UTC')


def notify_user(user_id):
    """Send the user's important alerts that they have neither read nor been sent"""
    from routes.ai import collect_alerts  # It imports a lot, and this module is loaded first

    awake = [d for d in devices(user_id) if datetime.now(_zone(d['timezone'])).hour in DAYTIME]
    if not awake:
        return 0
    zone = background_zone.set(awake[0]['timezone'])
    try:
        news = [a for a in alert_log.with_state(user_id, collect_alerts(user_id)) if a.get('notify') and not a['read'] and not a['pushed']]
    finally:
        background_zone.reset(zone)
    private = execute_query("SELECT private_mode FROM users WHERE id = ?", (user_id,), fetch_one=True)['private_mode']
    sent = 0
    for alert in news[:MOST_AT_ONCE]:
        arrived = False
        for device in awake:
            title, body = _in_language(alert, device['language'])
            arrived |= send(device, title, '' if private else body, alert.get('action_url') or '/dashboard', alert['id'])
        if arrived:
            alert_log.mark(user_id, [alert['id']], 'pushed')
            sent += 1
    return sent


def _is_our_turn():
    """Several processes run the site. Only one of them checks each time."""
    now, ticket = time.time(), random_secrets.token_hex(8)
    execute_query("INSERT INTO site_values (name, value, updated_at) VALUES ('push_check', '', 0) ON CONFLICT DO NOTHING", commit=True)
    execute_query("UPDATE site_values SET value = ?, updated_at = ? WHERE name = 'push_check' AND updated_at < ?",
                  (ticket, now, now - EVERY + 30), commit=True)
    return execute_query("SELECT value FROM site_values WHERE name = 'push_check'", fetch_one=True)['value'] == ticket


def check_everyone(app):
    with app.app_context():
        if not _is_our_turn():
            return
        users = execute_query("SELECT DISTINCT user_id FROM push_subscriptions", fetch_all=True)
    for user in users:
        try:
            with app.app_context():
                notify_user(user['user_id'])
        except Exception:
            logger.exception('The alerts of one user could not be sent')


_started = threading.Lock()


def start(app):
    """Check every ten minutes. Called with the first request, since threads don't survive gunicorn's fork."""
    if not _started.acquire(blocking=False):
        return

    def work():
        while True:
            try:
                check_everyone(app)
            except Exception as error:
                logger.warning('The alerts could not be checked: %s', type(error).__name__)
            time.sleep(EVERY)
    threading.Thread(target=work, daemon=True, name='push').start()
