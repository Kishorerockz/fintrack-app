"""Who can get into an account, how a login ends, and what happens while the database is away."""
import os
import subprocess
import sys
from unittest.mock import patch

import pytest

import app_api
from app_extensions import limiter
from test_audit_fixes import _google, _login
from test_security import PASSWORD, _user
from utils import DatabaseUnavailable


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


def _sign_up(client, name, email):
    with patch('routes.auth.send_in_background') as send:
        client.post('/api/register', json={'username': name, 'email': email, 'password': PASSWORD})
    login = _login(client, name).get_json()
    return send.call_args.args[3], {'Authorization': f"Bearer {login['access_token']}"}


def _confirm(client, headers, token):
    return client.post('/api/auth/verify-email', headers=headers, json={'token': token}).status_code


def test_a_stranger_who_used_my_email_is_locked_out(client):
    token, stranger = _sign_up(client, 'stranger', 'owner@example.com')
    _, other = _sign_up(client, 'other', 'other@example.com')
    assert _confirm(client, {}, token) == 401
    assert _confirm(client, other, token) == 403
    assert _google(client, 'owner@example.com').get_json()['password_removed'] is True
    assert _login(client, 'stranger').status_code == 400
    assert client.get('/api/profile', headers=stranger).status_code == 401


def test_accounts_confirmed_by_the_link_alone_are_not_trusted(client):
    """For a few hours the link worked without logging in"""
    from utils import execute_query
    _sign_up(client, 'stranger', 'owner@example.com')
    execute_query("UPDATE users SET email_verified = 1 WHERE username = 'stranger'", commit=True)
    assert _google(client, 'owner@example.com').get_json()['password_removed'] is True


def test_the_owner_keeps_their_password_with_google(client):
    token, headers = _sign_up(client, 'owner', 'owner@example.com')
    assert _confirm(client, headers, token) == 200
    for _ in range(2):
        assert _google(client, 'owner@example.com').get_json()['password_removed'] is False
    assert _login(client, 'owner').status_code == 200


def test_logging_out_ends_a_login_whose_short_token_ran_out(client):
    _user(client, 'alice')
    renewal = _login(client, 'alice').get_json()['refresh_token']

    def renew():
        return client.post('/api/auth/refresh', json={'refresh_token': renewal})
    renewed = renew().get_json()['access_token']
    assert client.get('/api/profile', headers={'Authorization': f'Bearer {renewed}'}).status_code == 200
    client.post('/api/logout', headers={'Authorization': 'Bearer expired'}, json={'refresh_token': renewal})
    assert renew().status_code == 401


def test_without_a_database_the_site_says_so_and_recovers(client, monkeypatch):
    monkeypatch.setattr(app_api, '_database_ready', False)
    monkeypatch.setattr(app_api, '_next_database_try', 0)
    with patch('app_api.init_db', side_effect=DatabaseUnavailable('no route')) as prepare:
        for _ in range(3):
            response = client.post('/api/register', json={'username': 'alice', 'email': 'a@example.com', 'password': PASSWORD})
            assert response.status_code == 503
            assert 'Nothing is lost' in response.get_json()['message']
        assert prepare.call_count == 1  # Not on every request
        assert client.get('/api/health').status_code == 503
    monkeypatch.setattr(app_api, '_next_database_try', 0)
    assert client.get('/api/health').status_code == 200


def test_never_uses_another_database_when_its_own_is_away(tmp_path):
    """In its own process, because the choice is made when the app starts"""
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    code = "import app_api; print('STATUS', app_api.app.test_client().get('/api/health').status_code)"
    result = subprocess.run([sys.executable, '-c', code], cwd=tmp_path, capture_output=True, text=True, timeout=60, env={
        **os.environ, 'PYTHONPATH': root, 'SECRET_KEY': 'test', 'DATABASE_URL': 'postgresql://nobody@127.0.0.1:1/none'})
    assert 'STATUS 503' in result.stdout, result.stderr[-500:]
    assert not (tmp_path / 'finance.db').exists()
