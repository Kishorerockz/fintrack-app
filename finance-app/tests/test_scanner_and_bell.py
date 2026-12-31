"""The receipt scanner, the alerts behind the bell, and notifications on phones"""
import base64
import io
import json
from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

import pytest
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric import ec

from app_extensions import limiter
from services import alert_log, push
from services.ai import detect_anomalies
from utils import execute_query

TODAY = date.today()
ENDPOINT = 'https://fcm.googleapis.com/fcm/send/abc'


@pytest.fixture(autouse=True)
def no_limits():
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


def _scan(client, headers, *answers, photo=b'photo', mimetype='image/jpeg', key='key'):
    """Send a photo while Gemini gives these answers, one after the other"""
    with patch('routes.ai.get_gemini_key', return_value=key), patch('routes.ai.genai.Client') as gemini, patch('routes.ai.time.sleep'):
        gemini.return_value.models.generate_content.side_effect = [
            a if isinstance(a, Exception) else SimpleNamespace(text=a if a is None or isinstance(a, str) else json.dumps(a)) for a in answers]
        return client.post('/api/scan-receipt', headers=headers, data={'receipt': (io.BytesIO(photo), 'r.jpg', mimetype)})


def test_scanner_cleans_what_the_ai_read(client, auth_headers):
    answer = {'amount': '₹1,245.50', 'category': 'food', 'merchant': 'Cafe', 'note': None, 'date': TODAY.isoformat()}
    assert _scan(client, auth_headers, answer).get_json()['extracted'] == {
        'amount': '1245.50', 'category': 'Food', 'merchant': 'Cafe', 'note': 'Cafe', 'date': TODAY.isoformat()}

    # Neither a made-up category nor a date in the future gets into the form
    answer = {'amount': 80, 'category': 'Groceries', 'date': (TODAY + timedelta(days=40)).isoformat()}
    extracted = _scan(client, auth_headers, f'```json\n{json.dumps(answer)}\n```').get_json()['extracted']
    assert (extracted['amount'], extracted['category'], extracted['date']) == ('80', '', '')


def test_scanner_tries_again(client, auth_headers):
    good = {'amount': 5}
    assert _scan(client, auth_headers, None, good).status_code == 200
    assert _scan(client, auth_headers, Exception('503 UNAVAILABLE'), good).status_code == 200


@pytest.mark.parametrize('answers,status,code', [
    ([None, ''], 422, 'unreadable'),
    ([{'amount': None}, {'amount': 0}], 422, 'unreadable'),
    (['[1]', 'sorry'], 422, 'unreadable'),
    ([Exception('429 RESOURCE_EXHAUSTED')], 429, 'limit'),
    ([Exception('400 API key not valid')], 502, 'bad_key'),
    ([Exception('secret details')], 503, 'unavailable'),
])
def test_scanner_says_what_is_wrong(client, auth_headers, answers, status, code):
    response = _scan(client, auth_headers, *answers)
    assert (response.status_code, response.get_json()['code']) == (status, code)
    assert 'secret details' not in response.get_data(as_text=True)


def test_scanner_refuses_what_it_cannot_read(client, auth_headers):
    assert _scan(client, auth_headers, photo=b'').status_code == 400
    assert _scan(client, auth_headers, mimetype='application/pdf').get_json()['code'] == 'type'
    assert _scan(client, auth_headers, key=None).get_json()['code'] == 'no_key'
    with patch('routes.ai.MAX_RECEIPT_BYTES', 3):
        assert _scan(client, auth_headers).status_code == 413


def _bill_due(client, headers, name='Rent'):
    assert client.post('/api/recurring-expenses', headers=headers, json={
        'name': name, 'amount': 50, 'category': 'Bills', 'frequency': 'monthly',
        'start_date': (TODAY + timedelta(days=1)).isoformat()}).status_code in (200, 201)


def _alerts(client, headers):
    return client.get('/api/alerts', headers=headers).get_json()['alerts']


def test_read_and_closed_alerts_stay_that_way(client, auth_headers):
    _bill_due(client, auth_headers)
    alert, = _alerts(client, auth_headers)
    assert alert['read'] is False and alert['since'] and alert['action_url'] == '/subscriptions'

    client.post('/api/alerts/read', headers=auth_headers, json={'ids': [alert['id']]})
    assert [a['read'] for a in _alerts(client, auth_headers)] == [True]
    client.post('/api/alerts/dismiss', headers=auth_headers, json={'ids': [alert['id'], 5, None]})
    assert _alerts(client, auth_headers) == []
    assert client.post('/api/alerts/read', headers=auth_headers, json={'ids': 'x'}).status_code == 200


def test_every_alert_can_be_told_apart(client, auth_headers):
    """Without an id, an alert could not be marked as read"""
    client.post('/api/budget', headers=auth_headers, json={'amount': 1000})
    client.post('/api/expenses', headers=auth_headers, json={'amount': 990, 'category': 'Food', 'date': TODAY.isoformat()})
    client.post('/api/income', headers=auth_headers, json={'amount': 90000, 'source': 'Salary', 'date': TODAY.isoformat()})
    _bill_due(client, auth_headers, 'A')
    _bill_due(client, auth_headers, 'B')
    alerts = _alerts(client, auth_headers)
    assert len(alerts) >= 3 and len({a['id'] for a in alerts}) == len(alerts)


def test_no_alerts_at_all_when_they_are_off(client, auth_headers):
    _bill_due(client, auth_headers)
    client.post('/api/user/preferences', headers=auth_headers, json={'notifications_enabled': False})
    assert _alerts(client, auth_headers) == []


