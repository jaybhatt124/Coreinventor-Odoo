from flask import Blueprint, request, jsonify
from flask_jwt_extended import jwt_required, get_jwt_identity
from models.db import get_db
from utils.roles import min_role, role_required

products_bp = Blueprint('products', __name__)

# ALL roles can view
@products_bp.route('', methods=['GET'])
@jwt_required()
def list_products():
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        category  = request.args.get('category_id')
        search    = request.args.get('search', '')
        low_stock = request.args.get('low_stock')
        q = """SELECT p.*, c.name as category_name, COALESCE(SUM(sl.quantity),0) as total_stock
               FROM products p LEFT JOIN product_categories c ON p.category_id=c.id
               LEFT JOIN stock_levels sl ON p.id=sl.product_id WHERE p.is_active=1"""
        params = []
        if search:
            q += " AND (p.name LIKE %s OR p.sku LIKE %s)"; params += [f'%{search}%', f'%{search}%']
        if category:
            q += " AND p.category_id=%s"; params.append(category)
        q += " GROUP BY p.id"
        if low_stock == '1':
            q += " HAVING total_stock <= p.min_stock"
        q += " ORDER BY p.name"
        cursor.execute(q, params)
        return jsonify(cursor.fetchall())
    finally:
        cursor.close()

# Manager + Admin can create
@products_bp.route('', methods=['POST'])
@min_role('manager')
def create_product():
    data = request.json
    if not data.get('name') or not data.get('sku'):
        return jsonify({'error': 'Name and SKU are required'}), 400
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM products WHERE sku=%s", (data['sku'],))
        if cursor.fetchone():
            return jsonify({'error': 'SKU already exists'}), 409
        cursor.execute(
            "INSERT INTO products (name, sku, category_id, uom, description, reorder_qty, min_stock) VALUES (%s,%s,%s,%s,%s,%s,%s)",
            (data['name'], data['sku'], data.get('category_id'), data.get('uom','pcs'),
             data.get('description',''), data.get('reorder_qty',0), data.get('min_stock',0))
        )
        product_id = cursor.lastrowid
        initial_stock = float(data.get('initial_stock') or 0)
        location_id   = data.get('location_id')
        if initial_stock > 0 and location_id:
            cursor.execute(
                "INSERT INTO stock_levels (product_id, location_id, quantity) VALUES (%s,%s,%s) ON DUPLICATE KEY UPDATE quantity=quantity+%s",
                (product_id, location_id, initial_stock, initial_stock)
            )
            cursor.execute(
                "INSERT INTO stock_moves (product_id, to_location_id, quantity, move_type, notes, created_by) VALUES (%s,%s,%s,'receipt','Initial stock',%s)",
                (product_id, location_id, initial_stock, get_jwt_identity())
            )
        db.commit()
        cursor.execute("SELECT p.*, c.name as category_name FROM products p LEFT JOIN product_categories c ON p.category_id=c.id WHERE p.id=%s", (product_id,))
        return jsonify(cursor.fetchone()), 201
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@products_bp.route('/<int:product_id>', methods=['GET'])
@jwt_required()
def get_product(product_id):
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("""SELECT p.*, c.name as category_name, COALESCE(SUM(sl.quantity),0) as total_stock
                          FROM products p LEFT JOIN product_categories c ON p.category_id=c.id
                          LEFT JOIN stock_levels sl ON p.id=sl.product_id WHERE p.id=%s GROUP BY p.id""", (product_id,))
        product = cursor.fetchone()
        if not product: return jsonify({'error': 'Not found'}), 404
        cursor.execute("""SELECT sl.quantity, sl.location_id, l.name as location_name, w.name as warehouse_name
                          FROM stock_levels sl JOIN locations l ON sl.location_id=l.id
                          JOIN warehouses w ON l.warehouse_id=w.id WHERE sl.product_id=%s""", (product_id,))
        product['stock_by_location'] = cursor.fetchall()
        return jsonify(product)
    finally:
        cursor.close()

# Manager + Admin can edit
@products_bp.route('/<int:product_id>', methods=['PUT'])
@min_role('manager')
def update_product(product_id):
    data = request.json; db = get_db(); cursor = db.cursor()
    try:
        cursor.execute(
            "UPDATE products SET name=%s, sku=%s, category_id=%s, uom=%s, description=%s, reorder_qty=%s, min_stock=%s WHERE id=%s",
            (data.get('name'), data.get('sku'), data.get('category_id'), data.get('uom','pcs'),
             data.get('description',''), data.get('reorder_qty',0), data.get('min_stock',0), product_id)
        )
        db.commit(); return jsonify({'message': 'Updated'})
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

# Only Admin can delete
@products_bp.route('/<int:product_id>', methods=['DELETE'])
@role_required('admin')
def delete_product(product_id):
    db = get_db(); cursor = db.cursor()
    try:
        cursor.execute("UPDATE products SET is_active=0 WHERE id=%s", (product_id,))
        db.commit(); return jsonify({'message': 'Deleted'})
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@products_bp.route('/categories', methods=['GET'])
@jwt_required()
def list_categories():
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM product_categories ORDER BY name")
        return jsonify(cursor.fetchall())
    finally:
        cursor.close()

@products_bp.route('/categories', methods=['POST'])
@min_role('manager')
def create_category():
    data = request.json; db = get_db(); cursor = db.cursor()
    try:
        cursor.execute("INSERT INTO product_categories (name, description) VALUES (%s,%s)",
                       (data['name'], data.get('description','')))
        db.commit(); return jsonify({'message': 'Category created'}), 201
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
