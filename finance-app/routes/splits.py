from flask import Blueprint, request, jsonify, session
from utils import get_db_connection, sql, is_using_postgres, get_current_user, login_required, db_bool, get_boolean_sql, execute_query, parse_amount, transaction
from app_extensions import cache
from services.splits import settle
from datetime import datetime

try:
    from psycopg2.extras import RealDictCursor
except ImportError:
    RealDictCursor = None

splits_bp = Blueprint('splits', __name__)

@splits_bp.route("/api/splits/owed", methods=["GET"])
@login_required
def get_owed_splits():
    user_id = request.user_id
    
    # Get splits where user is owed money (they created the expense, someone else owes)
    rows = execute_query("""
        SELECT s.id, s.amount, s.is_settled, s.paid_at, s.created_at,
               e.id as expense_id, e.category, e.note, e.amount as total_expense_amount,
               u.id as partner_id, u.username as partner_name, u.profile_pic
        FROM expense_splits s
        JOIN expenses e ON s.expense_id = e.id
        JOIN users u ON s.owed_by_user_id = u.id
        WHERE e.user_id = ? AND s.is_settled = ?
        ORDER BY s.created_at DESC
    """, (user_id, db_bool(False)), fetch_all=True)
        
    splits = []
    for row in rows:
        splits.append({
            'id': row['id'],
            'amount': row['amount'],
            'is_settled': bool(row['is_settled']),
            'is_paid': bool(row['paid_at']),  # The person who owes it says so
            'created_at': row['created_at'],
            'expense': {
                'id': row['expense_id'],
                'category': row['category'],
                'note': row['note'],
                'total_amount': row['total_expense_amount'],
            },
            'partner': {
                'id': row['partner_id'],
                'name': row['partner_name'],
                'profile_pic': row['profile_pic']
            }
        })
        
    return jsonify({'success': True, 'splits': splits})
    

@splits_bp.route("/api/splits/owing", methods=["GET"])
@login_required
def get_owing_splits():
    user_id = request.user_id
    
    # Get splits where user owes money (someone else created expense)
    rows = execute_query("""
        SELECT s.id, s.amount, s.is_settled, s.paid_at, s.created_at,
               e.id as expense_id, e.category, e.note, e.amount as total_expense_amount,
               u.id as partner_id, u.username as partner_name, u.profile_pic
        FROM expense_splits s
        JOIN expenses e ON s.expense_id = e.id
        JOIN users u ON e.user_id = u.id
        WHERE s.owed_by_user_id = ? AND s.is_settled = ?
        ORDER BY s.created_at DESC
    """, (user_id, db_bool(False)), fetch_all=True)
        
    splits = []
    for row in rows:
        splits.append({
            'id': row['id'],
            'amount': row['amount'],
            'is_settled': bool(row['is_settled']),
            'is_paid': bool(row['paid_at']),  # The person who owes it says so
            'created_at': row['created_at'],
            'expense': {
                'id': row['expense_id'],
                'category': row['category'],
                'note': row['note'],
                'total_amount': row['total_expense_amount'],
            },
            'partner': {
                'id': row['partner_id'],
                'name': row['partner_name'],
                'profile_pic': row['profile_pic']
            }
        })
        
    return jsonify({'success': True, 'splits': splits})
    

@splits_bp.route("/api/splits/<int:split_id>/settle", methods=["POST"])
@login_required
def settle_split(split_id):
    """
    Only the person who is owed the money can settle a split. When the other one calls this,
    it says "I've paid", and the split stays open until the owner confirms that the money arrived.
    """
    split = _find_split(split_id)
    if not split:
        return jsonify({'success': False, 'message': 'Split record not found'}), 404
    now = datetime.utcnow().strftime('%Y-%m-%d %H:%M:%S')

    if request.user_id == split['expense_owner_id']:
        with transaction() as run:
            settle(run, split_id, request.user_id)
        cache.clear()
        return jsonify({'success': True, 'settled': True, 'message': 'Split marked as settled'})
    if request.user_id == split['owed_by_user_id']:
        execute_query("UPDATE expense_splits SET paid_at = ? WHERE id = ? AND is_settled = ?", (now, split_id, db_bool(False)), commit=True)
        return jsonify({'success': True, 'settled': False, 'message': 'Marked as paid. It is settled once they confirm it.'})
    return jsonify({'success': False, 'message': 'Unauthorized to settle this split'}), 403


