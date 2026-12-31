from flask import Blueprint, request, jsonify, session
from utils import get_db_connection, sql, login_required, parse_profile
from datetime import datetime

profile_bp = Blueprint('profile', __name__)

@profile_bp.route("/api/user/profile", methods=["GET", "PUT"])
@login_required
def profile():
    conn = get_db_connection()
    c = conn.cursor()
    user_id = request.user_id

    if request.method == "PUT":
        data = request.json
        c.execute(sql("UPDATE users SET full_name=?, age=?, occupation=?, monthly_income=? WHERE id=?"),
                  (*parse_profile(data), user_id))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'Profile updated successfully'})

    c.execute(sql("SELECT username, email, full_name, age, occupation, monthly_income, profile_created FROM users WHERE id=?"), (user_id,))
    u = c.fetchone()
    conn.close()
    
    if not u:
        return jsonify({'error': 'User not found'}), 404
        
    return jsonify({
        'username': u[0],
        'email': u[1],
        'full_name': u[2],
        'age': u[3],
        'occupation': u[4],
        'monthly_income': u[5],
        'profile_created': u[6]
    })
