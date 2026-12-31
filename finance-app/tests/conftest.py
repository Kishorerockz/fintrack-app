import pytest
import sys
import os
import tempfile
import sqlite3
from unittest.mock import patch

# Add the project root to the python path
sys.path.append(os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

from app_api import app as flask_app, init_db
from app_extensions import db, limiter

@pytest.fixture(autouse=True)
def no_background_emails():
    """Sign-up sends an email in its own thread, which could outlive the test and reach the network"""
    with patch('routes.auth.send_in_background') as send:
        yield send

@pytest.fixture(autouse=True)
def fresh_email_checks(tmp_path, monkeypatch):
    """What one test finds out about the mail services must not reach the next"""
    from services import mailer
    monkeypatch.setattr(mailer, 'FAILURE_NOTE', str(tmp_path / 'email-failed'))
    mailer._smtp_check['at'] = mailer._brevo_check['at'] = None
    yield
    mailer._smtp_check['at'] = mailer._brevo_check['at'] = None

@pytest.fixture
def app():
    # Create a temporary database file
    db_fd, db_path = tempfile.mkstemp()
    
    flask_app.config.update({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
        "WTF_CSRF_ENABLED": False,
        'RATELIMIT_ENABLED': False  # Disable rate limiting in tests
    })
    
    limiter.enabled = False

    # Mock utils.get_db_connection to use our temp db
    # We need to mock it where it's used/imported. 
    # Since app_api imports it from utils, and routes import it from utils.
    # We should mock 'utils.get_db_connection' directly.
    
    with patch('utils.get_db_connection') as mock_db_conn:
        def get_test_db_connection():
            conn = sqlite3.connect(db_path)
            conn.row_factory = sqlite3.Row
            return conn
            
        mock_db_conn.side_effect = get_test_db_connection
        
        # Initialize the database using the app's init_db function (Raw SQL)
        # We need to make sure init_db uses our mocked connection.
        # Since we patched 'utils.get_db_connection', assuming init_db calls utils.get_db_connection, it should work.
        # However, init_db is in app_api.py. Let's check imports.
        # app_api imports get_db_connection from utils.
        # So patching utils.get_db_connection should work if imports are generic.
        # IMPORTANT: If app_api did "from utils import get_db_connection", we might need to patch "app_api.get_db_connection".
        # But let's try patching utils.get_db_connection first as it's the source.
        
        # We also need to patch it in routes.
        # It's safer to patch 'utils.get_db_connection' globally if possible, or patch where it is used.
        # Since we are using 'with patch(...)', it patches it in the utils module, so anyone importing it *after* patch (or re-accessing it) might see it.
        # But 'from utils import get_db_connection' executes at import time.
        # So we likely need to patch 'app_api.get_db_connection' AND 'routes.auth.get_db_connection' etc.
        # OR, better: We define a fixture that mocks these.
        
        pass

    # A better approach for the fixture:
    # 1. Start the patcher for 'utils.get_db_connection' (target the function implementation itself)
    #    This is tricky if other modules already did 'from utils import get_db_connection'.
    #    The 'from X import Y' syntax binds Y to the local namespace. Patching X.Y doesn't update the local Y.
    
    # So we need to patch:
    # 1. app_api.get_db_connection
    # 2. routes.auth.get_db_connection
    # 3. routes.expenses.get_db_connection
    # etc.
    
    # PROTIP: If we modify utils.py to allow overriding the DB path dynamically, that's cleaner.
    # But let's try patching.
    
    return flask_app

@pytest.fixture
def client_with_db():
    db_fd, db_path = tempfile.mkstemp()
    flask_app.config.update({
        "TESTING": True,
        "SQLALCHEMY_DATABASE_URI": f"sqlite:///{db_path}",
        "WTF_CSRF_ENABLED": False
    })

    # Define the mock connection factory
    def get_test_connection():
        conn = sqlite3.connect(db_path)
        conn.row_factory = sqlite3.Row
        return conn

    # Patch ALL locations where get_db_connection is imported
    # This is tedious but necessary given the import style
    patches = [
        patch('utils.get_db_connection', side_effect=get_test_connection),
        patch('app_api.get_db_connection', side_effect=get_test_connection),
        patch('routes.auth.get_db_connection', side_effect=get_test_connection),
        patch('routes.expenses.get_db_connection', side_effect=get_test_connection),
        patch('routes.dashboard.get_db_connection', side_effect=get_test_connection),
        patch('routes.settings.get_db_connection', side_effect=get_test_connection),
        patch('routes.exchange.get_db_connection', side_effect=get_test_connection),
        patch('routes.investments.get_db_connection', side_effect=get_test_connection),
        patch('routes.ai.get_db_connection', side_effect=get_test_connection),
        patch('services.database.get_db_connection', side_effect=get_test_connection),
        patch('test_ai_features.get_db_connection', side_effect=get_test_connection, create=True),
        
        # Patch USING_POSTGRES to False 
        patch('utils.USING_POSTGRES', False),
    ]
    
    for p in patches:
        p.start()
        
    with flask_app.app_context():
        # Initialize Schema
        # We call init_db() from app_api. Since we patched app_api.get_db_connection, it uses our test db.
        init_db()
        
        # Also init SQLAlchemy for models if needed
        db.create_all()
        
        yield flask_app.test_client()
        
    # Cleanup
    for p in patches:
        p.stop()
        
    # Force garbage collection to close lingering sqlite3 connections on Windows
    import gc
    gc.collect()
    
    try:
        os.close(db_fd)
        os.remove(db_path)
    except PermissionError:
        pass # Ignore specific Windows lock issues if GC doesn't catch it immediately

@pytest.fixture
def client(client_with_db):
    return client_with_db

@pytest.fixture
def auth_headers(client):
        # Register and login a test user
        reg_response = client.post('/api/register', json={
            "username": "testuser",
            "email": "test@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!"
        })
        
        response = client.post('/api/login', json={
            "username": "testuser",
            "password": "Password123!"
        })
        data = response.get_json()
        token = data.get('access_token') if data else None
        return {'Authorization': f'Bearer {token}'}
