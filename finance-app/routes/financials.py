from flask import Blueprint, request, jsonify, current_app
from utils import (user_now, get_db_connection, sql, is_using_postgres,
    get_db_type, db_bool, fetch_val, execute_query, login_required,
    parse_amount, parse_day, parse_text, transaction, row_lock, to_date, AmountError
)
from app_extensions import cache
from services.accounts import own_account_id, change_balance
from services.bills import record_bill_payment
from services.loans import loan_left, loan_total
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
from services.net_worth import get_net_worth_history, record_net_worth

financials_bp = Blueprint('financials', __name__)

# --- LOANS & EMIS ---

@financials_bp.route("/api/loans", methods=["GET"])
@login_required
def get_loans():
    user_id = request.user_id
    loans = execute_query(sql("""
        SELECT id, type, entity_name, principal_amount, interest_rate, 
               duration, start_date, status, repaid_amount
        FROM loans 
        WHERE user_id = ?
        ORDER BY created_at DESC
    """), (user_id,), fetch_all=True) or []
    for loan in loans:
        loan.update(total=loan_total(loan), left=loan_left(loan))
    return jsonify({'loans': loans})

class FormError(AmountError):
    """A form value that can't be used. The app answers 400 with its message."""

def parse_months(value, field):
    try:
        months = int(str(value))
    except ValueError:
        raise FormError(f'{field} must be a whole number') from None
    if not 0 <= months <= 600:
        raise FormError(f'{field} must be between 0 and 600')
    return months

def parse_loan(data):
    """Loan fields ready to save, in the order the queries below use"""
    if str(data.get('type') or '').lower() not in ('lent', 'borrowed'):
        raise FormError('Choose whether the money was lent or borrowed')
    loan = {
        'principal_amount': parse_amount(data.get('principal_amount'), field='Loan amount'),
        'interest_rate': parse_amount(data.get('interest_rate') or 0, allow_zero=True, field='Interest rate'),
        'duration': parse_months(data.get('duration') or 0, 'Months'),
        'repaid_amount': parse_amount(data.get('repaid_amount') or 0, allow_zero=True, field='Paid so far')
    }
    if loan['interest_rate'] > 1000:
        raise FormError('Interest rate cannot be more than 1000% a year')
    if loan['repaid_amount'] > loan_total(loan) + 0.01:  # One paisa for amounts converted from another currency
        raise FormError('More is paid back than the loan and its interest')
    return (
        data['type'], parse_text(data.get('entity_name'), 'Name'), loan['principal_amount'], loan['interest_rate'], loan['duration'],
        parse_day(data.get('start_date')), 'Active' if loan_left(loan) and data.get('status') != 'Paid' else 'Paid', loan['repaid_amount']
    )

def parse_emi(data, user_id):
    """EMI fields ready to save, in the order the queries below use"""
    name = (data.get('name') or data.get('product_name') or '').strip()
    if not name:
        raise FormError('Name is required')
    total = parse_amount(data.get('total_amount'), field='Total amount')
    monthly = parse_amount(data.get('monthly_installment'), field='Monthly installment')
    months = parse_months(data.get('remaining_tenure'), 'Months left')
    due = parse_day(data.get('start_date') or data.get('next_due_date'))
    return name, total, monthly, months, due, own_account_id(data.get('account_id'), user_id)

def parse_goal(data):
    """Goal fields ready to save, in the order the queries below use"""
    return (
        parse_text(data.get('name'), 'Name'), parse_amount(data.get('target_amount'), field='Target amount'),
        parse_amount(data.get('current_amount') or 0, allow_zero=True, field='Saved amount'),
        data.get('emoji') or '💰', data.get('color') or '#4f46e5', data.get('category'),
        parse_day(data['deadline'], 'Deadline') if data.get('deadline') else None,
        data.get('description'), data.get('priority') or 'medium'
    )

