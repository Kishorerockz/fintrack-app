"""Exports in the user's currency and script, what the AI is told about loans, and alerts that can be translated"""
import csv
import io
import json
import re
import zipfile
from datetime import date, timedelta
from unittest.mock import patch

import pytest

from app_extensions import cache, limiter
from routes.ai import _build_financial_context
from services.pdf_report import PdfReport
from utils import execute_query

TODAY = date.today()
TAMIL, HINDI = 'காய்கறி சந்தை', 'सब्ज़ी मंडी की ख़रीदारी'


@pytest.fixture(autouse=True)
def no_rate_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


@pytest.fixture
def dollars():
    """A user who sees dollars. One rupee is 0.02 dollars."""
    execute_query("UPDATE users SET currency = 'USD' WHERE username = 'testuser'", commit=True)
    with patch('services.money.fetch_exchange_rates', return_value={'USD': 0.02}):
        yield


def _expense(client, headers, amount=1000, note='lunch', day=TODAY):
    client.post('/api/expenses', headers=headers, json={'amount': amount, 'category': 'Food', 'note': note, 'date': day.isoformat()})


def _csv(data):
    assert data.startswith('\ufeff'.encode())  # Without it Excel shows Tamil as nonsense
    return list(csv.reader(io.StringIO(data.decode('utf-8-sig'))))


# --- Exports ---

def test_csv_exports_use_the_users_currency(client, auth_headers, dollars):
    client.post('/api/budget', headers=auth_headers, json={'amount': 5000})
    _expense(client, auth_headers, note=TAMIL)
    rows = _csv(client.get('/api/export/csv?filter=month', headers=auth_headers).data)
    assert ['Monthly budget (USD)', '100.0'] in rows
    assert ['Total spent (USD)', '20.0'] in rows
    assert ['Remaining (USD)', '80.0'] in rows
    assert rows[-2:] == [['Amount (USD)', 'Category', 'Note', 'Date'], ['20.0', 'Food', TAMIL, TODAY.isoformat()]]

    rows = _csv(client.get('/api/reports/export', headers=auth_headers).data)
    assert rows[0][:4] == ['Date', 'Amount (USD)', 'Category', 'Description']
    assert rows[1][:4] == [TODAY.isoformat(), '20.0', 'Food', TAMIL]


def test_the_monthly_budget_is_not_compared_with_all_expenses(client, auth_headers):
    client.post('/api/budget', headers=auth_headers, json={'amount': 5000})
    _expense(client, auth_headers, 9000, day=TODAY - timedelta(days=70))
    text = client.get('/api/export/csv?filter=all', headers=auth_headers).data.decode()
    assert '9000' in text and 'Remaining' not in text


def test_the_data_download_uses_the_users_currency(client, auth_headers, dollars):
    _expense(client, auth_headers, note=HINDI)
    client.post('/api/accounts', headers=auth_headers, json={'name': 'Bank', 'balance': 500})
    data = client.get('/api/user/export/json', headers=auth_headers).get_json()
    assert data['amounts_in'] == 'USD'
    assert data['expenses'][0]['amount'] == 20
    assert (data['accounts'][0]['balance'], data['accounts'][0]['currency']) == (10, 'USD')

    files = zipfile.ZipFile(io.BytesIO(client.get('/api/user/export/csv', headers=auth_headers).data))
    rows = _csv(files.read('expenses.csv'))
    expense = dict(zip(rows[0], rows[1]))
    assert (expense['amount (USD)'], expense['note']) == ('20.0', HINDI)


def test_pdfs_show_the_users_currency(client, auth_headers, dollars):
    for note in (TAMIL, HINDI, 'Tea \U0001f375 with friends'):
        _expense(client, auth_headers, note=note)
    with patch.object(PdfReport, 'rows', autospec=True, side_effect=PdfReport.rows) as tables:
        response = client.get('/api/export/pdf?filter=all', headers=auth_headers)
    assert response.data.startswith(b'%PDF')
    summary, expenses = (call.args[2] for call in tables.call_args_list)
    assert summary == [('Total spent', '$60.00')]
    assert {(row[2], row[3]) for row in expenses} == {(note, '$20.00') for note in (TAMIL, HINDI, 'Tea \U0001f375 with friends')}
    assert client.get('/api/ai-insights/export-pdf', headers=auth_headers).data.startswith(b'%PDF')


