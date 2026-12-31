"""Payments made in other apps arrive as messages from the user's phone."""
from datetime import date, timedelta
from unittest.mock import patch

import pytest

from app_extensions import cache, limiter
from services.phone_messages import NoPayment, read_payment

TODAY = date(2026, 12, 24)


@pytest.fixture(autouse=True)
def no_rate_limits_or_cache():
    previous, limiter.enabled = limiter.enabled, False
    cache.clear()
    yield
    limiter.enabled = previous


@pytest.mark.parametrize('text, kind, amount, name, day', [
    ('Dear UPI user A/C X1234 debited by 250.0 on date 05Dec26 trf to SWIGGY Refno 527812345678. If not u? call 1800111109. -SBI',
     'expense', 250, 'Swiggy', '2026-12-05'),
    ('Sent Rs.250.00\nFrom HDFC Bank A/C *1234\nTo RAVI STORES\nOn 05/12/26\nRef 527812345678\nNot You?\nCall 18002586161',
     'expense', 250, 'Ravi Stores', '2026-12-05'),
    ('ICICI Bank Acct XX123 debited for Rs 1,250.00 on 05-Dec-26; ZOMATO LTD credited. UPI:527812345678.',
     'expense', 1250, 'Zomato Ltd', '2026-12-05'),
    ('INR 250.00 debited\nA/c no. XX1234\n05-12-26, 19:20:11\nUPI/P2M/527812345678/UBER INDIA\nNot you? SMS BLOCKUPI\nAxis Bank',
     'expense', 250, 'Uber India', '2026-12-05'),
    ('Rs 1299 spent on HDFC Bank Card x1234 at AMAZON PAY INDIA on 2026-12-05:19:20:11. Avl bal: Rs 5000',
     'expense', 1299, 'Amazon Pay India', '2026-12-05'),
    ('Avl limit Rs 50,000. Rs.99.50 spent on your SBI Credit Card at FLIPKART on 05/12/26', 'expense', 99.5, 'Flipkart', '2026-12-05'),
    ('You paid ₹20 to Kumar Tea Stall', 'expense', 20, 'Kumar Tea Stall', '2026-12-24'),
    ('Ravi Kumar paid you ₹500.00', 'income', 500, 'Ravi Kumar', '2026-12-24'),
    ('Rs.500.00 credited to HDFC Bank A/c XX1234 on 05-12-26 from VPA ravi@okaxis (UPI 527812345678)',
     'income', 500, 'ravi@okaxis', '2026-12-05'),
    ('INR 45,000.00 credited to your A/c No XX1234 on 01/12/2026 through NEFT by ACME TECHNOLOGIES PVT LTD, INFO: SALARY',
     'income', 45000, 'Acme Technologies Pvt Ltd', '2026-12-01'),
    ('Rs 500 debited from A/c XX12 on 05-12-26 to X STORE. Never share your OTP with anyone.', 'expense', 500, 'X Store', '2026-12-05'),
    ('Rs 199 has been debited from A/c XX12 for autopay to NETFLIX. Next payment is due on 24-01-27', 'expense', 199, 'Netflix', '2026-12-24'),
    ('Paid Rs 800 to Airtel using credit card', 'expense', 800, 'Airtel', '2026-12-24'),
    ('Rs 500 spent using your HDFC Credit Card XX1 at DMART. Limit of your credit card is Rs 90000', 'expense', 500, 'Dmart', '2026-12-24'),
    ('Rs 300 debited on 20-12-26 has been reversed and credited to your A/c XX12', 'income', 300, '', '2026-12-20'),
    # A date that can't be right is not used
    ('Rs 10 paid to A SHOP on 05-12-30', 'expense', 10, 'A Shop', '2026-12-24'),
])
def test_reads_payments(text, kind, amount, name, day):
    payment = read_payment(text, TODAY)
    assert (payment['kind'], payment['amount'], payment['name'], payment['date']) == (kind, amount, name, day)


@pytest.mark.parametrize('text', [
    '123456 is your OTP for txn of Rs 500 at AMAZON', 'Ravi has requested Rs 500 on GPay',
    'Rs 199 will be debited on 28-12-26 for Netflix', 'Your txn of Rs 500 at Amazon has been declined',
    'Payment of Rs 5000 received on your HDFC credit card XX1234', 'Avl bal in A/c XX12 is Rs 5000',
    'Get a pre-approved loan of Rs 5,00,000. Apply now', 'See you at 5', '',
    'Congrats! Rs 5,00,000 personal loan can be credited in 10 minutes. Click bit.ly/x',
    'Shop at Myntra! Get Rs 500 off on your purchase of Rs 1999. T&C',
    'Your NEFT of Rs 2,500.00 has been credited to beneficiary RAVI on 24-12-26. Ref N358',
    'Rs 10000 debited from A/c XX12 and credited to your A/c XX99 on 24-12-26. IMPS Ref 412345678901',
    'Rs 500 added to your Paytm wallet from HDFC Bank',
    'Rs.8000.00 debited from A/c XX12 on 24-12-26 for payment of HDFC Credit Card bill. Ref 512345678901',
    'Rs 8000 sent to HDFC Bank Credit Card via UPI',
    'Your UPI mandate for Rs 199 to NETFLIX is created successfully',
    'Your txn of Rs 30000 at CROMA is converted to EMI', 'Hey I paid Rs 300 for dinner',
])
def test_leaves_other_messages_alone(text):
    with pytest.raises(NoPayment):
        read_payment(text, TODAY)