@financials_bp.route("/api/loans", methods=["POST"])
@login_required
def add_loan():
    user_id = request.user_id
    data = request.json
    execute_query(sql("""
        INSERT INTO loans (user_id, type, entity_name, principal_amount, 
                          interest_rate, duration, start_date, status, repaid_amount)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """), (user_id, *parse_loan(data)),
    commit=True)
    return jsonify({'message': 'Loan added successfully'})

@financials_bp.route("/api/loans/<int:loan_id>", methods=["PUT"])
@login_required
def update_loan(loan_id):
    user_id = request.user_id
    data = request.json or {}
    existing = execute_query(sql("""
        SELECT type, entity_name, principal_amount, interest_rate, duration, start_date, status, repaid_amount
        FROM loans WHERE id = ? AND user_id = ?
    """), (loan_id, user_id), fetch_one=True)
    if not existing:
        return jsonify({'error': 'Loan not found'}), 404

    # Fields that are not sent keep their stored value (e.g. the paid/active toggle only sends status)
    reopened = data.get('status') == 'Active' and 'repaid_amount' not in data
    data = {field: data.get(field, value) for field, value in existing.items()}
    if reopened and not loan_left(existing):
        data['repaid_amount'] = 0  # Everything was paid back, so "not paid yet" starts again
    execute_query(sql("""
        UPDATE loans SET type = ?, entity_name = ?, principal_amount = ?,
                           interest_rate = ?, duration = ?, start_date = ?, status = ?, repaid_amount = ?
        WHERE id = ? AND user_id = ?
    """), (*parse_loan(data), loan_id, user_id),
    commit=True)
    return jsonify({'message': 'Loan updated successfully'})

@financials_bp.route("/api/loans/<int:loan_id>/payments", methods=["POST"])
@login_required
def pay_loan(loan_id):
    """Part of a loan is paid back. With an account, the money goes into it (lent) or out of it (borrowed)."""
    user_id, data = request.user_id, request.json or {}
    amount, account_id = parse_amount(data.get('amount')), own_account_id(data.get('account_id'), user_id)
    with transaction() as run:
        loan = run("""
            SELECT type, principal_amount, interest_rate, duration, repaid_amount, status FROM loans WHERE id = ? AND user_id = ?
        """ + row_lock(), (loan_id, user_id), fetch_one=True)
        if not loan:
            return jsonify({'success': False, 'message': 'Loan not found'}), 404
        if loan['status'] != 'Active' or amount > loan_left(loan) + 0.01:
            return jsonify({'success': False, 'message': 'This is more than what is left of the loan'}), 400
        amount = min(amount, loan_left(loan))
        loan['repaid_amount'] = round((loan['repaid_amount'] or 0) + amount, 2)
        left = loan_left(loan)
        run("UPDATE loans SET repaid_amount = ?, status = ? WHERE id = ?", (loan['repaid_amount'], 'Active' if left else 'Paid', loan_id))
        change_balance(run, account_id, user_id, amount if loan['type'].lower() == 'lent' else -amount)
    cache.clear()
    return jsonify({'success': True, 'message': 'Payment saved', 'left': left})

@financials_bp.route("/api/loans/<int:loan_id>", methods=["DELETE"])
@login_required
def delete_loan(loan_id):
    user_id = request.user_id
    execute_query(sql("DELETE FROM loans WHERE id = ? AND user_id = ?"), (loan_id, user_id), commit=True)
    return jsonify({'message': 'Loan deleted successfully'})

@financials_bp.route("/api/emis", methods=["GET"])
@login_required
def get_emis():
    user_id = request.user_id
    emis = execute_query(sql("""
        SELECT id, product_name as name, total_amount, monthly_installment, 
               remaining_tenure, next_due_date as start_date, account_id
        FROM emis 
        WHERE user_id = ?
        ORDER BY next_due_date ASC
    """), (user_id,), fetch_all=True) or []
    return jsonify({'emis': emis, 'installments': emis}) # Return both for compatibility

