import json
from unittest.mock import patch

def test_register(client):
    with patch('routes.auth.validate_email_address', return_value=(True, "")):
        response = client.post('/api/register', json={
            "username": "newuser",
            "email": "new@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!"
        })
    assert response.status_code == 200 or response.status_code == 201
    data = response.get_json()
    assert data.get('success') == True or b"Account created successfully" in response.data

def test_login(client):
    # Register first (with email validation bypassed)
    with patch('routes.auth.validate_email_address', return_value=(True, "")):
        reg_response = client.post('/api/register', json={
            "username": "loginuser",
            "email": "login@example.com",
            "password": "Password123!",
            "confirm_password": "Password123!"
        })
    
    # Verify registration succeeded
    reg_data = reg_response.get_json()
    assert reg_response.status_code in (200, 201), f"Registration failed: {reg_data}"

    # Then login
    response = client.post('/api/login', json={
        "username": "loginuser",
        "password": "Password123!"
    })
    assert response.status_code == 200, f"Login failed: {response.get_json()}"
    data = response.get_json()
    assert data.get('success') == True

def test_dashboard_access_unauthorized(client):
    response = client.get('/api/dashboard')
    assert response.status_code == 401
