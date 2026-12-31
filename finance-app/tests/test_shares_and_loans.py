"""Splits, loans, EMI dates, number formats, limits, exports and what a page may load"""
import base64
import csv
import hashlib
import io
import re
from datetime import date, datetime, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest

from app_extensions import limiter
from services.money import group_digits
from test_unfinished_features import TODAY, _login
from utils import execute_query

FOOD = {'category': 'Food', 'note': 'dinner', 'date': TODAY}


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


@pytest.fixture
def anna(client):
    return _login(client, 'anna')


def _balance(client, headers):
    return client.get('/api/accounts', headers=headers).get_json()['accounts'][0]['balance']


@pytest.fixture
def dinner(client, anna):
    """Anna paid 1000 from her bank and Benn owes her 800 of it"""
    benn = _login(client, 'benn')
    trip = client.post('/api/workspaces', headers=anna, json={'name': 'Trip'}).get_json()['workspace_id']
    client.post(f'/api/workspaces/{trip}/invite', headers=anna, json={'identifier': 'benn'})
    client.post(f'/api/workspaces/{trip}/accept', headers=benn)
    bank = client.post('/api/accounts', headers=anna, json={'name': 'Bank', 'balance': 5000}).get_json()['account']['id']
    expense = client.post('/api/expenses', headers=anna, json={**FOOD, 'amount': 1000, 'account_id': bank}).get_json()['id']
    benn_id = execute_query("SELECT id FROM users WHERE username = 'benn'", fetch_one=True)['id']
    assert client.post('/api/splits', headers=anna, json={'expense_id': expense, 'owed_by_user_id': benn_id, 'amount': 800}).status_code == 200
    split = client.get('/api/splits/owed', headers=anna).get_json()['splits'][0]['id']
    return SimpleNamespace(path=f'/api/expenses/{expense}', split=f'/api/splits/{split}/settle', bank=bank)


def _spent(client, headers):
    return client.get('/api/dashboard?filter=month', headers=headers).get_json()['spent']


def test_an_expense_cannot_be_less_than_what_others_owe_for_it(client, anna, dinner):
    assert client.put(dinner.path, headers=anna, json={**FOOD, 'amount': 100}).status_code == 400
    assert client.put(dinner.path, headers=anna, json={**FOOD, 'amount': 900}).status_code == 200


def test_money_that_came_back_is_no_longer_spending(client, anna, dinner):
    assert (_spent(client, anna), _balance(client, anna)) == (1000, 4000)
    for _ in range(2):  # A second tap changes nothing
        assert client.post(dinner.split, headers=anna).status_code == 200
        assert (_spent(client, anna), _balance(client, anna)) == (200, 4800)
    assert client.get(dinner.path, headers=anna).get_json()['paid_back'] == 800
    assert client.put(dinner.path, headers=anna, json={**FOOD, 'amount': 150}).status_code == 200
    client.delete(dinner.path, headers=anna)
    assert _balance(client, anna) == 5000


@pytest.mark.parametrize('phone_first', [True, False])
def test_the_banks_message_about_a_settled_split_counts_once(client, anna, dinner, phone_first):
    link = client.post('/api/phone/link', headers=anna).get_json()['link']
    client.put('/api/phone', headers=anna, json={'account_id': dinner.bank})
    steps = [lambda: client.post(link[link.index('/api/'):], data='Benn paid you ₹800'.encode(), content_type='text/plain'),
             lambda: client.post(dinner.split, headers=anna)]
    for step in steps if phone_first else reversed(steps):
        assert step().status_code == 200
    data = client.get('/api/dashboard?filter=month', headers=anna).get_json()
    assert (data['spent'], data['income'], _balance(client, anna)) == (200, 0, 4800)


def _loan(client, headers, **fields):
    loan = {'type': 'Borrowed', 'entity_name': 'Bank', 'principal_amount': 1000, 'interest_rate': 12, 'duration': 12, 'start_date': TODAY}
    assert client.post('/api/loans', headers=headers, json={**loan, **fields}).status_code == 200
    return _loans(client, headers)[0]


def _loans(client, headers):
    return client.get('/api/loans', headers=headers).get_json()['loans']


def test_part_of_a_loan_can_be_paid_back(client, anna):
    bank = client.post('/api/accounts', headers=anna, json={'name': 'Bank', 'balance': 2000}).get_json()['account']['id']
    loan = _loan(client, anna)
    assert (loan['total'], loan['left']) == (1120, 1120)
    path = f"/api/loans/{loan['id']}"

    assert client.post(f'{path}/payments', headers=anna, json={'amount': 120, 'account_id': bank}).get_json()['left'] == 1000
    assert _balance(client, anna) == 1880
    assert client.get('/api/dashboard?filter=month', headers=anna).get_json()['money_i_owe'] == 1000
    assert client.get('/api/net-worth/history', headers=anna).get_json()['current_liabilities'] == 1000
    assert client.post(f'{path}/payments', headers=anna, json={'amount': 1001}).status_code == 400
    client.post(f'{path}/payments', headers=anna, json={'amount': 1000})
    assert (_loans(client, anna)[0]['status'], _loans(client, anna)[0]['left']) == ('Paid', 0)
    client.put(path, headers=anna, json={'status': 'Active'})
    assert (_loans(client, anna)[0]['status'], _loans(client, anna)[0]['left']) == ('Active', 1120)
    assert client.post(f'{path}/payments', headers=_login(client, 'benn'), json={'amount': 1}).status_code == 404