@financials_bp.route("/api/emis", methods=["POST"])
@login_required
def add_emi():
    user_id = request.user_id
    data = request.json
    values = parse_emi(data, user_id)
    
    execute_query(sql("""
        INSERT INTO emis (product_name, total_amount, monthly_installment,
                         remaining_tenure, next_due_date, account_id, due_day, user_id)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """), (*values, to_date(values[4]).day, user_id), commit=True)
    return jsonify({'message': 'EMI added successfully'})

@financials_bp.route("/api/emis/<int:emi_id>", methods=["PUT", "DELETE"])
@login_required
def emi_detail(emi_id):
    user_id = request.user_id
    
    if request.method == "PUT":
        data = request.json
        values = parse_emi(data, user_id)
        
        # The day of the month only changes with the date: an EMI due on the 31st is due on the 28th in February
        execute_query("UPDATE emis SET due_day = ? WHERE id = ? AND user_id = ? AND next_due_date <> ?",
                      (to_date(values[4]).day, emi_id, user_id, values[4]), commit=True)
        execute_query(sql("""
            UPDATE emis 
            SET product_name = ?, total_amount = ?, monthly_installment = ?, 
                remaining_tenure = ?, next_due_date = ?, account_id = ?
            WHERE id = ? AND user_id = ?
        """), (*values, emi_id, user_id), commit=True)
        return jsonify({'success': True, 'message': 'EMI updated'})
        
    elif request.method == "DELETE":
        execute_query(sql("DELETE FROM emis WHERE id = ? AND user_id = ?"), 
                     (emi_id, user_id), commit=True)
        return jsonify({'success': True, 'message': 'EMI deleted'})

@financials_bp.route("/api/emis/<int:emi_id>/pay", methods=["POST"])
@login_required
def pay_emi(emi_id):
    """Record this month's installment: adds the expense and moves the EMI to next month"""
    user_id = request.user_id
    today = user_now().date()
    with transaction() as run:
        emi = run("""
            SELECT product_name, monthly_installment, remaining_tenure, next_due_date, due_day, account_id
            FROM emis WHERE id = ? AND user_id = ?
        """ + row_lock(), (emi_id, user_id), fetch_one=True)
        if not emi:
            return jsonify({'success': False, 'message': 'EMI not found'}), 404
        # Two clicks, or two open tabs, must not pay the same month twice
        months_left = (request.get_json(silent=True) or {}).get('remaining_tenure', emi['remaining_tenure'])
        if months_left != emi['remaining_tenure'] or not emi['remaining_tenure'] or emi['remaining_tenure'] < 1:
            return jsonify({'success': False, 'message': 'This installment was already recorded'}), 409

        due = to_date(emi['next_due_date'] or today)
        next_due = due + relativedelta(months=1, day=emi['due_day'] or due.day)  # The 31st is the last day of shorter months
        run("UPDATE emis SET remaining_tenure = remaining_tenure - 1, next_due_date = ? WHERE id = ? AND user_id = ?",
            (next_due.isoformat(), emi_id, user_id))
        _, from_phone = record_bill_payment(
            run, user_id, amount=emi['monthly_installment'], category='Bills', note=f"EMI: {emi['product_name']}",
            account_id=emi['account_id'], today=today, is_essential=True)
    cache.clear()
    return jsonify({'success': True, 'message': 'Installment recorded', 'from_phone': from_phone, 'remaining_tenure': emi['remaining_tenure'] - 1})

# Aliases for /api/installments
@financials_bp.route("/api/installments", methods=["GET", "POST"])
@login_required
def installments_alias():
    if request.method == "GET": return get_emis()
    return add_emi()

@financials_bp.route("/api/installments/<int:emi_id>", methods=["PUT", "DELETE"])
@login_required
def installment_detail_alias(emi_id):
    return emi_detail(emi_id)

# --- SAVINGS ---

