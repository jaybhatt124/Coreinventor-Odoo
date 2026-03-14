from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.db import get_db
from utils.roles import min_role
import random, string

adjustments_bp = Blueprint('adjustments', __name__)

def gen_ref():
    return 'ADJ-' + ''.join(random.choices(string.digits, k=6))

@adjustments_bp.route('', methods=['GET'])
@jwt_required()
def list_adjustments():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT a.*, p.name as product_name, p.sku,
                                 l.name as location_name, w.name as warehouse_name
                          FROM stock_adjustments a
                          JOIN products p ON a.product_id=p.id
                          JOIN locations l ON a.location_id=l.id
                          JOIN warehouses w ON l.warehouse_id=w.id
                          ORDER BY a.created_at DESC""")
        return jsonify(cursor.fetchall())
    finally:
        cursor.close()

@adjustments_bp.route('', methods=['POST'])
@min_role('manager')
def create_adjustment():
    data        = request.json
    user_id     = get_jwt_identity()
    product_id  = data.get('product_id')
    location_id = data.get('location_id')
    counted_qty = float(data.get('counted_qty', 0))
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT quantity FROM stock_levels WHERE product_id=%s AND location_id=%s",
            (product_id, location_id)
        )
        stock      = cursor.fetchone()
        system_qty = float(stock['quantity']) if stock else 0.0
        difference = counted_qty - system_qty
        ref        = gen_ref()
        cursor.execute(
            """INSERT INTO stock_adjustments
               (reference_no, product_id, location_id, system_qty, counted_qty, difference, reason, created_by)
               VALUES (%s,%s,%s,%s,%s,%s,%s,%s)""",
            (ref, product_id, location_id, system_qty, counted_qty, difference, data.get('reason',''), user_id)
        )
        adj_id = cursor.lastrowid
        db.commit()
        cursor.execute("SELECT * FROM stock_adjustments WHERE id=%s", (adj_id,))
        return jsonify(cursor.fetchone()), 201
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@adjustments_bp.route('/<int:adj_id>/validate', methods=['POST'])
@min_role('manager')
def validate_adjustment(adj_id):
    user_id = get_jwt_identity()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM stock_adjustments WHERE id=%s", (adj_id,))
        adj = cursor.fetchone()
        if not adj:
            return jsonify({'error': 'Not found'}), 404
        if adj['status'] == 'done':
            return jsonify({'error': 'Already applied'}), 400
        cursor.execute(
            "INSERT INTO stock_levels (product_id, location_id, quantity) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE quantity=%s",
            (adj['product_id'], adj['location_id'], adj['counted_qty'], adj['counted_qty'])
        )
        cursor.execute(
            """INSERT INTO stock_moves (product_id, to_location_id, quantity, move_type, reference_id, reference_type, notes, created_by)
               VALUES (%s,%s,%s,'adjustment',%s,'adjustment',%s,%s)""",
            (adj['product_id'], adj['location_id'], adj['difference'], adj_id,
             f"Adjustment: {adj['reason']}", user_id)
        )
        cursor.execute(
            "UPDATE stock_adjustments SET status='done', validated_by=%s WHERE id=%s",
            (user_id, adj_id)
        )
        db.commit()
        return jsonify({'message': 'Adjustment applied. Stock updated.'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
