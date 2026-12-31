import csv
from io import StringIO
from flask import Blueprint, request, jsonify, session, Response
from utils import user_now, get_db_connection, sql, is_using_postgres, get_current_user, execute_query, login_required
from datetime import datetime
from services.money import UserMoney
import calendar

reports_bp = Blueprint('reports', __name__)

@reports_bp.route("/api/reports/sankey", methods=["GET"])
@login_required
def get_sankey_data():
    """
    Returns data formatted for a Sankey Diagram (Google Charts format).
    Flow: User's Total Income -> Expense Categories
    """
    user_id = request.user_id
    month = request.args.get('month', user_now().strftime('%Y-%m'))
    
    # 1. Get total income for the month
    user_row = execute_query(
        sql("SELECT monthly_income FROM users WHERE id = ?"),
        (user_id,),
        fetch_one=True
    )
    monthly_income = float(user_row['monthly_income'] if user_row and user_row['monthly_income'] is not None else 0)
    
    # 2. Get expenses grouped by category for the month
    from utils import get_date_format_sql
    expenses = execute_query(
        sql(f"""
            SELECT category, SUM(amount) as total
            FROM expenses
            WHERE user_id = ? AND {get_date_format_sql('date')} = ?
            GROUP BY category
        """),
        (user_id, month),
        fetch_all=True
    )
    
    total_spent = sum(float(row['total'] or 0) for row in expenses)
    savings = max(0, monthly_income - total_spent)
    
    # Format for Google Charts Sankey: [From, To, Weight]
    # Header row is required by Google Charts
    sankey_data = [
        ["From", "To", "Amount"]
    ]
    
    # Add income source
    if total_spent == 0 and monthly_income == 0:
        sankey_data.append(["No Data", "No Data", 1]) # placeholder
    else:
        for row in expenses:
            cat = row['category']
            amount = float(row['total'] or 0)
            # Income flows to categories
            sankey_data.append(["Income", cat, amount])
            
        if savings > 0:
            sankey_data.append(["Income", "Savings/Unspent", savings])
            
    return jsonify({
        'success': True,
        'data': sankey_data,
        'month': month,
        'total_income': monthly_income,
        'total_spent': total_spent
    })
    

@reports_bp.route("/api/reports/export", methods=["GET"])
@login_required
def export_csv():
    """
    Exports the user's filtered expenses to a CSV file.
    """
    user_id = request.user_id
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    category = request.args.get('category')
    tax_only = request.args.get('tax_only', 'false').lower() == 'true'
    
    query = "SELECT amount, category, note, date, payment_method, is_essential, is_tax_deductible FROM expenses WHERE user_id = %s"
    params = [user_id]
    
    if start_date:
        query += " AND date >= %s"
        params.append(start_date)
    if end_date:
        query += " AND date <= %s"
        params.append(end_date)
    if category and category != 'All':
        query += " AND category = %s"
        params.append(category)
    if tax_only:
        query += " AND is_tax_deductible = TRUE"
        
    query += " ORDER BY date DESC"
    
    rows = execute_query(sql(query), tuple(params), fetch_all=True)
    
    # Create CSV in memory
    si = StringIO()
    cw = csv.writer(si)
    money = UserMoney(user_id)
    cw.writerow(['Date', f'Amount ({money.currency})', 'Category', 'Description', 'Payment Method', 'Essential', 'Tax Deductible'])
    
    for row in rows:
        amt = money.convert(row['amount'])
        cat = row['category']
        note = row['note']
        dt = str(row['date'])[:10]
        pm = row['payment_method']
        ess = 'Yes' if row['is_essential'] else 'No'
        tax = 'Yes' if row['is_tax_deductible'] else 'No'
        
        cw.writerow([dt, amt, cat, note, pm, ess, tax])
        
    output = si.getvalue()
    
    return Response(
        output.encode('utf-8-sig'),  # With the mark that makes Excel show Tamil and Hindi
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment;filename=fintrack_report_{user_now().strftime('%Y%m%d')}.csv"}
    )
    
