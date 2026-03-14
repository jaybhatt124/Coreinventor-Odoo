from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required
from models.db import get_db
from utils.roles import role_required, min_role

dashboard_bp = Blueprint('dashboard', __name__)

@dashboard_bp.route('/kpis', methods=['GET'])
@jwt_required()
def get_kpis():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT COUNT(*) as c FROM products WHERE is_active=1")
        total_products = cursor.fetchone()['c']
        cursor.execute("""SELECT COUNT(*) as c FROM products p
                          LEFT JOIN (SELECT product_id, SUM(quantity) as total FROM stock_levels GROUP BY product_id) s
                          ON p.id=s.product_id
                          WHERE p.is_active=1 AND (s.total IS NULL OR s.total <= p.min_stock)""")
        low_stock = cursor.fetchone()['c']
        cursor.execute("SELECT COUNT(*) as c FROM receipts WHERE status NOT IN ('done','cancelled')")
        pending_receipts = cursor.fetchone()['c']
        cursor.execute("SELECT COUNT(*) as c FROM delivery_orders WHERE status NOT IN ('done','cancelled')")
        pending_deliveries = cursor.fetchone()['c']
        cursor.execute("SELECT COUNT(*) as c FROM internal_transfers WHERE status NOT IN ('done','cancelled')")
        pending_transfers = cursor.fetchone()['c']
        return jsonify({
            'total_products':    total_products,
            'low_stock_count':   low_stock,
            'pending_receipts':  pending_receipts,
            'pending_deliveries':pending_deliveries,
            'pending_transfers': pending_transfers,
        })
    finally:
        cursor.close()

@dashboard_bp.route('/recent-moves', methods=['GET'])
@jwt_required()
def recent_moves():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT sm.*, p.name as product_name, p.sku,
                                 lf.name as from_location, lt.name as to_location,
                                 u.name as created_by_name
                          FROM stock_moves sm
                          JOIN products p ON sm.product_id=p.id
                          LEFT JOIN locations lf ON sm.from_location_id=lf.id
                          LEFT JOIN locations lt ON sm.to_location_id=lt.id
                          LEFT JOIN users u ON sm.created_by=u.id
                          ORDER BY sm.created_at DESC LIMIT 20""")
        return jsonify(cursor.fetchall())
    finally:
        cursor.close()

@dashboard_bp.route('/stock-moves', methods=['GET'])
@jwt_required()
def stock_moves():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        move_type = request.args.get('move_type')
        q = """SELECT sm.*, p.name as product_name, p.sku,
                      lf.name as from_location, lt.name as to_location,
                      u.name as created_by_name
               FROM stock_moves sm
               JOIN products p ON sm.product_id=p.id
               LEFT JOIN locations lf ON sm.from_location_id=lf.id
               LEFT JOIN locations lt ON sm.to_location_id=lt.id
               LEFT JOIN users u ON sm.created_by=u.id
               WHERE 1=1"""
        params = []
        if move_type:
            q += " AND sm.move_type=%s"; params.append(move_type)
        q += " ORDER BY sm.created_at DESC LIMIT 500"
        cursor.execute(q, params)
        return jsonify(cursor.fetchall())
    finally:
        cursor.close()


# ── WAREHOUSES ──────────────────────────────────────────────
from flask import Blueprint as FB
warehouses_bp = FB('warehouses', __name__)

@warehouses_bp.route('', methods=['GET'])
@jwt_required()
def list_warehouses():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM warehouses WHERE is_active=1 ORDER BY name")
        whs = cursor.fetchall()
        for wh in whs:
            cursor.execute("SELECT * FROM locations WHERE warehouse_id=%s AND is_active=1", (wh['id'],))
            wh['locations'] = cursor.fetchall()
        return jsonify(whs)
    finally:
        cursor.close()

@warehouses_bp.route('', methods=['POST'])
@role_required('admin')
def create_warehouse():
    data = request.json
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("INSERT INTO warehouses (name, address) VALUES (%s,%s)",
                       (data['name'], data.get('address','')))
        wid = cursor.lastrowid
        for loc in data.get('locations', []):
            cursor.execute("INSERT INTO locations (warehouse_id, name) VALUES (%s,%s)", (wid, loc))
        db.commit()
        return jsonify({'message': 'Warehouse created', 'id': wid}), 201
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@warehouses_bp.route('/<int:wid>/locations', methods=['POST'])
@min_role('manager')
def add_location(wid):
    data = request.json
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("INSERT INTO locations (warehouse_id, name, description) VALUES (%s,%s,%s)",
                       (wid, data['name'], data.get('description','')))
        db.commit()
        return jsonify({'message': 'Location added'}), 201
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@warehouses_bp.route('/<int:wid>', methods=['DELETE'])
@role_required('admin')
def delete_warehouse(wid):
    db = get_db()
    cursor = db.cursor()
    try:
        cursor.execute("UPDATE warehouses SET is_active=0 WHERE id=%s", (wid,))
        db.commit()
        return jsonify({'message': 'Warehouse removed'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
