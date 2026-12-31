from flask import Blueprint, request, jsonify
from utils import login_required, execute_query, sql, get_db_connection, is_using_postgres, get_current_user, db_bool, execute_transaction, parse_balance, parse_text

accounts_bp = Blueprint('accounts', __name__)

@accounts_bp.route('/api/accounts', methods=['GET'])
@login_required
def get_accounts():
    try:
        user_id = request.user_id
        accounts = execute_query(sql("SELECT * FROM accounts WHERE user_id = ? ORDER BY id ASC"), (user_id,), fetch_all=True)
        for acc in accounts:
            acc['balance'] = round(float(acc['balance'] if acc['balance'] is not None else 0), 2)
            acc['is_default'] = bool(acc['is_default'])
        return jsonify({'success': True, 'accounts': accounts})
    except Exception as e:
        print(f"Error fetching accounts: {e}")
        return jsonify({'success': False, 'message': 'Failed to fetch accounts'}), 500

@accounts_bp.route('/api/accounts', methods=['POST'])
@login_required
def create_account():
    user_id = request.user_id
    data = request.json
    
    existing = execute_query(sql("SELECT COUNT(*) as count FROM accounts WHERE user_id = ?"), (user_id,), fetch_one=True)
    existing_count = existing['count'] if existing else 0
    is_default = existing_count == 0

    name = parse_text(data.get('name'), 'Name')
    type_ = data.get('type') or 'Bank Account'
    balance = parse_balance(data.get('balance'))
    currency = data.get('currency') or 'INR'
    make_default = bool(data.get('is_default', is_default))
    
    if make_default and existing_count > 0:
        execute_query(sql("UPDATE accounts SET is_default = ? WHERE user_id = ?"), (db_bool(False), user_id), commit=True)
        
    account_id = execute_query(
        sql("INSERT INTO accounts (user_id, name, type, balance, currency, is_default) VALUES (?, ?, ?, ?, ?, ?)"),
        (user_id, name, type_, balance, currency, db_bool(make_default)),
        commit=True,
        return_id=True
    )
    
    new_account = execute_query(sql("SELECT * FROM accounts WHERE id = ?"), (account_id,), fetch_one=True)
    if new_account:
        new_account['balance'] = float(new_account['balance'] if new_account['balance'] is not None else 0)
        new_account['is_default'] = bool(new_account['is_default'])
        
    return jsonify({'success': True, 'account': new_account, 'message': 'Account created successfully'})

@accounts_bp.route('/api/accounts/<int:account_id>', methods=['PUT'])
@login_required
def update_account(account_id):
    user_id = request.user_id
    account = execute_query(sql("SELECT * FROM accounts WHERE id = ? AND user_id = ?"), (account_id, user_id), fetch_one=True)
    
    if not account:
        return jsonify({'success': False, 'message': 'Account not found'}), 404
        
    data = request.json
    updates = []
    params = []
    
    if 'name' in data:
        updates.append("name = ?")
        params.append(parse_text(data['name'], 'Name'))
    if 'type' in data:
        updates.append("type = ?")
        params.append(data['type'] or 'Bank Account')
    if 'balance' in data:
        updates.append("balance = ?")
        params.append(parse_balance(data['balance']))
    if 'currency' in data:
        updates.append("currency = ?")
        params.append(data['currency'] or 'INR')
    if 'is_default' in data:
        make_default = bool(data['is_default'])
        if make_default and not account['is_default']:
            execute_query(sql("UPDATE accounts SET is_default = ? WHERE user_id = ?"), (db_bool(False), user_id), commit=True)
        updates.append("is_default = ?")
        params.append(db_bool(make_default))
        
    if updates:
        query = f"UPDATE accounts SET {', '.join(updates)} WHERE id = ? AND user_id = ?"
        params.extend([account_id, user_id])
        execute_query(sql(query), tuple(params), commit=True)
        
    updated_account = execute_query(sql("SELECT * FROM accounts WHERE id = ?"), (account_id,), fetch_one=True)
    if updated_account:
        updated_account['balance'] = float(updated_account['balance'] if updated_account['balance'] is not None else 0)
        updated_account['is_default'] = bool(updated_account['is_default'])
        
    return jsonify({'success': True, 'account': updated_account, 'message': 'Account updated successfully'})

@accounts_bp.route('/api/accounts/<int:account_id>', methods=['DELETE'])
@login_required
def delete_account(account_id):
    user_id = request.user_id
    account = execute_query(sql("SELECT * FROM accounts WHERE id = ? AND user_id = ?"), (account_id, user_id), fetch_one=True)
    
    if not account:
        return jsonify({'success': False, 'message': 'Account not found'}), 404
        
    # Expenses, income, bills and savings stay, they just no longer belong to an account
    execute_transaction([
        *((f"UPDATE {table} SET account_id = NULL WHERE account_id = ? AND user_id = ?", (account_id, user_id))
          for table in ('expenses', 'incomes', 'recurring_expenses', 'emis', 'savings')),
        ("DELETE FROM accounts WHERE id = ? AND user_id = ?", (account_id, user_id))
    ])
    return jsonify({'success': True, 'message': 'Account deleted successfully'})