def test_a_few_rupees_more_are_not_unusual(client, auth_headers):
    def spend(months_ago, amount):
        day = (TODAY.replace(day=1) - timedelta(days=30 * months_ago)).replace(day=1)
        client.post('/api/expenses', headers=auth_headers, json={'amount': amount, 'category': 'Bills', 'date': day.isoformat()})
    for months_ago, amount in enumerate([14010, 14000, 14010, 14000], start=1):
        spend(months_ago, amount)
    spend(0, 14210)
    assert detect_anomalies(1) == []
    spend(0, 9000)
    assert [a['category'] for a in detect_anomalies(1)] == ['Bills']


# --- Phones ---

def _device(endpoint=ENDPOINT):
    point = ec.generate_private_key(ec.SECP256R1()).public_key().public_bytes(
        serialization.Encoding.X962, serialization.PublicFormat.UncompressedPoint)
    b64 = lambda data: base64.urlsafe_b64encode(data).rstrip(b'=').decode()
    return {'endpoint': endpoint, 'keys': {'p256dh': b64(point), 'auth': b64(b'0' * 16)}, 'language': 'ta'}


@pytest.fixture
def phone(client, auth_headers):
    headers = {**auth_headers, 'X-Timezone': 'Asia/Kolkata'}
    assert client.post('/api/push/device', headers=headers, json=_device()).status_code == 200
    with patch('services.push.DAYTIME', range(24)):
        yield


def _answer(status):
    return SimpleNamespace(status_code=status, reason='', text='', headers={})


def test_an_alert_reaches_the_phone_once(client, auth_headers, phone):
    _bill_due(client, auth_headers)
    with patch('pywebpush.requests.post', return_value=_answer(201)) as post:
        assert push.notify_user(1) == 1
        assert push.notify_user(1) == 0
    (address,), request = post.call_args
    assert address == ENDPOINT
    assert b'Rent' not in request['data']  # Encrypted for the phone
    assert request['headers']['Authorization' if 'Authorization' in request['headers'] else 'authorization'].startswith('vapid')


def test_the_message_is_in_the_language_of_the_phone(client, auth_headers, phone):
    _bill_due(client, auth_headers)
    with patch('services.push.send', return_value=True) as send:
        push.notify_user(1)
    _, title, body, url, tag = send.call_args.args
    assert title == push.TEXTS['ta']['Bill Due Soon'] != 'Bill Due Soon'
    assert 'Rent' in body and '{0}' not in body
    assert url == '/subscriptions'


def test_private_mode_keeps_amounts_off_the_lock_screen(client, auth_headers, phone):
    _bill_due(client, auth_headers)
    client.post('/api/user/preferences', headers=auth_headers, json={'private_mode': True})
    with patch('services.push.send', return_value=True) as send:
        push.notify_user(1)
    assert send.call_args.args[2] == ''


def test_the_phone_stays_quiet(client, auth_headers, phone):
    _bill_due(client, auth_headers)
    with patch('services.push.send', return_value=True) as send:
        with patch('services.push.DAYTIME', ()):
            assert push.notify_user(1) == 0
        alert, = _alerts(client, auth_headers)
        alert_log.mark(1, [alert['id']], 'read')
        assert push.notify_user(1) == 0
        send.assert_not_called()


def test_a_failed_message_is_sent_again_and_a_lost_phone_forgotten(client, auth_headers, phone):
    _bill_due(client, auth_headers)
    for status, phones in ((500, 1), (410, 0)):
        with patch('pywebpush.requests.post', return_value=_answer(status)):
            assert push.notify_user(1) == 0
        assert len(push.devices(1)) == phones


@pytest.mark.parametrize('endpoint', [
    'http://fcm.googleapis.com/x', 'https://127.0.0.1/x', 'https://evil.com/fcm.googleapis.com', 'https://notfcm.googleapis.com.evil.com/',
    'https://fcm.googleapis.com:8443/x', 'https://a@fcm.googleapis.com/', 'https://xfcm.googleapis.com/', 'https://[', None, 5,
])
def test_only_real_push_services_are_contacted(client, auth_headers, endpoint):
    assert client.post('/api/push/device', headers=auth_headers, json=_device(endpoint)).status_code == 400


def test_devices_belong_to_whoever_is_logged_in(client, auth_headers, phone):
    client.post('/api/register', json={'username': 'second', 'email': 's@example.com', 'password': 'Password123!', 'confirm_password': 'Password123!'})
    token = client.post('/api/login', json={'username': 'second', 'password': 'Password123!'}).get_json()['access_token']
    second = {'Authorization': f'Bearer {token}'}
    client.delete('/api/push/device', headers=second, json={'endpoint': ENDPOINT})
    assert len(push.devices(1)) == 1
    client.post('/api/push/device', headers=second, json=_device())
    assert push.devices(1) == [] and len(push.devices(2)) == 1


def test_the_key_stays_the_same_until_the_secret_changes(client, auth_headers, phone):
    key = client.get('/api/push/key', headers=auth_headers).get_json()['key']
    assert push.public_key() == key and len(key) == 87
    assert 'enc:' in execute_query("SELECT value FROM site_values WHERE name = 'push_key'", fetch_one=True)['value']
    with patch('services.push.decrypt', side_effect=[None, push._private_key()]):
        push._private_key()
    assert push.devices(1) == []


def test_only_one_process_checks_each_time(client):
    assert push._is_our_turn() is True
    assert push._is_our_turn() is False
    execute_query("UPDATE site_values SET updated_at = 1 WHERE name = 'push_check'", commit=True)
    assert push._is_our_turn() is True


def test_push_needs_a_login(client):
    for path in ('/api/push/device', '/api/push/test', '/api/alerts/read', '/api/alerts/dismiss'):
        assert client.post(path, json={}).status_code == 401