def test_an_emi_on_the_31st_stays_at_the_end_of_the_month(client, anna):
    client.post('/api/emis', headers=anna, json={
        'name': 'Phone', 'total_amount': 1200, 'monthly_installment': 100, 'remaining_tenure': 12, 'start_date': '2027-01-31'})
    emi = lambda: client.get('/api/emis', headers=anna).get_json()['emis'][0]
    days = []
    for _ in range(3):
        client.post(f"/api/emis/{emi()['id']}/pay", headers=anna, json={})
        days.append(emi()['start_date'][:10])
        client.put(f"/api/emis/{emi()['id']}", headers=anna, json={**emi(), 'name': 'My phone'})  # The date stays the same
    assert days == ['2027-02-28', '2027-03-31', '2027-04-30']


def test_forecast_starts_with_the_real_balances(client, anna):
    client.post('/api/income', headers=anna, json={'amount': 90000, 'source': 'Salary', 'date': TODAY})
    client.post('/api/accounts', headers=anna, json={'name': 'Bank', 'balance': 700})
    assert client.get('/api/forecast/cashflow', headers=anna).get_json()['forecast'][0]['projected_balance'] == 700


def test_last_7_days_are_7_days(client, anna):
    for days_ago in (6, 7):
        day = (date.today() - timedelta(days=days_ago)).isoformat()
        client.post('/api/expenses', headers=anna, json={**FOOD, 'amount': 10 ** (days_ago - 5), 'date': day})
    assert client.get('/api/transactions?period=week', headers=anna).get_json()['total'] == 1
    assert client.get('/api/dashboard?filter=week', headers=anna).get_json()['spent'] == 10


def test_a_new_month_is_compared_with_the_same_days(client, anna):
    for day, amount in (('2026-08-03', 1), ('2026-07-05', 10), ('2026-07-06', 100)):
        execute_query("INSERT INTO expenses (user_id, amount, category, date) SELECT id, ?, 'Food', ? FROM users WHERE username = 'anna'",
                      (amount, day), commit=True)
        execute_query("INSERT INTO incomes (user_id, amount, source, date) SELECT id, ?, 'Salary', ? FROM users WHERE username = 'anna'",
                      (amount, day), commit=True)
    with patch('routes.dashboard.user_now', return_value=datetime(2026, 8, 5, 12)):
        data = client.get('/api/dashboard?filter=all', headers=anna).get_json()
    assert (data['month_spent'], data['last_month_spent'], data['last_month_income']) == (1, 10, 10)


def test_impossible_amounts_and_dates_are_refused(client, anna):
    for path in ('/api/expenses', '/api/income'):
        body = {**FOOD, 'source': 'Salary', 'amount': 100}
        assert client.post(path, headers=anna, json={**body, 'amount': 123_000_000_000}).status_code == 400
        response = client.post(path, headers=anna, json={**body, 'date': f'{date.today().year + 10}-01-01'})
        assert response.status_code == 400 and 'year away' in response.get_json()['message']


@pytest.mark.parametrize('amount, number_format, text', [
    (1234567.891, '12,34,567.00', '12,34,567.89'), (123456789, '12,34,567.00', '12,34,56,789.00'), (99999, '12,34,567.00', '99,999.00'),
    (999, '12,34,567.00', '999.00'), (0, '12,34,567.00', '0.00'), (1234567.5, '1,000.00', '1,234,567.50'),
    (1234567.5, '1.000,00', '1.234.567,50'), (1234567.5, '1 000.00', '1 234 567.50'), (1234567.5, '1000.00', '1234567.50'),
])
def test_number_formats(amount, number_format, text):
    assert group_digits(amount, number_format) == text


def test_export_has_what_the_page_shows(client, anna):
    client.post('/api/expenses', headers=anna, json={**FOOD, 'amount': 100})
    client.post('/api/expenses', headers=anna, json={**FOOD, 'amount': 50, 'note': 'taxi'})
    client.post('/api/income', headers=anna, json={'amount': 900, 'source': 'Salary', 'date': TODAY})

    def rows(query):
        text = client.get(f'/api/export/csv?{query}', headers=anna).data.decode('utf-8-sig')
        lines = list(csv.reader(io.StringIO(text)))
        return [(line[1], line[-1]) for line in lines if line and line[0] == TODAY]
    assert sorted(rows('filter=month&type=all')) == [('Expense', '100.0'), ('Expense', '50.0'), ('Income', '900.0')]
    assert rows('filter=month&type=expense&search=TAXI') == [('Expense', '50.0')]
    assert rows('filter=last_month&type=all') == []
    for kind in ('income', 'all'):
        assert client.get(f'/api/export/pdf?type={kind}&search=nothing', headers=anna).data.startswith(b'%PDF')


def test_only_known_scripts_may_run(client, tmp_path):
    import app_api
    (tmp_path / 'index.html').write_text('<script>one()</script><script type="module" src="/a.js"></script>')
    app_api.content_security_policy.cache_clear()
    with patch.object(app_api.app, '_static_folder', str(tmp_path)):
        policy = client.get('/api/health').headers['Content-Security-Policy']
    app_api.content_security_policy.cache_clear()
    scripts = re.search(r'script-src ([^;]*)', policy)[1]
    assert f"'sha256-{base64.b64encode(hashlib.sha256(b'one()').digest()).decode()}'" in scripts
    assert 'unsafe' not in scripts and 'https:' not in scripts.split()
