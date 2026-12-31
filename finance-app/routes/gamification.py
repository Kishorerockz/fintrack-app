from flask import Blueprint, request, jsonify, session
from datetime import datetime
from utils import get_db_connection, sql, login_required, fetch_val

gamification_bp = Blueprint('gamification', __name__)

AVAILABLE_BADGES = [
    {
        "key": "first_expense",
        "name": "First Step",
        "description": "Log your first expense",
        "icon": "fas fa-shoe-prints",
        "color": "#4caf50"
    },
    {
        "key": "budget_master",
        "name": "Budget Master",
        "description": "Set a monthly budget",
        "icon": "fas fa-bullseye",
        "color": "#2196f3"
    },
    {
        "key": "category_boss",
        "name": "Category Boss",
        "description": "Set a budget for at least one category",
        "icon": "fas fa-layer-group",
        "color": "#9c27b0"
    },
    {
        "key": "savings_starter",
        "name": "Savings Starter",
        "description": "Add your first savings record",
        "icon": "fas fa-piggy-bank",
        "color": "#e91e63"
    },
    {
        "key": "debt_free",
        "name": "Debt Free Journey",
        "description": "Add a loan or EMI to start tracking your debt",
        "icon": "fas fa-file-invoice-dollar",
        "color": "#ff9800"
    },
    {
        "key": "veteran_tracker",
        "name": "Veteran Tracker",
        "description": "Log more than 50 expenses",
        "icon": "fas fa-medal",
        "color": "#ffd700"
    }
]

@gamification_bp.route("/api/badges", methods=["GET"])
@login_required
def get_badges():
    user_id = request.user_id
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        # Fetch earned badges
        c.execute(sql("SELECT badge_key, earned_at FROM user_badges WHERE user_id = ?"), (user_id,))
        rows = c.fetchall()
        
        earned_badges = {row[0]: row[1] for row in rows}
        
        # Sync evaluating logic - see if user qualifies for new badges
        new_badges_awarded = []
        
        # 1. First expense / Veteran tracker
        c.execute(sql("SELECT COUNT(*) FROM expenses WHERE user_id = ?"), (user_id,))
        expense_count = fetch_val(c.fetchone()) or 0
        
        if expense_count > 0 and 'first_expense' not in earned_badges:
            new_badges_awarded.append('first_expense')
            
        if expense_count >= 50 and 'veteran_tracker' not in earned_badges:
            new_badges_awarded.append('veteran_tracker')
            
        # 2. Budget Master
        c.execute(sql("SELECT amount FROM budgets WHERE user_id = ?"), (user_id,))
        has_budget = c.fetchone()
        if has_budget and (has_budget['amount'] if isinstance(has_budget, dict) else has_budget[0]) > 0 and 'budget_master' not in earned_badges:
            new_badges_awarded.append('budget_master')
            
        # 3. Category Boss
        c.execute(sql("SELECT COUNT(*) FROM category_budgets WHERE user_id = ?"), (user_id,))
        cat_budget_count = fetch_val(c.fetchone()) or 0
        if cat_budget_count > 0 and 'category_boss' not in earned_badges:
            new_badges_awarded.append('category_boss')
            
        # 4. Savings Starter
        c.execute(sql("SELECT COUNT(*) FROM savings WHERE user_id = ?"), (user_id,))
        savings_count = fetch_val(c.fetchone()) or 0
        if savings_count > 0 and 'savings_starter' not in earned_badges:
            new_badges_awarded.append('savings_starter')
            
        # 5. Debt Free
        c.execute(sql("SELECT COUNT(*) FROM loans WHERE user_id = ?"), (user_id,))
        loans_count = fetch_val(c.fetchone()) or 0
        c.execute(sql("SELECT COUNT(*) FROM emis WHERE user_id = ?"), (user_id,))
        emis_count = fetch_val(c.fetchone()) or 0
        if (loans_count > 0 or emis_count > 0) and 'debt_free' not in earned_badges:
            new_badges_awarded.append('debt_free')
            
        # Insert any newly awarded badges
        if new_badges_awarded:
            timestamp = datetime.now().isoformat()
            for badge_key in new_badges_awarded:
                c.execute(sql("INSERT INTO user_badges (user_id, badge_key, earned_at) VALUES (?, ?, ?)"), 
                         (user_id, badge_key, timestamp))
                earned_badges[badge_key] = timestamp
                
            conn.commit()
            
        # Construct response
        response_badges = []
        for badge in AVAILABLE_BADGES:
            badge_info = badge.copy()
            if badge['key'] in earned_badges:
                badge_info['earned'] = True
                badge_info['earned_at'] = earned_badges[badge['key']]
            else:
                badge_info['earned'] = False
            response_badges.append(badge_info)
            
        return jsonify({
            'success': True,
            'badges': response_badges,
            'newly_awarded': new_badges_awarded
        })
        
    finally:
        conn.close()
