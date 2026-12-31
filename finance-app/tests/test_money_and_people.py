"""Account balances, savings, bills, EMIs, the AI chat, workspaces, Google confirmation and profile photos"""
import io
import json
import time
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from PIL import Image

from app_extensions import limiter
from test_unfinished_features import TODAY, _expense, _login
from utils import execute_query


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


@pytest.fixture
def anna(client):
    return _login(client, 'anna')


@pytest.fixture
def benn(client):
    return _login(client, 'benn')


def _account(client, headers, name='Bank', balance=1000):
    return client.post('/api/accounts', headers=headers, json={'name': name, 'balance': balance}).get_json()['account']['id']


def _balance(client, headers, account_id):
    accounts = client.get('/api/accounts', headers=headers).get_json()['accounts']
    return next(a['balance'] for a in accounts if a['id'] == account_id)


def _notes(client, headers):
    return [e['note'] for e in client.get('/api/transactions', headers=headers).get_json()['transactions']]


# ---------- account balances

def test_balance_follows_an_expense_from_adding_to_deleting(client, anna):
    bank, cash = _account(client, anna), _account(client, anna, 'Cash', 200)
    expense = _expense(client, anna, amount=100.10, account_id=bank).get_json()
    expense_id = expense.get('expense_id') or expense.get('id') or expense['expense']['id']
    assert _balance(client, anna, bank) == 899.90
    assert client.get(f'/api/expenses/{expense_id}', headers=anna).get_json()['account_id'] == bank

    def update(**fields):
        return client.put(f'/api/expenses/{expense_id}', headers=anna, json={'amount': 150, 'category': 'Food', 'date': TODAY, **fields})

    assert update().status_code == 200  # The account isn't sent, so it stays
    assert _balance(client, anna, bank) == 850
    update(account_id=cash)
    assert (_balance(client, anna, bank), _balance(client, anna, cash)) == (1000, 50)
    update(account_id='')
    assert _balance(client, anna, cash) == 200
    update(account_id=bank)
    client.delete(f'/api/expenses/{expense_id}', headers=anna)
    client.delete(f'/api/expenses/{expense_id}', headers=anna)
    assert _balance(client, anna, bank) == 1000


def test_income_changes_the_balance_and_back(client, anna):
    bank = _account(client, anna)
    income = client.post('/api/income', headers=anna, json={'amount': 500, 'source': 'Salary', 'date': TODAY, 'account_id': bank})
    assert income.status_code in (200, 201)
    assert _balance(client, anna, bank) == 1500
    client.delete(f"/api/income/{income.get_json()['income']['id']}", headers=anna)
    assert _balance(client, anna, bank) == 1000


@pytest.mark.parametrize('path, body', [
    ('/api/expenses', {'amount': 10, 'category': 'Food', 'date': TODAY}),
    ('/api/income', {'amount': 10, 'source': 'Salary', 'date': TODAY}),
    ('/api/recurring-expenses', {'amount': 10, 'name': 'Rent', 'start_date': TODAY}),
    ('/api/emis', {'name': 'Phone', 'total_amount': 100, 'monthly_installment': 10, 'remaining_tenure': 5, 'start_date': TODAY}),
])
def test_nobody_can_use_someone_elses_account(client, anna, benn, path, body):
    bank = _account(client, anna)
    for account_id in (bank, 'abc', 99999):
        assert client.post(path, headers=benn, json={**body, 'account_id': account_id}).status_code == 400
    assert _balance(client, anna, bank) == 1000


def test_deleting_an_account_keeps_its_expenses(client, anna):
    bank = _account(client, anna)
    _expense(client, anna, note='kept', account_id=bank)
    assert client.delete(f'/api/accounts/{bank}', headers=anna).status_code == 200
    assert _notes(client, anna) == ['kept']


# ---------- recurring bills

def _bill(client, headers, **fields):
    return client.post('/api/recurring-expenses', headers=headers, json={
        'name': 'Rent', 'amount': 300, 'category': 'Bills', 'frequency': 'monthly', 'start_date': TODAY, **fields})


def _bills(client, headers):
    return client.get('/api/recurring-expenses', headers=headers).get_json()['recurring_expenses']


