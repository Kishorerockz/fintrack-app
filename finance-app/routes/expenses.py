from flask import Blueprint, request, jsonify, session, current_app
from datetime import datetime, timedelta
from dateutil.relativedelta import relativedelta
import traceback
from utils import (user_now, get_db_connection, sql, login_required, DATABASE_URL, 
    POSTGRES_AVAILABLE, is_using_postgres, get_date_add_sql, 
    get_current_date_sql, get_date_extractor_sql, db_bool, fetch_val,
    execute_query, get_boolean_sql, execute_batch, to_date,
    parse_amount, parse_past_day, AmountError, transaction, row_lock
)
from services.accounts import own_account_id, change_balance
from services.bills import record_bill_payment
from services.splits import still_owed
from app_extensions import cache
from routes.workspaces import is_workspace_member

expenses_bp = Blueprint('expenses', __name__)

def _get_shared_workspace(data, user_id):
    """Workspace the expense is shared with, or None. Raises ValueError if the user isn't in it."""
    workspace_id = data.get('workspace_id')
    if workspace_id in (None, ''):
        return None
    try:
        workspace_id = int(workspace_id)
    except (TypeError, ValueError):
        raise ValueError('Invalid workspace')
    if not is_workspace_member(workspace_id, user_id):
        raise ValueError('You are not a member of this workspace')
    return workspace_id

# ---------------------------------------------------------------------------
# Shared Auto-Categorization Helper  (P4.5 fix – no duplication)
# ---------------------------------------------------------------------------
def _resolve_category(user_id: int, note: str, rules_cache: dict | None = None) -> str | None:
    """
    Look up the best-matching category for a given payee note.
    Accepts an optional pre-fetched rules cache (dict: keyword -> category) to
    avoid repeated DB round-trips in bulk scenarios (P4.3 fix).
    Returns the matched category or None if no rule found.
    """
    if not note:
        return None
    key = note.lower().strip()
    if rules_cache is not None:
        return rules_cache.get(key)
    rule = execute_query(
        "SELECT category FROM category_rules WHERE user_id = ? AND payee_keyword = ? ORDER BY use_count DESC, last_used DESC LIMIT 1",
        (user_id, key), fetch_one=True
    )
    return rule['category'] if rule and 'category' in rule else None


def _learn_category(user_id: int, note: str, category: str):
    """Upsert a payee→category mapping for future auto-categorization."""
    if not note or not category:
        return
    try:
        payee_key = note.lower().strip()
        existing = execute_query(
            "SELECT id FROM category_rules WHERE user_id = ? AND payee_keyword = ? AND category = ?",
            (user_id, payee_key, category), fetch_one=True
        )
        if existing and 'id' in existing:
            execute_query(
                "UPDATE category_rules SET use_count = use_count + 1, last_used = CURRENT_TIMESTAMP WHERE id = ?",
                (existing['id'],), commit=True
            )
        else:
            execute_query(
                "INSERT INTO category_rules (user_id, payee_keyword, category) VALUES (?, ?, ?)",
                (user_id, payee_key, category), commit=True
            )
    except Exception as e:
        current_app.logger.warning(f"Failed to learn category rule: {e}")

