from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.db import get_db
from utils.roles import min_role
import random, string

transfers_bp = Blueprint('transfers', __name__)

def gen_ref():
    return 'TRF-' + ''.join(random.choices(string.digits, k=6))

@transfers_bp.route('', methods=['GET'])
@jwt_required()
def list_transfers():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        status = request.args.get('status')
        q = """SELECT t.*, wf.name as from_warehouse, wt.name as to_warehouse, COUNT(tl.id) as line_count
               FROM internal_transfers t
               LEFT JOIN warehouses wf ON t.from_warehouse_id=wf.id
               LEFT JOIN warehouses wt ON t.to_warehouse_id=wt.id
               LEFT JOIN transfer_lines tl ON t.id=tl.transfer_id
               WHERE 1=1"""
        params = []
        if status:
            q += " AND t.status=%s"; params.append(status)
        q += " GROUP BY t.id ORDER BY t.created_at DESC"
        cursor.execute(q, params)
        return jsonify(cursor.fetchall())
    finally:
        cursor.close()

@transfers_bp.route('', methods=['POST'])
@jwt_required()
def create_transfer():
    data    = request.json
    user_id = get_jwt_identity()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        ref = gen_ref()
        cursor.execute(
            "INSERT INTO internal_transfers (reference_no, from_warehouse_id, to_warehouse_id, notes, created_by) VALUES (%s,%s,%s,%s,%s)",
            (ref, data.get('from_warehouse_id'), data.get('to_warehouse_id'), data.get('notes',''), user_id)
        )
        tid = cursor.lastrowid
        for line in data.get('lines', []):
            cursor.execute(
                "INSERT INTO transfer_lines (transfer_id, product_id, from_location_id, to_location_id, qty) VALUES (%s,%s,%s,%s,%s)",
                (tid, line['product_id'], line.get('from_location_id'), line.get('to_location_id'), line.get('qty',0))
            )
        db.commit()
        cursor.execute("SELECT * FROM internal_transfers WHERE id=%s", (tid,))
        return jsonify(cursor.fetchone()), 201
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@transfers_bp.route('/<int:tid>/validate', methods=['POST'])
@min_role('manager')
def validate_transfer(tid):
    user_id = get_jwt_identity()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM internal_transfers WHERE id=%s", (tid,))
        t = cursor.fetchone()
        if not t:
            return jsonify({'error': 'Not found'}), 404
        if t['status'] == 'done':
            return jsonify({'error': 'Already executed'}), 400
        cursor.execute("SELECT * FROM transfer_lines WHERE transfer_id=%s", (tid,))
        lines = cursor.fetchall()
        # Check stock first
        for line in lines:
            cursor.execute(
                "SELECT quantity FROM stock_levels WHERE product_id=%s AND location_id=%s",
                (line['product_id'], line['from_location_id'])
            )
            stock = cursor.fetchone()
            if not stock or float(stock['quantity']) < float(line['qty']):
                cursor.execute("SELECT name FROM products WHERE id=%s", (line['product_id'],))
                pname = cursor.fetchone()['name']
                return jsonify({'error': f'Insufficient stock for {pname}'}), 400
        # Execute moves
        for line in lines:
            cursor.execute(
                "UPDATE stock_levels SET quantity=quantity-%s WHERE product_id=%s AND location_id=%s",
                (line['qty'], line['product_id'], line['from_location_id'])
            )
            cursor.execute(
                "INSERT INTO stock_levels (product_id, location_id, quantity) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE quantity=quantity+%s",
                (line['product_id'], line['to_location_id'], line['qty'], line['qty'])
            )
            cursor.execute(
                "INSERT INTO stock_moves (product_id, from_location_id, to_location_id, quantity, move_type, reference_id, reference_type, created_by) VALUES (%s,%s,%s,%s,'transfer',%s,'transfer',%s)",
                (line['product_id'], line['from_location_id'], line['to_location_id'], line['qty'], tid, user_id)
            )
        cursor.execute(
            "UPDATE internal_transfers SET status='done', validated_by=%s, validated_at=NOW() WHERE id=%s",
            (user_id, tid)
        )
        db.commit()
        return jsonify({'message': 'Transfer executed. Stock moved.'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
