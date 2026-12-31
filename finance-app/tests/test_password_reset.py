"""Forgot password, from the form to the new password"""
import os
import re
import subprocess
import sys
import threading
import time
from unittest.mock import MagicMock, patch

import pytest

from app_extensions import limiter
from services import mailer
from utils import execute_query

OLD, NEW = 'Passw0rd1', 'Another22'
EMAIL_SETTINGS = ('RESEND_API_KEY', 'BREVO_API_KEY', 'RESEND_FROM', 'SENDGRID_API_KEY', 'EMAIL_HOST', 'EMAIL_PORT', 'EMAIL_USER',
                  'EMAIL_PASSWORD', 'EMAIL_FROM', 'FRONTEND_URL', 'RENDER')


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    for name in EMAIL_SETTINGS:
        monkeypatch.delenv(name, raising=False)
    previous, limiter.enabled = limiter.enabled, False
    yield
    limiter.enabled = previous


@pytest.fixture
def erin(client):
    client.post('/api/register', json={'username': 'erin', 'email': 'Erin@example.com', 'password': OLD, 'full_name': 'E'})


def _login(client, password, name='erin'):
    return client.post('/api/login', json={'username': name, 'password': password}).status_code


def _forgot(client, email='erin@example.com'):
    return client.post('/api/forgotpassword', json={'email': email})


def _resend(ok=True):
    return patch('services.mailer.requests.post', return_value=MagicMock(ok=ok, status_code=200 if ok else 403, text='no'))


def test_the_whole_way(client, erin, monkeypatch):
    monkeypatch.setenv('RESEND_API_KEY', 'key')
    monkeypatch.setenv('FLASK_ENV', 'production')
    with _resend() as post:
        assert _forgot(client).status_code == 200  # Typed without the capital letter
    sent = post.call_args.kwargs['json']
    assert sent['to'] == ['Erin@example.com']
    token = re.search(r'https://getfintrack\.tech/reset-password/(\S+)', sent['text']).group(1)
    assert token in sent['html']

    assert client.put(f'/api/resetpassword/{token}', json={'password': 'short'}).status_code == 400
    assert client.put(f'/api/resetpassword/{token}', json={'password': NEW}).status_code == 200
    assert _login(client, OLD) == 400
    assert _login(client, NEW) == 200

    # The link works once
    again = client.put(f'/api/resetpassword/{token}', json={'password': 'Third3333'})
    assert again.status_code == 400 and again.get_json()['expired']
    assert _login(client, NEW) == 200


def test_the_page_says_so_when_email_is_not_set_up(client, erin):
    answers = [_forgot(client), _forgot(client, 'nobody@example.com')]
    assert [a.status_code for a in answers] == [503, 503]
    assert answers[0].get_json() == answers[1].get_json()
    assert 'Google' in answers[0].get_json()['message']


def test_the_page_says_so_when_the_host_blocks_mail(client, erin, monkeypatch):
    """Render's free plan does"""
    monkeypatch.setenv('EMAIL_USER', 'a@example.com')
    monkeypatch.setenv('EMAIL_PASSWORD', 'x')
    with patch('services.mailer.socket.create_connection', side_effect=TimeoutError) as connect:
        assert _forgot(client).status_code == 503
        assert _forgot(client).status_code == 503
    assert connect.call_count == 2  # Both ports, checked once


def test_a_refused_email_is_not_reported_as_sent_to_the_next_person(client, erin, monkeypatch):
    monkeypatch.setenv('RESEND_API_KEY', 'wrong')
    with _resend(ok=False):
        assert _forgot(client).status_code == 200  # The same answer as for an unknown email
    assert _forgot(client, 'nobody@example.com').status_code == 503


def test_capital_letters_in_emails_do_not_matter(client, erin):
    assert _login(client, OLD, 'ERIN@example.com') == 200
    second = client.post('/api/register', json={'username': 'erin2', 'email': 'erin@example.com', 'password': OLD})
    assert second.status_code == 409


def test_an_exact_email_goes_before_one_with_other_capitals(client, erin):
    execute_query("INSERT INTO users (username, email, password) VALUES (?, ?, ?)", ('older', 'erin@example.com', 'x'), commit=True)
    from utils import find_user_by_email
    assert find_user_by_email('erin@example.com', 'username')['username'] == 'older'
    assert find_user_by_email('Erin@example.com', 'username')['username'] == 'erin'


def test_email_text_cannot_carry_html():
    _, html = mailer._letter('<b>x</b>', 'Title', 'Text')
    assert '<b>' not in html


