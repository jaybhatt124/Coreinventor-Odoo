import mysql.connector
from mysql.connector import pooling
from flask import g, current_app

connection_pool = None

def init_db(app):
    global connection_pool
    connection_pool = pooling.MySQLConnectionPool(
        pool_name="coreinventory_pool",
        pool_size=20,           # increased from 5
        pool_reset_session=True,
        host=app.config['MYSQL_HOST'],
        user=app.config['MYSQL_USER'],
        password=app.config['MYSQL_PASSWORD'],
        database=app.config['MYSQL_DB'],
        autocommit=False,
        connection_timeout=30,
    )
    # Register teardown so every connection returns to pool after each request
    app.teardown_appcontext(close_db)
    create_tables(app)

def get_db():
    if 'db' not in g:
        g.db = connection_pool.get_connection()
    return g.db

def close_db(e=None):
    """Called automatically after every request — returns connection to pool."""
    db = g.pop('db', None)
    if db is not None:
        try:
            if db.is_connected():
                db.close()   # returns to pool, does NOT drop the connection
        except Exception:
            pass

def create_tables(app):
    conn = connection_pool.get_connection()
    cursor = conn.cursor()

    statements = [
        """CREATE TABLE IF NOT EXISTS users (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            email VARCHAR(150) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            role ENUM('admin','manager','staff') DEFAULT 'staff',
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS warehouses (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            address TEXT,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS locations (
            id INT AUTO_INCREMENT PRIMARY KEY,
            warehouse_id INT NOT NULL,
            name VARCHAR(100) NOT NULL,
            description VARCHAR(255),
            is_active BOOLEAN DEFAULT TRUE,
            FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE CASCADE
        )""",
        """CREATE TABLE IF NOT EXISTS product_categories (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(100) NOT NULL,
            description VARCHAR(255),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
        """CREATE TABLE IF NOT EXISTS products (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(200) NOT NULL,
            sku VARCHAR(100) UNIQUE NOT NULL,
            category_id INT,
            uom VARCHAR(50) DEFAULT 'pcs',
            description TEXT,
            reorder_qty DECIMAL(10,2) DEFAULT 0,
            min_stock DECIMAL(10,2) DEFAULT 0,
            is_active BOOLEAN DEFAULT TRUE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (category_id) REFERENCES product_categories(id) ON DELETE SET NULL
        )""",
        """CREATE TABLE IF NOT EXISTS stock_levels (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT NOT NULL,
            location_id INT NOT NULL,
            quantity DECIMAL(10,2) DEFAULT 0,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            UNIQUE KEY unique_product_location (product_id, location_id),
            FOREIGN KEY (product_id) REFERENCES products(id) ON DELETE CASCADE,
            FOREIGN KEY (location_id) REFERENCES locations(id) ON DELETE CASCADE
        )""",
        """CREATE TABLE IF NOT EXISTS stock_moves (
            id INT AUTO_INCREMENT PRIMARY KEY,
            product_id INT NOT NULL,
            from_location_id INT,
            to_location_id INT,
            quantity DECIMAL(10,2) NOT NULL,
            move_type ENUM('receipt','delivery','transfer','adjustment') NOT NULL,
            reference_id INT,
            reference_type VARCHAR(50),
            notes TEXT,
            created_by INT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        )""",
        """CREATE TABLE IF NOT EXISTS receipts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            reference_no VARCHAR(100) UNIQUE NOT NULL,
            supplier_name VARCHAR(200),
            warehouse_id INT,
            status ENUM('draft','waiting','ready','done','cancelled') DEFAULT 'draft',
            notes TEXT,
            created_by INT,
            validated_by INT,
            validated_at TIMESTAMP NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (warehouse_id) REFERENCES warehouses(id),
            FOREIGN KEY (created_by) REFERENCES users(id),
            FOREIGN KEY (validated_by) REFERENCES users(id)
        )""",
        """CREATE TABLE IF NOT EXISTS receipt_lines (
            id INT AUTO_INCREMENT PRIMARY KEY,
            receipt_id INT NOT NULL,
            product_id INT NOT NULL,
            location_id INT,
            expected_qty DECIMAL(10,2) DEFAULT 0,
            received_qty DECIMAL(10,2) DEFAULT 0,
            FOREIGN KEY (receipt_id) REFERENCES receipts(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id),
            FOREIGN KEY (location_id) REFERENCES locations(id)
        )""",
        """CREATE TABLE IF NOT EXISTS delivery_orders (
            id INT AUTO_INCREMENT PRIMARY KEY,
            reference_no VARCHAR(100) UNIQUE NOT NULL,
            customer_name VARCHAR(200),
            warehouse_id INT,
            status ENUM('draft','waiting','ready','done','cancelled') DEFAULT 'draft',
            notes TEXT,
            created_by INT,
            validated_by INT,
            validated_at TIMESTAMP NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (warehouse_id) REFERENCES warehouses(id),
            FOREIGN KEY (created_by) REFERENCES users(id),
            FOREIGN KEY (validated_by) REFERENCES users(id)
        )""",
        """CREATE TABLE IF NOT EXISTS delivery_lines (
            id INT AUTO_INCREMENT PRIMARY KEY,
            delivery_id INT NOT NULL,
            product_id INT NOT NULL,
            location_id INT,
            qty DECIMAL(10,2) NOT NULL,
            FOREIGN KEY (delivery_id) REFERENCES delivery_orders(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id),
            FOREIGN KEY (location_id) REFERENCES locations(id)
        )""",
        """CREATE TABLE IF NOT EXISTS internal_transfers (
            id INT AUTO_INCREMENT PRIMARY KEY,
            reference_no VARCHAR(100) UNIQUE NOT NULL,
            from_warehouse_id INT,
            to_warehouse_id INT,
            status ENUM('draft','waiting','ready','done','cancelled') DEFAULT 'draft',
            notes TEXT,
            created_by INT,
            validated_by INT,
            validated_at TIMESTAMP NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (from_warehouse_id) REFERENCES warehouses(id),
            FOREIGN KEY (to_warehouse_id) REFERENCES warehouses(id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        )""",
        """CREATE TABLE IF NOT EXISTS transfer_lines (
            id INT AUTO_INCREMENT PRIMARY KEY,
            transfer_id INT NOT NULL,
            product_id INT NOT NULL,
            from_location_id INT,
            to_location_id INT,
            qty DECIMAL(10,2) NOT NULL,
            FOREIGN KEY (transfer_id) REFERENCES internal_transfers(id) ON DELETE CASCADE,
            FOREIGN KEY (product_id) REFERENCES products(id),
            FOREIGN KEY (from_location_id) REFERENCES locations(id),
            FOREIGN KEY (to_location_id) REFERENCES locations(id)
        )""",
        """CREATE TABLE IF NOT EXISTS stock_adjustments (
            id INT AUTO_INCREMENT PRIMARY KEY,
            reference_no VARCHAR(100) UNIQUE NOT NULL,
            product_id INT NOT NULL,
            location_id INT NOT NULL,
            system_qty DECIMAL(10,2) NOT NULL,
            counted_qty DECIMAL(10,2) NOT NULL,
            difference DECIMAL(10,2) NOT NULL,
            reason TEXT,
            status ENUM('draft','done','cancelled') DEFAULT 'draft',
            created_by INT,
            validated_by INT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (product_id) REFERENCES products(id),
            FOREIGN KEY (location_id) REFERENCES locations(id),
            FOREIGN KEY (created_by) REFERENCES users(id)
        )""",
        """CREATE TABLE IF NOT EXISTS otps (
            id INT AUTO_INCREMENT PRIMARY KEY,
            email VARCHAR(150) NOT NULL,
            otp_code VARCHAR(10) NOT NULL,
            expires_at TIMESTAMP NOT NULL,
            used BOOLEAN DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )""",
    ]

    for stmt in statements:
        cursor.execute(stmt)

    # Seed default data
    cursor.execute("SELECT COUNT(*) FROM warehouses")
    if cursor.fetchone()[0] == 0:
        cursor.execute("INSERT INTO warehouses (name, address) VALUES ('Main Warehouse', '123 Industrial Area')")
        cursor.execute("INSERT INTO warehouses (name, address) VALUES ('Production Floor', '123 Industrial Area - Floor 2')")
        cursor.execute("INSERT INTO locations (warehouse_id, name) VALUES (1, 'Rack A')")
        cursor.execute("INSERT INTO locations (warehouse_id, name) VALUES (1, 'Rack B')")
        cursor.execute("INSERT INTO locations (warehouse_id, name) VALUES (1, 'Bin 1')")
        cursor.execute("INSERT INTO locations (warehouse_id, name) VALUES (1, 'Receiving Bay')")
        cursor.execute("INSERT INTO locations (warehouse_id, name) VALUES (2, 'Production Rack 1')")
        cursor.execute("INSERT INTO locations (warehouse_id, name) VALUES (2, 'Production Rack 2')")
        cursor.execute("INSERT INTO product_categories (name) VALUES ('Raw Materials')")
        cursor.execute("INSERT INTO product_categories (name) VALUES ('Finished Goods')")
        cursor.execute("INSERT INTO product_categories (name) VALUES ('Spare Parts')")
        cursor.execute("INSERT INTO product_categories (name) VALUES ('Packaging')")
        cursor.execute("INSERT INTO product_categories (name) VALUES ('Consumables')")

    conn.commit()
    cursor.close()
    conn.close()
