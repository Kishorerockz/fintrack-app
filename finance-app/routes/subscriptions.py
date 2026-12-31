from flask import Blueprint, jsonify, session, request
from datetime import datetime, timedelta
from utils import user_now, get_db_connection, sql, login_required, get_db_type, execute_query, get_date_extractor_sql
from collections import defaultdict

subscriptions_bp = Blueprint('subscriptions', __name__)

def _is_recorded_bill(note):
    """Payments of the user's own bills and EMIs are listed on their own, so they aren't "found" again"""
    return str(note or '').strip().lower().startswith(('[recurring]', 'emi: '))

def _detect_subscription_patterns(expenses):
    # Group by mapped merchant name
    merchant_groups = defaultdict(list)
    for exp in expenses:
        merchant = (exp['merchant'] if isinstance(exp, dict) else exp[0]).strip().title()
        if _is_recorded_bill(merchant):
            continue
        amount = exp['amount'] if isinstance(exp, dict) else exp[1]
        date_val = exp['date_str'] if isinstance(exp, dict) else exp[2]
        
        parsed_date = None
        if isinstance(date_val, str):
            try:
                parsed_date = datetime.strptime(date_val[:10], '%Y-%m-%d')
            except ValueError:
                continue
        elif isinstance(date_val, datetime) or hasattr(date_val, 'timetuple'): # datetime.date or datetime.datetime
            if hasattr(date_val, 'date'):
                parsed_date = datetime.combine(date_val.date() if type(date_val) != datetime else date_val.date(), datetime.min.time())
            else: 
                 # if it's already a date object we can create a datetime from it
                 parsed_date = datetime(date_val.year, date_val.month, date_val.day)
        else:
            continue

        merchant_groups[merchant].append({
            'amount': amount,
            'date': parsed_date
        })

        
    detected_subscriptions = []
    
    for merchant, txns in merchant_groups.items():
        if len(txns) < 2:
            continue
            
        # Sort transactions by date descending
        txns.sort(key=lambda x: x['date'], reverse=True)
        
        # Calculate intervals between payments
        intervals = []
        for i in range(len(txns) - 1):
            delta = (txns[i]['date'] - txns[i+1]['date']).days
            intervals.append(delta)
            
        if not intervals:
            continue
            
        # Calculate average interval and variance
        avg_interval = sum(intervals) / len(intervals)
        
        # Calculate average amount and variance
        amounts = [t['amount'] for t in txns]
        avg_amount = sum(amounts) / len(amounts)
        amount_variance = sum((a - avg_amount) ** 2 for a in amounts) / len(amounts)
        
        # A simple heuristic: if intervals are consistent and amounts are similar
        # Threshold: interval variance is small, or it hits specific buckets (like ~30 days, ~7 days)
        # We'll use a simpler check: if average is close to known cycle lengths
        
        is_recurring = False
        cycle = 'Monthly'
        
        # Standard deviation of amount shouldn't be too wild (e.g. less than 20% of avg)
        if (amount_variance ** 0.5) < (avg_amount * 0.2):
            if 25 <= avg_interval <= 35:
                is_recurring = True
                cycle = 'Monthly'
            elif 6 <= avg_interval <= 8:
                is_recurring = True
                cycle = 'Weekly'
            elif 80 <= avg_interval <= 100:
                is_recurring = True
                cycle = 'Quarterly'
            elif 350 <= avg_interval <= 380:
                is_recurring = True
                cycle = 'Yearly'

        if is_recurring:
            # Calculate next expected date
            last_date = txns[0]['date']
            next_date = last_date + timedelta(days=round(avg_interval))
            
            confidence = 'High' if len(txns) > 2 else 'Medium'
            if cycle in ['Quarterly', 'Yearly'] or (user_now() - last_date).days > 90:
                confidence = 'Low'
                
            detected_subscriptions.append({
                'merchant': merchant,
                'avg_amount': round(avg_amount, 2),
                'cycle': cycle,
                'last_paid': last_date.strftime('%Y-%m-%d'),
                'next_expected': next_date.strftime('%Y-%m-%d'),
                'confidence': confidence
            })
            
    return detected_subscriptions

@subscriptions_bp.route("/api/subscriptions/auto-detect", methods=["GET"])
@login_required
def auto_detect_subscriptions():
    user_id = getattr(request, 'user_id', None)
    if not user_id:
        return jsonify({'success': False, 'error': 'Unauthorized'}), 401

    # Fetch expenses from the last 400 days to find patterns including quarterly/annual
    lookback_date = (user_now() - timedelta(days=400)).strftime('%Y-%m-%d')
    date_expr = get_date_extractor_sql('date')
    
    query = sql(f"""
        SELECT note as merchant, amount, {date_expr} as date_str
        FROM expenses 
        WHERE user_id = ? AND date >= ? AND note IS NOT NULL AND note != ''
        ORDER BY date DESC
    """)
    expenses = execute_query(query, (user_id, lookback_date), fetch_all=True)
    
    detected_subscriptions = _detect_subscription_patterns(expenses)

    return jsonify({
        'success': True,
        'subscriptions': detected_subscriptions
    })
