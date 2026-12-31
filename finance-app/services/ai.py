
import numpy as np
import pandas as pd
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from services.money import money_formatter
from utils import to_date, user_now, get_db_connection, sql, execute_query

PREDICTION_MONTHS = 3

def calculate_expense_predictions(user_id):
    """
    Next month's expenses per category: the middle one of up to three whole months that end today.
    The middle one, so something bought once isn't expected again.
    Calendar months don't work here, because the current one isn't over and would count as a cheap one.
    Returns a list of dicts: {'category': str, 'predicted_amount': float, 'confidence': float}
    """
    try:
        today = user_now().date()
        # A month runs up to the same day, so a bill paid on the 1st is in each of them once
        starts = [today - relativedelta(months=n) for n in range(PREDICTION_MONTHS + 1)]
        rows = execute_query("""
            SELECT category, amount, date FROM expenses
            WHERE user_id = ? AND date > ? AND date < ? ORDER BY date
        """, (user_id, starts[-1].isoformat(), (today + timedelta(days=1)).isoformat()), fetch_all=True) or []
        spent = [(row['category'], float(row['amount'] or 0), to_date(row['date'])) for row in rows]
        spent = [row for row in spent if row[2] > starts[-1]]
        if not spent:
            return []

        # A month counts if the user was already writing expenses down when it began
        months = sum(1 for start in starts[1:] if spent[0][2] <= start + timedelta(days=3))
        if months == 0:
            return []  # Less than a month of expenses says nothing about a whole one

        totals = {}
        for category, amount, day in spent:
            for n in range(months):
                if starts[n + 1] < day <= starts[n]:
                    totals.setdefault(category, [0.0] * months)[n] += amount

        predictions = []
        for category, amounts in totals.items():
            usual = float(np.median(amounts))
            if not usual:
                continue
            # Sure when every month was alike, unsure when they differ or there is only one
            spread = float(np.std(amounts)) / usual
            predictions.append({
                'category': category,
                'predicted_amount': round(usual, 2),
                'confidence': 50.0 if months == 1 else round(max(0.0, 1 - spread) * 100, 1),
                'period': 'next_month'
            })

        predictions.sort(key=lambda x: x['predicted_amount'], reverse=True)
        save_predictions_to_db(user_id, predictions)
        return predictions
        
    except Exception as e:
        print(f"Prediction error: {e}")
        return []

def save_predictions_to_db(user_id, predictions):
    try:
        # Clear old predictions
        execute_query(sql("DELETE FROM expense_predictions WHERE user_id = ?"), (user_id,), commit=True)
        
        # Insert new
        for p in predictions:
            execute_query(sql("""
                INSERT INTO expense_predictions (user_id, category, predicted_amount, confidence, period) 
                VALUES (?, ?, ?, ?, ?)
            """), (user_id, p['category'], p['predicted_amount'], p['confidence'], p['period']), commit=True)
            
    except Exception as e:
        print(f"Error saving predictions: {e}")


def detect_anomalies(user_id):
    """
    Detect spending anomalies using Z-score analysis on category history.
    Returns a list of anomalies: {'category': str, 'amount': float, 'usual_amount': float, 'severity': str}
    """
    try:
        # Get all expenses ever
        rows = execute_query(
            sql("SELECT category, amount, date FROM expenses WHERE user_id = ? ORDER BY date DESC"),
            (user_id,),
            fetch_all=True
        )
        
        if not rows:
            return []
            
        df = pd.DataFrame(rows, columns=['category', 'amount', 'date'])
        df['date'] = pd.to_datetime(df['date'])
        
        # Current month's spending
        current_month = user_now().strftime('%Y-%m')
        df['month'] = df['date'].dt.to_period('M')
        
        current_month_data = df[df['month'].astype(str) == current_month]
        if current_month_data.empty:
            return []
            
        anomalies = []
        
        for category in current_month_data['category'].unique():
            # Get historical monthly totals for this category
            cat_history = df[(df['category'] == category) & (df['month'].astype(str) < current_month)]
            
            if cat_history.empty:
                continue
                
            historical_monthly = cat_history.groupby('month')['amount'].sum()
            
            if len(historical_monthly) < 3:
                continue # Need at least 3 months history
                
            mean = historical_monthly.mean()
            std = historical_monthly.std()
            
            if std == 0:
                continue
                
            current_spend = current_month_data[current_month_data['category'] == category]['amount'].sum()
            
            # Calculate Z-score
            z_score = (current_spend - mean) / std
            
            # When a category hardly changes, a few rupees more are already 2 standard deviations
            is_noticeable = current_spend > mean * 1.2 and current_spend - mean >= 200
            if z_score > 2 and is_noticeable:
                severity = 'high' if z_score > 3 else 'medium'
                
                anomalies.append({
                    'category': category,
                    'amount': float(current_spend),
                    'usual_amount': float(mean),
                    'difference': float(current_spend - mean),
                    'z_score': float(z_score),
                    'severity': severity
                })
        
        return anomalies
        
    except Exception as e:
        print(f"Anomaly detection error: {e}")
        return []

ANOMALY_TEXT = "You've spent {0} on {1} this month. You usually spend about {2}."

def generate_smart_notifications(user_id):
    """
    Generate smart notifications based on anomalies and budget status.
    Inserts them into the notifications table.
    """
    try:
        # 1. Check for Anomalies
        anomalies = detect_anomalies(user_id)
        money = money_formatter(user_id)
        current_date_iso = user_now().strftime('%Y-%m-%d')
        
        for anomaly in anomalies:
            # Check if we already alerted this today to avoid spam
            existing = execute_query(sql("""
                SELECT id FROM notifications 
                WHERE user_id = ? AND type = 'anomaly' AND title = 'Unusual Spending Detected' 
                AND message LIKE ? AND created_at LIKE ?
            """), (user_id, f"%{anomaly['category']}%", f"{current_date_iso}%"), fetch_one=True)
            
            if not existing:
                execute_query(sql("""
                    INSERT INTO notifications (user_id, title, message, type, priority, action_url, action_label)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                """), (
                    user_id, 
                    'Unusual Spending Detected', 
                    ANOMALY_TEXT.format(money(anomaly['amount']), anomaly['category'], money(anomaly['usual_amount'])),
                    'anomaly', 
                    'high' if anomaly['severity'] == 'high' else 'medium',
                    '/analytics',
                    'View Details'
                ), commit=True)
                
        # 2. Check Budget (Simplified for now, as Dashboard does it too, but we want persistent notif)
        # ... logic can be added later or copied from routes/ai.py if used there ...
        
    except Exception as e:
        print(f"Error generating smart notifications: {e}")
