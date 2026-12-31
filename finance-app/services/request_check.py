"""One check of every JSON request, so a wrong kind of value gets a clear answer instead of an error page"""
from flask import request

from utils import AmountError

MAX_NOTE = 2000
MAX_NAME = 200

# Fields that are text wherever they are used, with the longest value allowed
TEXT_FIELDS = {
    **dict.fromkeys(('name', 'full_name', 'username', 'email', 'identifier', 'category', 'source', 'type',
                     'entity_name', 'asset_name', 'asset_symbol', 'asset_type', 'product_name', 'payment_method',
                     'period', 'frequency', 'priority', 'status', 'currency', 'from_currency', 'to_currency',
                     'emoji', 'color', 'occupation', 'date', 'start_date', 'end_date', 'deadline', 'next_due_date'), MAX_NAME),
    **dict.fromkeys(('note', 'notes', 'description'), MAX_NOTE),
    **dict.fromkeys(('password', 'current_password', 'new_password', 'old_password', 'api_key'), 1000),
    'message': 10000,
}


class RequestError(AmountError):
    """A request that can't be used. The app answers 400 with its message."""


def _check_fields(data):
    for field, limit in TEXT_FIELDS.items():
        value = data.get(field)
        if value is None:
            continue
        label = field.replace('_', ' ').capitalize()
        if not isinstance(value, str):
            raise RequestError(f'{label} must be text')
        if '\x00' in value:
            raise RequestError(f'{label} contains a character that is not allowed')
        if len(value) > limit:
            raise RequestError(f'{label} is too long. Use at most {limit} characters.')


def check_json_request():
    if request.endpoint == 'phone.receive':
        return  # A phone automation can send broken JSON around a readable message
    if request.method not in ('POST', 'PUT', 'PATCH', 'DELETE') or not request.is_json or not request.get_data(cache=True):
        return
    data = request.get_json(silent=True)
    if data is None and request.get_data().strip() == b'null':
        return
    if not isinstance(data, dict):
        raise RequestError('The request could not be read')
    _check_fields(data)