@splits_bp.route("/api/splits/<int:split_id>/not-received", methods=["POST"])
@login_required
def split_not_received(split_id):
    """The owner didn't get the money, so the other person is asked again"""
    split = _find_split(split_id)
    if not split or request.user_id != split['expense_owner_id']:
        return jsonify({'success': False, 'message': 'Split record not found'}), 404
    execute_query("UPDATE expense_splits SET paid_at = NULL WHERE id = ? AND is_settled = ?", (split_id, db_bool(False)), commit=True)
    return jsonify({'success': True, 'message': 'They will be asked again'})


def _find_split(split_id):
    return execute_query("""
        SELECT s.owed_by_user_id, e.user_id as expense_owner_id
        FROM expense_splits s
        JOIN expenses e ON s.expense_id = e.id
        WHERE s.id = ?
    """, (split_id,), fetch_one=True)


def share_a_workspace(user_id, other_id):
    """True if both people belong to the same workspace. Members had to accept an invitation."""
    return bool(execute_query("""
        SELECT 1 FROM workspaces w
        WHERE (w.owner_id = ? OR EXISTS (
            SELECT 1 FROM workspace_members m WHERE m.workspace_id = w.id AND m.user_id = ? AND m.status = 'accepted'))
        AND (w.owner_id = ? OR EXISTS (
            SELECT 1 FROM workspace_members m WHERE m.workspace_id = w.id AND m.user_id = ? AND m.status = 'accepted'))
    """, (user_id, user_id, other_id, other_id), fetch_one=True))

@splits_bp.route("/api/splits", methods=["POST"])
@login_required
def create_split():
    data = request.json
    expense_id = data.get('expense_id')
    owed_by_user_id = data.get('owed_by_user_id')
    amount = data.get('amount')
    
    if not expense_id or not owed_by_user_id or amount is None:
        return jsonify({'success': False, 'message': 'Missing required fields'}), 400
    amount = parse_amount(amount)
        
    # Explicitly cast to ensure DB compatibility (Postgres is strict)
    try:
        expense_id = int(expense_id)
        owed_by_user_id = int(owed_by_user_id)
    except (ValueError, TypeError):
        return jsonify({'success': False, 'message': 'Invalid input types'}), 400

    # Only the owner of an expense may split it; otherwise any user could read its details
    expense = execute_query("SELECT amount FROM expenses WHERE id = ? AND user_id = ?", (expense_id, request.user_id), fetch_one=True)
    if not expense:
        return jsonify({'success': False, 'message': 'Expense not found'}), 404

    if owed_by_user_id == request.user_id or not share_a_workspace(request.user_id, owed_by_user_id):
        return jsonify({'success': False, 'message': 'You can only split with people in your shared workspaces'}), 403

    already = execute_query("SELECT COALESCE(SUM(amount), 0) AS total FROM expense_splits WHERE expense_id = ? AND money_back IS NULL", (expense_id,), fetch_one=True)
    # One paisa of slack for amounts converted from another currency
    if amount + float(already['total']) > float(expense['amount']) + 0.01:
        return jsonify({'success': False, 'message': 'The split is more than the expense'}), 400

    # The other person sees it in their alerts, see _get_people_alerts
    execute_query("INSERT INTO expense_splits (expense_id, owed_by_user_id, amount) VALUES (?, ?, ?)", 
                 (expense_id, owed_by_user_id, amount), commit=True)
    
    return jsonify({'success': True, 'message': 'Split created and notification sent'})
    
