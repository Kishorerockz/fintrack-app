from datetime import date, datetime, timedelta
from unittest.mock import patch

import pytest
from dateutil.relativedelta import relativedelta

from app_extensions import cache, limiter
from routes import budget as budget_routes
from services import forecast

TODAY = date.today()
MONTH_START = TODAY.replace(day=1)


@pytest.fixture(autouse=True)
def no_rate_limits_or_cache():
    previous, limiter.enabled = limiter.enabled, False
    cache.clear()
    yield
    limiter.enabled = previous


def _post(client, headers, path, **body):
    response = client.post(path, headers=headers, json=body)
    assert response.status_code in (200, 201), response.get_json()
    return response.get_json()


def _expense(client, headers, amount, day, category='Food'):
    return _post(client, headers, '/api/expenses', amount=amount, category=category, note='x', date=day.isoformat())


def _dashboard(client, headers, period='month'):
    return client.get(f'/api/dashboard?filter={period}', headers=headers).get_json()


def test_dashboard_income_is_logged_income_not_budget(client, auth_headers):
    last_month = MONTH_START - relativedelta(months=1)
    _post(client, auth_headers, '/api/budget', amount=9999)
    _post(client, auth_headers, '/api/income', amount=500, source='Salary', date=TODAY.isoformat())
    _post(client, auth_headers, '/api/income', amount=300, source='Salary', date=last_month.isoformat())

    data = _dashboard(client, auth_headers)
    assert (data['income'], data['month_income'], data['last_month_income']) == (500, 500, 300)
    assert data['budget'] == 9999
    assert _dashboard(client, auth_headers, 'last_month')['income'] == 300
    assert _dashboard(client, auth_headers, 'today')['income'] == 500
    assert _dashboard(client, auth_headers, 'all')['income'] == 800
    assert data['income_trend'] == {'dates': [last_month.isoformat(), TODAY.isoformat()], 'amounts': [300, 500]}


def test_dashboard_income_is_zero_when_nothing_is_logged(client, auth_headers):
    _post(client, auth_headers, '/api/budget', amount=9999)
    data = _dashboard(client, auth_headers)
    assert data['income'] == 0
    assert data['income_trend'] == {'dates': [], 'amounts': []}


def test_spending_trend_includes_recent_days(client, auth_headers):
    for days_ago in range(45):
        _expense(client, auth_headers, 10, TODAY - timedelta(days=days_ago))
    _expense(client, auth_headers, 10, TODAY - relativedelta(years=3))

    for period in ('today', 'all'):
        dates = _dashboard(client, auth_headers, period)['spending_trend']['dates']
        assert dates == [(TODAY - timedelta(days=d)).isoformat() for d in range(44, -1, -1)]


def test_net_worth_history_only_has_recorded_days(client, auth_headers):
    from utils import execute_query
    _post(client, auth_headers, '/api/savings', amount=1000, date=TODAY.isoformat(), note='')
    client.get('/api/net-worth/history', headers=auth_headers)
    _post(client, auth_headers, '/api/savings', amount=500, date=TODAY.isoformat(), note='')
    user_id = execute_query("SELECT id FROM users", fetch_one=True)['id']
    yesterday = (TODAY - timedelta(days=1)).isoformat()
    execute_query("INSERT INTO net_worth_history (user_id, date, net_worth) VALUES (?, ?, ?)",
                  (user_id, yesterday, 700), commit=True)

    history = client.get('/api/net-worth/history', headers=auth_headers).get_json()['history']
    assert len(history) == 30
    assert [(h['date'], h['net_worth']) for h in history if h['net_worth'] is not None] == \
        [(yesterday, 700), (TODAY.isoformat(), 1500)]


@pytest.mark.parametrize('period,start,end', [
    ('daily', date(2026, 8, 19), date(2026, 8, 20)),
    ('weekly', date(2026, 8, 17), date(2026, 8, 24)),
    ('monthly', date(2026, 8, 1), date(2026, 9, 1)),
    ('yearly', date(2026, 1, 1), date(2027, 1, 1)),
])
def test_budget_period_dates(period, start, end):
    with patch.object(budget_routes, 'user_now', return_value=datetime(2026, 8, 19, 12)):
        assert budget_routes._period_dates(period) == (start, end)


def test_yearly_category_budget_counts_the_whole_year(client, auth_headers):
    year_start = TODAY.replace(month=1, day=1)
    _expense(client, auth_headers, 100, year_start)
    _expense(client, auth_headers, 40, year_start - timedelta(days=1))
    _post(client, auth_headers, '/api/category-budgets', category='Food', amount=1000, period='yearly')
    assert client.get('/api/category-budgets', headers=auth_headers).get_json()['budgets'][0]['spent'] == 100


def _recurring(client, headers, day, frequency='monthly', **fields):
    return _post(client, headers, '/api/recurring-expenses', name='Gym', amount=50, category='Health',
                 frequency=frequency, start_date=day.isoformat(), **fields)


def _alert_titles(client, headers):
    return [a['title'] for a in client.get('/api/alerts', headers=headers).get_json()['alerts']]


def test_alerts_survive_a_bill_due_soon(client, auth_headers):
    _recurring(client, auth_headers, TODAY + timedelta(days=1))
    titles = _alert_titles(client, auth_headers)
    assert titles == ['Bill Due Soon']


def test_alerts_for_a_new_user_with_recent_spending(client, auth_headers):
    _expense(client, auth_headers, 900, TODAY - timedelta(days=1))
    assert client.get('/api/alerts', headers=auth_headers).status_code == 200


def test_one_failing_check_keeps_the_other_alerts(client, auth_headers):
    _recurring(client, auth_headers, TODAY + timedelta(days=1))
    with patch('routes.ai._get_performance_alerts', side_effect=RuntimeError):
        assert 'Bill Due Soon' in _alert_titles(client, auth_headers)


def test_forecast_includes_every_upcoming_bill(client, auth_headers):
    first, last = TODAY + timedelta(days=2), TODAY + timedelta(days=20)
    _recurring(client, auth_headers, first, 'weekly', end_date=last.isoformat())
    days = client.get('/api/forecast/cashflow', headers=auth_headers).get_json()['forecast']
    assert [d['date'] for d in days if d['has_bills']] == \
        [(first + timedelta(weeks=w)).isoformat() for w in range(3)]
    assert days[-1]['projected_balance'] == -150


def test_forecast_accepts_postgres_dates():
    due = TODAY + timedelta(days=3)
    bill = {'id': 1, 'name': 'Loan', 'amount': 200, 'due_date': due}
    with patch.object(forecast, 'execute_query', side_effect=lambda query, *a, **k: [dict(bill)] if 'FROM emis' in query else ([] if k.get('fetch_all') else {})):
        days, _, _ = forecast.generate_cashflow_forecast(1)
    assert [d['date'] for d in days if d['has_bills']] == [due.isoformat()]


def test_forecast_counts_logged_income(client, auth_headers):
    _post(client, auth_headers, '/api/income', amount=500, source='Salary', date=TODAY.isoformat())
    data = client.get('/api/forecast/cashflow', headers=auth_headers).get_json()
    assert data['estimated_monthly_surplus'] == 500