def test_a_mistyped_address_at_sign_up_does_not_stop_password_resets(client, monkeypatch):
    monkeypatch.setenv('RESEND_API_KEY', 'key')
    thread = MagicMock(side_effect=lambda target, daemon: MagicMock(start=target))
    with _resend(ok=False), patch('services.mailer.threading.Thread', thread):
        mailer.send_in_background(mailer.send_email, 'typo@exmaple', 'Hello', 'Text')
    del mailer._background.on
    assert mailer.can_send_email()


# --- Brevo ---

def _brevo(*senders, ok=True):
    answer = MagicMock(ok=ok, status_code=200 if ok else 401, text='no',
                       json=lambda: {'senders': [{'email': email, 'active': active} for email, active in senders]})
    return patch('services.mailer.requests.get', return_value=answer)


def test_brevo_sends_from_the_confirmed_address(client, erin, monkeypatch):
    monkeypatch.setenv('BREVO_API_KEY', ' key\n')
    with _brevo(('new@gmail.com', False), ('me@gmail.com', True)), _resend() as post:
        assert _forgot(client).status_code == 200
    assert post.call_args.args == ('https://api.brevo.com/v3/smtp/email',)
    assert post.call_args.kwargs['headers']['api-key'] == 'key'
    sent = post.call_args.kwargs['json']
    assert (sent['sender']['email'], sent['to']) == ('me@gmail.com', [{'email': 'Erin@example.com'}])
    assert '/reset-password/' in sent['textContent'] and '/reset-password/' in sent['htmlContent']


def test_brevo_prefers_the_sites_own_domain(monkeypatch):
    monkeypatch.setenv('BREVO_API_KEY', 'key')
    with _brevo(('me@gmail.com', True), ('no-reply@getfintrack.tech', True)):
        assert mailer.brevo_sender() == 'no-reply@getfintrack.tech'


@pytest.mark.parametrize('answer', [{'ok': False}, {}])
def test_a_wrong_key_or_no_sender_is_said_to_the_first_person_already(client, erin, monkeypatch, answer):
    monkeypatch.setenv('BREVO_API_KEY', 'key')
    with _brevo(**answer):
        assert [_forgot(client).status_code, _forgot(client, 'nobody@example.com').status_code] == [503, 503]


def test_brevo_takes_over_when_resend_refuses(monkeypatch):
    monkeypatch.setenv('RESEND_API_KEY', 'unverified')
    monkeypatch.setenv('BREVO_API_KEY', 'key')
    answers = [MagicMock(ok=False, status_code=403, text='no'), MagicMock(ok=True)]
    with _brevo(('me@gmail.com', True)), patch('services.mailer.requests.post', side_effect=answers):
        assert mailer.send_email('a@example.com', 'Hello', 'Text')
    assert mailer.can_send_email()


def test_messages_go_to_the_brevo_sender_without_a_support_address(client, monkeypatch):
    monkeypatch.delenv('SUPPORT_EMAIL', raising=False)
    monkeypatch.setenv('BREVO_API_KEY', 'key')
    with _brevo(('me@gmail.com', True)), _resend() as post:
        assert client.post('/api/contact', json={'email': 'visitor@example.com', 'message': 'Hello'}).status_code == 200
    assert post.call_args.kwargs['json']['to'] == [{'email': 'me@gmail.com'}]


# --- A mail service that doesn't answer ---

def test_a_silent_mail_service_does_not_keep_people_waiting(client, erin, monkeypatch):
    monkeypatch.setenv('RESEND_API_KEY', 'key')
    monkeypatch.setattr(mailer, 'TIME_LIMIT', 0.2)
    waiting = threading.Event()
    with patch('services.mailer.requests.post', side_effect=lambda *a, **k: waiting.wait(5)):
        started = time.monotonic()
        monkeypatch.setenv('SUPPORT_EMAIL', 'me@example.com')
        response = client.post('/api/contact', json={'email': 'visitor@example.com', 'message': 'Hello'})
        assert time.monotonic() - started < 3
        waiting.set()
    assert response.status_code == 503


def test_every_server_process_knows_that_email_fails(monkeypatch):
    monkeypatch.setenv('RESEND_API_KEY', 'wrong')
    with _resend(ok=False):
        assert not mailer.send_email('a@example.com', 'Hello', 'Text')
    check = ('from services import mailer; import sys; mailer.FAILURE_NOTE = sys.argv[1]; print(mailer.can_send_email())')
    other = subprocess.run([sys.executable, '-c', check, mailer.FAILURE_NOTE], capture_output=True, text=True)
    assert other.stdout.strip() == 'False', other.stderr
    os.utime(mailer.FAILURE_NOTE, (0, 0))
    assert mailer.can_send_email()  # Tried again after a few minutes
