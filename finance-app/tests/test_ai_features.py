import pytest
import sqlite3
from utils import get_db_connection, sql
import json
from datetime import datetime, timedelta

# Try importing psycopg2 for error handling
try:
    import psycopg2
    IntegrityError = (sqlite3.IntegrityError, psycopg2.IntegrityError)
except ImportError:
    IntegrityError = sqlite3.IntegrityError

def test_ai_predictions_and_anomalies(client, app, auth_headers):
    # Setup: Create user and add historical expenses
    with app.app_context():
        conn = get_db_connection()
        c = conn.cursor()
        
        # Determine the user_id created by the auth_headers fixture
        c.execute(sql("SELECT id FROM users WHERE username = 'testuser'"))
        user_row = c.fetchone()
        
        if user_row:
            user_id = user_row[0]
        else:
            # Fallback if somehow not created
            try:
                query = sql("INSERT INTO users (username, email, password, currency) VALUES (?, ?, ?, ?)")
                c.execute(query, ('testuser', 'test@example.com', 'hashed_pw', 'INR'))
                conn.commit()
                c.execute(sql("SELECT id FROM users WHERE username = 'testuser'"))
                user_id = c.fetchone()[0]
            except IntegrityError:
                conn.rollback()
                c.execute(sql("SELECT id FROM users WHERE username = 'testuser'"))
                user_id = c.fetchone()[0]
                
        # Clear existing expenses for this user to have clean slate
        c.execute(sql("DELETE FROM expenses WHERE user_id = ?"), (user_id,))
        
        # Add 5 months of history for 'Food' category (min req: 4 months, 5 txns)
        today = datetime.now()
        month1 = today - timedelta(days=120)
        month2 = today - timedelta(days=90)
        month3 = today - timedelta(days=60)
        month4 = today - timedelta(days=30)
        month5 = today - timedelta(days=5)
        
        insert_query = sql("INSERT INTO expenses (user_id, amount, category, date, note) VALUES (?, ?, ?, ?, ?)")
        
        c.execute(insert_query, (user_id, 5000, 'Food', month1.strftime('%Y-%m-%d %H:%M:%S'), 'Food 1'))
        c.execute(insert_query, (user_id, 5200, 'Food', month2.strftime('%Y-%m-%d %H:%M:%S'), 'Food 2'))
        c.execute(insert_query, (user_id, 4900, 'Food', month3.strftime('%Y-%m-%d %H:%M:%S'), 'Food 3'))
        c.execute(insert_query, (user_id, 5100, 'Food', month4.strftime('%Y-%m-%d %H:%M:%S'), 'Food 4'))
        c.execute(insert_query, (user_id, 5050, 'Food', month5.strftime('%Y-%m-%d %H:%M:%S'), 'Food 5'))
                  
        conn.commit()
        conn.close()
        
    # Test Predictions
    response = client.get('/api/predictions', headers=auth_headers)
    print("PREDICTIONS RESPONSE:", response.status_code, response.get_data(as_text=True))
    assert response.status_code == 200
    data = response.get_json()
    assert 'predictions' in data
    predictions = data['predictions']
    
    found_food = False
    for p in predictions:
        if p['category'] == 'Food':
            found_food = True
            print(f"Predicted Food: {p['predicted_amount']}")
            assert 4000 < p['predicted_amount'] < 6000
            
    assert found_food
    
    # Test Anomalies
    with app.app_context():
        conn = get_db_connection()
        c = conn.cursor()
        c.execute(sql("INSERT INTO expenses (user_id, amount, category, date, note) VALUES (?, ?, ?, ?, ?)"),
                  (user_id, 15000, 'Food', datetime.now().strftime('%Y-%m-%d %H:%M:%S'), 'Expensive Food'))
        conn.commit()
        conn.close()
        
    response = client.get('/api/alerts', headers=auth_headers)
    assert response.status_code == 200
    data = response.get_json()
    alerts = data['alerts']
    
    found_anomaly = False
    for alert in alerts:
        if 'Unusual Spending Detected' in alert['title'] and 'Food' in alert['message']:
            found_anomaly = True
            
    assert found_anomaly
            
    assert found_anomaly

if __name__ == "__main__":
    print("Run with pytest: pytest tests/test_ai_features.py")
