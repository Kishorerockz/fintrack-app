from flask_bcrypt import Bcrypt
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from flask import request
from flask_compress import Compress
from flask_sqlalchemy import SQLAlchemy
from flask_caching import Cache
import os

# Initialize extensions (unbound to app)
db = SQLAlchemy()
bcrypt = Bcrypt()
compress = Compress()
cache = Cache()

def get_visitor_ip():
    """
    Address that rate limits count against. On Render every request arrives from a proxy,
    so remote_addr is the same for all visitors. Cloudflare sets CF-Connecting-IP itself and
    replaces any value a visitor sends; elsewhere the header can be forged and is ignored.
    """
    if os.getenv('RENDER'):
        return request.headers.get('CF-Connecting-IP') or get_remote_address()
    return get_remote_address()

limiter = Limiter(
    key_func=get_visitor_ip,
    default_limits=[os.getenv('RATELIMIT_DEFAULT', '2000 per hour;500 per minute')],
    storage_uri=os.getenv('RATELIMIT_STORAGE_URL', 'memory://')
)
