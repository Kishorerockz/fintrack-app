from flask import Blueprint, request, jsonify, session
from utils import find_user, get_db_connection, sql, is_using_postgres, get_current_user, login_required, USING_POSTGRES, fetch_val, execute_query, execute_transaction, get_date_format_sql
from datetime import datetime

workspaces_bp = Blueprint('workspaces', __name__)

def is_workspace_member(workspace_id, user_id):
    """True for the owner and for members who accepted their invitation"""
    return bool(execute_query("""
        SELECT 1 FROM workspaces WHERE id = ? AND owner_id = ?
        UNION
        SELECT 1 FROM workspace_members WHERE workspace_id = ? AND user_id = ? AND status = 'accepted'
    """, (workspace_id, user_id, workspace_id, user_id), fetch_one=True))

@workspaces_bp.route("/api/workspaces", methods=["GET"])
@login_required
def get_workspaces():
    user_id = request.user_id
    
    # Only show workspaces where user is owner OR accepted member
    rows = execute_query(sql("""
        SELECT w.id, w.name, w.owner_id, wm.role 
        FROM workspaces w
        LEFT JOIN workspace_members wm ON w.id = wm.workspace_id AND wm.user_id = ? AND wm.status = 'accepted'
        WHERE w.owner_id = ? OR (wm.user_id = ? AND wm.status = 'accepted')
    """), (user_id, user_id, user_id), fetch_all=True)
        
    workspaces = []
    for row in rows:
        w_id = row['id']
        name = row['name']
        owner_id = row['owner_id']
        role = row['role']
        
        if owner_id == user_id:
            role = 'owner'
            
        if not any(w['id'] == w_id for w in workspaces):
            workspaces.append({
                'id': w_id,
                'name': name,
                'role': role,
                'is_owner': owner_id == user_id
            })
            
    return jsonify({'success': True, 'workspaces': workspaces})
    

@workspaces_bp.route("/api/workspaces", methods=["POST"])
@login_required
def create_workspace():
    user_id = request.user_id
    data = request.json
    name = (data.get('name') or '').strip()
    
    if not name:
        return jsonify({'success': False, 'message': 'Workspace name is required'}), 400
        
    workspace_id = execute_query(
        sql("INSERT INTO workspaces (name, owner_id) VALUES (?, ?)"),
        (name, user_id),
        commit=True,
        return_id=True
    )
    return jsonify({'success': True, 'message': 'Workspace created', 'workspace_id': workspace_id})

def _owned_workspace(workspace_id, user_id):
    return execute_query("SELECT id FROM workspaces WHERE id = ? AND owner_id = ?", (workspace_id, user_id), fetch_one=True)

@workspaces_bp.route("/api/workspaces/<int:workspace_id>", methods=["PUT", "DELETE"])
@login_required
def change_workspace(workspace_id):
    """Rename or delete a workspace. Only its owner can."""
    if not _owned_workspace(workspace_id, request.user_id):
        return jsonify({'success': False, 'message': 'Only the owner can change this workspace'}), 403

    if request.method == "PUT":
        name = str((request.json or {}).get('name') or '').strip()[:100]
        if not name:
            return jsonify({'success': False, 'message': 'Workspace name is required'}), 400
        execute_query("UPDATE workspaces SET name = ? WHERE id = ?", (name, workspace_id), commit=True)
        return jsonify({'success': True, 'message': 'Workspace renamed'})

    # Everyone keeps the expenses they added, as personal expenses
    execute_transaction([
        ("UPDATE expenses SET workspace_id = NULL WHERE workspace_id = ?", (workspace_id,)),
        ("DELETE FROM workspace_members WHERE workspace_id = ?", (workspace_id,)),
        ("DELETE FROM workspaces WHERE id = ?", (workspace_id,)),
    ])
    return jsonify({'success': True, 'message': 'Workspace deleted'})

@workspaces_bp.route("/api/workspaces/<int:workspace_id>/members/<int:member_id>", methods=["DELETE"])
@login_required
def remove_workspace_member(workspace_id, member_id):
    """The owner removes someone or cancels their invitation, or a member leaves"""
    user_id = request.user_id
    is_owner = bool(_owned_workspace(workspace_id, user_id))
    if member_id != user_id and not is_owner:
        return jsonify({'success': False, 'message': 'Only the owner can remove members'}), 403
    if member_id == user_id and is_owner:
        return jsonify({'success': False, 'message': "You own this workspace, so you can't leave it. You can delete it instead."}), 400
    if not execute_query("SELECT 1 AS found FROM workspace_members WHERE workspace_id = ? AND user_id = ?",
                         (workspace_id, member_id), fetch_one=True):
        return jsonify({'success': False, 'message': 'Not a member of this workspace'}), 404

    # Their expenses stay theirs, as personal expenses
    execute_transaction([
        ("UPDATE expenses SET workspace_id = NULL WHERE workspace_id = ? AND user_id = ?", (workspace_id, member_id)),
        ("DELETE FROM workspace_members WHERE workspace_id = ? AND user_id = ?", (workspace_id, member_id)),
    ])
    return jsonify({'success': True, 'message': 'You left the workspace' if member_id == user_id else 'Member removed'})

