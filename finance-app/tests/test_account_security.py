import re
from datetime import date, timedelta
from pathlib import Path
from unittest.mock import patch

import pytest

import app_api
from app_extensions import get_visitor_ip, limiter
from utils import execute_query, generate_reset_token

TODAY = date.today().isoformat()
PASSWORD = 'Passw0rd1'


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


def _register(client, username):
    client.post('/api/register', json={
        'username': username, 'email': f'{username}@example.com', 'password': PASSWORD, 'full_name': username.title()
    })


def _login(client, username, password=PASSWORD):
    return client.post('/api/login', json={'username': username, 'password': password}).get_json()


def _bearer(tokens):
    return {'Authorization': f"Bearer {tokens['access_token']}"}


def _is_logged_in(client, tokens):
    return client.get('/api/expenses', headers=_bearer(tokens)).status_code == 200


def _can_refresh(client, tokens):
    return client.post('/api/auth/refresh', json={'refresh_token': tokens['refresh_token']}).status_code == 200


def _user_id(username):
    return execute_query("SELECT id FROM users WHERE username = ?", (username,), fetch_one=True)['id']


@pytest.fixture
def user(client):
    _register(client, 'erin')
    return _login(client, 'erin')


@pytest.mark.parametrize('new_password', ['1', 'short1', 'onlyletters', '1234567890'])
def test_change_password_rejects_weak_passwords(client, user, new_password):
    response = client.put('/api/auth/change-password', headers=_bearer(user), json={
        'current_password': PASSWORD, 'new_password': new_password})
    assert response.status_code == 400
    assert _login(client, 'erin')['success']


def test_wrong_current_password_does_not_look_like_an_expired_login(client, user):
    response = client.put('/api/auth/change-password', headers=_bearer(user), json={
        'current_password': 'wrong', 'new_password': 'NewPassw0rd'})
    assert response.status_code == 400
    assert _is_logged_in(client, user)


def test_changing_the_password_ends_other_logins_but_not_this_one(client, user):
    other_device = _login(client, 'erin')
    new_tokens = client.put('/api/auth/change-password', headers=_bearer(user), json={
        'current_password': PASSWORD, 'new_password': 'NewPassw0rd1'}).get_json()

    assert _is_logged_in(client, new_tokens) and _can_refresh(client, new_tokens)
    for old in (user, other_device):
        assert not _is_logged_in(client, old)
        assert not _can_refresh(client, old)


def test_resetting_a_forgotten_password_ends_existing_logins(client, user):
    token = generate_reset_token(_user_id('erin'), 'erin@example.com')
    assert client.put(f'/api/resetpassword/{token}', json={'password': 'NewPassw0rd1'}).status_code == 200
    assert not _is_logged_in(client, user)
    assert _login(client, 'erin', 'NewPassw0rd1')['success']


def test_logout_ends_only_that_login(client, user):
    other_device = _login(client, 'erin')
    assert client.post('/api/logout', headers=_bearer(user)).status_code == 200
    assert not _is_logged_in(client, user) and not _can_refresh(client, user)
    assert _is_logged_in(client, other_device)


def test_refreshed_login_can_still_be_logged_out(client, user):
    refreshed = client.post('/api/auth/refresh', json={'refresh_token': user['refresh_token']}).get_json()
    client.post('/api/logout', headers=_bearer(user))
    assert not _is_logged_in(client, refreshed)


@pytest.mark.parametrize('amount', [-5, 0, 'abc', '', 'nan', 'inf', None, True, 1e15])
def test_unusable_expense_amounts_are_rejected(client, user, amount):
    expense = {'amount': 20, 'category': 'Food', 'note': 'x', 'date': TODAY}
    headers = _bearer(user)
    expense_id = client.post('/api/expenses', headers=headers, json=expense).get_json()['id']

    bad = {**expense, 'amount': amount}
    assert client.post('/api/expenses', headers=headers, json=bad).status_code == 400
    assert client.put(f'/api/expenses/{expense_id}', headers=headers, json=bad).status_code == 400
    assert client.post('/api/expenses/bulk', headers=headers, json={'expenses': [expense, bad]}).status_code == 400

    stored = client.get('/api/expenses', headers=headers).get_json()['expenses']
    assert [e['amount'] for e in stored] == [20]


