"""Logins and invites with other capital letters, alerts, predictions, splits, income, backup codes and the data download"""
import io
import zipfile
from datetime import date, timedelta
from unittest.mock import patch

import pyotp
import pytest
from dateutil.relativedelta import relativedelta

from app_extensions import cache, limiter
from test_security import PASSWORD, _enable_2fa, _share_workspace, _user
from utils import execute_query

TODAY = date.today()


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


def _login(client, name, password=PASSWORD):
    return client.post('/api/login', json={'username': name, 'password': password})


def _alerts(client, headers):
    cache.clear()
    return client.get('/api/alerts', headers=headers).get_json()['alerts']


def _titles(client, headers):
    return [a['title'] for a in _alerts(client, headers)]


def _balance(client, headers, account_id):
    accounts = client.get('/api/accounts', headers=headers).get_json()['accounts']
    return next(a['balance'] for a in accounts if a['id'] == account_id)


def _account(client, headers, name='Bank', balance=1000):
    return client.post('/api/accounts', headers=headers, json={'name': name, 'balance': balance}).get_json()['account']['id']


# --- Capital letters ---

def test_names_work_with_any_capital_letters(client):
    _user(client, 'Anu')
    for name in ('Anu', 'anu', 'ANU ', 'ANU@example.com'):
        assert _login(client, name).status_code == 200, name
    assert _login(client, 'anu', 'Wrong1234').status_code == 400
    again = client.post('/api/register', json={'username': 'aNU', 'email': 'other@example.com', 'password': PASSWORD})
    assert again.status_code == 409


def test_old_names_that_differ_only_in_capital_letters_are_not_mixed_up(client):
    first, _ = _user(client, 'anu')
    second, _ = _user(client, 'bob')
    execute_query("UPDATE users SET username = 'Anu' WHERE id = ?", (second,), commit=True)
    assert _login(client, 'anu').get_json()['user']['id'] == first
    assert _login(client, 'Anu').get_json()['user']['id'] == second
    assert _login(client, 'ANU').status_code == 400


def test_invited_people_are_found_and_told(client):
    _, owner = _user(client, 'Owner')
    _, ben = _user(client, 'Ben')
    workspace = client.post('/api/workspaces', headers=owner, json={'name': 'Home'}).get_json()['workspace_id']
    assert client.post(f'/api/workspaces/{workspace}/invite', headers=owner, json={'identifier': ' bEN '}).status_code == 200
    alert = next(a for a in _alerts(client, ben) if a['title'] == 'Workspace Invitation')
    assert '"Home"' in alert['message'] and alert['notify'] and alert['action_url'] == '/shared-workspaces'
    client.post(f'/api/workspaces/{workspace}/accept', headers=ben)
    assert 'Workspace Invitation' not in _titles(client, ben)


# --- Alerts ---

def test_overdue_bills_and_emis_stay_in_the_alerts_until_paid(client, auth_headers):
    late = (TODAY - timedelta(days=5)).isoformat()
    bill = client.post('/api/recurring-expenses', headers=auth_headers, json={
        'name': 'Rent', 'amount': 5000, 'category': 'Bills', 'frequency': 'monthly', 'start_date': TODAY.isoformat()}).get_json()['id']
    client.put(f'/api/recurring-expenses/{bill}', headers=auth_headers, json={'next_due_date': late})
    client.post('/api/emis', headers=auth_headers, json={
        'name': 'Phone', 'monthly_installment': 900, 'total_amount': 9000, 'remaining_tenure': 5, 'start_date': late})
    alerts = {a['title']: a for a in _alerts(client, auth_headers)}
    assert alerts['Bill Overdue']['message'].endswith('was due 5 days ago')
    assert alerts['Bill Overdue']['priority'] == 'high' and alerts['Bill Overdue']['notify']
    assert 'EMI Overdue' in alerts
    client.post(f'/api/recurring-expenses/{bill}/process', headers=auth_headers, json={})
    assert 'Bill Overdue' not in _titles(client, auth_headers)


def test_closing_one_alert_does_not_hide_the_others(client, auth_headers):
    for name in ('Rent', 'Netflix'):
        client.post('/api/recurring-expenses', headers=auth_headers, json={
            'name': name, 'amount': 500, 'category': 'Bills', 'frequency': 'monthly', 'start_date': TODAY.isoformat()})
    ids = [a['id'] for a in _alerts(client, auth_headers) if a['title'] == 'Bill Due Soon']
    assert len(set(ids)) == 2


def test_a_spent_budget_is_worth_a_notification(client, auth_headers):
    client.post('/api/budget', headers=auth_headers, json={'amount': 1000})
    client.post('/api/expenses', headers=auth_headers, json={'amount': 950, 'category': 'Food', 'date': TODAY.isoformat()})
    alert = next(a for a in _alerts(client, auth_headers) if a['title'] == 'Budget Alert!')
    assert alert['notify'] and TODAY.strftime('%Y-%m') in alert['id']