@pytest.fixture
def phone(client, auth_headers):
    link = client.post('/api/phone/link', headers={**auth_headers, 'X-Timezone': 'Asia/Kolkata'}).get_json()['link']
    path = link[link.index('/api/'):]

    def send(text, **kwargs):
        response = client.post(path, **(kwargs or {'data': text.encode(), 'content_type': 'text/plain'}))
        assert response.status_code == 200, response.get_json()
        return response.get_json()['saved']
    send.path = path
    return send


def _history(client, headers):
    return client.get('/api/transactions', headers=headers).get_json()['transactions']


def test_a_payment_appears_in_the_history(client, auth_headers, phone):
    account = client.post('/api/accounts', headers=auth_headers, json={'name': 'Bank', 'balance': 1000}).get_json()['account']
    client.put('/api/phone', headers=auth_headers, json={'account_id': account['id']})
    assert phone('You paid ₹120 to Swiggy')
    assert phone('Ravi paid you ₹20')
    expense, income = sorted(_history(client, auth_headers), key=lambda tx: tx['tx_type'])
    assert (expense['amount'], expense['note'], expense['category'], expense['source']) == (120, 'Swiggy', 'Food', 'UPI')
    assert (income['amount'], income['title']) == (20, 'Ravi')
    assert client.get('/api/accounts', headers=auth_headers).get_json()['accounts'][0]['balance'] == 900

    status = client.get('/api/phone', headers=auth_headers).get_json()
    assert status['connected'] and status['last_result'] == 'Payment saved' and len(status['recent']) == 2


@pytest.mark.parametrize('body', [
    {'json': {'text': 'You paid ₹120 to Swiggy'}},
    {'data': {'text': 'You paid ₹120 to Swiggy'}},
    {'data': '{"text": "You paid ₹120\nto Swiggy"}'.encode(), 'content_type': 'application/json'},
    {'data': '{"text": "You paid ₹120 to "Swiggy""}'.encode(), 'content_type': 'application/json'},
    {'data': 'You paid ₹120 to Swiggy'.encode(), 'content_type': 'application/x-www-form-urlencoded'},
])
def test_accepts_what_phone_automations_send(client, auth_headers, phone, body):
    assert phone('', **body)
    assert _history(client, auth_headers)[0]['amount'] == 120


def test_one_payment_reported_twice_is_saved_once(client, auth_headers, phone):
    bank = 'A/C X1234 debited by 60.0 trf to KUMAR Refno {}'
    assert phone('You paid ₹60 to Kumar Tea Stall')
    assert not phone(bank.format(527812345678))
    assert not phone(bank.format(527812345678) + ' -SBI')
    # Then the same amount is paid again
    assert phone('You paid ₹60 to Kumar Tea Stall again')
    assert not phone(bank.format(527812345679))
    assert phone(bank.format(527812345680))
    assert len(_history(client, auth_headers)) == 3


def test_a_deleted_payment_does_not_come_back(client, auth_headers, phone):
    text = 'A/C X1234 debited by 60.0 trf to KUMAR Refno 527812345678'
    assert phone(text)
    client.delete(f"/api/expenses/{_history(client, auth_headers)[0]['id']}", headers=auth_headers)
    assert not phone(text)
    assert _history(client, auth_headers) == []


def test_a_corrected_category_is_remembered(client, auth_headers, phone):
    assert phone('You paid ₹60 to Kumar')
    tx = _history(client, auth_headers)[0]
    assert tx['category'] == 'Other'
    client.put(f"/api/expenses/{tx['id']}", headers=auth_headers, json={'amount': 60, 'category': 'Food', 'note': 'Kumar'})
    assert phone('You paid ₹70 to Kumar')
    assert {t['category'] for t in _history(client, auth_headers)} == {'Food'}


def test_only_the_newest_link_works(client, auth_headers, phone):
    client.post('/api/phone/link', headers=auth_headers)
    assert client.post(phone.path, data='You paid ₹60 to Kumar').status_code == 404
    client.delete('/api/phone', headers=auth_headers)
    assert client.get('/api/phone', headers=auth_headers).get_json()['connected'] is False
    assert client.get('/api/phone').status_code == 401
    assert client.post('/api/phone/paste', json={'message': 'You paid ₹60 to Kumar'}).status_code == 401


def test_a_message_can_be_pasted_without_a_phone(client, auth_headers):
    def paste(text):
        return client.post('/api/phone/paste', headers=auth_headers, json={'message': text})
    assert paste('You paid ₹60 to Kumar').get_json()['saved']
    assert paste('Hello').get_json() == {'success': True, 'saved': False, 'message': 'There is no payment in this message'}
    assert paste(' ').status_code == 400


