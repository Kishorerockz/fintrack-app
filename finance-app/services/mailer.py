"""Sends the site's emails: through Resend, Brevo or SendGrid when a key is set, otherwise over SMTP.

Render's free plan blocks the SMTP ports, so the live site needs one of the services. Resend needs
DNS records for the site's domain. Brevo can also send from a confirmed address such as Gmail.
"""
import logging
import os
import smtplib
import socket
import tempfile
import threading
import time
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from html import escape

import requests

logger = logging.getLogger(__name__)

SITE_URL = 'https://getfintrack.tech'
RESEND_FROM = 'FinTrack <no-reply@getfintrack.tech>'
BREVO_API = 'https://api.brevo.com/v3'
TIMEOUT = 10  # Seconds for one answer of a mail service
TIME_LIMIT = 20  # Seconds for everything. Someone is waiting for the page to answer.
RECHECK_AFTER = 300
# A file, because the server runs several processes and all of them have to know
FAILURE_NOTE = os.path.join(tempfile.gettempdir(), 'fintrack-email-failed')

_smtp_check = {'at': None, 'ok': False}
_brevo_check = {'at': None, 'sender': None}
_background = threading.local()


def _is_live():
    return os.getenv('FLASK_ENV') == 'production' or bool(os.getenv('RENDER'))


def site_url():
    """Where links in emails point to"""
    return (os.getenv('FRONTEND_URL') or (SITE_URL if _is_live() else 'http://localhost:5173')).rstrip('/')


def _smtp_attempts():
    port = int(os.getenv('EMAIL_PORT') or 587)
    # The two standard ports stand in for each other
    return {465: [465, 587], 587: [587, 465]}.get(port, [port])


def _smtp_reachable():
    now = time.monotonic()
    if _smtp_check['at'] is None or now - _smtp_check['at'] > RECHECK_AFTER:
        host = os.getenv('EMAIL_HOST') or 'smtp.gmail.com'
        ok = False
        for port in _smtp_attempts():
            try:
                socket.create_connection((host, port), timeout=4).close()
                ok = True
                break
            except OSError as error:
                logger.error('Mail server %s:%s cannot be reached: %s', host, port, error)
        _smtp_check.update(at=now, ok=ok)
    return _smtp_check['ok']


def brevo_sender():
    """The address Brevo may send from, or None. The site's own domain goes first once it is set up there."""
    if not os.getenv('BREVO_API_KEY'):
        return None
    now = time.monotonic()
    if _brevo_check['at'] is None or now - _brevo_check['at'] > RECHECK_AFTER:
        sender = None
        try:
            response = requests.get(f'{BREVO_API}/senders', headers=_brevo_headers(), timeout=TIMEOUT)
            if not response.ok:
                raise RuntimeError(f'{response.status_code}: {response.text[:300]}')
            senders = [s['email'] for s in response.json().get('senders') or [] if s.get('active', True)]
            own = [email for email in senders if email.lower().endswith('@' + SITE_URL.split('//')[1])]
            sender = next(iter(own + senders), None)
            if not sender:
                logger.error('Brevo has no confirmed sender. Add one under Senders.')
        except Exception as error:
            logger.error('Brevo cannot be used: %s', error)
        _brevo_check.update(at=now, sender=sender)
    return _brevo_check['sender']


def _note_failure():
    try:
        with open(FAILURE_NOTE, 'w'):
            pass
    except OSError as error:
        logger.error('Could not note that email fails: %s', error)


def _forget_failure():
    try:
        os.remove(FAILURE_NOTE)
    except OSError:
        pass


def _failed_recently():
    try:
        return time.time() - os.path.getmtime(FAILURE_NOTE) < RECHECK_AFTER
    except OSError:
        return False


def can_send_email():
    """Whether emails can go out right now. Says nothing about who they would go to."""
    if _failed_recently():
        return False
    if os.getenv('RESEND_API_KEY') or os.getenv('SENDGRID_API_KEY') or brevo_sender():
        return True
    if not (os.getenv('EMAIL_USER') and os.getenv('EMAIL_PASSWORD')):
        logger.error('No email is set up. Set RESEND_API_KEY or BREVO_API_KEY.')
        return False
    return _smtp_reachable()


