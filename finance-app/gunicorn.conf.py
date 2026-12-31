import multiprocessing
import os

# Gunicorn Production Configuration

# Bind to 0.0.0.0 for Docker compatibility
bind = "0.0.0.0:5000"

# Worker tuning
# Rule of thumb: (2 x num_cores) + 1
workers = int(os.getenv('GUNICORN_WORKERS', multiprocessing.cpu_count() * 2 + 1))
worker_class = 'gthread'
threads = 4
timeout = 120
keepalive = 5

# Logging
accesslog = "-"  # Log to stdout
errorlog = "-"   # Log to stderr
loglevel = os.getenv('LOG_LEVEL', 'info').lower()

# Security & Reliability
limit_request_line = 4094
limit_request_fields = 100
limit_request_field_size = 8190

# Preload app for memory efficiency
preload_app = True

# Restart workers periodically to prevent memory leaks
max_requests = 1000
max_requests_jitter = 50
