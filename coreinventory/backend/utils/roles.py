from functools import wraps
from flask import jsonify
from flask_jwt_extended import get_jwt_identity, verify_jwt_in_request
from models.db import get_db

ROLE_HIERARCHY = {'staff': 1, 'manager': 2, 'admin': 3}

def get_current_user():
    user_id = get_jwt_identity()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, name, email, role FROM users WHERE id=%s AND is_active=1", (user_id,))
        return cursor.fetchone()
    finally:
        cursor.close()

def role_required(*allowed_roles):
    """Only allow exact roles listed."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if not user:
                return jsonify({'error': 'User not found'}), 404
            if user['role'] not in allowed_roles:
                return jsonify({
                    'error': f'Access denied. Requires: {" or ".join(allowed_roles)}. Your role: {user["role"]}',
                    'code': 'FORBIDDEN'
                }), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator

def min_role(min_role_name):
    """Allow this role and above in the hierarchy."""
    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            verify_jwt_in_request()
            user = get_current_user()
            if not user:
                return jsonify({'error': 'User not found'}), 404
            user_level = ROLE_HIERARCHY.get(user['role'], 0)
            min_level  = ROLE_HIERARCHY.get(min_role_name, 99)
            if user_level < min_level:
                return jsonify({
                    'error': f'Access denied. Minimum role required: {min_role_name}. Your role: {user["role"]}',
                    'code': 'FORBIDDEN'
                }), 403
            return fn(*args, **kwargs)
        return wrapper
    return decorator
