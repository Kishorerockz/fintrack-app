from flask import Blueprint, jsonify, request

from app_extensions import limiter
from services import alert_log, push
from utils import login_required

push_bp = Blueprint('push', __name__)


def _alert_ids():
    ids = (request.get_json(silent=True) or {}).get('ids')
    return [i for i in ids if isinstance(i, str) and 0 < len(i) <= 700][:200] if isinstance(ids, list) else []


@push_bp.route('/api/alerts/read', methods=['POST'])
@login_required
def read_alerts():
    alert_log.mark(request.user_id, _alert_ids(), 'read')
    return jsonify({'success': True})


@push_bp.route('/api/alerts/dismiss', methods=['POST'])
@login_required
def dismiss_alerts():
    alert_log.mark(request.user_id, _alert_ids(), 'dismissed')
    return jsonify({'success': True})


@push_bp.route('/api/push/key', methods=['GET'])
@login_required
def push_key():
    return jsonify({'key': push.public_key()})


@push_bp.route('/api/push/device', methods=['POST'])
@login_required
@limiter.limit('30 per hour')
def add_device():
    data = request.get_json(silent=True) or {}
    keys = data.get('keys') if isinstance(data.get('keys'), dict) else {}
    values = [data.get('endpoint'), keys.get('p256dh'), keys.get('auth')]
    if not all(isinstance(v, str) and 0 < len(v) <= 1000 for v in values) or not push.is_push_address(values[0]):
        return jsonify({'success': False, 'message': 'This browser cannot receive notifications'}), 400
    language = data.get('language') if data.get('language') in ('ta', 'hi') else 'en'
    push.add_device(request.user_id, *values, language, (request.headers.get('X-Timezone') or '')[:64])
    return jsonify({'success': True})


@push_bp.route('/api/push/device', methods=['DELETE'])
@login_required
def remove_device():
    push.remove_device(request.user_id, str((request.get_json(silent=True) or {}).get('endpoint')))
    return jsonify({'success': True})


@push_bp.route('/api/push/test', methods=['POST'])
@login_required
@limiter.limit('10 per hour')
def test_push():
    data = request.get_json(silent=True) or {}
    title, body = (str(data.get(field) or 'FinTrack')[:200] for field in ('title', 'body'))
    results = [push.send(d, title, body, '/dashboard', 'test') for d in push.devices(request.user_id) if d['endpoint'] == data.get('endpoint')]
    return jsonify({'success': any(results)})