@financials_bp.route("/api/savings", methods=["GET", "POST"])
@login_required
def savings():
    user_id = request.user_id
    if request.method == "POST":
        data = request.json
        execute_query(sql("INSERT INTO savings (amount, note, date, account_id, user_id) VALUES (?,?,?,?,?)"),
                  (parse_amount(data.get('amount')), data.get('note', ''),
                   parse_day(data.get('date') or user_now()), own_account_id(data.get('account_id'), user_id), user_id), commit=True)
        cache.clear()
        return jsonify({'success': True, 'message': 'Savings added'})

    savings_raw = execute_query(sql("SELECT id, amount, date, note, account_id FROM savings WHERE user_id = ? ORDER BY date DESC"), (user_id,), fetch_all=True) or []
    res = execute_query(sql("SELECT SUM(amount) FROM savings WHERE user_id = ?"), (user_id,), fetch_one=True)
    total_savings = fetch_val(res) or 0
    goal_row = execute_query(sql("SELECT target_amount, deadline FROM savings_goals WHERE user_id = ? ORDER BY id DESC LIMIT 1"), (user_id,), fetch_one=True)
    
    progress = 0
    goal_data = None
    if goal_row:
        goal_target = float(goal_row.get('target_amount') or 0) if isinstance(goal_row, dict) else float(goal_row[0] or 0)
        goal_deadline = goal_row.get('deadline') if isinstance(goal_row, dict) else goal_row[1]
        if goal_target > 0:
            progress = round((total_savings / goal_target) * 100, 1)
            goal_data = {'target_amount': goal_target, 'deadline': goal_deadline}
    
    return jsonify({'savings': savings_raw, 'total_savings': total_savings, 'goal': goal_data, 'progress': progress})

@financials_bp.route("/api/savings/<int:savings_id>", methods=["PUT", "DELETE"])
@login_required
def savings_detail(savings_id):
    user_id = request.user_id
    
    if request.method == "PUT":
        data = request.json
        # The date only changes when it is sent
        execute_query(sql("UPDATE savings SET amount = ?, note = ?, date = COALESCE(?, date) WHERE id = ? AND user_id = ?"),
                      (parse_amount(data.get('amount')), data.get('note', ''),
                       parse_day(data['date']) if data.get('date') else None, savings_id, user_id), commit=True)
        if 'account_id' in data:
            execute_query(sql("UPDATE savings SET account_id = ? WHERE id = ? AND user_id = ?"),
                          (own_account_id(data['account_id'], user_id), savings_id, user_id), commit=True)
        cache.clear()
        return jsonify({'success': True, 'message': 'Savings record updated'})
        
    elif request.method == "DELETE":
        execute_query(sql("DELETE FROM savings WHERE id = ? AND user_id = ?"), 
                     (savings_id, user_id), commit=True)
        cache.clear()
        return jsonify({'success': True, 'message': 'Savings record deleted'})

# --- BUDGET GOALS ---

