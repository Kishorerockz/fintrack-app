
import pytest
from flask import session
from unittest.mock import patch, MagicMock

def test_get_exchange_rates_no_auth(client):
    """Test getting rates without login"""
    response = client.get('/api/exchange-rates/USD')
    assert response.status_code == 401

def test_get_exchange_rates_success(client, auth_headers):
    """Test getting rates with valid login"""
    # Mock settings.fetch_exchange_rates to avoid external API calls
    with patch('routes.exchange.fetch_exchange_rates') as mock_fetch:
        mock_fetch.return_value = {'EUR': 0.9, 'GBP': 0.8}
        
        response = client.get('/api/exchange-rates/USD', headers=auth_headers)
        assert response.status_code == 200
        data = response.get_json()
        assert 'rates' in data
        assert data['rates']['EUR'] == 0.9

def test_get_exchange_rates_failure(client, auth_headers):
    """Test getting rates when fetch fails"""
    with patch('routes.exchange.fetch_exchange_rates') as mock_fetch:
        mock_fetch.return_value = None
        
        response = client.get('/api/exchange-rates/USD', headers=auth_headers)
        # Should return 500 as per implementation
        assert response.status_code == 500
        assert 'error' in response.get_json()

def test_get_specific_rate(client, auth_headers):
    """Test getting specific rate"""
    with patch('routes.exchange.fetch_exchange_rates') as mock_fetch:
        mock_fetch.return_value = {'EUR': 0.92, 'INR': 83.0}
        
        # Test valid
        response = client.get('/api/exchange-rates/USD/INR', headers=auth_headers)
        assert response.status_code == 200
        assert response.get_json()['rate'] == 83.0
        
        # Test same currency
        response = client.get('/api/exchange-rates/USD/USD', headers=auth_headers)
        assert response.status_code == 200
        assert response.get_json()['rate'] == 1.0

def test_refresh_rates(client, auth_headers):
    """Test forcing refresh"""
    with patch('routes.exchange.fetch_exchange_rates') as mock_fetch:
        mock_fetch.return_value = {'EUR': 0.9}
        
        response = client.post('/api/exchange-rates/refresh', json={'base_currency': 'USD'}, headers=auth_headers)
        assert response.status_code == 200
        assert response.get_json()['success'] == True