@pytest.mark.parametrize('path, body', [
    ('/api/income', {'amount': -1, 'source': 'Salary', 'date': TODAY}),
    ('/api/budget', {'amount': 'abc'}),
    ('/api/category-budgets', {'category': 'Food', 'amount': -1}),
    ('/api/savings', {'amount': -1}),
    ('/api/budget-goals', {'name': 'Car', 'target_amount': -1}),
    ('/api/loans', {'type': 'Borrowed', 'entity_name': 'Bank', 'principal_amount': -1, 'interest_rate': 5,
                    'duration': 1, 'start_date': TODAY, 'status': 'Active'}),
    ('/api/emis', {'name': 'Phone', 'total_amount': 'abc', 'monthly_installment': 1, 'remaining_tenure': 1,
                   'start_date': TODAY}),
])
def test_other_money_forms_reject_unusable_amounts(client, user, path, body):
    response = client.post(path, headers=_bearer(user), json=body)
    assert response.status_code == 400
    assert response.get_json()['message']


def test_deleting_an_account_removes_all_of_its_data_and_nobody_elses(client, user):
    _register(client, 'finn')
    finn = _login(client, 'finn')
    erin_id, finn_id = _user_id('erin'), _user_id('finn')
    headers = _bearer(user)

    workspace_id = client.post('/api/workspaces', headers=headers, json={'name': 'Home'}).get_json()['workspace_id']
    client.post(f'/api/workspaces/{workspace_id}/invite', headers=headers, json={'identifier': 'finn'})
    client.post(f'/api/workspaces/{workspace_id}/accept', headers=_bearer(finn))
    expense = {'amount': 20, 'category': 'Food', 'note': 'x', 'date': TODAY, 'workspace_id': workspace_id}
    ids = {name: client.post('/api/expenses', headers=_bearer(t), json=expense).get_json()['id']
           for name, t in (('erin', user), ('finn', finn))}
    for expense_id, owed_by in ((ids['erin'], finn_id), (ids['finn'], erin_id)):
        execute_query("INSERT INTO expense_splits (expense_id, owed_by_user_id, amount) VALUES (?, ?, 10)",
                      (expense_id, owed_by), commit=True)
    account_id = client.post('/api/accounts', headers=headers, json={'name': 'HDFC'}).get_json()['account']['id']
    for path, body in (
        ('/api/income', {'amount': 9, 'source': 'Salary', 'date': TODAY, 'account_id': account_id}),
        ('/api/savings', {'amount': 9}),
        ('/api/category-budgets', {'category': 'Food', 'amount': 9}),
        ('/api/loans', {'type': 'Borrowed', 'entity_name': 'Bank', 'principal_amount': 9, 'interest_rate': 5,
                        'duration': 1, 'start_date': TODAY, 'status': 'Active'}),
        ('/api/investments', {'asset_name': 'A', 'asset_symbol': 'A', 'quantity': 1, 'purchase_price': 1, 'current_price': 1}),
    ):
        assert client.post(path, headers=headers, json=body).status_code < 300, path

    assert client.delete('/api/user/delete-account', headers=headers, json={'password': 'wrong'}).status_code == 400
    assert client.delete('/api/user/delete-account', headers=headers, json={'password': PASSWORD}).status_code == 200

    for table in ('expenses', 'savings', 'incomes', 'accounts', 'category_budgets', 'loans', 'investments',
                  'workspace_members', 'category_rules'):
        left = execute_query(f"SELECT COUNT(*) AS n FROM {table} WHERE user_id = ?", (erin_id,), fetch_one=True)
        assert left['n'] == 0, table
    assert execute_query("SELECT COUNT(*) AS n FROM workspaces", fetch_one=True)['n'] == 0
    assert execute_query("SELECT COUNT(*) AS n FROM expense_splits", fetch_one=True)['n'] == 0
    assert not _is_logged_in(client, user)

    kept = client.get('/api/expenses', headers=_bearer(finn)).get_json()['expenses']
    assert [e['id'] for e in kept] == [ids['finn']]


