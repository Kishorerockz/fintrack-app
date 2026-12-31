from unittest.mock import patch

import pyotp
import pytest

from app_extensions import limiter
from utils import generate_reset_token

PASSWORD = "Password123!"


def _user(client, name):
    client.post('/api/register', json={
        "username": name, "email": f"{name}@example.com", "password": PASSWORD
    })
    data = client.post('/api/login', json={"username": name, "password": PASSWORD}).get_json()
    return data['user']['id'], {'Authorization': f"Bearer {data['access_token']}"}


def _share_workspace(client, owner, member, member_name):
    workspace_id = client.post('/api/workspaces', headers=owner, json={"name": "Home"}).get_json()['workspace_id']
    invite = client.post(f'/api/workspaces/{workspace_id}/invite', headers=owner, json={"identifier": member_name})
    assert invite.status_code == 200, invite.get_json()
    assert client.post(f'/api/workspaces/{workspace_id}/accept', headers=member).status_code == 200


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


def _enable_2fa(client, headers):
    secret = client.post('/api/auth/setup-2fa', headers=headers).get_json()['secret']
    response = client.post('/api/auth/enable-2fa', headers=headers, json={"code": pyotp.TOTP(secret).now()})
    assert response.status_code == 200
    return secret


def test_2fa_login_requires_code(client):
    _, headers = _user(client, 'alice')
    assert client.get('/api/profile', headers=headers).get_json()['is_2fa_enabled'] is False
    secret = _enable_2fa(client, headers)
    assert client.get('/api/profile', headers=headers).get_json()['is_2fa_enabled'] is True

    response = client.post('/api/login', json={"username": "alice", "password": PASSWORD})
    challenge = response.get_json()
    assert challenge['requires_2fa'] is True
    assert 'access_token' not in challenge

    code = pyotp.TOTP(secret).now()
    wrong = str((int(code) + 1) % 1000000).zfill(6)
    bad = client.post('/api/auth/verify-2fa', json={"temp_token": challenge['temp_token'], "code": wrong})
    assert bad.status_code == 401
    good = client.post('/api/auth/verify-2fa', json={"temp_token": challenge['temp_token'], "code": code})
    assert good.status_code == 200
    assert good.get_json()['access_token']


def test_google_login_requires_2fa_code(client):
    _, headers = _user(client, 'alice')
    _enable_2fa(client, headers)
    identity = {'email': 'alice@example.com', 'email_verified': True, 'sub': '123'}
    with patch('routes.auth.id_token.verify_oauth2_token', return_value=identity):
        data = client.post('/api/auth/google', json={"token": "x"}).get_json()
    assert data['requires_2fa'] is True
    assert 'access_token' not in data


def test_2fa_step_rejects_other_tokens(client):
    user_id, headers = _user(client, 'alice')
    secret = _enable_2fa(client, headers)
    response = client.post('/api/auth/verify-2fa', json={
        "temp_token": generate_reset_token(user_id, 'alice@example.com'),
        "code": pyotp.TOTP(secret).now()
    })
    assert response.status_code == 401


def test_active_2fa_secret_cannot_be_replaced(client):
    _, headers = _user(client, 'alice')
    _enable_2fa(client, headers)
    assert client.post('/api/auth/setup-2fa', headers=headers).status_code == 400
    assert client.post('/api/auth/disable-2fa', headers=headers, json={"password": "nope"}).status_code == 400
    assert client.post('/api/auth/disable-2fa', headers=headers, json={"password": PASSWORD}).status_code == 200


def test_cannot_split_someone_elses_expense(client):
    _, alice = _user(client, 'alice')
    bob_id, bob = _user(client, 'bob')
    expense_id = client.post('/api/expenses', headers=alice, json={
        "amount": 999, "category": "Health", "note": "private", "date": "2026-01-01"
    }).get_json()['id']
    split = {"expense_id": expense_id, "owed_by_user_id": bob_id, "amount": 1}

    assert client.post('/api/splits', headers=bob, json=split).status_code == 404
    assert client.get('/api/splits/owing', headers=bob).get_json()['splits'] == []

    # The owner can still split it with someone in their workspace
    _share_workspace(client, alice, bob, 'bob')
    assert client.post('/api/splits', headers=alice, json=split).status_code == 200
    assert len(client.get('/api/splits/owing', headers=bob).get_json()['splits']) == 1


def test_verify_identity_hides_account_details(client):
    _user(client, 'alice')
    with patch('routes.auth.send_code_email', return_value=True) as send:
        known = client.post('/api/verify-identity', json={"identifier": "alice"})
        unknown = client.post('/api/verify-identity', json={"identifier": "nobody"})
    assert send.call_count == 1
    assert known.status_code == unknown.status_code == 200
    assert known.get_json() == unknown.get_json()
    assert 'example.com' not in known.get_data(as_text=True)


def test_verify_identity_is_rate_limited_per_account(client):
    limiter.enabled = True
    limiter.reset()
    with patch('routes.auth.send_code_email', return_value=True):
        codes = [client.post('/api/verify-identity', json={"identifier": i}).status_code
                 for i in ("victim", "victim", "VICTIM", "victim", "someone_else")]
    limiter.reset()
    assert codes == [200, 200, 200, 429, 200]