def test_savings_in_an_account_count_once_in_net_worth(client, auth_headers):
    account = client.post('/api/accounts', headers=auth_headers, json={'name': 'Bank', 'balance': 1000}).get_json()['account']['id']

    def assets():
        cache.clear()
        return client.get('/api/net-worth/history', headers=auth_headers).get_json()['current_assets']

    client.post('/api/savings', headers=auth_headers, json={'amount': 300, 'account_id': account})
    assert assets() == 1000
    client.post('/api/savings', headers=auth_headers, json={'amount': 50, 'note': 'Cash at home'})
    assert assets() == 1050
    saved = next(s for s in client.get('/api/savings', headers=auth_headers).get_json()['savings'] if s['amount'] == 300)
    client.put(f"/api/savings/{saved['id']}", headers=auth_headers, json={'amount': 300, 'account_id': ''})
    assert assets() == 1350


def _balance(client, headers):
    return client.get('/api/accounts', headers=headers).get_json()['accounts'][0]['balance']


def test_a_transfer_between_own_accounts_counts_as_neither(client, auth_headers, phone):
    account = client.post('/api/accounts', headers=auth_headers, json={'name': 'Bank', 'balance': 1000}).get_json()['account']
    client.put('/api/phone', headers=auth_headers, json={'account_id': account['id']})
    out = 'Rs 400 debited from A/c XX12 to ME on 24-12-26. IMPS Ref 412345678901'
    assert phone(out)
    assert _balance(client, auth_headers) == 600
    assert not phone('Rs 400 credited to A/c XX99 on 24-12-26. IMPS Ref 412345678901')
    assert not phone(out)
    assert _history(client, auth_headers) == []
    assert _balance(client, auth_headers) == 1000


@pytest.mark.parametrize('is_emi', [False, True])
@pytest.mark.parametrize('phone_first', [False, True])
def test_a_paid_bill_and_its_bank_message_count_once(client, auth_headers, phone, is_emi, phone_first):
    account = client.post('/api/accounts', headers=auth_headers, json={'name': 'Bank', 'balance': 9000}).get_json()['account']['id']
    client.put('/api/phone', headers=auth_headers, json={'account_id': account})
    day = date.today().isoformat()
    if is_emi:
        client.post('/api/emis', headers=auth_headers, json={
            'name': 'Phone', 'monthly_installment': 1999.99, 'total_amount': 24000, 'remaining_tenure': 5, 'start_date': day, 'account_id': account})
        url = f"/api/emis/{client.get('/api/emis', headers=auth_headers).get_json()['emis'][0]['id']}/pay"
    else:
        bill = client.post('/api/recurring-expenses', headers=auth_headers, json={
            'name': 'Rent', 'amount': 1999.99, 'category': 'Bills', 'frequency': 'monthly', 'start_date': day, 'account_id': account}).get_json()
        url = f"/api/recurring-expenses/{bill['id']}/process"

    def pay():
        response = client.post(url, headers=auth_headers, json={})
        assert response.status_code == 200
        return response.get_json()['from_phone']
    message = 'Rs 1999.99 debited from A/c XX12 to LANDLORD. UPI Ref 412345678901'
    if phone_first:
        assert phone(message)
        assert pay() == 'Landlord'
    else:
        assert pay() is None
        assert not phone(message)
    history = _history(client, auth_headers)
    assert len(history) == 1
    assert ('EMI: Phone' if is_emi else '[Recurring] Rent') in str(history[0])
    assert _balance(client, auth_headers) == pytest.approx(9000 - 1999.99)
    # Another payment of the same amount is its own expense
    assert phone('Rs 1999.99 debited from A/c XX12 to CROMA. UPI Ref 512345678902')


def test_sign_up_sends_a_link_that_confirms_the_email(client):
    with patch('routes.auth.send_in_background') as send:
        client.post('/api/register', json={'username': 'newuser', 'email': 'new@example.com', 'password': 'Password123!'})
    _, email, username, token = send.call_args.args
    assert (email, username) == ('new@example.com', 'newuser')
    login = client.post('/api/login', json={'username': 'newuser', 'password': 'Password123!'}).get_json()
    headers = {'Authorization': f"Bearer {login['access_token']}"}
    assert client.get('/api/profile', headers=headers).get_json()['email_verified'] is False
    # The link alone isn't enough: the owner of the address could be approving a stranger's account
    assert client.post('/api/auth/verify-email', json={'token': token}).status_code == 401
    assert client.post('/api/auth/verify-email', headers=headers, json={'token': token}).status_code == 200
    assert client.get('/api/profile', headers=headers).get_json()['email_verified'] is True


def test_old_messages_keep_their_date():
    day = TODAY - timedelta(days=40)
    assert read_payment(f'Rs 10 paid to A SHOP on {day:%d-%m-%Y}', TODAY)['date'] == day.isoformat()
