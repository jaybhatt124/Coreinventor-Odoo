-- ============================================================
--  CoreInventory — Complete MySQL Database Schema
--  Run this file in MySQL Workbench or phpMyAdmin
--  Then update app.py with your password and run python app.py
-- ============================================================

CREATE DATABASE IF NOT EXISTS coreinventory
  CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE coreinventory;

-- ============================================================
-- 1. USERS
-- ============================================================
CREATE TABLE IF NOT EXISTS users (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    name          VARCHAR(100) NOT NULL,
    email         VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    role          ENUM('admin','manager','staff') DEFAULT 'staff',
    is_active     BOOLEAN DEFAULT TRUE,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 2. WAREHOUSES
-- ============================================================
CREATE TABLE IF NOT EXISTS warehouses (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    name       VARCHAR(100) NOT NULL,
    address    TEXT,
    is_active  BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 3. LOCATIONS  (racks, bins inside a warehouse)
-- ============================================================
CREATE TABLE IF NOT EXISTS locations (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    warehouse_id INT NOT NULL,
    name         VARCHAR(100) NOT NULL,
    description  VARCHAR(255),
    is_active    BOOLEAN DEFAULT TRUE,
    FOREIGN KEY (warehouse_id) REFERENCES warehouses(id) ON DELETE CASCADE
);

-- ============================================================
-- 4. PRODUCT CATEGORIES
-- ============================================================
CREATE TABLE IF NOT EXISTS product_categories (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(100) NOT NULL,
    description VARCHAR(255),
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- 5. PRODUCTS
-- ============================================================
CREATE TABLE IF NOT EXISTS products (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    name        VARCHAR(200) NOT NULL,
    sku         VARCHAR(100) NOT NULL UNIQUE,
    category_id INT,
    uom         VARCHAR(50)  DEFAULT 'pcs',
    description TEXT,
    reorder_qty DECIMAL(10,2) DEFAULT 0,
    min_stock   DECIMAL(10,2) DEFAULT 0,
    is_active   BOOLEAN DEFAULT TRUE,
    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (category_id) REFERENCES product_categories(id) ON DELETE SET NULL
);

-- ============================================================
-- 6. STOCK LEVELS  (real-time qty per product per location)
-- ============================================================
CREATE TABLE IF NOT EXISTS stock_levels (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    product_id  INT NOT NULL,
    location_id INT NOT NULL,
    quantity    DECIMAL(10,2) DEFAULT 0,
    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY unique_product_location (product_id, location_id),
    FOREIGN KEY (product_id)  REFERENCES products(id)  ON DELETE CASCADE,
    FOREIGN KEY (location_id) REFERENCES locations(id) ON DELETE CASCADE
);

-- ============================================================
-- 7. STOCK MOVES  (immutable ledger — every movement logged)
-- ============================================================
CREATE TABLE IF NOT EXISTS stock_moves (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    product_id       INT NOT NULL,
    from_location_id INT,
    to_location_id   INT,
    quantity         DECIMAL(10,2) NOT NULL,
    move_type        ENUM('receipt','delivery','transfer','adjustment') NOT NULL,
    reference_id     INT,
    reference_type   VARCHAR(50),
    notes            TEXT,
    created_by       INT,
    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id)  REFERENCES products(id),
    FOREIGN KEY (created_by)  REFERENCES users(id)
);

-- ============================================================
-- 8. RECEIPTS  (incoming stock from vendors)
-- ============================================================
CREATE TABLE IF NOT EXISTS receipts (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    reference_no  VARCHAR(100) NOT NULL UNIQUE,
    supplier_name VARCHAR(200),
    warehouse_id  INT,
    status        ENUM('draft','waiting','ready','done','cancelled') DEFAULT 'draft',
    notes         TEXT,
    created_by    INT,
    validated_by  INT,
    validated_at  TIMESTAMP NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (warehouse_id) REFERENCES warehouses(id),
    FOREIGN KEY (created_by)   REFERENCES users(id),
    FOREIGN KEY (validated_by) REFERENCES users(id)
);

-- ============================================================
-- 9. RECEIPT LINES
-- ============================================================
CREATE TABLE IF NOT EXISTS receipt_lines (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    receipt_id   INT NOT NULL,
    product_id   INT NOT NULL,
    location_id  INT,
    expected_qty DECIMAL(10,2) DEFAULT 0,
    received_qty DECIMAL(10,2) DEFAULT 0,
    FOREIGN KEY (receipt_id)  REFERENCES receipts(id)  ON DELETE CASCADE,
    FOREIGN KEY (product_id)  REFERENCES products(id),
    FOREIGN KEY (location_id) REFERENCES locations(id)
);

-- ============================================================
-- 10. DELIVERY ORDERS  (outgoing stock to customers)
-- ============================================================
CREATE TABLE IF NOT EXISTS delivery_orders (
    id            INT AUTO_INCREMENT PRIMARY KEY,
    reference_no  VARCHAR(100) NOT NULL UNIQUE,
    customer_name VARCHAR(200),
    warehouse_id  INT,
    status        ENUM('draft','waiting','ready','done','cancelled') DEFAULT 'draft',
    notes         TEXT,
    created_by    INT,
    validated_by  INT,
    validated_at  TIMESTAMP NULL,
    created_at    TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (warehouse_id) REFERENCES warehouses(id),
    FOREIGN KEY (created_by)   REFERENCES users(id),
    FOREIGN KEY (validated_by) REFERENCES users(id)
);

-- ============================================================
-- 11. DELIVERY LINES
-- ============================================================
CREATE TABLE IF NOT EXISTS delivery_lines (
    id          INT AUTO_INCREMENT PRIMARY KEY,
    delivery_id INT NOT NULL,
    product_id  INT NOT NULL,
    location_id INT,
    qty         DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (delivery_id) REFERENCES delivery_orders(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id)  REFERENCES products(id),
    FOREIGN KEY (location_id) REFERENCES locations(id)
);

-- ============================================================
-- 12. INTERNAL TRANSFERS  (stock movement between locations)
-- ============================================================
CREATE TABLE IF NOT EXISTS internal_transfers (
    id                INT AUTO_INCREMENT PRIMARY KEY,
    reference_no      VARCHAR(100) NOT NULL UNIQUE,
    from_warehouse_id INT,
    to_warehouse_id   INT,
    status            ENUM('draft','waiting','ready','done','cancelled') DEFAULT 'draft',
    notes             TEXT,
    created_by        INT,
    validated_by      INT,
    validated_at      TIMESTAMP NULL,
    created_at        TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (from_warehouse_id) REFERENCES warehouses(id),
    FOREIGN KEY (to_warehouse_id)   REFERENCES warehouses(id),
    FOREIGN KEY (created_by)        REFERENCES users(id)
);

-- ============================================================
-- 13. TRANSFER LINES
-- ============================================================
CREATE TABLE IF NOT EXISTS transfer_lines (
    id               INT AUTO_INCREMENT PRIMARY KEY,
    transfer_id      INT NOT NULL,
    product_id       INT NOT NULL,
    from_location_id INT,
    to_location_id   INT,
    qty              DECIMAL(10,2) NOT NULL,
    FOREIGN KEY (transfer_id)      REFERENCES internal_transfers(id) ON DELETE CASCADE,
    FOREIGN KEY (product_id)       REFERENCES products(id),
    FOREIGN KEY (from_location_id) REFERENCES locations(id),
    FOREIGN KEY (to_location_id)   REFERENCES locations(id)
);

-- ============================================================
-- 14. STOCK ADJUSTMENTS  (physical count corrections)
-- ============================================================
CREATE TABLE IF NOT EXISTS stock_adjustments (
    id           INT AUTO_INCREMENT PRIMARY KEY,
    reference_no VARCHAR(100) NOT NULL UNIQUE,
    product_id   INT NOT NULL,
    location_id  INT NOT NULL,
    system_qty   DECIMAL(10,2) NOT NULL,
    counted_qty  DECIMAL(10,2) NOT NULL,
    difference   DECIMAL(10,2) NOT NULL,
    reason       TEXT,
    status       ENUM('draft','done','cancelled') DEFAULT 'draft',
    created_by   INT,
    validated_by INT,
    created_at   TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    FOREIGN KEY (product_id)  REFERENCES products(id),
    FOREIGN KEY (location_id) REFERENCES locations(id),
    FOREIGN KEY (created_by)  REFERENCES users(id)
);

-- ============================================================
-- 15. OTP  (password reset codes)
-- ============================================================
CREATE TABLE IF NOT EXISTS otps (
    id         INT AUTO_INCREMENT PRIMARY KEY,
    email      VARCHAR(150) NOT NULL,
    otp_code   VARCHAR(10)  NOT NULL,
    expires_at TIMESTAMP    NOT NULL,
    used       BOOLEAN DEFAULT FALSE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- ============================================================
-- SEED DATA — Default warehouses, locations, categories
-- ============================================================

INSERT INTO warehouses (id, name, address) VALUES
(1, 'Main Warehouse',   '123 Industrial Area, Unit 1'),
(2, 'Production Floor', '123 Industrial Area, Floor 2')
ON DUPLICATE KEY UPDATE name = VALUES(name);

INSERT INTO locations (warehouse_id, name, description) VALUES
(1, 'Rack A',            'Primary storage rack'),
(1, 'Rack B',            'Secondary storage rack'),
(1, 'Bin 1',             'Small parts bin'),
(1, 'Receiving Bay',     'Incoming goods area'),
(2, 'Production Rack 1', 'Main production line'),
(2, 'Production Rack 2', 'Secondary production line')
ON DUPLICATE KEY UPDATE name = VALUES(name);

INSERT INTO product_categories (name, description) VALUES
('Raw Materials',  'Base materials used in production'),
('Finished Goods', 'Ready-to-ship products'),
('Spare Parts',    'Machine and equipment spare parts'),
('Packaging',      'Boxes, bags, wrapping materials'),
('Consumables',    'Items consumed during operations')
ON DUPLICATE KEY UPDATE name = VALUES(name);

-- ============================================================
-- SAMPLE PRODUCTS (optional — delete if not needed)
-- ============================================================

INSERT INTO products (name, sku, category_id, uom, min_stock, reorder_qty) VALUES
('Steel Rod 12mm',      'STL-ROD-12',  1, 'kg',  50,  200),
('Aluminium Sheet 2mm', 'ALU-SHT-02',  1, 'kg',  30,  100),
('Cardboard Box Large', 'PKG-BOX-LG',  4, 'pcs', 100, 500),
('Bearing 6205',        'SPN-BRG-6205',3, 'pcs', 20,  50),
('Finished Chair',      'FIN-CHR-001', 2, 'pcs', 10,  30)
ON DUPLICATE KEY UPDATE name = VALUES(name);

-- ============================================================
-- DONE!
-- Now update backend/app.py with your MySQL password
-- Then run:  python app.py
-- ============================================================