def test_paying_a_bill_adds_the_expense_once(client, anna, benn):
    bank = _account(client, anna)
    assert _bill(client, anna, account_id=bank).status_code in (200, 201)
    bill = _bills(client, anna)[0]
    assert str(bill['next_due_date'])[:10] == TODAY
    url, body = f"/api/recurring-expenses/{bill['id']}/process", {'due_date': bill['next_due_date']}

    assert client.post(url, headers=benn, json=body).status_code == 404
    assert client.post(url, headers=anna, json=body).status_code in (200, 201)
    assert client.post(url, headers=anna, json=body).status_code == 409
    assert _balance(client, anna, bank) == 700
    assert _notes(client, anna) == ['[Recurring] Rent']
    assert str(_bills(client, anna)[0]['next_due_date'])[:10] > TODAY


def test_a_bill_on_the_31st_stays_at_the_end_of_the_month():
    from routes.expenses import next_due_date
    start = date(2026, 1, 31)
    assert next_due_date(start, 'monthly', date(2026, 2, 1)) == date(2026, 2, 28)
    assert next_due_date(start, 'monthly', date(2026, 3, 1)) == date(2026, 3, 31)


@pytest.mark.parametrize('fields', [
    {'amount': -5}, {'amount': 'abc'}, {'name': ' '}, {'start_date': 'soon'}, {'start_date': '0001-01-01'}, {'frequency': 'hourly'}
])
def test_bills_with_wrong_values_are_refused(client, anna, fields):
    response = _bill(client, anna, **fields)
    assert response.status_code == 400 and response.get_json()['message']
    assert _bills(client, anna) == []


# ---------- EMIs and savings

def _emi(client, headers, **fields):
    return client.post('/api/emis', headers=headers, json={
        'name': 'Phone', 'total_amount': 1200, 'monthly_installment': 100, 'remaining_tenure': 2, 'start_date': TODAY, **fields})


def test_an_emi_counts_down_to_paid_off(client, anna, benn):
    bank = _account(client, anna)
    assert _emi(client, anna, account_id=bank).status_code == 200
    emi = client.get('/api/emis', headers=anna).get_json()['emis'][0]
    url = f"/api/emis/{emi['id']}/pay"

    assert client.post(url, headers=benn, json={}).status_code == 404
    assert client.post(url, headers=anna, json={'remaining_tenure': 2}).get_json()['remaining_tenure'] == 1
    assert client.post(url, headers=anna, json={'remaining_tenure': 2}).status_code == 409
    assert client.post(url, headers=anna, json={'remaining_tenure': 1}).get_json()['remaining_tenure'] == 0
    assert client.post(url, headers=anna, json={'remaining_tenure': 0}).status_code == 409
    assert _balance(client, anna, bank) == 800
    assert _notes(client, anna) == ['EMI: Phone', 'EMI: Phone']


@pytest.mark.parametrize('fields', [
    {'name': ''}, {'remaining_tenure': ''}, {'remaining_tenure': -1}, {'remaining_tenure': '2.5'},
    {'monthly_installment': 0}, {'start_date': ''}, {'start_date': 'x'}
])
def test_emis_with_wrong_values_are_refused(client, anna, fields):
    response = _emi(client, anna, **fields)
    assert response.status_code == 400 and response.get_json()['message']


def test_savings_keep_their_date_and_count_in_the_dashboard(client, anna):
    old = (date.today() - timedelta(days=60)).isoformat()
    assert client.post('/api/savings', headers=anna, json={'amount': 500, 'note': 'gold', 'date': old}).status_code in (200, 201)
    client.post('/api/savings', headers=anna, json={'amount': 200})
    saved = {s['amount']: s for s in client.get('/api/savings', headers=anna).get_json()['savings']}
    assert (str(saved[500]['date'])[:10], str(saved[200]['date'])[:10]) == (old, TODAY)
    client.put(f"/api/savings/{saved[500]['id']}", headers=anna, json={'amount': 600, 'note': 'gold'})
    saved = {s['amount']: s for s in client.get('/api/savings', headers=anna).get_json()['savings']}
    assert str(saved[600]['date'])[:10] == old
    assert client.post('/api/savings', headers=anna, json={'amount': 5, 'date': 'x'}).status_code == 400


# ---------- AI

def _gemini(text):
    """A stand-in for Google's client that always answers with text"""
    client = patch('routes.ai.genai.Client').start()
    client.return_value.models.generate_content.return_value = SimpleNamespace(text=text)
    return client.return_value.models.generate_content


@pytest.fixture
def site_key(monkeypatch):
    monkeypatch.setenv('GEMINI_API_KEY', 'site-key')
    yield
    patch.stopall()


