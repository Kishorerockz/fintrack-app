from flask import Blueprint, request, jsonify
from utils import sql, login_required, is_using_postgres, execute_query
from services.money import money_formatter

search_bp = Blueprint('search', __name__)

@search_bp.route("/api/search", methods=["GET"])
@login_required
def search():
    user_id = request.user_id
    query = request.args.get('q', '').strip()
    
    if not query or len(query) < 2:
        return jsonify({'results': []})
    
    search_term = f"%{query}%"
    money = money_formatter(user_id)
    results = []
    
    # Dialect agnostic ILIKE vs LIKE
    like_op = "ILIKE" if is_using_postgres() else "LIKE"
    
    # 1. Search Expenses
    expenses = execute_query(sql(f"""
        SELECT id, amount, category, note, date 
        FROM expenses 
        WHERE user_id = ? AND (note {like_op} ? OR category {like_op} ?)
        ORDER BY date DESC LIMIT 10
    """), (user_id, search_term, search_term), fetch_all=True)
    
    for res in expenses:
        results.append({
            'type': 'expense',
            'title': res.get('category', 'Expense'),
            'subtitle': res.get('note') or money(res.get('amount')),
            'date': str(res.get('date') or '')[:10],
            'url': f"/edit_expense/{res['id']}",
            'data': res
        })
        
    # 2. Search Budget Goals
    goals = execute_query(sql(f"""
        SELECT id, name, target_amount, current_amount, description 
        FROM budget_goals 
        WHERE user_id = ? AND (name {like_op} ? OR description {like_op} ?)
        LIMIT 5
    """), (user_id, search_term, search_term), fetch_all=True)
    
    for res in goals:
        results.append({
            'type': 'goal',
            'title': res.get('name'),
            'subtitle': f"{money(res.get('current_amount'))} saved of {money(res.get('target_amount'))}",
            'url': "/budget-goals",
            'data': res
        })
        
    # 3. Search Recurring Expenses
    recurring = execute_query(sql(f"""
        SELECT id, name, amount, category, frequency 
        FROM recurring_expenses 
        WHERE user_id = ? AND (name {like_op} ? OR category {like_op} ?)
        LIMIT 5
    """), (user_id, search_term, search_term), fetch_all=True)
    
    for res in recurring:
        results.append({
            'type': 'recurring',
            'title': res.get('name'),
            'subtitle': f"{money(res.get('amount'))} {res.get('frequency')}",
            'url': "/subscriptions",
            'data': res
        })
        
    # 4. Search Investments
    investments = execute_query(sql(f"""
        SELECT id, asset_name, asset_symbol, quantity, current_price 
        FROM investments 
        WHERE user_id = ? AND (asset_name {like_op} ? OR asset_symbol {like_op} ?)
        LIMIT 5
    """), (user_id, search_term, search_term), fetch_all=True)
    
    for res in investments:
        results.append({
            'type': 'investment',
            'title': res.get('asset_name'),
            'subtitle': f"{res.get('asset_symbol')} - {res.get('quantity')} units at {money(res.get('current_price'))}",
            'url': "/investments",
            'data': res
        })
        
    # 5. Search Loans & EMIs
    loans = execute_query(sql(f"""
        SELECT id, entity_name, principal_amount, type 
        FROM loans 
        WHERE user_id = ? AND (entity_name {like_op} ? OR type {like_op} ?)
        LIMIT 5
    """), (user_id, search_term, search_term), fetch_all=True)
    
    for res in loans:
        results.append({
            'type': 'loan',
            'title': res.get('entity_name'),
            'subtitle': f"{res.get('type')}: {money(res.get('principal_amount'))}",
            'url': "/debt-manager",
            'data': res
        })
        
    return jsonify({'results': results})
    
