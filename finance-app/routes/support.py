import os
from html import escape

from flask import Blueprint, request, jsonify, current_app

from app_extensions import limiter
from services.mailer import brevo_sender
from utils import execute_query, get_current_user, login_required, send_email_with_reason, validate_email_address

support_bp = Blueprint('support', __name__)

MAX_MESSAGE_LENGTH = 2000


def _support_rate_limit_key():
    user = get_current_user()
    return f"support:{user['user_id'] if user else request.remote_addr}"


def _send_to_inbox(subject, sender, message):
    """Email a message to the site's own mailbox and return the response for the browser"""
    message = str(message or '').strip()
    if not message:
        return jsonify({'success': False, 'message': 'Please write a message'}), 400
    if len(message) > MAX_MESSAGE_LENGTH:
        return jsonify({'success': False, 'message': f'Please keep it under {MAX_MESSAGE_LENGTH} characters'}), 400

    inbox = os.getenv('SUPPORT_EMAIL') or os.getenv('EMAIL_FROM') or os.getenv('EMAIL_USER') or brevo_sender()
    sent = False
    if inbox:
        body = f"From: {sender}\n\n{message}"
        sent, reason = send_email_with_reason(
            inbox, subject, body, f"<pre style=\"white-space: pre-wrap\">{escape(body)}</pre>"
        )
        if not sent:
            current_app.logger.error(f"Support email failed: {reason}")
    else:
        current_app.logger.error("Support email failed: no SUPPORT_EMAIL is set")

    if not sent:
        return jsonify({'success': False, 'message': 'Your message could not be sent. Please try again later.'}), 503
    return jsonify({'success': True, 'message': 'Message sent. We will reply by email.'})


@support_bp.route('/api/support', methods=['POST'])
@login_required
@limiter.limit("5 per hour", key_func=_support_rate_limit_key)
def contact_support():
    """Message from a logged-in user"""
    user = execute_query("SELECT username, email FROM users WHERE id = ?", (request.user_id,), fetch_one=True)
    data = request.get_json(silent=True) or {}
    return _send_to_inbox('FinTrack support request', f"{user['username']} ({user['email']})", data.get('message'))


@support_bp.route('/api/contact', methods=['POST'])
@limiter.limit("5 per hour")
def contact_from_visitor():
    """Message from someone who isn't logged in, or can't log in"""
    data = request.get_json(silent=True) or {}
    email = str(data.get('email') or '').strip()
    valid, _ = validate_email_address(email)
    if not valid:
        return jsonify({'success': False, 'message': 'Please enter a valid email address'}), 400
    return _send_to_inbox('FinTrack contact form', f"{email} (not verified)", data.get('message'))