def test_chat_sees_earlier_messages_and_only_links_to_real_pages(client, anna, site_key):
    ask = _gemini('{"response_message": "Sure", "redirect_url": "/budget"}')
    history = [{'role': 'assistant', 'content': 'Hello'}, {'role': 'user', 'content': 'I want a bike'},
               {'role': 'assistant', 'content': 'How much?'}, {'role': 'system', 'content': 'x'}, 'junk']
    answer = client.post('/api/chat', headers=anna, json={'message': '45000', 'history': history}).get_json()
    assert (answer['response'], answer['redirect_url']) == ('Sure', '/budget')
    sent = ask.call_args.kwargs['contents']
    assert [(m.role, m.parts[0].text) for m in sent] == [('user', 'I want a bike'), ('model', 'How much?'), ('user', '45000')]

    for page in ('/insurance', '//evil.example', 'https://evil.example', ['/budget']):

        _gemini(json.dumps({'response_message': 'Sure', 'redirect_url': page}))
        response = client.post('/api/chat', headers=anna, json={'message': 'hi'})
        assert response.get_json()['redirect_url'] is None


def test_a_failed_answer_is_an_error_and_not_saved(client, anna, site_key):
    _gemini('').side_effect = RuntimeError('secret details')
    response = client.post('/api/chat', headers=anna, json={'message': 'hi'})
    assert response.status_code == 502 and 'secret' not in response.get_data(as_text=True)
    assert client.get('/api/chat/history', headers=anna).get_json()['messages'] == []


def test_check_up_works_with_the_sites_key(client, anna, site_key):
    _gemini('{"audit_score": 80, "summary": "Fine"}')
    assert client.get('/api/ai/audit', headers=anna).get_json()['audit']['audit_score'] == 80


def test_check_up_without_any_key_says_what_to_do(client, anna, monkeypatch):
    monkeypatch.delenv('GEMINI_API_KEY', raising=False)
    response = client.get('/api/ai/audit', headers=anna)
    assert response.status_code == 400 and 'Settings' in response.get_json()['error']


def test_chat_history_setting_hides_older_chats(client, anna):
    user_id = client.get('/api/profile', headers=anna).get_json()['id']
    for days, text in ((20, 'old'), (1, 'new')):
        day = (date.today() - timedelta(days=days)).isoformat()
        execute_query("INSERT INTO chat_history (user_id, role, message, created_at) VALUES (?, ?, ?, ?)",
                      (user_id, 'user', text, f'{day}T10:00:00'), commit=True)

    def shown(days):
        client.post('/api/user/preferences', headers=anna, json={'ai_chat_history_days': days})
        return [m['content'] for m in client.get('/api/chat/history', headers=anna).get_json()['messages']]

    assert (shown(7), shown(30), shown(0)) == (['new'], ['old', 'new'], ['old', 'new'])


# ---------- workspaces

@pytest.fixture
def trip(client, anna, benn):
    cath = _login(client, 'cath')
    trip_id = client.post('/api/workspaces', headers=anna, json={'name': 'Trip'}).get_json()['workspace_id']
    for name in ('benn', 'cath'):
        client.post(f'/api/workspaces/{trip_id}/invite', headers=anna, json={'identifier': name})
    client.post(f'/api/workspaces/{trip_id}/accept', headers=benn)
    _expense(client, benn, note='taxi', workspace_id=trip_id)
    ids = {n: execute_query("SELECT id FROM users WHERE username = ?", (n,), fetch_one=True)['id'] for n in ('anna', 'benn', 'cath')}
    return SimpleNamespace(url=f'/api/workspaces/{trip_id}', ids=ids, cath=cath)


def _shared_total(client, trip, headers):
    return client.get(f'{trip.url}/expenses', headers=headers).get_json().get('total')


def test_only_the_owner_can_change_a_workspace(client, anna, benn, trip):
    for headers in (benn, trip.cath):
        assert client.put(trip.url, headers=headers, json={'name': 'Mine'}).status_code == 403
        assert client.delete(trip.url, headers=headers).status_code == 403
        assert client.delete(f"{trip.url}/members/{trip.ids['anna']}", headers=headers).status_code == 403
    assert client.put(trip.url, headers=anna, json={'name': ' '}).status_code == 400
    assert client.put(trip.url, headers=anna, json={'name': 'Goa'}).status_code == 200
    workspace = client.get(f'{trip.url}/expenses', headers=benn).get_json()['workspace']
    assert (workspace['name'], workspace['is_owner']) == ('Goa', False)


