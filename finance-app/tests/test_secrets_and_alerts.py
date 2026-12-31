from datetime import date, timedelta
from unittest.mock import patch

import pytest

from app_extensions import limiter
from services.gemini import get_gemini_key
from services.net_worth import calculate_net_worth_summary
from services.secrets import decrypt, encrypt, encrypt_old_secrets
from utils import execute_query

TODAY = date.today().isoformat()


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


def _user_id():
    return execute_query('SELECT id FROM users ORDER BY id DESC LIMIT 1', fetch_one=True)['id']


def _stored_key():
    return execute_query('SELECT gemini_api_key FROM users WHERE id = ?', (_user_id(),), fetch_one=True)['gemini_api_key']


def test_gemini_keys_are_saved_encrypted(client, auth_headers):
    assert client.post('/api/user/api-key', headers=auth_headers, json={'api_key': 'my-own-key'}).status_code == 200
    assert 'my-own-key' not in _stored_key()
    assert get_gemini_key(_user_id()) == 'my-own-key'


def test_keys_saved_before_are_encrypted_once(client, auth_headers):
    execute_query('UPDATE users SET gemini_api_key = ? WHERE id = ?', ('old-plain-key', _user_id()), commit=True)
    assert get_gemini_key(_user_id()) == 'old-plain-key'
    encrypt_old_secrets()
    stored = _stored_key()
    assert 'old-plain-key' not in stored
    encrypt_old_secrets()
    assert _stored_key() == stored
    assert get_gemini_key(_user_id()) == 'old-plain-key'


def test_a_key_that_cannot_be_read_is_skipped(client, auth_headers, monkeypatch):
    execute_query('UPDATE users SET gemini_api_key = ? WHERE id = ?', (encrypt('my-own-key'), _user_id()), commit=True)
    monkeypatch.setenv('DATA_ENCRYPTION_KEY', 'another secret')
    assert decrypt(_stored_key()) is None
    monkeypatch.setenv('GEMINI_API_KEY', 'site-key')
    assert get_gemini_key(_user_id()) == 'site-key'


def test_alerts_use_the_currency_of_the_user(client, auth_headers):
    client.post('/api/user/preferences', headers=auth_headers, json={'currency': 'USD'})
    due = (date.today() + timedelta(days=2)).isoformat()
    client.post('/api/recurring-expenses', headers=auth_headers, json={
        'name': 'Internet', 'amount': 1000, 'category': 'Bills', 'frequency': 'monthly', 'start_date': due})
    with patch('services.money.fetch_exchange_rates', return_value={'USD': 0.0125}):
        alerts = client.get('/api/alerts', headers=auth_headers).get_json()['alerts']
    bill = next(a for a in alerts if 'Internet' in a['message'])
    assert '$12.50' in bill['message']
    assert not any('₹' in a['message'] for a in alerts)


def test_net_worth_includes_account_balances(client, auth_headers):
    client.post('/api/accounts', headers=auth_headers, json={'name': 'Bank', 'type': 'bank', 'balance': 500})
    client.post('/api/accounts', headers=auth_headers, json={'name': 'Card', 'type': 'credit', 'balance': -200})
    assert calculate_net_worth_summary(_user_id()) == (500, 200)


@pytest.mark.parametrize('path, body', [
    ('/api/expenses', ['not', 'an', 'object']),
    ('/api/expenses', {'amount': 10, 'category': {'a': 1}, 'date': TODAY}),
    ('/api/expenses', {'amount': 10, 'category': 'Food', 'date': TODAY, 'note': 'x' * 2001}),
    ('/api/income', {'amount': 10, 'source': 5, 'date': TODAY}),
    ('/api/accounts', {'name': 'a\x00b', 'type': 'bank', 'balance': 1}),
])
def test_wrong_kinds_of_values_get_a_clear_answer(client, auth_headers, path, body):
    response = client.post(path, headers=auth_headers, json=body)
    assert response.status_code == 400
    assert response.is_json


def test_account_stats_count_savings(client, auth_headers):
    client.post('/api/savings', headers=auth_headers, json={'amount': 50, 'date': TODAY})
    assert client.get('/api/user/account-stats', headers=auth_headers).get_json()['total_savings_entries'] == 1
