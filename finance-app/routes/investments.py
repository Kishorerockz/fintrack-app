from flask import Blueprint, request, jsonify, session
from datetime import datetime
from utils import get_db_connection, sql, login_required, parse_amount, parse_text

investments_bp = Blueprint('investments', __name__)

@investments_bp.route("/api/investments", methods=["GET"])
@login_required
def get_investments():
    """Get all investments for the current user."""
    user_id = request.user_id
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute(sql("""
            SELECT id, asset_name, asset_symbol, quantity, purchase_price, 
                   current_price, asset_type, notes, created_at, updated_at
            FROM investments
            WHERE user_id = ?
            ORDER BY created_at DESC
        """), (user_id,))
        
        rows = c.fetchall()
        
        investments = []
        for r in rows:
            investments.append({
                'id': r[0],
                'asset_name': r[1],
                'asset_symbol': r[2],
                'quantity': r[3],
                'purchase_price': r[4],
                'current_price': r[5],
                'asset_type': r[6],
                'notes': r[7],
                'created_at': r[8],
                'updated_at': r[9]
            })
            
        return jsonify({
            'success': True,
            'investments': investments
        })
    finally:
        conn.close()

@investments_bp.route("/api/investments", methods=["POST"])
@login_required
def add_investment():
    """Add a new investment."""
    user_id = request.user_id
    data = request.json
    
    name = parse_text(data.get('asset_name'), 'Name')
    symbol = (data.get('asset_symbol') or '').strip().upper()
    quantity = parse_amount(data.get('quantity'), field='Quantity')
    purchase_price = parse_amount(data.get('purchase_price'), allow_zero=True, field='Purchase price')
    current_price = parse_amount(data.get('current_price', purchase_price), allow_zero=True, field='Current price')

    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute(sql("""
            INSERT INTO investments 
            (user_id, asset_name, asset_symbol, quantity, purchase_price, current_price, asset_type, notes)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """), (
            user_id,
            name,
            symbol,
            quantity,
            purchase_price,
            current_price,
            data.get('asset_type', 'Stock'),
            data.get('notes', '')
        ))
        
        new_id = c.lastrowid
        conn.commit()
        
        return jsonify({
            'success': True,
            'message': 'Investment added successfully',
            'investment': {
                'id': new_id,
                'asset_name': name,
                'asset_symbol': symbol,
                'quantity': quantity,
                'purchase_price': purchase_price,
                'current_price': current_price,
                'asset_type': data.get('asset_type', 'Stock'),
                'notes': data.get('notes', '')
            }
        }), 201
    finally:
        conn.close()

@investments_bp.route("/api/investments/<int:investment_id>", methods=["PUT"])
@login_required
def update_investment(investment_id):
    """Update an existing investment (e.g. update current price or quantity)."""
    user_id = request.user_id
    data = request.json
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        # First verify ownership
        c.execute(sql("SELECT id FROM investments WHERE id = ? AND user_id = ?"), (investment_id, user_id))
        if not c.fetchone():
            return jsonify({'success': False, 'error': 'Investment not found or access denied'}), 404
            
        update_fields = []
        values = []
        
        # Build dynamic update query based on provided fields
        mapping = {
            'asset_name': 'asset_name',
            'asset_symbol': 'asset_symbol',
            'asset_type': 'asset_type',
            'notes': 'notes'
        }
        
        for json_key, db_col in mapping.items():
            if json_key in data:
                update_fields.append(f"{db_col} = ?")
                if json_key == 'asset_name':
                    values.append(parse_text(data[json_key], 'Name'))
                elif json_key == 'asset_symbol':
                    values.append((data[json_key] or '').strip().upper())
                else:
                    values.append(data[json_key])
                
        # Handle numeric fields with validation
        numeric_mapping = {
            'quantity': 'quantity',
            'purchase_price': 'purchase_price',
            'current_price': 'current_price'
        }
        
        for json_key, db_col in numeric_mapping.items():
            if json_key in data:
                update_fields.append(f"{db_col} = ?")
                values.append(parse_amount(data[json_key], allow_zero=json_key != 'quantity', field=json_key.replace('_', ' ').capitalize()))
                    
        if not update_fields:
            return jsonify({'success': False, 'error': 'No fields provided to update'}), 400
            
        # Add updated_at timestamp
        update_fields.append("updated_at = ?")
        values.append(datetime.now().isoformat())
            
        values.extend([investment_id, user_id])
        query = sql(f"UPDATE investments SET {', '.join(update_fields)} WHERE id = ? AND user_id = ?")
        
        c.execute(query, values)
        conn.commit()
        
        return jsonify({
            'success': True,
            'message': 'Investment updated successfully'
        })
        
    finally:
        conn.close()

@investments_bp.route("/api/investments/<int:investment_id>", methods=["DELETE"])
@login_required
def delete_investment(investment_id):
    """Delete an investment."""
    user_id = request.user_id
    
    conn = get_db_connection()
    c = conn.cursor()
    
    try:
        c.execute(sql("DELETE FROM investments WHERE id = ? AND user_id = ?"), (investment_id, user_id))
        
        if c.rowcount == 0:
             return jsonify({'success': False, 'error': 'Investment not found or access denied'}), 404
             
        conn.commit()
        
        return jsonify({
            'success': True,
            'message': 'Investment deleted successfully'
        })
    finally:
        conn.close()
