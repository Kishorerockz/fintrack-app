from datetime import date, timedelta
from unittest.mock import patch

import pytest

from app_extensions import limiter

TODAY = date.today()
LAST_MONTH = TODAY.replace(day=1) - timedelta(days=1)


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


@pytest.fixture
def history(client, auth_headers):
    """Two expenses today, one last month, and one salary today"""
    for note, amount, day in (('Lunch', 100, TODAY), ('Bus ticket', 40, TODAY), ('Old shoes', 900, LAST_MONTH)):
        client.post('/api/expenses', headers=auth_headers, json={
            'amount': amount, 'category': 'Other', 'note': note, 'date': day.isoformat(), 'payment_method': 'UPI'
        })
    client.post('/api/income', headers=auth_headers, json={
        'amount': 5000, 'source': 'Salary', 'date': TODAY.isoformat()
    })

    def get(query=''):
        return client.get(f'/api/transactions?{query}', headers=auth_headers).get_json()
    return get


def _names(result):
    return {tx['note'] or tx['title'] for tx in result['transactions']}


def test_all_transactions_newest_first(history):
    result = history()
    assert result['total'] == 4
    assert result['transactions'][-1]['note'] == 'Old shoes'


@pytest.mark.parametrize('query, expected', [
    ('type=income', {'Salary'}),
    ('type=expense', {'Lunch', 'Bus ticket', 'Old shoes'}),
    ('period=today', {'Lunch', 'Bus ticket', 'Salary'}),
    ('period=month', {'Lunch', 'Bus ticket', 'Salary'}),
    ('period=last_month', {'Old shoes'}),
    ('search=LUNCH', {'Lunch'}),
    ('search=salary', {'Salary'}),
    ('search=upi&type=expense&period=today', {'Lunch', 'Bus ticket'}),
    ('search=nothing', set()),
])
def test_filters(history, query, expected):
    result = history(query)
    assert _names(result) == expected
    assert result['total'] == len(expected)


def test_pages_do_not_overlap_and_total_counts_everything(history):
    first, second = history('limit=3'), history('limit=3&offset=3')
    assert first['total'] == second['total'] == 4
    assert len(first['transactions']) == 3 and len(second['transactions']) == 1
    assert not _names(first) & _names(second)


def test_other_users_see_nothing_of_it(client, history):
    client.post('/api/register', json={
        'username': 'other', 'email': 'other@example.com', 'password': 'Passw0rd1', 'full_name': 'Other'
    })
    token = client.post('/api/login', json={'username': 'other', 'password': 'Passw0rd1'}).get_json()['access_token']
    result = client.get('/api/transactions', headers={'Authorization': f'Bearer {token}'}).get_json()
    assert result['total'] == 0


def test_contact_form_works_without_login(client, monkeypatch):
    monkeypatch.setenv('SUPPORT_EMAIL', 'help@example.com')
    with patch('routes.support.send_email_with_reason', return_value=(True, '')) as send:
        response = client.post('/api/contact', json={'email': 'visitor@example.com', 'message': "I can't log in"})
    assert response.status_code == 200
    recipient, _, text, _ = send.call_args.args
    assert recipient == 'help@example.com'
    assert 'visitor@example.com' in text and "I can't log in" in text


@pytest.mark.parametrize('body', [{}, {'email': 'nope', 'message': 'Hi'}, {'email': 'visitor@example.com', 'message': ' '}])
def test_contact_form_needs_an_address_and_a_message(client, body):
    with patch('routes.support.send_email_with_reason') as send:
        assert client.post('/api/contact', json=body).status_code == 400
    send.assert_not_called()