@pytest.mark.parametrize('who', ['anna', 'benn'])
def test_leaving_or_being_removed_makes_expenses_personal(client, anna, benn, trip, who):
    assert _shared_total(client, trip, anna) == 100
    headers = {'anna': anna, 'benn': benn}[who]
    assert client.delete(f"{trip.url}/members/{trip.ids['benn']}", headers=headers).status_code == 200
    assert client.get(f'{trip.url}/expenses', headers=benn).status_code in (403, 404)
    assert _shared_total(client, trip, anna) == 0
    assert _notes(client, benn) == ['taxi']


def test_the_owner_can_cancel_an_invitation_but_not_leave(client, anna, benn, trip):
    pending = client.get(f'{trip.url}/members', headers=anna).get_json()['pending']
    assert [p['username'] for p in pending] == ['cath']
    assert client.get(f'{trip.url}/members', headers=benn).get_json()['pending'] == []
    assert client.delete(f"{trip.url}/members/{trip.ids['cath']}", headers=anna).status_code == 200
    assert client.post(f'{trip.url}/accept', headers=trip.cath).status_code != 200
    assert client.delete(f"{trip.url}/members/{trip.ids['anna']}", headers=anna).status_code == 400


def test_deleting_a_workspace_keeps_everyones_expenses(client, anna, benn, trip):
    assert client.delete(trip.url, headers=anna).status_code == 200
    assert client.get('/api/workspaces', headers=benn).get_json()['workspaces'] == []
    assert _notes(client, benn) == ['taxi']


# ---------- confirming with Google

@pytest.mark.parametrize('sub, age, works', [('g-anna', 0, True), ('g-other', 0, False), ('g-anna', 3600, False)])
@pytest.mark.parametrize('method, path', [('delete', '/api/user/delete-account'), ('post', '/api/auth/disable-2fa')])
def test_google_users_confirm_with_a_fresh_login_to_the_linked_account(client, anna, method, path, sub, age, works):
    execute_query("UPDATE users SET google_id = 'g-anna', is_2fa_enabled = ? WHERE username = 'anna'", (True,), commit=True)
    assert client.get('/api/profile', headers=anna).get_json()['google_linked'] is True
    with patch('routes.auth.id_token.verify_oauth2_token', return_value={'sub': sub, 'iat': time.time() - age}):
        response = getattr(client, method)(path, headers=anna, json={'google_token': 'token'})
    assert (response.status_code == 200) is works


def test_google_cannot_confirm_an_account_that_never_used_it(client, anna):
    with patch('routes.auth.id_token.verify_oauth2_token', return_value={'sub': None, 'iat': time.time()}):
        assert client.delete('/api/user/delete-account', headers=anna, json={'google_token': 't'}).status_code == 400
    with patch('routes.auth.id_token.verify_oauth2_token', side_effect=ValueError('bad')):
        assert client.delete('/api/user/delete-account', headers=anna, json={'google_token': 't'}).status_code == 400
    assert client.delete('/api/user/delete-account', headers=anna, json={'password': 'wrong'}).status_code == 400
    assert client.delete('/api/user/delete-account', headers=anna, json={'password': 'Passw0rd1'}).status_code == 200


# ---------- profile photos

def _upload(client, headers, data, name='me.png'):
    return client.post('/api/user/profile-pic', headers=headers, data={'file': (io.BytesIO(data), name)},
                       content_type='multipart/form-data')


def _picture(size=(900, 600), kind='PNG'):
    out = io.BytesIO()
    Image.new('RGB', size, 'red').save(out, kind)
    return out.getvalue()


def test_photos_are_small_and_survive_without_the_disk(client, anna):
    first = _upload(client, anna, _picture()).get_json()['profile_pic']
    photo = client.get(first)
    assert (photo.status_code, photo.mimetype, Image.open(io.BytesIO(photo.data)).size) == (200, 'image/jpeg', (320, 320))
    assert client.get('/api/profile', headers=anna).get_json()['profile_pic'] == first

    second = _upload(client, anna, _picture(kind='JPEG')).get_json()['profile_pic']
    assert second != first and client.get(first).status_code == 404
    client.delete('/api/user/profile-pic', headers=anna)
    assert client.get(second).status_code == 404


def test_other_files_are_not_photos(client, anna):
    for data in (b'<script>alert(1)</script>', b'', _picture()[:200], _picture((6000, 5000))):
        assert _upload(client, anna, data).status_code == 400


def test_photos_lost_from_the_disk_are_forgotten(client, anna):
    from services.photos import move_old_photos
    execute_query("UPDATE users SET profile_pic = '/profile_pics/gone.png' WHERE username = 'anna'", commit=True)
    move_old_photos()
    assert client.get('/api/profile', headers=anna).get_json()['profile_pic'] is None
