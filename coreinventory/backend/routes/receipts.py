from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.db import get_db
from utils.roles import min_role

receipts_bp = Blueprint('receipts', __name__)

import random, string
def gen_ref(): return 'REC-' + ''.join(random.choices(string.digits, k=6))

@receipts_bp.route('', methods=['GET'])
@jwt_required()
def list_receipts():
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        status = request.args.get('status')
        q = """SELECT r.*, w.name as warehouse_name, u.name as created_by_name, COUNT(rl.id) as line_count
               FROM receipts r LEFT JOIN warehouses w ON r.warehouse_id=w.id
               LEFT JOIN users u ON r.created_by=u.id LEFT JOIN receipt_lines rl ON r.id=rl.receipt_id
               WHERE 1=1"""
        params = []
        if status: q += " AND r.status=%s"; params.append(status)
        q += " GROUP BY r.id ORDER BY r.created_at DESC"
        cursor.execute(q, params); return jsonify(cursor.fetchall())
    finally:
        cursor.close()

# All roles can CREATE a receipt
@receipts_bp.route('', methods=['POST'])
@jwt_required()
def create_receipt():
    data = request.json; user_id = get_jwt_identity(); ref = gen_ref()
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("INSERT INTO receipts (reference_no, supplier_name, warehouse_id, status, notes, created_by) VALUES (%s,%s,%s,'draft',%s,%s)",
                       (ref, data.get('supplier_name',''), data.get('warehouse_id'), data.get('notes',''), user_id))
        rid = cursor.lastrowid
        for line in data.get('lines', []):
            cursor.execute("INSERT INTO receipt_lines (receipt_id, product_id, location_id, expected_qty, received_qty) VALUES (%s,%s,%s,%s,%s)",
                           (rid, line['product_id'], line.get('location_id'), line.get('expected_qty',0), line.get('received_qty',0)))
        db.commit()
        cursor.execute("SELECT * FROM receipts WHERE id=%s", (rid,))
        return jsonify(cursor.fetchone()), 201
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@receipts_bp.route('/<int:receipt_id>', methods=['GET'])
@jwt_required()
def get_receipt(receipt_id):
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT r.*, w.name as warehouse_name, u.name as created_by_name
                          FROM receipts r LEFT JOIN warehouses w ON r.warehouse_id=w.id
                          LEFT JOIN users u ON r.created_by=u.id WHERE r.id=%s""", (receipt_id,))
        receipt = cursor.fetchone()
        if not receipt: return jsonify({'error': 'Not found'}), 404
        cursor.execute("""SELECT rl.*, p.name as product_name, p.sku, p.uom, l.name as location_name
                          FROM receipt_lines rl JOIN products p ON rl.product_id=p.id
                          LEFT JOIN locations l ON rl.location_id=l.id WHERE rl.receipt_id=%s""", (receipt_id,))
        receipt['lines'] = cursor.fetchall(); return jsonify(receipt)
    finally:
        cursor.close()

@receipts_bp.route('/<int:receipt_id>', methods=['PUT'])
@jwt_required()
def update_receipt(receipt_id):
    data = request.json; db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT status FROM receipts WHERE id=%s", (receipt_id,))
        r = cursor.fetchone()
        if not r: return jsonify({'error': 'Not found'}), 404
        if r['status'] == 'done': return jsonify({'error': 'Cannot edit a validated receipt'}), 400
        cursor.execute("UPDATE receipts SET supplier_name=%s, warehouse_id=%s, notes=%s, status=%s WHERE id=%s",
                       (data.get('supplier_name'), data.get('warehouse_id'), data.get('notes',''), data.get('status','draft'), receipt_id))
        if 'lines' in data:
            cursor.execute("DELETE FROM receipt_lines WHERE receipt_id=%s", (receipt_id,))
            for line in data['lines']:
                cursor.execute("INSERT INTO receipt_lines (receipt_id, product_id, location_id, expected_qty, received_qty) VALUES (%s,%s,%s,%s,%s)",
                               (receipt_id, line['product_id'], line.get('location_id'), line.get('expected_qty',0), line.get('received_qty',0)))
        db.commit(); return jsonify({'message': 'Updated'})
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

# Only Manager + Admin can VALIDATE (stock changes)
@receipts_bp.route('/<int:receipt_id>/validate', methods=['POST'])
@min_role('manager')
def validate_receipt(receipt_id):
    user_id = get_jwt_identity(); db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM receipts WHERE id=%s", (receipt_id,))
        receipt = cursor.fetchone()
        if not receipt: return jsonify({'error': 'Not found'}), 404
        if receipt['status'] == 'done': return jsonify({'error': 'Already validated'}), 400
        cursor.execute("SELECT * FROM receipt_lines WHERE receipt_id=%s", (receipt_id,))
        lines = cursor.fetchall()
        if not lines: return jsonify({'error': 'No lines to validate'}), 400
        for line in lines:
            qty = line['received_qty'] or line['expected_qty']
            loc_id = line['location_id']
            if not loc_id: return jsonify({'error': 'Location not set for a product line'}), 400
            cursor.execute("INSERT INTO stock_levels (product_id, location_id, quantity) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE quantity=quantity+%s",
                           (line['product_id'], loc_id, qty, qty))
            cursor.execute("INSERT INTO stock_moves (product_id, to_location_id, quantity, move_type, reference_id, reference_type, created_by) VALUES (%s,%s,%s,'receipt',%s,'receipt',%s)",
                           (line['product_id'], loc_id, qty, receipt_id, user_id))
        cursor.execute("UPDATE receipts SET status='done', validated_by=%s, validated_at=NOW() WHERE id=%s", (user_id, receipt_id))
        db.commit(); return jsonify({'message': 'Receipt validated. Stock updated.'})
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@receipts_bp.route('/<int:receipt_id>/cancel', methods=['POST'])
@min_role('manager')
def cancel_receipt(receipt_id):
    db = get_db(); cursor = db.cursor()
    try:
        cursor.execute("UPDATE receipts SET status='cancelled' WHERE id=%s AND status!='done'", (receipt_id,))
        db.commit(); return jsonify({'message': 'Cancelled'})
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
