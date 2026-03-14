from flask import Flask, send_from_directory, redirect
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from datetime import timedelta
import os
import socket

from routes.auth import auth_bp
from routes.products import products_bp
from routes.receipts import receipts_bp
from routes.deliveries import deliveries_bp
from routes.transfers import transfers_bp
from routes.adjustments import adjustments_bp
from routes.dashboard import dashboard_bp
from routes.warehouses import warehouses_bp
from models.db import init_db

# ─────────────────────────────────────────────
#  Paths
# ─────────────────────────────────────────────
BASE_DIR     = os.path.dirname(os.path.abspath(__file__))
FRONTEND_DIR = os.path.join(BASE_DIR, '..', 'frontend')

app = Flask(__name__, static_folder=None)

# ─────────────────────────────────────────────
#  Config  ← PUT YOUR MYSQL PASSWORD BELOW
# ─────────────────────────────────────────────
app.config['SECRET_KEY']                = os.environ.get('SECRET_KEY',     'coreinventory-secret-2024')
app.config['JWT_SECRET_KEY']            = os.environ.get('JWT_SECRET_KEY', 'coreinventory-jwt-secret-2024')
app.config['JWT_ACCESS_TOKEN_EXPIRES']  = timedelta(hours=8)
app.config['JWT_REFRESH_TOKEN_EXPIRES'] = timedelta(days=30)
app.config['MYSQL_HOST']                = os.environ.get('MYSQL_HOST',     'localhost')
app.config['MYSQL_USER']                = os.environ.get('MYSQL_USER',     'root')
app.config['MYSQL_PASSWORD']            = os.environ.get('MYSQL_PASSWORD', 'root')   # ← ADD PASSWORD HERE
app.config['MYSQL_DB']                  = os.environ.get('MYSQL_DB',       'coreinventory')

CORS(app, origins='*', supports_credentials=True)
jwt = JWTManager(app)

# ─────────────────────────────────────────────
#  Init DB
# ─────────────────────────────────────────────
with app.app_context():
    init_db(app)

# ─────────────────────────────────────────────
#  API Blueprints
# ─────────────────────────────────────────────
app.register_blueprint(auth_bp,        url_prefix='/api/auth')
app.register_blueprint(products_bp,    url_prefix='/api/products')
app.register_blueprint(receipts_bp,    url_prefix='/api/receipts')
app.register_blueprint(deliveries_bp,  url_prefix='/api/deliveries')
app.register_blueprint(transfers_bp,   url_prefix='/api/transfers')
app.register_blueprint(adjustments_bp, url_prefix='/api/adjustments')
app.register_blueprint(dashboard_bp,   url_prefix='/api/dashboard')
app.register_blueprint(warehouses_bp,  url_prefix='/api/warehouses')

@app.route('/api/health')
def health():
    return {'status': 'ok', 'app': 'CoreInventory'}

# ─────────────────────────────────────────────
#  Serve Frontend — all pages via Flask
# ─────────────────────────────────────────────

# Root → redirect to login
@app.route('/')
def root():
    return redirect('/login')

# Login page
@app.route('/login')
def login_page():
    return send_from_directory(FRONTEND_DIR, 'index.html')

# All named pages  e.g. /dashboard  /products  /receipts
PAGE_MAP = {
    'dashboard':   'pages/dashboard.html',
    'products':    'pages/products.html',
    'receipts':    'pages/receipts.html',
    'deliveries':  'pages/deliveries.html',
    'transfers':   'pages/transfers.html',
    'adjustments': 'pages/adjustments.html',
    'history':     'pages/history.html',
    'warehouses':  'pages/warehouses.html',
    'users':       'pages/users.html',
}

@app.route('/<page>')
def serve_page(page):
    if page in PAGE_MAP:
        return send_from_directory(FRONTEND_DIR, PAGE_MAP[page])
    return send_from_directory(FRONTEND_DIR, 'index.html')

# Static assets — css / js

@app.route("/favicon.ico")
def favicon_ico():
    return send_from_directory(FRONTEND_DIR, "favicon.ico", mimetype="image/x-icon")

@app.route("/favicon.png")
def favicon_png():
    return send_from_directory(FRONTEND_DIR, "favicon.png", mimetype="image/png")

@app.route('/css/<path:filename>')
def serve_css(filename):
    return send_from_directory(os.path.join(FRONTEND_DIR, 'css'), filename)

@app.route('/js/<path:filename>')
def serve_js(filename):
    return send_from_directory(os.path.join(FRONTEND_DIR, 'js'), filename)

# ─────────────────────────────────────────────
#  Start
# ─────────────────────────────────────────────
def get_local_ip():
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        s.connect(('8.8.8.8', 80))
        ip = s.getsockname()[0]
        s.close()
        return ip
    except Exception:
        return '127.0.0.1'

if __name__ == '__main__':
    port = 5000
    local_ip = get_local_ip()
    print()
    print('=' * 50)
    print('  CoreInventory is running!')
    print('=' * 50)
    print(f'  PC / Browser  →  http://localhost:{port}')
    print(f'  Mobile / LAN  →  http://{local_ip}:{port}')
    print('=' * 50)
    print('  Make sure your phone is on the SAME Wi-Fi!')
    print('=' * 50)
    print()
    app.run(host='0.0.0.0', port=port, debug=True)