@expenses_bp.route("/api/expenses", methods=["GET", "POST"])
@login_required
def expenses():
    """
    Manage expenses
    """
    user_id = request.user_id

    if request.method == "POST":
        try:
            data = request.json
            if not data:
                return jsonify({'success': False, 'message': 'No data provided'}), 400
                
            amount = data.get('amount')
            note = data.get('note', '')
            category = data.get('category', '')
            
            if amount is None:
                return jsonify({'success': False, 'message': 'Amount is required'}), 400
            amount = parse_amount(amount)
                
            # --- Auto-Categorization Engine ---
            if not category and note:
                matched = _resolve_category(user_id, note)
                if matched:
                    category = matched
                    current_app.logger.info(f"Auto-categorized '{note}' as '{category}' for user {user_id}")
            
            if not category:
                category = 'Other'
            elif note:
                _learn_category(user_id, note, category)
            # ----------------------------------

            try:
                date_obj = parse_past_day(data.get('date') or user_now())
            except ValueError as e:
                return jsonify({'success': False, 'message': str(e)}), 400
            expense_date = date_obj.isoformat()

            day_of_week = date_obj.strftime('%A')
            is_essential = db_bool(data.get('is_essential'))
            payment_method = data.get('payment_method', 'Cash')
            is_tax_deductible = db_bool(data.get('is_tax_deductible'))
            
            try:
                workspace_id = _get_shared_workspace(data, user_id)
            except ValueError as e:
                return jsonify({'success': False, 'message': str(e)}), 400
            account_id = own_account_id(data.get('account_id'), user_id)
            
            current_app.logger.info(f"Adding expense for user {user_id}: {amount} in {category}")
            
            with transaction() as run:
                expense_id = run("""
                    INSERT INTO expenses 
                    (amount, category, note, date, day_of_week, is_essential, payment_method, is_tax_deductible, workspace_id, account_id, user_id) 
                    VALUES (?,?,?,?,?,?,?,?,?,?,?)
                """, (amount, category, data.get('note', ''), expense_date, day_of_week, is_essential, payment_method, is_tax_deductible, workspace_id, account_id, user_id), return_id=True)
                change_balance(run, account_id, user_id, -amount)
            
            try:
                cache.clear()
            except Exception as e:
                current_app.logger.error(f"Cache invalidation error: {e}")
                
            return jsonify({'success': True, 'message': 'Expense added successfully', 'id': expense_id})
        except AmountError:
            raise

    # GET - List expenses
    page = request.args.get('page', 1, type=int)
    per_page = request.args.get('per_page', 10, type=int)
    start_date = request.args.get('start_date')
    end_date = request.args.get('end_date')
    offset = (page - 1) * per_page
    
    query_parts = ["WHERE user_id = ?"]
    params = [user_id]
    
    if start_date:
        query_parts.append("AND date >= ?")
        params.append(start_date)
    if end_date:
        query_parts.append("AND date <= ?")
        params.append(end_date)
        
    where_clause = " ".join(query_parts)
    
    try:
        # Get total count
        count_res = execute_query(f"SELECT COUNT(*) as count FROM expenses {where_clause}", tuple(params), fetch_one=True)
        total = count_res['count'] if count_res else 0
        
        # Get paginated expenses
        params.extend([per_page, offset])
        rows = execute_query(f"SELECT id, amount, category, note, date, payment_method, is_tax_deductible, is_essential FROM expenses {where_clause} ORDER BY date DESC LIMIT ? OFFSET ?", 
                  tuple(params), fetch_all=True)
        
        expenses = []
        for e in rows:
            expenses.append({
                'id': e['id'], 
                'amount': e['amount'], 
                'category': e['category'], 
                'note': e['note'], 
                'date': e['date'], 
                'payment_method': e.get('payment_method', 'Cash'), 
                'is_tax_deductible': bool(e.get('is_tax_deductible', False)), 
                'is_essential': bool(e.get('is_essential', False))
            })
        
        return jsonify({
            'expenses': expenses,
            'pagination': {
                'page': page,
                'per_page': per_page,
                'total': total,
                'pages': (total + per_page - 1) // per_page
            }
        })
    except Exception as e:
        current_app.logger.error(f"Error fetching expenses: {str(e)}")
        current_app.logger.error(traceback.format_exc())
        return jsonify({'success': False, 'message': 'Failed to fetch expenses'}), 500