@financials_bp.route("/api/budget-goals", methods=["GET", "POST"])
@login_required
def budget_goals():
    user_id = request.user_id

    def _goal_to_dict(g):
        """Normalize a DB row (dict or tuple) into a consistent goal dict."""
        if isinstance(g, dict):
            target = float(g.get('target_amount') or 0)
            current = float(g.get('current_amount') or 0)
            return {
                'id': g['id'],
                'name': g.get('name', ''),
                'target_amount': target,
                'current_amount': current,
                'emoji': g.get('emoji', '💰'),
                'color': g.get('color', '#4f46e5'),
                'category': g.get('category'),
                'deadline': str(g['deadline']) if g.get('deadline') else None,
                'description': g.get('description'),
                'priority': g.get('priority', 'medium'),
                'status': g.get('status', 'active'),
                'completed_at': g.get('completed_at'),
                'created_at': str(g.get('created_at', '')),
                'progress': round((current / target * 100), 1) if target > 0 else 0
            }
        else:
            # Tuple indices based on SELECT: id, name, target_amount, current_amount, emoji, color, category, deadline, description, priority, status, completed_at, created_at
            target = float(g[2] or 0)
            current = float(g[3] or 0)
            return {
                'id': g[0], 'name': g[1], 'target_amount': target, 'current_amount': current,
                'emoji': g[4], 'color': g[5], 'category': g[6],
                'deadline': str(g[7]) if g[7] else None,
                'description': g[8], 'priority': g[9],
                'status': g[10], 'completed_at': g[11],
                'created_at': str(g[12]),
                'progress': round((current / target * 100), 1) if target > 0 else 0
            }

    if request.method == "POST":
        data = request.json
        goal_id = execute_query(sql("""
            INSERT INTO budget_goals (user_id, name, target_amount, current_amount, emoji, color, category, deadline, description, priority)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """), (user_id, *parse_goal(data)), commit=True, return_id=True)
        return jsonify({'success': True, 'id': goal_id, 'message': 'Goal created'})

    goals_raw = execute_query(sql("""
        SELECT id, name, target_amount, current_amount, emoji, color, category,
               deadline, description, priority, status, completed_at, created_at
        FROM budget_goals WHERE user_id=? ORDER BY created_at DESC
    """), (user_id,), fetch_all=True) or []
    return jsonify({'goals': [_goal_to_dict(g) for g in goals_raw]})

@financials_bp.route("/api/budget-goals/<int:goal_id>", methods=["PUT", "DELETE"])
@login_required
def budget_goal_detail(goal_id):
    user_id = request.user_id

    if request.method == "DELETE":
        execute_query(sql("DELETE FROM budget_goals WHERE id = ? AND user_id = ?"), 
                     (goal_id, user_id), commit=True)
        return jsonify({'success': True, 'message': 'Goal deleted'})
    
    # PUT
    data = request.json
    status = data.get('status', 'active')
    completed_at = datetime.now().isoformat() if status == 'completed' else None
    execute_query(sql("""
        UPDATE budget_goals 
        SET name=?, target_amount=?, current_amount=?, emoji=?, color=?, 
            category=?, deadline=?, description=?, priority=?, status=?, completed_at=?
        WHERE id=? AND user_id=?
    """), (*parse_goal(data), status, completed_at, goal_id, user_id), commit=True)
    return jsonify({'success': True, 'message': 'Goal updated'})

@financials_bp.route("/api/budget-goals/<int:goal_id>/deposit", methods=["POST"])
@login_required
def deposit_to_goal(goal_id):
    user_id = request.user_id
    data = request.json
    amount = parse_amount(data.get('amount'))

    # Two deposits at the same moment must both count
    with transaction() as run:
        goal = run("SELECT current_amount, target_amount FROM budget_goals WHERE id = ? AND user_id = ?" + row_lock(),
                   (goal_id, user_id), fetch_one=True)
        if not goal:
            return jsonify({'success': False, 'message': 'Goal not found'}), 404
        new_amount = round(float(goal['current_amount'] or 0) + amount, 2)
        status = 'completed' if new_amount >= float(goal['target_amount']) else 'active'
        run("UPDATE budget_goals SET current_amount = ?, status = ?, completed_at = ? WHERE id = ? AND user_id = ?",
            (new_amount, status, datetime.now().isoformat() if status == 'completed' else None, goal_id, user_id))

    return jsonify({
        'success': True,
        'message': 'Money added to your goal',
        'new_amount': new_amount,
        'status': status
    })

# --- NET WORTH ---

@financials_bp.route("/api/net-worth/history", methods=["GET"])
@login_required
def net_worth_history():
    user_id = request.user_id
    
    current_assets, current_liabilities = record_net_worth(user_id)
    current_net_worth = current_assets - current_liabilities
    history = get_net_worth_history(user_id)

    return jsonify({
        'success': True,
        'current_assets': current_assets,
        'current_liabilities': current_liabilities,
        'current_net_worth': current_net_worth,
        'history': history
    })
