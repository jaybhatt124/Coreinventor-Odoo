# CoreInventory — Full Setup Guide

## Tech Stack
- Frontend: HTML5 + CSS3 + Vanilla JS (no framework)
- Backend: Python 3.10+ / Flask
- Database: MySQL 8.0+

---

## 1. MySQL Setup

```sql
CREATE DATABASE coreinventory CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
CREATE USER 'inv_user'@'localhost' IDENTIFIED BY 'yourpassword';
GRANT ALL PRIVILEGES ON coreinventory.* TO 'inv_user'@'localhost';
FLUSH PRIVILEGES;
```

---

## 2. Backend Setup

```bash
cd backend
pip install -r requirements.txt
```

Edit `app.py` — update DB credentials:
```python
app.config['MYSQL_USER'] = 'inv_user'
app.config['MYSQL_PASSWORD'] = 'yourpassword'
app.config['MYSQL_DB'] = 'coreinventory'
```

Start Flask:
```bash
python app.py
# → Running on http://localhost:5000
```

Tables are created automatically on first run.

---

## 3. Frontend Setup

Open `frontend/index.html` directly in your browser.
OR serve via Flask — add to `app.py`:

```python
import os
from flask import send_from_directory

@app.route('/app/', defaults={'path': ''})
@app.route('/app/<path:path>')
def serve_frontend(path):
    frontend_path = os.path.join(os.path.dirname(__file__), '../frontend')
    if path and os.path.exists(os.path.join(frontend_path, path)):
        return send_from_directory(frontend_path, path)
    return send_from_directory(frontend_path, 'index.html')
```

---

## 4. API Base URL

All pages use `http://localhost:5000/api` — defined in `frontend/js/api.js`.
Change this if deploying to a server.

---

## File Structure

```
coreinventory/
├── backend/
│   ├── app.py                  ← Flask entry point
│   ├── requirements.txt
│   ├── models/
│   │   └── db.py               ← DB connection + schema creation
│   └── routes/
│       ├── auth.py             ← /api/auth/*
│       ├── products.py         ← /api/products/*
│       ├── receipts.py         ← /api/receipts/*
│       ├── deliveries.py       ← /api/deliveries/*
│       ├── transfers.py        ← /api/transfers/*
│       ├── adjustments.py      ← /api/adjustments/*
│       ├── dashboard.py        ← /api/dashboard/* + /api/warehouses/*
│       └── warehouses.py       ← re-exports warehouses_bp
│
└── frontend/
    ├── index.html              ← Login / Register page
    ├── css/
    │   └── style.css           ← Global styles (dark theme)
    ├── js/
    │   ├── api.js              ← apiFetch(), showToast(), helpers
    │   └── sidebar.js          ← Sidebar HTML component
    └── pages/
        ├── dashboard.html
        ├── products.html
        ├── receipts.html
        ├── deliveries.html
        ├── transfers.html
        ├── adjustments.html
        ├── history.html
        └── warehouses.html
```

---

## Default Seed Data (auto-created)

On first run, the system creates:
- 2 Warehouses: Main Warehouse, Production Floor
- 4 Locations: Rack A, Rack B, Bin 1, Production Rack 1
- 4 Categories: Raw Materials, Finished Goods, Spare Parts, Packaging

---

## API Endpoints Reference

### Auth
| Method | Endpoint | Description |
|--------|----------|-------------|
| POST | /api/auth/register | Create account |
| POST | /api/auth/login | Login → JWT token |
| POST | /api/auth/refresh | Refresh access token |
| GET  | /api/auth/me | Get current user |
| POST | /api/auth/forgot-password | Send OTP |
| POST | /api/auth/reset-password | Reset with OTP |

### Products
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/products | List (filter: search, category_id, low_stock) |
| POST | /api/products | Create product |
| GET | /api/products/:id | Get with stock by location |
| PUT | /api/products/:id | Update |
| DELETE | /api/products/:id | Soft delete |
| GET | /api/products/categories | List categories |
| POST | /api/products/categories | Create category |

### Receipts
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/receipts | List (filter: status) |
| POST | /api/receipts | Create receipt |
| GET | /api/receipts/:id | Get with lines |
| PUT | /api/receipts/:id | Update (not if done) |
| POST | /api/receipts/:id/validate | Validate → stock +qty |
| POST | /api/receipts/:id/cancel | Cancel |

### Deliveries
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/deliveries | List |
| POST | /api/deliveries | Create |
| GET | /api/deliveries/:id | Get with lines |
| POST | /api/deliveries/:id/validate | Dispatch → stock −qty |
| POST | /api/deliveries/:id/cancel | Cancel |

### Transfers
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/transfers | List |
| POST | /api/transfers | Create |
| POST | /api/transfers/:id/validate | Execute → move stock |

### Adjustments
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/adjustments | List |
| POST | /api/adjustments | Create |
| POST | /api/adjustments/:id/validate | Apply → fix stock |

### Dashboard
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/dashboard/kpis | All KPI numbers |
| GET | /api/dashboard/recent-moves | Last 20 stock moves |
| GET | /api/dashboard/stock-moves | Full ledger (filter: move_type) |

### Warehouses
| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/warehouses | List with locations |
| POST | /api/warehouses | Create warehouse |
| POST | /api/warehouses/:id/locations | Add location |
| DELETE | /api/warehouses/:id | Soft delete |