@expenses_bp.route("/api/expenses/bulk", methods=["POST"])
@login_required
def save_bulk_expenses():
    """Save multiple expenses at once (from CSV import) using a single transaction (Issue 4)"""
    data = request.json
    expenses_list = data.get('expenses')
    user_id = request.user_id
    
    if not isinstance(expenses_list, list) or not all(isinstance(e, dict) for e in expenses_list) or not expenses_list:
        return jsonify({'error': 'No expenses provided', 'success': False}), 400
         
    current_app.logger.info(f"Bulk importing {len(expenses_list)} expenses for user {user_id}")
    
    # 1. Pre-fetch ALL category rules for this user into an in-memory dict (P4.3 fix)
    raw_rules = execute_query(
        "SELECT payee_keyword, category FROM category_rules WHERE user_id = ? ORDER BY use_count DESC",
        (user_id,), fetch_all=True
    ) or []
    rules_cache = {r['payee_keyword']: r['category'] for r in raw_rules}
    
    # 2. Iterate and Batch inserts in a single transaction using execute_batch
    params_list = []
    for row_number, exp in enumerate(expenses_list, start=1):
        note = exp.get('note', '')
        try:
            amount = parse_amount(exp.get('amount'))
        except AmountError as e:
            return jsonify({
                'success': False,
                'error': f"Row {row_number} ({note or 'no description'}): {e}. Nothing was imported."
            }), 400
        category = exp.get('category', '') or 'Other'
        
        # Auto-Categorization (uses cached rules)
        if (category == 'Other') and note:
            matched = _resolve_category(user_id, note, rules_cache=rules_cache)
            if matched:
                category = matched
        
        payment_method = exp.get('payment_method', 'Other')
        is_essential = db_bool(category in ['Bills', 'Health', 'Education'])
        
        # Reject the import rather than silently filing the expense under today
        try:
            date_obj = parse_past_day(exp.get('date'))
        except ValueError:
            return jsonify({
                'success': False,
                'error': f"Row {row_number} ({note or 'no description'}) has an invalid date. Nothing was imported."
            }), 400
        date_str = date_obj.isoformat()

        day_of_week = date_obj.strftime('%A')
        params_list.append((amount, category, note, date_str, day_of_week, payment_method, is_essential, user_id))
        
    execute_batch("""
        INSERT INTO expenses 
        (amount, category, note, date, day_of_week, payment_method, is_essential, user_id) 
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
    """, params_list)
    
    try:
        cache.clear()
    except:
        pass
        
    return jsonify({'success': True, 'message': f'{len(expenses_list)} expenses imported successfully'})

@expenses_bp.route("/api/expenses/<int:expense_id>", methods=["GET", "PUT", "DELETE"])
@login_required
def expense_detail(expense_id):
    """
    Get, update or delete an expense
    """
    user_id = request.user_id

    if request.method == "GET":
        expense = execute_query(
            "SELECT id, amount, category, note, date, is_essential, payment_method, is_tax_deductible, workspace_id, account_id FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id), fetch_one=True
        )
        
        if expense:
            back = execute_query("SELECT COALESCE(SUM(amount), 0) AS total FROM expense_splits WHERE expense_id = ? AND money_back IS NOT NULL",
                                 (expense_id,), fetch_one=True)['total']
            return jsonify({
                'paid_back': back,
                'id': expense['id'],
                'amount': expense['amount'],
                'category': expense['category'],
                'note': expense['note'],
                'date': str(expense['date'])[:10] if expense['date'] else None,
                'is_essential': bool(expense['is_essential']),
                'payment_method': expense.get('payment_method', 'Cash'),
                'is_tax_deductible': bool(expense.get('is_tax_deductible', False)),
                'workspace_id': expense['workspace_id'],
                'account_id': expense['account_id']
            })
        return jsonify({'error': 'Expense not found'}), 404

    elif request.method == "PUT":
        data = request.json
        existing = execute_query(
            "SELECT amount, date, workspace_id, category FROM expenses WHERE id = ? AND user_id = ?",
            (expense_id, user_id), fetch_one=True
        )
        if not existing:
            return jsonify({'error': 'Expense not found'}), 404

        # Keep the stored date unless a new one is sent
        try:
            date_obj = parse_past_day(data.get('date') or existing['date'] or user_now())
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
        expense_date = date_obj.isoformat()

        # Sharing only changes when it is sent
        workspace_id = existing['workspace_id']
        if 'workspace_id' in data:
            try:
                workspace_id = _get_shared_workspace(data, user_id)
            except ValueError as e:
                return jsonify({'success': False, 'message': str(e)}), 400

        day_of_week = date_obj.strftime('%A')
        is_essential = db_bool(data.get('is_essential'))
        payment_method = data.get('payment_method', 'Cash')
        is_tax_deductible = db_bool(data.get('is_tax_deductible'))
        amount = parse_amount(data.get('amount'), allow_zero=not existing['amount'])  # 0 once others paid all of it back
        new_account_id = own_account_id(data.get('account_id'), user_id)
        
        with transaction() as run:
            old = run("SELECT amount, account_id FROM expenses WHERE id=? AND user_id=?" + row_lock(), (expense_id, user_id), fetch_one=True)
            if not old:
                return jsonify({'error': 'Expense not found'}), 404
            owed = still_owed(run, expense_id)
            if amount < owed - 0.01:
                return jsonify({'success': False, 'message': 'Others still owe you more than this for the expense. Settle the split first, or enter a higher amount.'}), 400
            # Like sharing, the account only changes when it is sent
            account_id = new_account_id if 'account_id' in data else old['account_id']
            run(
                "UPDATE expenses SET amount=?, category=?, note=?, date=?, day_of_week=?, is_essential=?, payment_method=?, is_tax_deductible=?, workspace_id=?, account_id=? WHERE id=? AND user_id=?",
                (amount, data['category'], data.get('note', ''), expense_date, day_of_week, is_essential, payment_method, is_tax_deductible, workspace_id, account_id, expense_id, user_id)
            )
            change_balance(run, old['account_id'], user_id, float(old['amount'] or 0))
            change_balance(run, account_id, user_id, -amount)
        if data['category'] != existing['category']:
            _learn_category(user_id, data.get('note', ''), data['category'])  # For the next payment to the same place
        try:
            cache.clear()
        except:
            pass
        return jsonify({'success': True, 'message': 'Expense updated successfully'})

    elif request.method == "DELETE":
        with transaction() as run:
            old = run("SELECT amount, account_id FROM expenses WHERE id=? AND user_id=?" + row_lock(), (expense_id, user_id), fetch_one=True)
            if old:
                run("DELETE FROM expenses WHERE id=? AND user_id=?", (expense_id, user_id))
                change_balance(run, old['account_id'], user_id, float(old['amount'] or 0))
        try:
            cache.clear()
        except:
            pass
        return jsonify({'success': True, 'message': 'Expense deleted successfully'})

