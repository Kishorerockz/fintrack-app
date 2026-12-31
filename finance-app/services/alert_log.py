"""Which alerts a user has read or closed, on any of their devices, and since when an alert is there"""
import time

from utils import execute_query

STATES = {'read': 'read_at', 'dismissed': 'dismissed_at', 'pushed': 'pushed_at'}
YEAR = 400 * 24 * 3600


def with_state(user_id, alerts):
    """The alerts that were not closed, each with `since` (seconds) and `read`"""
    alerts = list({alert['id']: alert for alert in alerts}.values())  # An alert can be found twice
    if not alerts:
        return []
    log = _log(user_id, alerts)
    new = [alert['id'] for alert in alerts if alert['id'] not in log]
    if new:
        now = time.time()
        execute_query(
            f"INSERT INTO alert_log (user_id, alert_id, first_seen) VALUES {', '.join(['(?, ?, ?)'] * len(new))} ON CONFLICT DO NOTHING",
            [value for alert_id in new for value in (user_id, alert_id, now)], commit=True)
        execute_query("DELETE FROM alert_log WHERE user_id = ? AND first_seen < ?", (user_id, now - YEAR), commit=True)
        log = _log(user_id, alerts)
    return [
        {**alert, 'since': log[alert['id']]['first_seen'], 'read': bool(log[alert['id']]['read_at']),
         'pushed': bool(log[alert['id']]['pushed_at'])}
        for alert in alerts if alert['id'] in log and not log[alert['id']]['dismissed_at']
    ]


def _log(user_id, alerts):
    rows = execute_query(
        f"SELECT * FROM alert_log WHERE user_id = ? AND alert_id IN ({', '.join('?' * len(alerts))})",
        [user_id] + [alert['id'] for alert in alerts], fetch_all=True)
    return {row['alert_id']: row for row in rows}


def mark(user_id, alert_ids, state):
    column, now = STATES[state], time.time()
    for alert_id in alert_ids:
        execute_query(f"""
            INSERT INTO alert_log (user_id, alert_id, first_seen, {column}) VALUES (?, ?, ?, ?)
            ON CONFLICT (user_id, alert_id) DO UPDATE SET {column} = excluded.{column}
        """, (user_id, alert_id, now, now), commit=True)