@workspaces_bp.route("/api/workspaces/<int:workspace_id>/members", methods=["GET"])
@login_required
def get_workspace_members(workspace_id):
    user_id = request.user_id
    
    # Verify user is part of this workspace
    if not is_workspace_member(workspace_id, user_id):
        return jsonify({'success': False, 'message': 'Access denied'}), 403
    
    # Get owner
    owner = execute_query(sql("""
        SELECT u.id, u.username, u.email, u.profile_pic, 'owner' as role
        FROM users u
        JOIN workspaces w ON w.owner_id = u.id
        WHERE w.id = ?
    """), (workspace_id,), fetch_one=True)
    
    members = []
    if owner:
        members.append({
            'id': owner['id'],
            'username': owner['username'],
            'email': owner['email'],
            'profile_pic': owner['profile_pic'],
            'role': 'owner',
            'status': 'accepted'
        })
    
    # Get accepted members
    rows = execute_query(sql("""
        SELECT u.id, u.username, u.email, u.profile_pic, wm.role, wm.status
        FROM workspace_members wm
        JOIN users u ON wm.user_id = u.id
        WHERE wm.workspace_id = ? AND wm.status = 'accepted'
    """), (workspace_id,), fetch_all=True)
    
    for row in rows:
        uid = row['id']
        if not any(m['id'] == uid for m in members):
            members.append({
                'id': uid,
                'username': row['username'],
                'email': row['email'],
                'profile_pic': row['profile_pic'],
                'role': row['role'],
                'status': row['status']
            })
    
    # The owner can also cancel invitations nobody has answered yet
    pending = []
    if owner and owner['id'] == user_id:
        pending = execute_query("""
            SELECT u.id, u.username FROM workspace_members wm JOIN users u ON wm.user_id = u.id
            WHERE wm.workspace_id = ? AND wm.status = 'pending' ORDER BY u.username
        """, (workspace_id,), fetch_all=True) or []

    return jsonify({'success': True, 'members': members, 'pending': pending})
    

@workspaces_bp.route("/api/workspaces/<int:workspace_id>/expenses", methods=["GET"])
@login_required
def get_workspace_expenses(workspace_id):
    """Expenses that members chose to share with this workspace, newest first"""
    user_id = request.user_id
    if not is_workspace_member(workspace_id, user_id):
        return jsonify({'success': False, 'message': 'Workspace not found'}), 404

    # Only count people who belong to the workspace now
    shared = """
        FROM expenses e
        JOIN users u ON u.id = e.user_id
        JOIN workspaces w ON w.id = e.workspace_id
        WHERE e.workspace_id = ? AND (e.user_id = w.owner_id OR EXISTS (
            SELECT 1 FROM workspace_members wm
            WHERE wm.workspace_id = w.id AND wm.user_id = e.user_id AND wm.status = 'accepted'
        ))
    """
    try:
        workspace = execute_query("SELECT id, name, owner_id FROM workspaces WHERE id = ?", (workspace_id,), fetch_one=True)
        rows = execute_query(f"""
            SELECT e.id, e.amount, e.category, e.note, SUBSTR(CAST(e.date AS TEXT), 1, 10) as date,
                   e.user_id, COALESCE(NULLIF(u.full_name, ''), u.username) as added_by
            {shared}
            ORDER BY e.date DESC, e.id DESC LIMIT 200
        """, (workspace_id,), fetch_all=True) or []
        totals = execute_query(f"""
            SELECT e.user_id, COALESCE(NULLIF(u.full_name, ''), u.username) as name, SUM(e.amount) as total
            {shared}
            GROUP BY e.user_id, u.full_name, u.username
            ORDER BY total DESC
        """, (workspace_id,), fetch_all=True) or []

        return jsonify({
            'success': True,
            'workspace': {'id': workspace['id'], 'name': workspace['name'], 'is_owner': workspace['owner_id'] == user_id},
            'expenses': [{
                'id': row['id'],
                'amount': float(row['amount'] or 0),
                'category': row['category'],
                'note': row['note'],
                'date': row['date'],
                'added_by': row['added_by'],
                'is_mine': row['user_id'] == user_id
            } for row in rows],
            'members': [{'id': row['user_id'], 'name': row['name'], 'total': float(row['total'] or 0)} for row in totals],
            'total': sum(float(row['total'] or 0) for row in totals)
        })
    except Exception as e:
        print(f"Error fetching workspace expenses: {e}")
        return jsonify({'success': False, 'message': 'Failed to load workspace expenses'}), 500

