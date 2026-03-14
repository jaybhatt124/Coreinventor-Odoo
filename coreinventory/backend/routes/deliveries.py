from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.db import get_db
from utils.roles import min_role
from utils.roles import min_role
import random, string

deliveries_bp = Blueprint('deliveries', __name__)

def gen_ref():
    return 'DEL-' + ''.join(random.choices(string.digits, k=6))

@deliveries_bp.route('', methods=['GET'])
@jwt_required()
def list_deliveries():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        status = request.args.get('status')
        q = """SELECT d.*, w.name as warehouse_name, u.name as created_by_name,
                      COUNT(dl.id) as line_count
               FROM delivery_orders d
               LEFT JOIN warehouses w ON d.warehouse_id=w.id
               LEFT JOIN users u ON d.created_by=u.id
               LEFT JOIN delivery_lines dl ON d.id=dl.delivery_id
               WHERE 1=1"""
        params = []
        if status:
            q += " AND d.status=%s"; params.append(status)
        q += " GROUP BY d.id ORDER BY d.created_at DESC"
        cursor.execute(q, params)
        return jsonify(cursor.fetchall())
    finally:
        cursor.close()

@deliveries_bp.route('', methods=['POST'])
@jwt_required()
def create_delivery():
    data = request.json
    user_id = get_jwt_identity()
    ref = gen_ref()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "INSERT INTO delivery_orders (reference_no, customer_name, warehouse_id, status, notes, created_by) VALUES (%s,%s,%s,%s,%s,%s)",
            (ref, data.get('customer_name',''), data.get('warehouse_id'), data.get('status','draft'), data.get('notes',''), user_id)
        )
        did = cursor.lastrowid
        for line in data.get('lines', []):
            cursor.execute(
                "INSERT INTO delivery_lines (delivery_id, product_id, location_id, qty) VALUES (%s,%s,%s,%s)",
                (did, line['product_id'], line.get('location_id'), line.get('qty', 0))
            )
        db.commit()
        cursor.execute("SELECT * FROM delivery_orders WHERE id=%s", (did,))
        return jsonify(cursor.fetchone()), 201
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@deliveries_bp.route('/<int:did>', methods=['GET'])
@jwt_required()
def get_delivery(did):
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT d.*, w.name as warehouse_name
                          FROM delivery_orders d LEFT JOIN warehouses w ON d.warehouse_id=w.id
                          WHERE d.id=%s""", (did,))
        d = cursor.fetchone()
        if not d:
            return jsonify({'error': 'Not found'}), 404
        cursor.execute("""SELECT dl.*, p.name as product_name, p.sku, p.uom, l.name as location_name
                          FROM delivery_lines dl JOIN products p ON dl.product_id=p.id
                          LEFT JOIN locations l ON dl.location_id=l.id
                          WHERE dl.delivery_id=%s""", (did,))
        d['lines'] = cursor.fetchall()
        return jsonify(d)
    finally:
        cursor.close()

@deliveries_bp.route('/<int:did>/validate', methods=['POST'])
@min_role('manager')
def validate_delivery(did):
    user_id = get_jwt_identity()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM delivery_orders WHERE id=%s", (did,))
        d = cursor.fetchone()
        if not d:
            return jsonify({'error': 'Not found'}), 404
        if d['status'] == 'done':
            return jsonify({'error': 'Already dispatched'}), 400
        cursor.execute("SELECT * FROM delivery_lines WHERE delivery_id=%s", (did,))
        lines = cursor.fetchall()
        if not lines:
            return jsonify({'error': 'No items to dispatch'}), 400
        for line in lines:
            cursor.execute(
                "SELECT quantity FROM stock_levels WHERE product_id=%s AND location_id=%s",
                (line['product_id'], line['location_id'])
            )
            stock = cursor.fetchone()
            if not stock or float(stock['quantity']) < float(line['qty']):
                cursor.execute("SELECT name FROM products WHERE id=%s", (line['product_id'],))
                pname = cursor.fetchone()['name']
                return jsonify({'error': f'Insufficient stock for {pname}'}), 400
        for line in lines:
            cursor.execute(
                "UPDATE stock_levels SET quantity=quantity-%s WHERE product_id=%s AND location_id=%s",
                (line['qty'], line['product_id'], line['location_id'])
            )
            cursor.execute(
                "INSERT INTO stock_moves (product_id, from_location_id, quantity, move_type, reference_id, reference_type, created_by) VALUES (%s,%s,%s,'delivery',%s,'delivery',%s)",
                (line['product_id'], line['location_id'], line['qty'], did, user_id)
            )
        cursor.execute(
            "UPDATE delivery_orders SET status='done', validated_by=%s, validated_at=NOW() WHERE id=%s",
            (user_id, did)
        )
        db.commit()
        return jsonify({'message': 'Delivery dispatched. Stock reduced.'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@deliveries_bp.route('/<int:did>/cancel', methods=['POST'])
@min_role('manager')
def cancel_delivery(did):
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("UPDATE delivery_orders SET status='cancelled' WHERE id=%s AND status!='done'", (did,))
        db.commit()
        return jsonify({'message': 'Cancelled'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