def _send_with_resend(to_email, subject, text, html):
    response = requests.post(
        'https://api.resend.com/emails',
        headers={'Authorization': f"Bearer {os.environ['RESEND_API_KEY'].strip()}", 'User-Agent': 'fintrack-server'},
        json={'from': os.getenv('RESEND_FROM') or RESEND_FROM, 'to': [to_email], 'subject': subject,
              'text': text, **({'html': html} if html else {})},
        timeout=TIMEOUT,
    )
    if not response.ok:
        raise RuntimeError(f'Resend answered {response.status_code}: {response.text[:300]}')


def _brevo_headers():
    return {'api-key': os.environ['BREVO_API_KEY'].strip(), 'accept': 'application/json'}


def _send_with_brevo(to_email, subject, text, html):
    sender = brevo_sender()
    if not sender:
        raise RuntimeError('Brevo has no confirmed sender, or refused the key')
    response = requests.post(
        f'{BREVO_API}/smtp/email', headers=_brevo_headers(), timeout=TIMEOUT,
        json={'sender': {'name': 'FinTrack', 'email': sender}, 'to': [{'email': to_email}], 'subject': subject,
              'textContent': text, **({'htmlContent': html} if html else {})},
    )
    if not response.ok:
        raise RuntimeError(f'Brevo answered {response.status_code}: {response.text[:300]}')


def _send_with_sendgrid(to_email, subject, text, html):
    from sendgrid import SendGridAPIClient
    from sendgrid.helpers.mail import Mail

    sender = os.getenv('EMAIL_FROM') or os.getenv('EMAIL_USER')
    message = Mail(from_email=sender, to_emails=to_email, subject=subject, plain_text_content=text, html_content=html)
    service = SendGridAPIClient(os.getenv('SENDGRID_API_KEY'))
    service.client.timeout = TIMEOUT  # It waits forever otherwise
    status = service.send(message).status_code
    if not 200 <= status < 300:
        raise RuntimeError(f'SendGrid answered {status}')


def _send_with_smtp(to_email, subject, text, html):
    host = os.getenv('EMAIL_HOST') or 'smtp.gmail.com'
    user, password = os.getenv('EMAIL_USER'), os.getenv('EMAIL_PASSWORD')
    if not (user and password):
        raise RuntimeError('Email is not set up')
    if not _smtp_reachable():
        raise RuntimeError('The mail server cannot be reached')

    message = MIMEMultipart('alternative')
    message['From'] = os.getenv('EMAIL_FROM') or user
    message['To'] = to_email
    message['Subject'] = subject
    message.attach(MIMEText(text, 'plain'))
    if html:
        message.attach(MIMEText(html, 'html'))

    error = None
    for port in _smtp_attempts():
        try:
            with (smtplib.SMTP_SSL if port == 465 else smtplib.SMTP)(host, port, timeout=TIMEOUT) as server:
                if port != 465:
                    server.starttls()
                server.login(user, password)
                server.send_message(message)
            return
        except (OSError, smtplib.SMTPException) as failure:
            error = failure
    raise RuntimeError(f'{type(error).__name__}: {error}')


def send_email_with_reason(to_email, subject, plain_body, html_body=None):
    """Send an email. Returns (sent, reason), after TIME_LIMIT seconds at the latest."""
    services = (('RESEND_API_KEY', _send_with_resend), ('BREVO_API_KEY', _send_with_brevo), ('SENDGRID_API_KEY', _send_with_sendgrid))
    ways = [send for key, send in services if os.getenv(key)]
    if not ways or os.getenv('EMAIL_PASSWORD'):
        ways.append(_send_with_smtp)

    sent, reasons = [], []

    def run():
        for send in ways:
            try:
                send(to_email, subject, plain_body, html_body)
                sent.append(send)
                _forget_failure()
                return
            except Exception as error:
                reasons.append(str(error))
                logger.error('Email not sent: %s', error)

    thread = threading.Thread(target=run, daemon=True)
    thread.start()
    thread.join(TIME_LIMIT)
    if sent:
        return True, 'Email sent'
    if thread.is_alive():
        reasons.append(f'No answer within {TIME_LIMIT} seconds')
        logger.error('Email not sent: %s', reasons[-1])
    if not getattr(_background, 'on', False):
        _note_failure()
    return False, '; '.join(reasons)