@workspaces_bp.route("/api/workspaces/<int:workspace_id>/invite", methods=["POST"])
@login_required
def invite_member(workspace_id):
    user_id = request.user_id
    data = request.json
    invitee_identifier = str(data.get('identifier') or '').strip()  # email or username
    
    if not invitee_identifier:
        return jsonify({'success': False, 'message': 'Username or email required'}), 400
    
    # Verify ownership
    workspace = execute_query(sql("SELECT owner_id FROM workspaces WHERE id = ?"), (workspace_id,), fetch_one=True)
    if not workspace:
        return jsonify({'success': False, 'message': 'Workspace not found'}), 404
        
    owner_id = workspace['owner_id']
    if owner_id != user_id:
        return jsonify({'success': False, 'message': 'Only workspace owner can invite members'}), 403
        
    # Find user to invite
    invitee = find_user(invitee_identifier, 'id')
                 
    if not invitee:
        return jsonify({'success': False, 'message': 'User not found'}), 404
        
    invitee_id = invitee['id']
    if invitee_id == user_id:
        return jsonify({'success': False, 'message': 'Cannot invite yourself'}), 400
    
    # Check if already a member or has a pending invite
    existing = execute_query(sql("SELECT status FROM workspace_members WHERE workspace_id = ? AND user_id = ?"),
             (workspace_id, invitee_id), fetch_one=True)
    
    if existing:
        status = existing['status']
        if status == 'accepted':
            return jsonify({'success': False, 'message': 'User is already a member'}), 400
        elif status == 'pending':
            return jsonify({'success': False, 'message': 'Invitation already pending'}), 400
        elif status == 'declined':
            # Re-invite: update status back to pending
            execute_query(sql("UPDATE workspace_members SET status = 'pending', invited_by = ? WHERE workspace_id = ? AND user_id = ?"),
                     (user_id, workspace_id, invitee_id), commit=True)
    else:
        # Create new pending invitation
        execute_query(sql("INSERT INTO workspace_members (workspace_id, user_id, role, status, invited_by) VALUES (?, ?, ?, ?, ?)"), 
                     (workspace_id, invitee_id, 'member', 'pending', user_id), commit=True)
                 
    return jsonify({'success': True, 'message': 'Invitation sent successfully'})
    


# ---- Invitation endpoints for the INVITED user ----

@workspaces_bp.route("/api/workspaces/invitations", methods=["GET"])
@login_required
def get_pending_invitations():
    """Get all pending workspace invitations for the current user"""
    user_id = request.user_id
    
    rows = execute_query(sql("""
        SELECT w.id, w.name, wm.joined_at, u.username as invited_by_name, u.profile_pic as invited_by_pic
        FROM workspace_members wm
        JOIN workspaces w ON wm.workspace_id = w.id
        LEFT JOIN users u ON wm.invited_by = u.id
        WHERE wm.user_id = ? AND wm.status = 'pending'
        ORDER BY wm.joined_at DESC
    """), (user_id,), fetch_all=True)
    
    invitations = []
    for row in rows:
        invitations.append({
            'workspace_id': row['id'],
            'workspace_name': row['name'],
            'invited_at': row['joined_at'],
            'invited_by': row['invited_by_name'],
            'invited_by_pic': row['invited_by_pic'],
        })
    
    return jsonify({'success': True, 'invitations': invitations})


@workspaces_bp.route("/api/workspaces/<int:workspace_id>/accept", methods=["POST"])
@login_required
def accept_invitation(workspace_id):
    """Accept a pending workspace invitation"""
    user_id = request.user_id
    
    row = execute_query(sql("SELECT status FROM workspace_members WHERE workspace_id = ? AND user_id = ?"),
             (workspace_id, user_id), fetch_one=True)
    
    if not row:
        return jsonify({'success': False, 'message': 'No invitation found'}), 404
    
    status = row['status']
    if status != 'pending':
        return jsonify({'success': False, 'message': 'No pending invitation for this workspace'}), 400
    
    execute_query(sql("UPDATE workspace_members SET status = 'accepted' WHERE workspace_id = ? AND user_id = ?"),
             (workspace_id, user_id), commit=True)
    
    return jsonify({'success': True, 'message': 'Invitation accepted! You are now a member.'})


@workspaces_bp.route("/api/workspaces/<int:workspace_id>/decline", methods=["POST"])
@login_required
def decline_invitation(workspace_id):
    """Decline a pending workspace invitation"""
    user_id = request.user_id
    
    row = execute_query(sql("SELECT status FROM workspace_members WHERE workspace_id = ? AND user_id = ?"),
             (workspace_id, user_id), fetch_one=True)
    
    if not row:
        return jsonify({'success': False, 'message': 'No invitation found'}), 404
    
    status = row['status']
    if status != 'pending':
        return jsonify({'success': False, 'message': 'No pending invitation for this workspace'}), 400
    
    execute_query(sql("DELETE FROM workspace_members WHERE workspace_id = ? AND user_id = ?"),
             (workspace_id, user_id), commit=True)
    
    return jsonify({'success': True, 'message': 'Invitation declined.'})