FREQUENCIES = {
    'daily': relativedelta(days=1), 'weekly': relativedelta(weeks=1),
    'monthly': relativedelta(months=1), 'yearly': relativedelta(years=1)
}

def _bill_date(value):
    try:
        day = to_date(value)
    except (TypeError, ValueError):
        raise ValueError('Invalid date. Use YYYY-MM-DD.') from None
    if not 2000 <= day.year <= 2100:
        raise ValueError('Choose a date after the year 2000')
    return day

def next_due_date(start, frequency, not_before):
    """The first due date on or after a day. Counting from the start keeps a bill on the 31st at the end of the month."""
    if frequency not in FREQUENCIES:
        raise ValueError('Choose daily, weekly, monthly or yearly')
    periods, due = 0, start
    while due < not_before:
        periods += 1
        due = start + FREQUENCIES[frequency] * periods
    return due

# ============================================
# Recurring Expenses Endpoints (Power Feature)
# ============================================
@expenses_bp.route("/api/recurring-expenses", methods=["GET", "POST"])
@login_required
def recurring_expenses():
    user_id = request.user_id

    if request.method == "POST":
        data = request.json
        name = (data.get('name') or '').strip()
        start_date = data.get('start_date')
        if not name or not start_date:
            return jsonify({'success': False, 'message': 'Name and date are required'}), 400
        amount = parse_amount(data.get('amount'))
        frequency = data.get('frequency', 'monthly')
        try:
            next_due = next_due_date(_bill_date(start_date), frequency, not_before=user_now().date())
        except ValueError as e:
            return jsonify({'success': False, 'message': str(e)}), 400
        
        new_id = execute_query("""
            INSERT INTO recurring_expenses 
            (user_id, name, amount, category, frequency, start_date, next_due_date, end_date, note, reminder_days, account_id) 
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, name, amount, data.get('category') or 'Other', frequency, start_date, next_due.isoformat(),
              data.get('end_date') or None, data.get('note', ''), data.get('reminder_days', 3),
              own_account_id(data.get('account_id'), user_id)), commit=True, return_id=True)
        
        return jsonify({
            'success': True, 
            'message': 'Recurring expense created',
            'id': new_id,
            'next_due_date': str(next_due)
        }), 201

    # GET - List all recurring expenses
    rows = execute_query("""
        SELECT id, name, amount, category, frequency, start_date, next_due_date, 
               end_date, note, is_active, reminder_days, last_created_date, created_at, account_id
        FROM recurring_expenses 
        WHERE user_id = ? 
        ORDER BY next_due_date ASC
    """, (user_id,), fetch_all=True)
    
    expenses = []
    for r in rows:
        expenses.append({
            'id': r['id'], 
            'name': r['name'], 
            'amount': r['amount'], 
            'category': r['category'], 
            'frequency': r['frequency'], 
            'start_date': r['start_date'], 
            'next_due_date': r['next_due_date'], 
            'end_date': r['end_date'], 
            'note': r['note'], 
            'is_active': bool(r['is_active']), 
            'reminder_days': r['reminder_days'], 
            'last_created_date': r['last_created_date'], 
            'created_at': r['created_at'],
            'account_id': r['account_id']
        })
    
    return jsonify({'recurring_expenses': expenses})


@expenses_bp.route("/api/recurring-expenses/<int:recurring_id>", methods=["GET", "PUT", "DELETE"])
@login_required
def recurring_expense_detail(recurring_id):
    user_id = request.user_id

    if request.method == "GET":
        r = execute_query("""
            SELECT id, name, amount, category, frequency, start_date, next_due_date, 
                   end_date, note, is_active, reminder_days, last_created_date, created_at, account_id
            FROM recurring_expenses 
            WHERE id = ? AND user_id = ?
        """, (recurring_id, user_id), fetch_one=True)
        
        if not r:
            return jsonify({'error': 'Recurring expense not found'}), 404
            
        return jsonify({
            'id': r['id'], 
            'name': r['name'], 
            'amount': r['amount'], 
            'category': r['category'], 
            'frequency': r['frequency'], 
            'start_date': r['start_date'], 
            'next_due_date': r['next_due_date'], 
            'end_date': r['end_date'], 
            'note': r['note'], 
            'is_active': bool(r['is_active']), 
            'reminder_days': r['reminder_days'], 
            'last_created_date': r['last_created_date'], 
            'created_at': r['created_at'],
            'account_id': r['account_id']
        })

    elif request.method == "PUT":
        data = dict(request.json or {})
        if 'name' in data and not (data['name'] or '').strip():
            return jsonify({'success': False, 'message': 'Name is required'}), 400
        if 'amount' in data:
            data['amount'] = parse_amount(data['amount'])
        if 'account_id' in data:
            data['account_id'] = own_account_id(data['account_id'], user_id)
        if data.get('frequency', 'monthly') not in FREQUENCIES:
            return jsonify({'success': False, 'message': 'Choose daily, weekly, monthly or yearly'}), 400
        if 'next_due_date' in data:
            try:
                # The new date is also what later due dates are counted from
                data['next_due_date'] = data['start_date'] = _bill_date(data['next_due_date']).isoformat()
            except ValueError as e:
                return jsonify({'success': False, 'message': str(e)}), 400
        
        # Build dynamic update query
        fields = []
        values = []
        
        field_mapping = {
            'name': 'name', 'amount': 'amount', 'category': 'category',
            'frequency': 'frequency', 'start_date': 'start_date', 
            'next_due_date': 'next_due_date', 'end_date': 'end_date',
            'note': 'note', 'is_active': 'is_active', 'reminder_days': 'reminder_days',
            'account_id': 'account_id'
        }
        
        for key, col in field_mapping.items():
            if key in data:
                fields.append(f"{col} = ?")
                values.append(data[key] if key != 'is_active' else db_bool(data[key]))
        
        if not fields:
            return jsonify({'error': 'No valid fields to update'}), 400
            
        values.extend([recurring_id, user_id])
        
        execute_query(f"UPDATE recurring_expenses SET {', '.join(fields)} WHERE id = ? AND user_id = ?", values, commit=True)
        return jsonify({'success': True, 'message': 'Recurring expense updated'})

    elif request.method == "DELETE":
        execute_query("DELETE FROM recurring_expenses WHERE id = ? AND user_id = ?", (recurring_id, user_id), commit=True)
        return jsonify({'success': True, 'message': 'Recurring expense deleted'})


@expenses_bp.route("/api/recurring-expenses/<int:recurring_id>/process", methods=["POST"])
@login_required
def process_recurring_expense(recurring_id):
    """Manually process a recurring expense (create actual expense entry)"""
    user_id = request.user_id
    
    today = user_now().date()

    # Add the expense and move the schedule in one transaction, so a failure leaves neither behind
    with transaction() as run:
        r = run("""
            SELECT name, amount, category, frequency, start_date, next_due_date, end_date, is_active, note, account_id
            FROM recurring_expenses 
            WHERE id = ? AND user_id = ?
        """ + row_lock(), (recurring_id, user_id), fetch_one=True)
        if not r:
            return jsonify({'success': False, 'message': 'Bill not found'}), 404
        if not r['is_active']:
            return jsonify({'success': False, 'message': 'This bill is paused'}), 400

        due = to_date(r['next_due_date'])
        # Two clicks, or two open tabs, must not pay the same bill twice
        paid_date = (request.get_json(silent=True) or {}).get('due_date')
        if paid_date and str(paid_date)[:10] != due.isoformat():
            return jsonify({'success': False, 'message': 'This payment was already recorded'}), 409

        frequency = r['frequency'] if r['frequency'] in FREQUENCIES else 'monthly'
        new_next_due = next_due_date(min(to_date(r['start_date']), due), frequency, not_before=due + timedelta(days=1))
        is_still_active = not r['end_date'] or new_next_due <= to_date(r['end_date'])
        run("UPDATE recurring_expenses SET next_due_date = ?, last_created_date = ?, is_active = ? WHERE id = ? AND user_id = ?",
            (new_next_due.isoformat(), today.isoformat(), db_bool(is_still_active), recurring_id, user_id))

        note = f"[Recurring] {r['name']}: {r['note']}" if r['note'] else f"[Recurring] {r['name']}"
        expense_id, from_phone = record_bill_payment(
            run, user_id, amount=r['amount'], category=r['category'], note=note, account_id=r['account_id'], today=today)
    cache.clear()
    
    return jsonify({
        'success': True,
        'message': 'Expense created from recurring',
        'from_phone': from_phone,
        'expense_id': expense_id,
        'next_due_date': new_next_due.isoformat(),
        'is_active': bool(is_still_active)
    })


@expenses_bp.route("/api/recurring-expenses/due", methods=["GET"])
@login_required
def get_due_recurring_expenses():
    """Get recurring expenses that are due or upcoming"""
    user_id = request.user_id
    
    today = user_now().date()
    
    # Get expenses due within next 7 days
    rows = execute_query(f"""
        SELECT id, name, amount, category, frequency, next_due_date, reminder_days
        FROM recurring_expenses 
        WHERE user_id = ? AND is_active = ?
        AND {get_date_extractor_sql('next_due_date')} <= {get_date_add_sql(get_current_date_sql(), '7 days')}
        ORDER BY next_due_date ASC
    """, (user_id, db_bool(True)), fetch_all=True)
    
    due_expenses = []
    for r in rows:
        due_date_val = r['next_due_date']
        due_date = datetime.strptime(due_date_val, '%Y-%m-%d').date() if isinstance(due_date_val, str) else due_date_val
        days_until_due = (due_date - today).days
        
        status = 'overdue' if days_until_due < 0 else ('due_today' if days_until_due == 0 else 'upcoming')
        
        due_expenses.append({
            'id': r['id'], 
            'name': r['name'], 
            'amount': r['amount'], 
            'category': r['category'], 
            'frequency': r['frequency'], 
            'next_due_date': r['next_due_date'], 
            'days_until_due': days_until_due, 
            'status': status
        })
    
    return jsonify({'due_expenses': due_expenses})

# ============================================
# Quick Add Templates
# ============================================
@expenses_bp.route("/api/expenses/templates", methods=["GET"])
@login_required
def get_expense_templates():
    """Get the user's most frequent unique transaction patterns to use as templates"""
    user_id = request.user_id
    
    try:
        # Query to get the top 5 most frequently occurring category+note combinations 
        # to act as quick-add templates. Exclude empty notes and auto-generated recurring notes.
        rows = execute_query("""
            SELECT category, note, AVG(amount) as avg_amount, COUNT(*) as freq
            FROM expenses
            WHERE user_id = ? AND note IS NOT NULL AND note != '' AND note NOT LIKE '[Recurring]%'
            GROUP BY category, note
            ORDER BY freq DESC, MAX(date) DESC
            LIMIT 5
        """, (user_id,), fetch_all=True)
        
        templates = []
        for r in rows:
            if isinstance(r, dict):
                templates.append({
                    'category': r.get('category'),
                    'note': r.get('note'),
                    'amount': round(float(r.get('avg_amount') or 0), 2)
                })
            else:
                # Fallback for tuples if DictCursor/Row is missing
                templates.append({
                    'category': r[0],
                    'note': r[1],
                    'amount': round(float(r[2] or 0), 2)
                })
            
        return jsonify({'success': True, 'templates': templates})
    except Exception as e:
        if 'current_app' in globals() or 'current_app' in locals():
            current_app.logger.error(f"Error fetching expense templates: {str(e)}")
        else:
            print(f"Error fetching expense templates: {str(e)}")
        return jsonify({'success': False, 'message': 'Failed to fetch templates'}), 500