def test_rate_limits_count_each_visitor_separately_behind_the_render_proxy(monkeypatch):
    visitor = {'CF-Connecting-IP': '203.0.113.7'}
    with app_api.app.test_request_context(headers=visitor, environ_base={'REMOTE_ADDR': '10.0.0.1'}):
        monkeypatch.setenv('RENDER', 'true')
        assert get_visitor_ip() == '203.0.113.7'
        # Anywhere else a visitor could write this header themselves
        monkeypatch.delenv('RENDER')
        assert get_visitor_ip() == '10.0.0.1'


def test_predictions_use_recent_spending(client, user):
    for days_ago in (5, 40, 70, 300):
        client.post('/api/expenses', headers=_bearer(user), json={
            'amount': 100, 'category': 'Food', 'note': 'x',
            'date': (date.today() - timedelta(days=days_ago)).isoformat()})
    from services.ai import calculate_expense_predictions
    predictions = calculate_expense_predictions(_user_id('erin'))
    assert [p['category'] for p in predictions] == ['Food']


def test_every_app_page_is_known_to_the_server_and_other_addresses_are_404(client, tmp_path, monkeypatch):
    (tmp_path / 'index.html').write_text('<html></html>')
    monkeypatch.setattr(app_api.app, 'static_folder', str(tmp_path))
    app_source = (Path(app_api.__file__).parent / 'src' / 'App.jsx')
    if app_source.exists():
        for route in re.findall(r'<Route path="(/[^"]*)"', app_source.read_text()):
            assert client.get(re.sub(r':\w+', '1', route)).status_code == 200, route
    assert client.get('/dashboard').status_code == 200
    assert client.get('/no-such-page').status_code == 404


def test_failed_login_does_not_reveal_whether_the_account_exists(client):
    _register(client, 'erin')

    def attempt(name):
        response = client.post('/api/login', json={'username': name, 'password': 'Wrongpass1'})
        return response.status_code, response.get_json()

    assert attempt('erin') == attempt('erin@example.com') == attempt('nobody') == attempt('nobody@example.com')
    assert attempt('nobody') == (400, {'success': False, 'message': 'Wrong username or password'})


def test_a_password_is_checked_even_without_an_account(client):
    """Otherwise the faster answer would give away that there is no account"""
    with patch('routes.auth.bcrypt.check_password_hash', return_value=True) as check:
        response = client.post('/api/login', json={'username': 'nobody', 'password': PASSWORD})
    check.assert_called_once()
    assert response.status_code == 400


def test_wrong_reset_code_does_not_reveal_whether_the_account_exists(client):
    _register(client, 'erin')

    def attempt(name):
        with patch('routes.auth.send_code_email', return_value=True):
            client.post('/api/verify-identity', json={'identifier': name})
        response = client.post('/api/reset-password-code', json={
            'identifier': name, 'verification_code': '000000', 'new_password': 'Newpass22'
        })
        return response.status_code, response.get_json()

    assert attempt('erin') == attempt('nobody')


@pytest.mark.parametrize('sent', [(True, ''), (False, 'mail server down')])
def test_forgot_password_does_not_reveal_whether_the_account_exists(client, sent, monkeypatch):
    monkeypatch.setenv('RESEND_API_KEY', 'test-key')
    _register(client, 'erin')
    with patch('routes.auth.send_password_reset_email', return_value=sent) as send:
        answers = [client.post('/api/forgotpassword', json={'email': f'{name}@example.com'})
                   for name in ('erin', 'nobody')]
    send.assert_called_once()
    assert answers[0].status_code == answers[1].status_code == 200
    assert answers[0].get_json() == answers[1].get_json()


def test_resend_verification_does_not_reveal_whether_the_account_exists(client, monkeypatch):
    monkeypatch.setenv('RESEND_API_KEY', 'test-key')
    _register(client, 'erin')
    with patch('routes.auth.send_in_background') as send:
        answers = [client.post('/api/auth/resend-verification', json={'email': f'{name}@example.com'}).get_json()
                   for name in ('erin', 'nobody')]
        send.assert_called_once()
        execute_query("UPDATE users SET email_verified = 1 WHERE username = 'erin'", commit=True)
        answers.append(client.post('/api/auth/resend-verification', json={'email': 'erin@example.com'}).get_json())
        send.assert_called_once()
    assert answers[0] == answers[1] == answers[2]
