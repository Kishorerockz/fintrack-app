"""Payments made in other apps: the user's phone sends its bank messages and payment alerts here"""
import hashlib
import json
import secrets
import time
from datetime import datetime
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from flask import Blueprint, jsonify, request

from app_extensions import cache, limiter
from routes.expenses import _resolve_category
from services.accounts import change_balance, own_account_id
from services.bills import find_paid_bill
from services.mailer import site_url
from services.splits import match_returned_money
from services.phone_messages import MAX_LENGTH, OWN_TRANSFER, NoPayment, guess_category, read_payment
from utils import db_bool, execute_query, login_required, row_lock, transaction, user_now

phone_bp = Blueprint('phone', __name__)

REPEAT_SECONDS = 2 * 60    # The same text again is the same message sent twice
SAME_PAYMENT_SECONDS = 20 * 60  # The bank's message can arrive a while after the payment app's


def _hash(text):
    return hashlib.sha256(text.encode()).hexdigest()


def _already_saved(run, user_id, payment, message_hash, now):
    """The record this payment was saved as before, if another message already reported it"""
    if payment['reference']:
        row = run("SELECT record_id FROM phone_payments WHERE user_id = ? AND kind = ? AND reference = ?",
                  (user_id, payment['kind'], payment['reference']), fetch_one=True)
        if row:
            return row['record_id']
    row = run("SELECT record_id FROM phone_payments WHERE user_id = ? AND message_hash = ? AND received_at > ?",
              (user_id, message_hash, now - REPEAT_SECONDS), fetch_one=True)
    if row:
        return row['record_id']
    # A payment is reported at most once per channel, so a second one in the same channel is a new payment
    row = run("""
        SELECT record_id FROM phone_payments p
        WHERE user_id = ? AND kind = ? AND amount = ? AND received_at > ? AND NOT EXISTS (
            SELECT 1 FROM phone_payments other
            WHERE other.user_id = p.user_id AND other.kind = p.kind AND other.record_id = p.record_id
              AND (other.channel = ? OR (other.reference IS NOT NULL AND ? = 1))
        ) ORDER BY received_at
    """, (user_id, payment['kind'], payment['amount'], now - SAME_PAYMENT_SECONDS,
          payment['channel'], 1 if payment['reference'] else 0), fetch_one=True)
    return row['record_id'] if row else None


def _undo_own_transfer(run, user_id, payment):
    """
    Money out and money in with the same bank reference moved between two of the user's accounts (or came
    back), so neither side counts. Removes the side saved before. True if there was one.
    """
    other = 'income' if payment['kind'] == 'expense' else 'expense'
    saved = payment['reference'] and run(
        "SELECT record_id FROM phone_payments WHERE user_id = ? AND kind = ? AND reference = ? AND ABS(amount - ?) < 0.01",
        (user_id, other, payment['reference'], payment['amount']), fetch_one=True)
    if not saved:
        return False
    table = 'incomes' if other == 'income' else 'expenses'
    record = run(f"SELECT amount, account_id FROM {table} WHERE id = ? AND user_id = ?", (saved['record_id'], user_id), fetch_one=True)
    if record:
        if other == 'expense':
            run("DELETE FROM expense_splits WHERE expense_id = ?", (saved['record_id'],))
        run(f"DELETE FROM {table} WHERE id = ? AND user_id = ?", (saved['record_id'], user_id))
        change_balance(run, record['account_id'], user_id, float(record['amount']) * (1 if other == 'expense' else -1))
    return True


def _save(user_id, text, today, account_id):
    """Save the payment in a message. Returns (saved, message for the person)."""
    try:
        payment = read_payment(text, today)
    except NoPayment as reason:
        return False, str(reason)

    name, amount, is_expense = payment['name'], payment['amount'], payment['kind'] == 'expense'
    category = (_resolve_category(user_id, name) or guess_category(name)) if is_expense else None
    account = execute_query("SELECT id FROM accounts WHERE id = ? AND user_id = ?", (account_id, user_id), fetch_one=True)
    account_id = account['id'] if account else None
    message_hash, now = _hash(text.strip()), time.time()

    with transaction() as run:
        # The alert and the bank's message can arrive together, so they wait for each other
        run("SELECT id FROM users WHERE id = ?" + row_lock(), (user_id,), fetch_one=True)
        record_id = _already_saved(run, user_id, payment, message_hash, now)
        is_transfer = record_id is None and _undo_own_transfer(run, user_id, payment)
        if is_transfer:
            record_id = 0  # Remembered without a record, so the same message again changes nothing
        paid_bill = find_paid_bill(run, user_id, amount, payment['date']) if record_id is None and is_expense else None
        if paid_bill:
            record_id = paid_bill['id']
        is_returned = record_id is None and not is_expense and match_returned_money(run, user_id, amount, payment['date'])
        if is_returned:
            record_id = 0
        is_new = record_id is None
        if is_new and is_expense:
            day = datetime.fromisoformat(payment['date']).strftime('%A')
            record_id = run("""
                INSERT INTO expenses (amount, category, note, date, day_of_week, is_essential, payment_method, is_tax_deductible, account_id, user_id)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (amount, category, name, payment['date'], day, db_bool(False), payment['method'], db_bool(False), account_id, user_id),
                return_id=True)
        elif is_new:
            record_id = run(
                "INSERT INTO incomes (user_id, amount, source, date, note, account_id) VALUES (?, ?, ?, ?, ?, ?)",
                (user_id, amount, name or 'Money received', payment['date'], payment['method'], account_id), return_id=True)
        if is_new:
            change_balance(run, account_id, user_id, -amount if is_expense else amount)
        run("""
            INSERT INTO phone_payments (user_id, kind, record_id, amount, reference, channel, message_hash, received_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, payment['kind'], record_id, amount, payment['reference'], payment['channel'], message_hash, now))
    cache.clear()
    if is_transfer:
        return False, OWN_TRANSFER
    if paid_bill:
        return False, 'You already marked this bill as paid, so it is not counted again'
    if is_returned:
        return False, 'You already marked this split as settled, so it is not counted again'
    if not is_new:
        return False, 'This payment is already saved'
    return True, 'Payment saved'


