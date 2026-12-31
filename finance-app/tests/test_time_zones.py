"""The server runs on UTC, but "today" has to be the user's day."""
from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

from app_extensions import cache, limiter

# 26 hours apart, so it is never the same day in both
EAST, WEST = 'Pacific/Kiritimati', 'Etc/GMT+12'


@pytest.fixture(autouse=True)
def no_rate_limits_or_cache():
    previous, limiter.enabled = limiter.enabled, False
    cache.clear()
    yield
    limiter.enabled = previous


def _today(zone):
    return datetime.now(ZoneInfo(zone)).date().isoformat()


def _add(client, headers, **body):
    response = client.post('/api/expenses', headers=headers, json={'amount': 70, 'category': 'Food', 'note': 'Lunch', **body})
    assert response.status_code in (200, 201), response.get_json()


def test_today_is_the_day_where_the_user_is(client, auth_headers):
    _add(client, auth_headers, date=_today(EAST))

    def spent_today(zone):
        cache.clear()
        return client.get('/api/dashboard?filter=today', headers={**auth_headers, 'X-Timezone': zone}).get_json()['spent']

    assert spent_today(EAST) == 70
    assert spent_today(WEST) == 0


def test_expense_without_a_date_gets_the_users_day(client, auth_headers):
    _add(client, {**auth_headers, 'X-Timezone': WEST})
    expenses = client.get('/api/expenses', headers=auth_headers).get_json()
    expenses = expenses if isinstance(expenses, list) else expenses['expenses']
    assert expenses[0]['date'][:10] == _today(WEST)


@pytest.mark.parametrize('period,included', [('today', 1), ('week', 1), ('month', 1), ('last_month', 0), ('year', 1), ('all', 1)])
def test_export_has_the_chosen_period(client, auth_headers, period, included):
    headers = {**auth_headers, 'X-Timezone': 'Asia/Kolkata'}
    _add(client, headers, date=_today('Asia/Kolkata'))
    response = client.get(f'/api/export/csv?filter={period}', headers=headers)
    assert response.status_code == 200
    assert response.get_data(as_text=True).count('Lunch') == included


@pytest.mark.parametrize('zone', ['Mars/Base', '../../etc/passwd', '/etc/passwd', "'; DROP TABLE users", 'UTC' * 200, 'Asia'])
def test_unknown_zone_falls_back_to_the_servers_day(client, auth_headers, zone):
    response = client.get('/api/dashboard', headers={**auth_headers, 'X-Timezone': zone})
    assert response.status_code == 200