# --- Predictions and categories ---

def _predicted(client, headers):
    cache.clear()
    return {p['category']: p['predicted_amount'] for p in client.get('/api/predictions', headers=headers).get_json()['predictions']}


@pytest.mark.parametrize('today', [date(2026, 3, 1), date(2026, 3, 15), date(2026, 3, 31)])
def test_next_month_looks_like_the_months_before_on_any_day(client, auth_headers, today):
    from datetime import datetime
    day = today - relativedelta(months=4)
    while day <= today:
        spending = [('Food', 100)] + ([('Bills', 7000)] if day.day == 1 else [])
        if day == today - timedelta(days=20):
            spending.append(('Shopping', 60000))  # Once, so not expected again
        for category, amount in spending:
            execute_query("INSERT INTO expenses (user_id, amount, category, date) VALUES ((SELECT id FROM users WHERE username = 'testuser'), ?, ?, ?)",
                          (amount, category, day.isoformat()), commit=True)
        day += timedelta(days=1)
    with patch('services.ai.user_now', return_value=datetime(today.year, today.month, today.day, 9)):
        predicted = _predicted(client, auth_headers)
    assert predicted['Bills'] == 7000
    assert 2800 <= predicted['Food'] <= 3100
    assert 'Shopping' not in predicted


def test_a_few_days_of_expenses_are_not_a_prediction(client, auth_headers):
    for days in (0, 4, 9):
        client.post('/api/expenses', headers=auth_headers, json={
            'amount': 500, 'category': 'Food', 'date': (TODAY - timedelta(days=days)).isoformat()})
    assert _predicted(client, auth_headers) == {}


def test_suggested_categories_are_in_the_users_list(client, auth_headers):
    def suggest(text):
        answer = client.post('/api/smart/suggest-category', headers=auth_headers, json={'description': text}).get_json()
        return answer['category'] if answer['confidence'] > 50 else None
    assert suggest('Apollo pharmacy') == 'Health'
    assert suggest('House rent') == 'Bills'
    assert suggest('Gift for parents') is None  # "rent" is only a part of the word
    client.post('/api/user/categories', headers=auth_headers, json={'name': 'Rent', 'type': 'expense'})
    assert suggest('House rent') == 'Rent'
    # An earlier choice that isn't in the list any more
    for _ in range(3):
        client.post('/api/expenses', headers=auth_headers, json={'amount': 5, 'category': 'Healthcare', 'note': 'dentist visit', 'date': TODAY.isoformat()})
    assert suggest('dentist visit') == 'Health'


# --- Savings and income ---

def test_savings_survive_their_account(client, auth_headers):
    account = _account(client, auth_headers)
    client.post('/api/savings', headers=auth_headers, json={'amount': 300, 'account_id': account})
    client.delete(f'/api/accounts/{account}', headers=auth_headers)
    cache.clear()
    saved = client.get('/api/savings', headers=auth_headers).get_json()['savings'][0]
    assert saved['account_id'] is None
    assert client.put(f"/api/savings/{saved['id']}", headers=auth_headers, json={'amount': 400, 'account_id': ''}).status_code == 200


def test_editing_income_moves_the_balances(client, auth_headers):
    bank, cash = _account(client, auth_headers), _account(client, auth_headers, 'Cash', 0)
    income = client.post('/api/income', headers=auth_headers, json={
        'amount': 500, 'source': 'Salry', 'date': '2026-01-01', 'account_id': bank}).get_json()['income']['id']
    new = {'amount': 700, 'source': 'Salary', 'date': '2026-01-02', 'note': 'Jan', 'account_id': cash}
    assert client.put(f'/api/income/{income}', headers=auth_headers, json=new).status_code == 200
    assert (_balance(client, auth_headers, bank), _balance(client, auth_headers, cash)) == (1000, 700)
    saved = client.get('/api/income', headers=auth_headers).get_json()['incomes'][0]
    assert (saved['source'], saved['amount'], saved['note'], str(saved['date'])[:10]) == ('Salary', 700, 'Jan', '2026-01-02')

    assert client.put(f'/api/income/{income}', headers=auth_headers, json={**new, 'amount': -5}).status_code == 400
    _, stranger = _user(client, 'stranger')
    assert client.put(f'/api/income/{income}', headers=stranger, json={**new, 'account_id': ''}).status_code == 404
    assert _balance(client, auth_headers, cash) == 700


# --- Splits ---

