from flask import Blueprint, request, jsonify
from utils import sql, login_required, execute_query

todos_bp = Blueprint('todos', __name__)

@todos_bp.route("/api/todos", methods=["GET", "POST"])
@login_required
def todos():
    if request.method == "POST":
        data = request.json
        execute_query(sql("INSERT INTO todos (user_id, title, description, category, priority, due_date, status) VALUES (?,?,?,?,?,?,?)"),
                  (request.user_id, data['title'], data.get('description', ''), 
                   data.get('category', 'Personal'), data.get('priority', 'medium'),
                   data.get('due_date', ''), 'pending'), commit=True)
        return jsonify({'success': True, 'message': 'Todo added'})

    todos_raw = execute_query(
        sql("SELECT id, title, description, category, priority, due_date, status FROM todos WHERE user_id=? ORDER BY created_at DESC"),
        (request.user_id,), fetch_all=True
    ) or []
    
    todos_list = []
    for t in todos_raw:
        row = dict(t) if isinstance(t, dict) else {
            'id': t[0], 'title': t[1], 'description': t[2], 'category': t[3],
            'priority': t[4], 'due_date': t[5], 'status': t[6]
        }
        # Issue 11 fix: expose is_completed boolean mapped from status string
        # Also expose 'completed' alias for backward compatibility
        row['is_completed'] = row.get('status') == 'completed'
        row['completed'] = row['is_completed']
        todos_list.append(row)
    
    return jsonify({'todos': todos_list})

@todos_bp.route("/api/todos/<int:todo_id>", methods=["PUT", "DELETE"])
@login_required
def todo_detail(todo_id):
    if request.method == "PUT":
        data = request.json
        # Support is_completed boolean (frontend) OR direct status string
        if 'is_completed' in data and len(data) <= 2:
            new_status = 'completed' if data['is_completed'] else 'pending'
            execute_query(sql("UPDATE todos SET status=? WHERE id=? AND user_id=?"),
                          (new_status, todo_id, request.user_id), commit=True)
        elif 'completed' in data and len(data) == 1:
            new_status = 'completed' if data['completed'] else 'pending'
            execute_query(sql("UPDATE todos SET status=? WHERE id=? AND user_id=?"),
                          (new_status, todo_id, request.user_id), commit=True)
        elif 'status' in data and len(data) == 1:
            execute_query(sql("UPDATE todos SET status=? WHERE id=? AND user_id=?"),
                          (data['status'], todo_id, request.user_id), commit=True)
        else:
            # Full update - map is_completed to status if present
            status = 'completed' if data.get('is_completed') else 'pending'
            execute_query(sql("""
                UPDATE todos SET title=?, description=?, category=?,
                                priority=?, due_date=?, status=?
                WHERE id=? AND user_id=?
            """), (data['title'], data.get('description', ''), data.get('category', 'Personal'),
                  data.get('priority', 'medium'), data.get('due_date', ''), status, todo_id, request.user_id),
            commit=True)
        return jsonify({'success': True, 'message': 'Todo updated'})

    elif request.method == "DELETE":
        execute_query(sql("DELETE FROM todos WHERE id=? AND user_id=?"), (todo_id, request.user_id), commit=True)
        return jsonify({'success': True, 'message': 'Todo deleted'})
