from datetime import date
from unittest.mock import patch

import pytest

from app_extensions import limiter

TODAY = date.today().isoformat()


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


def _login(client, username):
    client.post('/api/register', json={
        'username': username, 'email': f'{username}@example.com', 'password': 'Passw0rd1', 'full_name': username.title()
    })
    response = client.post('/api/login', json={'username': username, 'password': 'Passw0rd1'})
    return {'Authorization': f"Bearer {response.get_json()['access_token']}"}


def _expense(client, headers, **fields):
    return client.post('/api/expenses', headers=headers, json={
        'amount': 100, 'category': 'Food', 'note': 'lunch', 'date': TODAY, **fields
    })


@pytest.fixture
def workspace(client):
    """A workspace owned by anna, joined by benn. cath is invited but has not accepted, dann is a stranger."""
    users = {name: _login(client, name) for name in ('anna', 'benn', 'cath', 'dann')}
    workspace_id = client.post('/api/workspaces', headers=users['anna'], json={'name': 'Trip'}).get_json()['workspace_id']
    for name in ('benn', 'cath'):
        client.post(f'/api/workspaces/{workspace_id}/invite', headers=users['anna'], json={'identifier': name})
    client.post(f'/api/workspaces/{workspace_id}/accept', headers=users['benn'])
    return workspace_id, users


def _shared(client, workspace_id, headers):
    return client.get(f'/api/workspaces/{workspace_id}/expenses', headers=headers)


def test_members_see_only_the_expenses_shared_with_the_workspace(client, workspace):
    workspace_id, users = workspace
    _expense(client, users['anna'], note='hotel', amount=300, workspace_id=workspace_id)
    _expense(client, users['anna'], note='private gift')
    _expense(client, users['benn'], note='taxi', amount=50, workspace_id=str(workspace_id))

    data = _shared(client, workspace_id, users['benn']).get_json()
    assert sorted((e['note'], e['added_by'], e['is_mine'], e['date']) for e in data['expenses']) == [
        ('hotel', 'Anna', False, TODAY), ('taxi', 'Benn', True, TODAY)]
    assert data['total'] == 350
    assert [(m['name'], m['total']) for m in data['members']] == [('Anna', 300), ('Benn', 50)]


@pytest.mark.parametrize('name', ['cath', 'dann'])
def test_people_outside_the_workspace_cannot_read_or_add(client, workspace, name):
    workspace_id, users = workspace
    _expense(client, users['anna'], workspace_id=workspace_id)
    assert _shared(client, workspace_id, users[name]).status_code == 404
    assert _expense(client, users[name], workspace_id=workspace_id).status_code == 400

    own_id = _expense(client, users[name]).get_json()['id']
    response = client.put(f'/api/expenses/{own_id}', headers=users[name],
                          json={'amount': 1, 'category': 'Food', 'workspace_id': workspace_id})
    assert response.status_code == 400
    assert len(_shared(client, workspace_id, users['anna']).get_json()['expenses']) == 1


def test_members_cannot_change_each_others_expenses(client, workspace):
    workspace_id, users = workspace
    expense_id = _expense(client, users['anna'], workspace_id=workspace_id).get_json()['id']
    assert client.get(f'/api/expenses/{expense_id}', headers=users['benn']).status_code == 404
    assert client.put(f'/api/expenses/{expense_id}', headers=users['benn'],
                      json={'amount': 1, 'category': 'Food'}).status_code == 404
    client.delete(f'/api/expenses/{expense_id}', headers=users['benn'])
    assert _shared(client, workspace_id, users['anna']).get_json()['total'] == 100


def test_sharing_can_be_stopped_and_survives_other_edits(client, workspace):
    workspace_id, users = workspace
    expense_id = _expense(client, users['anna'], workspace_id=workspace_id).get_json()['id']
    url = f'/api/expenses/{expense_id}'

    client.put(url, headers=users['anna'], json={'amount': 120, 'category': 'Food'})
    assert _shared(client, workspace_id, users['benn']).get_json()['total'] == 120
    client.put(url, headers=users['anna'], json={'amount': 120, 'category': 'Food', 'workspace_id': ''})
    assert _shared(client, workspace_id, users['benn']).get_json()['expenses'] == []


def test_search_opens_the_expense_that_was_found(client, auth_headers):
    expense_id = _expense(client, auth_headers, note='dentist').get_json()['id']
    result = client.get('/api/search?q=dentist', headers=auth_headers).get_json()['results'][0]
    assert result['url'] == f'/edit_expense/{expense_id}'
    assert result['date'] == TODAY


@pytest.mark.parametrize('file_format', ['pdf', 'csv'])
def test_export_works_without_expenses(client, auth_headers, file_format):
    response = client.get(f'/api/export/{file_format}?filter=all', headers=auth_headers)
    assert response.status_code == 200
    assert response.data


def test_support_message_is_emailed_to_the_site(client, auth_headers, monkeypatch):
    monkeypatch.setenv('SUPPORT_EMAIL', 'help@example.com')
    with patch('routes.support.send_email_with_reason', return_value=(True, '')) as send:
        response = client.post('/api/support', headers=auth_headers, json={'message': '<b>Hi</b>'})
    assert response.status_code == 200
    recipient, _, text, html = send.call_args.args
    assert recipient == 'help@example.com'
    assert '<b>Hi</b>' in text and '&lt;b&gt;Hi&lt;/b&gt;' in html


def test_support_reports_failure(client, auth_headers, monkeypatch):
    for name in ('SUPPORT_EMAIL', 'EMAIL_FROM', 'EMAIL_USER'):
        monkeypatch.delenv(name, raising=False)
    assert client.post('/api/support', headers=auth_headers, json={'message': 'Hi'}).status_code == 503
    assert client.post('/api/support', headers=auth_headers, json={'message': ' '}).status_code == 400
    assert client.post('/api/support', json={'message': 'Hi'}).status_code == 401