def test_only_the_person_who_is_owed_settles_a_split(client):
    _, anna = _user(client, 'anna')
    ben_id, ben = _user(client, 'ben')
    _, eve = _user(client, 'eve')
    _share_workspace(client, anna, ben, 'ben')
    expense = client.post('/api/expenses', headers=anna, json={'amount': 100, 'category': 'Food', 'date': TODAY.isoformat()}).get_json()['id']
    client.post('/api/splits', headers=anna, json={'expense_id': expense, 'owed_by_user_id': ben_id, 'amount': 40})

    def owed():
        return client.get('/api/splits/owed', headers=anna).get_json()['splits']
    split = owed()[0]['id']
    assert 'New Bill Split' in _titles(client, ben)
    assert client.post(f'/api/splits/{split}/settle', headers=eve).status_code == 403

    assert client.post(f'/api/splits/{split}/settle', headers=ben).get_json()['settled'] is False
    assert owed()[0]['is_paid'] is True
    assert 'New Bill Split' not in _titles(client, ben)
    assert 'Split Marked as Paid' in _titles(client, anna)

    assert client.post(f'/api/splits/{split}/not-received', headers=ben).status_code == 404
    client.post(f'/api/splits/{split}/not-received', headers=anna)
    assert owed()[0]['is_paid'] is False
    assert 'New Bill Split' in _titles(client, ben)

    assert client.post(f'/api/splits/{split}/settle', headers=anna).get_json()['settled'] is True
    assert owed() == []
    assert not {'New Bill Split', 'Split Marked as Paid'} & set(_titles(client, ben) + _titles(client, anna))


# --- Backup codes ---

def test_backup_codes_replace_the_phone_once_each(client):
    _, headers = _user(client, 'alice')
    secret = client.post('/api/auth/setup-2fa', headers=headers).get_json()['secret']
    codes = client.post('/api/auth/enable-2fa', headers=headers, json={'code': pyotp.TOTP(secret).now()}).get_json()['backup_codes']
    assert len(set(codes)) == 10
    stored = execute_query("SELECT backup_codes FROM users WHERE username = 'alice'", fetch_one=True)['backup_codes']
    assert not any(code in stored for code in codes)

    def login(code):
        challenge = _login(client, 'alice').get_json()['temp_token']
        return client.post('/api/auth/verify-2fa', json={'temp_token': challenge, 'code': code}).status_code

    def left():
        return client.get('/api/profile', headers=headers).get_json()['backup_codes_left']
    assert login(codes[0].upper().replace('-', ' ')) == 200
    assert login(codes[0]) == 401
    assert [login(c) for c in ('-', 'aaaaa-aaaaa')] == [401, 401]
    assert left() == 9

    renew = lambda password: client.post('/api/auth/backup-codes', headers=headers, json={'password': password})
    assert renew('nope').status_code == 400
    fresh = renew(PASSWORD).get_json()['backup_codes']
    assert (login(codes[1]), login(fresh[0])) == (401, 200)

    client.post('/api/auth/disable-2fa', headers=headers, json={'password': PASSWORD})
    assert left() == 0
    assert renew(PASSWORD).status_code == 400


def test_a_backup_code_belongs_to_one_account(client):
    _, alice = _user(client, 'alice')
    _, bob = _user(client, 'bob')
    _enable_2fa(client, alice)
    _enable_2fa(client, bob)
    codes = client.post('/api/auth/backup-codes', headers=bob, json={'password': PASSWORD}).get_json()['backup_codes']
    challenge = _login(client, 'alice').get_json()['temp_token']
    assert client.post('/api/auth/verify-2fa', json={'temp_token': challenge, 'code': codes[0]}).status_code == 401


# --- Data download ---

def test_the_download_has_everything_but_no_secrets(client):
    _, anna = _user(client, 'anna')
    ben_id, ben = _user(client, 'ben')
    _share_workspace(client, anna, ben, 'ben')
    _enable_2fa(client, anna)
    client.post('/api/investments', headers=anna, json={
        'asset_name': 'Infosys', 'asset_symbol': 'INFY', 'quantity': 2, 'purchase_price': 10})
    expense = client.post('/api/expenses', headers=anna, json={'amount': 100, 'category': 'Food', 'date': TODAY.isoformat()}).get_json()['id']
    client.post('/api/splits', headers=anna, json={'expense_id': expense, 'owed_by_user_id': ben_id, 'amount': 40})

    data = client.get('/api/user/export/json', headers=anna).get_json()
    assert 'Infosys' in str(data['investments'])
    assert data['profile'][0]['email'] == 'anna@example.com'
    assert data['bill_splits'][0]['owed_by'] == 'ben'
    text = str(data).lower()
    assert not any(word in text for word in ('totp', 'password', 'backup_codes', 'gemini', 'ben@example.com'))

    names = zipfile.ZipFile(io.BytesIO(client.get('/api/user/export/csv', headers=anna).data)).namelist()
    assert {'investments.csv', 'profile.csv', 'bill_splits.csv'} <= set(names)
