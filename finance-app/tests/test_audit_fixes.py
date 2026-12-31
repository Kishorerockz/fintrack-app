from unittest.mock import patch

import pytest

from app_extensions import limiter
from test_security import PASSWORD, _enable_2fa, _share_workspace, _user
from utils import generate_reset_token


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


def _google(client, email, verified=True):
    identity = {'email': email, 'email_verified': verified, 'sub': '123', 'name': 'Real Owner'}
    with patch('routes.auth.id_token.verify_oauth2_token', return_value=identity):
        return client.post('/api/auth/google', json={"token": "x"})


def _login(client, name, password=PASSWORD):
    return client.post('/api/login', json={"username": name, "password": password})


def _expense(client, headers, amount=100):
    return client.post('/api/expenses', headers=headers, json={
        "amount": amount, "category": "Food", "note": "lunch", "date": "2026-01-01"
    }).get_json()['id']


# --- Profile ---

def test_profile_saves_with_age_and_income_blank(client):
    _, alice = _user(client, 'alice')
    form = {"full_name": "Alice", "age": "", "occupation": "", "monthly_income": ""}
    assert client.put('/api/profile', headers=alice, json=form).status_code == 200
    saved = client.get('/api/profile', headers=alice).get_json()
    assert (saved['full_name'], saved['age'], saved['monthly_income']) == ('Alice', None, 0)

    form.update(age="30", monthly_income="45000.50")
    assert client.put('/api/profile', headers=alice, json=form).status_code == 200
    saved = client.get('/api/profile', headers=alice).get_json()
    assert (saved['age'], saved['monthly_income']) == (30, 45000.5)


@pytest.mark.parametrize('field,value,message', [
    ('age', 'abc', 'Age must be a whole number'),
    ('age', -5, 'Age must be between 1 and 120'),
    ('monthly_income', 'abc', 'Monthly income must be a number'),
    ('monthly_income', -1, 'Monthly income cannot be negative'),
])
def test_profile_explains_bad_values(client, field, value, message):
    _, alice = _user(client, 'alice')
    response = client.put('/api/profile', headers=alice, json={"full_name": "Alice", field: value})
    assert response.status_code == 400
    assert response.get_json()['message'] == message


# --- User list ---

def test_nobody_can_list_all_users(client):
    _, alice = _user(client, 'alice')
    _user(client, 'bob')
    response = client.get('/api/users', headers=alice)
    assert response.status_code == 404
    assert 'bob' not in response.get_data(as_text=True)


# --- Bill splits ---

def test_cannot_split_with_a_stranger(client):
    _, alice = _user(client, 'alice')
    bob_id, bob = _user(client, 'bob')
    split = {"expense_id": _expense(client, alice), "owed_by_user_id": bob_id, "amount": 10}
    assert client.post('/api/splits', headers=alice, json=split).status_code == 403

    # An invitation bob hasn't accepted doesn't count
    workspace_id = client.post('/api/workspaces', headers=alice, json={"name": "Home"}).get_json()['workspace_id']
    client.post(f'/api/workspaces/{workspace_id}/invite', headers=alice, json={"identifier": "bob"})
    assert client.post('/api/splits', headers=alice, json=split).status_code == 403
    assert client.get('/api/splits/owing', headers=bob).get_json()['splits'] == []
    assert 'Bill Split' not in client.get('/api/alerts', headers=bob).get_data(as_text=True)


def test_two_members_of_the_same_workspace_can_split(client):
    _, owner = _user(client, 'owner')
    _, alice = _user(client, 'alice')
    bob_id, bob = _user(client, 'bob')
    workspace_id = client.post('/api/workspaces', headers=owner, json={"name": "Home"}).get_json()['workspace_id']
    for name, headers in (('alice', alice), ('bob', bob)):
        client.post(f'/api/workspaces/{workspace_id}/invite', headers=owner, json={"identifier": name})
        client.post(f'/api/workspaces/{workspace_id}/accept', headers=headers)
    split = {"expense_id": _expense(client, alice), "owed_by_user_id": bob_id, "amount": 10}
    assert client.post('/api/splits', headers=alice, json=split).status_code == 200


def test_split_amount_must_fit_the_expense(client):
    alice_id, alice = _user(client, 'alice')
    bob_id, bob = _user(client, 'bob')
    _share_workspace(client, alice, bob, 'bob')
    expense_id = _expense(client, alice, 100)

    def split(amount, person=bob_id):
        return client.post('/api/splits', headers=alice, json={
            "expense_id": expense_id, "owed_by_user_id": person, "amount": amount
        }).status_code

    assert [split(a) for a in (-500, 0, 'abc', 'NaN', 100.5)] == [400] * 5
    assert split(10, alice_id) == 403
    assert split(60) == 200
    assert split(60) == 400  # only 40 is left
    assert split(40) == 200
    owing = client.get('/api/splits/owing', headers=bob).get_json()['splits']
    assert sorted(s['amount'] for s in owing) == [40, 60]


# --- Signing up with someone else's email ---

def test_google_login_shuts_out_whoever_set_an_unproven_password(client):
    _, intruder = _user(client, 'alice')
    data = _google(client, 'alice@example.com').get_json()
    assert data['success'] and data['password_removed'] is True

    owner = {'Authorization': f"Bearer {data['access_token']}"}
    assert client.get('/api/profile', headers=owner).status_code == 200
    assert _login(client, 'alice').status_code == 400
    assert client.get('/api/profile', headers=intruder).status_code == 401


def test_owner_can_set_a_new_password_and_keep_it(client):
    user_id, _ = _user(client, 'alice')
    _google(client, 'alice@example.com')
    token = generate_reset_token(user_id, 'alice@example.com')
    assert client.put(f'/api/resetpassword/{token}', json={"password": "NewPassword1!"}).status_code == 200
    assert _google(client, 'alice@example.com').get_json()['password_removed'] is False
    assert _login(client, 'alice', "NewPassword1!").status_code == 200


def test_password_set_through_an_emailed_link_is_kept(client):
    user_id, _ = _user(client, 'alice')
    token = generate_reset_token(user_id, 'alice@example.com')
    client.put(f'/api/resetpassword/{token}', json={"password": "NewPassword1!"})
    assert _google(client, 'alice@example.com').get_json()['password_removed'] is False
    assert _login(client, 'alice', "NewPassword1!").status_code == 200


def test_new_google_user_is_not_told_about_a_password(client):
    data = _google(client, 'new@example.com').get_json()
    assert data['success'] and data['password_removed'] is False


def test_google_email_must_be_verified(client):
    _user(client, 'alice')
    response = _google(client, 'alice@example.com', verified=False)
    assert response.status_code == 403
    assert 'access_token' not in response.get_json()
    assert _login(client, 'alice').status_code == 200


def test_google_login_still_asks_for_2fa_and_keeps_the_password(client):
    _, headers = _user(client, 'alice')
    _enable_2fa(client, headers)
    assert _google(client, 'alice@example.com').get_json()['requires_2fa'] is True
    assert _login(client, 'alice').get_json()['requires_2fa'] is True