def send_email(to_email, subject, plain_body, html_body=None):
    return send_email_with_reason(to_email, subject, plain_body, html_body)[0]


def _letter(name, title, text, button=None, code=None, footer=''):
    """The one design all emails share. Returns (text, html). Styles are inline: mail apps drop the rest."""
    plain = f'Hi {name},\n\n{text}\n\n'
    action = ''
    if button:
        label, link = button
        plain += f'{label}: {link}\n\n'
        action = (
            f'<p style="margin:28px 0"><a href="{escape(link)}" style="display:inline-block;padding:13px 26px;'
            f'background:#1f3a8a;color:#ffffff;text-decoration:none;border-radius:4px;font-weight:bold">{escape(label)}</a></p>'
            f'<p style="font-size:13px;color:#5c5358">If the button does not work, open this link:<br>'
            f'<a href="{escape(link)}" style="color:#1f3a8a;word-break:break-all">{escape(link)}</a></p>'
        )
    if code:
        plain += f'{code}\n\n'
        action = (f'<p style="margin:28px 0;padding:18px;border:1px solid #d9cfd3;font-size:30px;font-weight:bold;'
                  f'letter-spacing:6px;text-align:center">{escape(str(code))}</p>')
    html = f"""<!DOCTYPE html>
<html><body style="margin:0;padding:24px 12px;background:#f4f1f2;font-family:Arial,sans-serif;font-size:16px;line-height:1.6;color:#231a1e">
<table role="presentation" width="100%" cellpadding="0" cellspacing="0" style="max-width:560px;margin:0 auto;background:#ffffff">
<tr><td style="padding:20px 32px;background:#7d1a2e;color:#ffffff;font-size:20px;font-weight:bold;border-bottom:3px dashed #f3c14b">FinTrack</td></tr>
<tr><td style="padding:32px">
<h1 style="margin:0 0 16px;font-size:24px;line-height:1.3">{escape(title)}</h1>
<p>Hi {escape(name)},</p><p>{escape(text)}</p>{action}
<p style="margin-top:28px;font-size:13px;color:#5c5358">{escape(footer)}</p>
</td></tr></table></body></html>"""
    return f'{plain}{footer}\n\nFinTrack\n{SITE_URL}\n', html


def send_in_background(send, *args):
    """
    Send an email without making the person wait for it.
    A failure here is not remembered: a mistyped address at sign-up must not stop password resets for everyone.
    """
    def run():
        _background.on = True
        try:
            send(*args)
        except Exception:
            logger.exception('An email could not be sent')
    threading.Thread(target=run, daemon=True).start()


def send_verification_email(email, username, token):
    link = f'{site_url()}/verify-email?token={token}'
    text, html = _letter(username, 'Confirm your email address',
                         'Thanks for joining FinTrack. Confirm that this is your email address. The link works for 24 hours.',
                         button=('Confirm my email', link), footer="If you didn't sign up, you can ignore this email.")
    return send_email(email, 'Confirm your FinTrack email address', text, html)


def send_code_email(email, username, code):
    text, html = _letter(username, 'Your code', 'Enter this code to continue. It works for 15 minutes.', code=code,
                         footer="If you didn't ask for a code, you can ignore this email.")
    return send_email(email, 'Your FinTrack code', text, html)


def send_password_reset_email(email, username, token):
    """Returns (sent, reason)"""
    link = f'{site_url()}/reset-password/{token}'
    text, html = _letter(username, 'Set a new password',
                         'You asked to reset your FinTrack password. The link works once, for 1 hour.',
                         button=('Set a new password', link),
                         footer="If you didn't ask for this, you can ignore this email. Your password stays the same.")
    return send_email_with_reason(email, 'Reset your FinTrack password', text, html)
