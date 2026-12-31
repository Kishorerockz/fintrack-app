from flask import Blueprint, request, jsonify, send_file
from utils import execute_query, sql, login_required
from datetime import datetime
from services.money import UserMoney
import json
import io
import csv
import zipfile

export_bp = Blueprint('export', __name__)

# Tables available for data export (strictly hardcoded — never allow user input)
EXPORT_TABLES = {
    'expenses', 'budgets', 'insurances', 'savings', 
    'savings_goals', 'todos', 'loans', 'emis', 
    'category_budgets', 'recurring_expenses', 'budget_goals',
    'accounts', 'incomes', 'investments', 'custom_categories',
    'net_worth_history', 'chat_history'
}

# Rows that aren't found by a user_id column, or tables with columns that must not leave the server
EXPORT_QUERIES = {
    'profile': '''SELECT username, email, full_name, age, occupation, monthly_income, currency
                  FROM users WHERE id = ?''',
    'bill_splits': '''SELECT s.id, s.expense_id, s.amount, s.is_settled, s.settled_at, s.created_at, e.category, e.note,
                             debtor.username AS owed_by, owner.username AS owed_to
                      FROM expense_splits s JOIN expenses e ON e.id = s.expense_id
                      JOIN users debtor ON debtor.id = s.owed_by_user_id JOIN users owner ON owner.id = e.user_id
                      WHERE e.user_id = ? OR s.owed_by_user_id = ?''',
}

# Amounts are stored in rupees and leave in the currency the user sees on the website
MONEY_COLUMNS = {
    'amount', 'balance', 'premium_amount', 'target_amount', 'current_amount', 'principal_amount', 'total_amount',
    'monthly_installment', 'purchase_price', 'current_price', 'net_worth', 'monthly_income'
}

def _in_currency(row, money):
    row = {name: money.convert(value) if name in MONEY_COLUMNS and value is not None else value for name, value in row.items()}
    if 'balance' in row:
        row['currency'] = money.currency
    return row

def _user_data(user_id, money):
    """Everything saved about the user: {name: rows}"""
    data = {name: execute_query(query, (user_id,) * query.count('?'), fetch_all=True) or []
            for name, query in EXPORT_QUERIES.items()}
    data.update({table: _fetch_table_safe(user_id, table) for table in sorted(EXPORT_TABLES)})
    return {name: [_in_currency(row, money) for row in rows] for name, rows in data.items()}

def _fetch_table_safe(user_id, table_name):
    """Fetch all rows for a user from a table using execute_query. Returns list of dicts."""
    # Allowlist validation to prevent SQL injection via table name interpolation
    if table_name not in EXPORT_TABLES:
        return []
    try:
        rows = execute_query(
            sql(f"SELECT * FROM {table_name} WHERE user_id = ?"),
            (user_id,),
            fetch_all=True
        )
        return rows or []
    except Exception:
        return []  # Table may not exist or have no user_id column


@export_bp.route('/api/user/export/json', methods=['GET'])
@login_required
def export_data_json():
    user_id = request.user_id

    try:
        money = UserMoney(user_id)
        data = {'exported_at': datetime.now().isoformat(), 'amounts_in': money.currency, **_user_data(user_id, money)}

        json_str = json.dumps(data, indent=2, default=str)
        mem = io.BytesIO(json_str.encode('utf-8'))
        mem.seek(0)

        return send_file(
            mem,
            mimetype='application/json',
            as_attachment=True,
            download_name=f"fintrack_export_{datetime.now().strftime('%Y%m%d_%H%M%S')}.json"
        )
    except Exception as e:
        print(f"Error exporting JSON: {e}")
        return jsonify({'success': False, 'message': 'Failed to export data'}), 500


@export_bp.route('/api/user/export/csv', methods=['GET'])
@login_required
def export_data_csv():
    user_id = request.user_id

    try:
        money = UserMoney(user_id)
        mem_zip = io.BytesIO()

        with zipfile.ZipFile(mem_zip, 'w', zipfile.ZIP_DEFLATED) as zf:
            for table, rows in _user_data(user_id, money).items():
                if not rows:
                    continue

                csv_buffer = io.StringIO()
                writer = csv.writer(csv_buffer)
                # Write header row from keys of first dict
                writer.writerow([f'{name} ({money.currency})' if name in MONEY_COLUMNS else name for name in rows[0]])
                for row in rows:
                    writer.writerow(row.values())

                zf.writestr(f"{table}.csv", csv_buffer.getvalue().encode('utf-8-sig'))

        mem_zip.seek(0)

        return send_file(
            mem_zip,
            mimetype='application/zip',
            as_attachment=True,
            download_name=f"fintrack_export_csv_{datetime.now().strftime('%Y%m%d_%H%M%S')}.zip"
        )
    except Exception as e:
        print(f"Error exporting CSV: {e}")
        return jsonify({'success': False, 'message': 'Failed to export data'}), 500
