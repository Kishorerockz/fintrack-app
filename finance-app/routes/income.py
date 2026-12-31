from flask import Blueprint, request, jsonify
from utils import login_required, execute_query, sql, parse_amount, parse_past_day, transaction, row_lock
from services.accounts import own_account_id, change_balance

income_bp = Blueprint('income', __name__)

@income_bp.route('/api/income', methods=['GET'])
@login_required
def get_income():
    try:
        user_id = request.user_id
        incomes = execute_query(sql("SELECT * FROM incomes WHERE user_id = ? ORDER BY date DESC"), (user_id,), fetch_all=True)
        for inc in incomes:
            inc['amount'] = float(inc['amount'] if inc['amount'] is not None else 0)
        return jsonify({'success': True, 'incomes': incomes})
    except Exception as e:
        print(f"Error fetching income: {e}")
        return jsonify({'success': False, 'message': 'Failed to fetch income'}), 500

@income_bp.route('/api/income', methods=['POST'])
@login_required
def create_income():
    user_id = request.user_id
    data = request.json
    
    amount = parse_amount(data.get('amount'))
    source = data.get('source') or 'Other'
    date = parse_past_day(data.get('date')).isoformat()
    note = data.get('note') or ''
    account_id = own_account_id(data.get('account_id'), user_id)
    
    with transaction() as run:
        income_id = run(
            "INSERT INTO incomes (user_id, amount, source, date, note, account_id) VALUES (?, ?, ?, ?, ?, ?)",
            (user_id, amount, source, date, note, account_id), return_id=True
        )
        change_balance(run, account_id, user_id, amount)
    
    new_income = execute_query(sql("SELECT * FROM incomes WHERE id = ?"), (income_id,), fetch_one=True)
    if new_income:
        new_income['amount'] = float(new_income['amount'] if new_income['amount'] is not None else 0)
        
    return jsonify({'success': True, 'income': new_income, 'message': 'Income added successfully'})

@income_bp.route('/api/income/<int:income_id>', methods=['PUT'])
@login_required
def update_income(income_id):
    user_id = request.user_id
    data = request.json
    amount = parse_amount(data.get('amount'))
    date = parse_past_day(data.get('date')).isoformat()
    account_id = own_account_id(data.get('account_id'), user_id)

    with transaction() as run:
        old = run("SELECT amount, account_id FROM incomes WHERE id = ? AND user_id = ?" + row_lock(), (income_id, user_id), fetch_one=True)
        if not old:
            return jsonify({'success': False, 'message': 'Income not found'}), 404
        run("UPDATE incomes SET amount = ?, source = ?, date = ?, note = ?, account_id = ? WHERE id = ? AND user_id = ?",
            (amount, data.get('source') or 'Other', date, data.get('note') or '', account_id, income_id, user_id))
        # The balances move as if the new version had been there from the start
        change_balance(run, old['account_id'], user_id, -float(old['amount'] or 0))
        change_balance(run, account_id, user_id, amount)
    return jsonify({'success': True, 'message': 'Income updated'})

@income_bp.route('/api/income/<int:income_id>', methods=['DELETE'])
@login_required
def delete_income(income_id):
    user_id = request.user_id
    with transaction() as run:
        income = run("SELECT amount, account_id FROM incomes WHERE id = ? AND user_id = ?" + row_lock(), (income_id, user_id), fetch_one=True)
        if not income:
            return jsonify({'success': False, 'message': 'Income not found'}), 404
        run("DELETE FROM incomes WHERE id = ? AND user_id = ?", (income_id, user_id))
        change_balance(run, income['account_id'], user_id, -float(income['amount'] or 0))
    return jsonify({'success': True, 'message': 'Income deleted successfully'})