def _message_text():
    """The message from any body a phone automation may send: plain text, a form or JSON"""
    raw = request.get_data(cache=True, as_text=True)
    if request.is_json or raw.lstrip().startswith('{'):
        try:
            # strict=False allows the line breaks that automations put in without escaping them
            data = json.loads(raw, strict=False)
        except ValueError:
            return raw
        return str(data.get('text') or '') if isinstance(data, dict) else ''
    return request.form.get('text') or raw


@phone_bp.route('/api/phone/message/<key>', methods=['POST'])
@limiter.limit('60 per minute;1000 per day', key_func=lambda: 'phone:' + _hash(request.view_args.get('key', '')))
def receive(key):
    """Called by the phone. The key in the link can only add payments, never read anything."""
    if (request.content_length or 0) > 20000:
        return jsonify({'success': False, 'message': 'This message is too long'}), 413
    link = execute_query("SELECT user_id, timezone, account_id FROM phone_links WHERE key_hash = ?", (_hash(key),), fetch_one=True)
    if not link:
        return jsonify({'success': False, 'message': 'This link does not work any more. Copy the new one from FinTrack.'}), 404
    try:
        today = datetime.now(ZoneInfo(link['timezone'] or 'Asia/Kolkata')).date()
    except (ValueError, OSError, ZoneInfoNotFoundError):
        today = user_now().date()

    saved, message = _save(link['user_id'], _message_text()[:MAX_LENGTH], today, link['account_id'])
    execute_query("UPDATE phone_links SET last_message_at = ?, last_result = ? WHERE user_id = ?",
                  (time.time(), message, link['user_id']), commit=True)
    return jsonify({'success': True, 'saved': saved, 'message': message})


@phone_bp.route('/api/phone/paste', methods=['POST'])
@login_required
def paste():
    """A message the user copied in by hand"""
    text = (request.json or {}).get('message') or ''
    if not text.strip():
        return jsonify({'success': False, 'message': 'Paste a message first'}), 400
    link = execute_query("SELECT account_id FROM phone_links WHERE user_id = ?", (request.user_id,), fetch_one=True)
    saved, message = _save(request.user_id, text[:MAX_LENGTH], user_now().date(),
                           link['account_id'] if link else _default_account(request.user_id))
    return jsonify({'success': True, 'saved': saved, 'message': message})


def _default_account(user_id):
    account = execute_query("SELECT id FROM accounts WHERE user_id = ? AND is_default = ?", (user_id, db_bool(True)), fetch_one=True)
    return account['id'] if account else None


@phone_bp.route('/api/phone', methods=['GET'])
@login_required
def status():
    link = execute_query("SELECT account_id, last_message_at, last_result FROM phone_links WHERE user_id = ?",
                         (request.user_id,), fetch_one=True)
    recent = execute_query("""
        SELECT e.id, 'expense' AS kind, e.amount, e.note AS name, e.category, CAST(e.date AS TEXT) AS date, p.received_at
        FROM expenses e JOIN (SELECT record_id, MIN(received_at) AS received_at FROM phone_payments
                              WHERE user_id = ? AND kind = 'expense' GROUP BY record_id) p ON p.record_id = e.id
        WHERE e.user_id = ?
        UNION ALL
        SELECT i.id, 'income' AS kind, i.amount, i.source AS name, 'Income' AS category, CAST(i.date AS TEXT) AS date, p.received_at
        FROM incomes i JOIN (SELECT record_id, MIN(received_at) AS received_at FROM phone_payments
                             WHERE user_id = ? AND kind = 'income' GROUP BY record_id) p ON p.record_id = i.id
        WHERE i.user_id = ?
        ORDER BY received_at DESC LIMIT 10
    """, (request.user_id,) * 4, fetch_all=True) or []
    for row in recent:
        row['date'] = (row['date'] or '')[:10]
    return jsonify({'connected': bool(link), **(link or {}), 'recent': recent})


@phone_bp.route('/api/phone', methods=['PUT'])
@login_required
def choose_account():
    account_id = own_account_id((request.json or {}).get('account_id'), request.user_id)
    execute_query("UPDATE phone_links SET account_id = ? WHERE user_id = ?", (account_id, request.user_id), commit=True)
    return jsonify({'success': True, 'message': 'Saved'})


@phone_bp.route('/api/phone/link', methods=['POST'])
@login_required
def create_link():
    """A new private link. An older one stops working. Only its hash is kept, so it can't be shown again."""
    key = secrets.token_urlsafe(24)
    zone = (request.headers.get('X-Timezone') or '')[:64] or None
    execute_query("""
        INSERT INTO phone_links (user_id, key_hash, timezone, account_id) VALUES (?, ?, ?, ?)
        ON CONFLICT (user_id) DO UPDATE SET key_hash = excluded.key_hash, timezone = excluded.timezone,
            last_message_at = NULL, last_result = NULL
    """, (request.user_id, _hash(key), zone, _default_account(request.user_id)), commit=True)
    return jsonify({'success': True, 'link': f'{site_url()}/api/phone/message/{key}'})


@phone_bp.route('/api/phone', methods=['DELETE'])
@login_required
def disconnect():
    execute_query("DELETE FROM phone_links WHERE user_id = ?", (request.user_id,), commit=True)
    return jsonify({'success': True, 'message': 'Phone disconnected'})
