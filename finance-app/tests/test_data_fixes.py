import sqlite3
from datetime import datetime
from unittest.mock import patch

import pytest

from app_extensions import limiter


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


def _today():
    return datetime.now().strftime('%Y-%m-%d')


def _add_expense(client, headers, **fields):
    body = {"amount": 10, "category": "Food", "note": "lunch", "date": "2026-01-15", **fields}
    return client.post('/api/expenses', headers=headers, json=body)


def _expenses(client, headers):
    return client.get('/api/expenses?per_page=100', headers=headers).get_json()['expenses']


def test_init_db_creates_missing_tables():
    """init_db alone must be enough; production never runs db.create_all()."""
    from services import database

    connection = sqlite3.connect(':memory:')
    connection.row_factory = sqlite3.Row

    class KeepOpen:
        def __getattr__(self, name):
            return getattr(connection, name)

        def close(self):
            pass

    with patch('services.database.get_db_connection', return_value=KeepOpen()), \
            patch('services.database.is_using_postgres', return_value=False):
        database.init_db()
    tables = {row[0] for row in connection.execute("SELECT name FROM sqlite_master WHERE type = 'table'")}
    assert {'accounts', 'incomes', 'category_rules'} <= tables


def test_editing_an_expense_keeps_its_date(client, auth_headers):
    expense_id = _add_expense(client, auth_headers).get_json()['id']
    url = f'/api/expenses/{expense_id}'

    # PostgreSQL timestamps reach the client with a time part, older clients send no date at all
    for date in ({"date": "2026-01-15T00:00:00"}, {}):
        response = client.put(url, headers=auth_headers, json={"amount": 12, "category": "Food", "note": "edited", **date})
        assert response.status_code == 200
        assert client.get(url, headers=auth_headers).get_json()['date'] == '2026-01-15'

    client.put(url, headers=auth_headers, json={"amount": 12, "category": "Food", "date": "2026-02-01"})
    assert client.get(url, headers=auth_headers).get_json()['date'] == '2026-02-01'


def test_invalid_expense_dates_are_rejected(client, auth_headers):
    assert _add_expense(client, auth_headers, date='2026-25-12').status_code == 400
    expense_id = _add_expense(client, auth_headers).get_json()['id']
    response = client.put(f'/api/expenses/{expense_id}', headers=auth_headers,
                          json={"amount": 12, "category": "Food", "date": "nonsense"})
    assert response.status_code == 400
    assert client.put('/api/expenses/99999', headers=auth_headers,
                      json={"amount": 1, "category": "Food"}).status_code == 404


def test_expense_without_date_uses_today(client, auth_headers):
    response = client.post('/api/expenses', headers=auth_headers, json={"amount": 5, "category": "Food"})
    expense = client.get(f"/api/expenses/{response.get_json()['id']}", headers=auth_headers).get_json()
    assert expense['date'] == _today()


def test_note_without_category_uses_learned_category(client, auth_headers):
    assert _add_expense(client, auth_headers, category='', note='Metro card').status_code == 200
    _add_expense(client, auth_headers, category='Transport', note='Uber')
    expense_id = _add_expense(client, auth_headers, category='', note='uber').get_json()['id']
    assert client.get(f'/api/expenses/{expense_id}', headers=auth_headers).get_json()['category'] == 'Transport'


def test_csv_import(client, auth_headers):
    rows = [{"amount": 4.5, "note": "Coffee", "category": "Food", "date": "2025-12-25"},
            {"amount": 200, "note": "Uber", "category": "Transport", "date": "2026-01-05"}]
    assert client.post('/api/expenses/bulk', headers=auth_headers, json={"expenses": rows}).status_code == 200
    assert {(e['note'], e['date'][:10]) for e in _expenses(client, auth_headers)} == \
        {("Coffee", "2025-12-25"), ("Uber", "2026-01-05")}


def test_csv_import_with_a_bad_date_imports_nothing(client, auth_headers):
    rows = [{"amount": 1, "note": "ok", "date": "2026-01-05"}, {"amount": 1, "note": "bad", "date": "2025-25-12"}]
    response = client.post('/api/expenses/bulk', headers=auth_headers, json={"expenses": rows})
    assert response.status_code == 400
    assert 'Row 2' in response.get_json()['error']
    assert _expenses(client, auth_headers) == []


def test_loan_status_toggle_keeps_other_fields(client, auth_headers):
    loan = {"type": "Lent", "entity_name": "Sam", "principal_amount": 500, "interest_rate": 5,
            "duration": 6, "start_date": "2026-01-01", "status": "Active"}
    client.post('/api/loans', headers=auth_headers, json=loan)
    loan_id = client.get('/api/loans', headers=auth_headers).get_json()['loans'][0]['id']

    assert client.put(f'/api/loans/{loan_id}', headers=auth_headers, json={"status": "Paid"}).status_code == 200
    assert client.get('/api/loans', headers=auth_headers).get_json()['loans'] == \
        [{**loan, "id": loan_id, "status": "Paid", "repaid_amount": 0, "total": 512.5, "left": 512.5}]
    assert client.put('/api/loans/99999', headers=auth_headers, json={"status": "Paid"}).status_code == 404


def test_goal_without_deadline(client, auth_headers):
    goal = {"name": "Bike", "target_amount": 5000, "deadline": ""}
    goal_id = client.post('/api/budget-goals', headers=auth_headers, json=goal).get_json()['id']
    assert client.put(f'/api/budget-goals/{goal_id}', headers=auth_headers, json=goal).status_code == 200

    # PostgreSQL rejects '' for a DATE column, so it has to be stored as NULL
    from routes import financials
    stored = financials.execute_query("SELECT deadline FROM budget_goals WHERE id = ?", (goal_id,), fetch_one=True)
    assert stored['deadline'] is None


def _recurring(client, headers, **fields):
    body = {"name": "Rent", "amount": 100, "category": "Rent", "frequency": "monthly", "start_date": _today(), **fields}
    return client.post('/api/recurring-expenses', headers=headers, json=body)


def test_recording_a_recurring_payment(client, auth_headers):
    _recurring(client, auth_headers, end_date=_today())
    recurring_id = client.get('/api/recurring-expenses', headers=auth_headers).get_json()['recurring_expenses'][0]['id']

    response = client.post(f'/api/recurring-expenses/{recurring_id}/process', headers=auth_headers)
    assert response.status_code == 200
    assert response.get_json()['next_due_date'] > _today()
    assert response.get_json()['is_active'] is False
    assert [e['id'] for e in _expenses(client, auth_headers)] == [response.get_json()['expense_id']]


def test_failed_recurring_payment_adds_no_expense(client, auth_headers):
    _recurring(client, auth_headers, end_date='not a date')
    recurring_id = client.get('/api/recurring-expenses', headers=auth_headers).get_json()['recurring_expenses'][0]['id']

    response = client.post(f'/api/recurring-expenses/{recurring_id}/process', headers=auth_headers)
    assert response.status_code == 500
    assert _expenses(client, auth_headers) == []


def test_income_without_an_account(client, auth_headers):
    response = client.post('/api/income', headers=auth_headers,
                           json={"amount": 100, "source": "Salary", "date": "2026-01-01", "account_id": ""})
    assert response.status_code == 200
    assert response.get_json()['income']['account_id'] is None