def test_the_fonts_have_every_letter_of_the_sites_languages():
    pdf = PdfReport('Test', [])
    assert {ord(c) for c in TAMIL + HINDI + '₹$€£¥₩₽₺₱₪áéñü…'} <= pdf.letters
    assert pdf.printable('चाय 🍵 ₹20') == 'चाय ₹20'


def test_a_currency_without_a_symbol_in_the_fonts_uses_its_code(client, auth_headers):
    from services.money import UserMoney
    execute_query("UPDATE users SET currency = 'AED' WHERE username = 'testuser'", commit=True)
    with patch('services.money.fetch_exchange_rates', return_value={'AED': 0.04}):
        user = execute_query("SELECT id FROM users WHERE username = 'testuser'", fetch_one=True)
        assert PdfReport('Test', []).money(UserMoney(user['id']))(100) == 'AED 4.00'


# --- AI ---

def test_the_ai_does_not_take_lent_money_for_debt(client, auth_headers):
    def loan(type_, name, amount):
        client.post('/api/loans', headers=auth_headers, json={
            'type': type_, 'entity_name': name, 'principal_amount': amount, 'interest_rate': 0, 'duration': 12, 'start_date': '2026-01-01'})
    loan('Lent', 'Sam', 700)
    loan('Borrowed', 'Bank', 3000)
    client.post('/api/emis', headers=auth_headers, json={
        'name': 'Phone', 'monthly_installment': 100, 'total_amount': 1000, 'remaining_tenure': 5, 'start_date': TODAY.isoformat()})
    user = execute_query("SELECT id FROM users WHERE username = 'testuser'", fetch_one=True)
    lines = _build_financial_context(user['id']).split('\n')
    debt, taken, lent = (next(line for line in lines if text in line) for text in ('Total Debt', 'Loans the user took', 'lent to others'))
    assert debt.endswith('₹3,500.00')
    assert 'Bank' in taken and 'Sam' not in taken
    assert 'Sam: ₹700.00' in lent and 'Bank' not in lent


def test_the_ai_gets_amounts_in_the_users_currency(client, auth_headers, dollars):
    _expense(client, auth_headers)
    user = execute_query("SELECT id FROM users WHERE username = 'testuser'", fetch_one=True)
    context = _build_financial_context(user['id'])
    assert 'in USD' in context and 'Food: $20.00' in context and 'Rs.' not in context


# --- Alerts ---

def _filled(sentence):
    return re.sub(r'\{(\d)\}', lambda gap: str(sentence['values'][int(gap[1])]), sentence['text'])


def test_alerts_can_be_translated(client, auth_headers):
    client.post('/api/budget', headers=auth_headers, json={'amount': 1000})
    _expense(client, auth_headers, 1200)
    client.post('/api/recurring-expenses', headers=auth_headers, json={
        'name': 'Rent {0}', 'amount': 5000, 'category': 'Bills', 'frequency': 'monthly', 'start_date': TODAY.isoformat()})
    cache.clear()
    alerts = client.get('/api/alerts', headers=auth_headers).get_json()['alerts']
    for alert in alerts:
        assert ' '.join(map(_filled, alert['sentences'])) == alert['message']
    messages = {a['title']: a['message'] for a in alerts}
    assert messages['Budget Alert!'] == "You've used 120.0% of your monthly budget. You're ₹200.00 over."
    assert messages['Bill Due Soon'] == 'Rent {0}: ₹5,000.00 due today'
    texts = {s['text'] for a in alerts for s in a['sentences']} | {a['title'] for a in alerts}
    for language in ('ta', 'hi'):
        with open(f'src/i18n/{language}.js', encoding='utf-8') as file:
            translated = file.read()
        assert [t for t in texts if json.dumps(t, ensure_ascii=False) + ':' not in translated] == []
