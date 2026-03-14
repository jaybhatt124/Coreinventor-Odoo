from flask import Blueprint, request, jsonify
from flask_jwt_extended import create_access_token, create_refresh_token, jwt_required, get_jwt_identity
from werkzeug.security import generate_password_hash, check_password_hash
from models.db import get_db
import random, string, smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from datetime import datetime, timedelta

# ── Email config — put your Gmail + App Password here ──
SMTP_EMAIL    = "jayybhatt350@gmail.com"       # your Gmail address
SMTP_PASSWORD = "gbtf ffve seba bkkw"        # 16-char App Password from Google
SMTP_HOST     = "smtp.gmail.com"
SMTP_PORT     = 587

def send_otp_email(to_email, otp):
    msg = MIMEMultipart("alternative")
    msg["Subject"] = "Your CoreInventory OTP Code"
    msg["From"]    = SMTP_EMAIL
    msg["To"]      = to_email

    html = f"""
    <div style="font-family:Arial,sans-serif;max-width:480px;margin:auto;padding:32px;border:1px solid #e0e0e0;border-radius:10px;">
      <h2 style="color:#1a1a2e;margin-bottom:8px;">🔐 Password Reset OTP</h2>
      <p style="color:#555;font-size:15px;">Use the OTP below to reset your CoreInventory password. It expires in <strong>10 minutes</strong>.</p>
      <div style="font-size:36px;font-weight:bold;letter-spacing:10px;text-align:center;padding:24px;background:#f4f4f4;border-radius:8px;margin:24px 0;color:#333;">
        {otp}
      </div>
      <p style="color:#999;font-size:13px;">If you did not request this, please ignore this email.</p>
    </div>
    """
    msg.attach(MIMEText(html, "html"))

    with smtplib.SMTP(SMTP_HOST, SMTP_PORT) as server:
        server.starttls()
        server.login(SMTP_EMAIL, SMTP_PASSWORD)
        server.sendmail(SMTP_EMAIL, to_email, msg.as_string())

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/register', methods=['POST'])
def register():
    data = request.json
    name     = data.get('name','').strip()
    email    = data.get('email','').strip().lower()
    password = data.get('password','')
    role     = data.get('role','staff')
    if not name or not email or not password:
        return jsonify({'error': 'Name, email and password required'}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        if cursor.fetchone():
            return jsonify({'error': 'Email already registered'}), 409
        pw_hash = generate_password_hash(password)
        cursor.execute("INSERT INTO users (name, email, password_hash, role) VALUES (%s,%s,%s,%s)",
                       (name, email, pw_hash, role))
        db.commit()
        user_id = cursor.lastrowid
        return jsonify({
            'user': {'id': user_id, 'name': name, 'email': email, 'role': role},
            'access_token':  create_access_token(identity=str(user_id)),
            'refresh_token': create_refresh_token(identity=str(user_id))
        }), 201
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@auth_bp.route('/login', methods=['POST'])
def login():
    data = request.json
    email    = data.get('email','').strip().lower()
    password = data.get('password','')
    if not email or not password:
        return jsonify({'error': 'Email and password required'}), 400
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT * FROM users WHERE email=%s AND is_active=1", (email,))
        user = cursor.fetchone()
        if not user or not check_password_hash(user['password_hash'], password):
            return jsonify({'error': 'Invalid email or password'}), 401
        return jsonify({
            'user': {'id': user['id'], 'name': user['name'], 'email': user['email'], 'role': user['role']},
            'access_token':  create_access_token(identity=str(user['id'])),
            'refresh_token': create_refresh_token(identity=str(user['id']))
        })
    finally:
        cursor.close()

@auth_bp.route('/refresh', methods=['POST'])
@jwt_required(refresh=True)
def refresh():
    return jsonify({'access_token': create_access_token(identity=get_jwt_identity())})

@auth_bp.route('/me', methods=['GET'])
@jwt_required()
def me():
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, name, email, role, created_at FROM users WHERE id=%s", (get_jwt_identity(),))
        user = cursor.fetchone()
        if not user:
            return jsonify({'error': 'User not found'}), 404
        return jsonify(user)
    finally:
        cursor.close()

@auth_bp.route('/forgot-password', methods=['POST'])
def forgot_password():
    email = request.json.get('email','').strip().lower()
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id FROM users WHERE email=%s", (email,))
        if not cursor.fetchone():
            return jsonify({'message': 'If email exists, OTP sent'}), 200
        otp     = ''.join(random.choices(string.digits, k=6))
        expires = datetime.now() + timedelta(minutes=10)
        cursor.execute("INSERT INTO otps (email, otp_code, expires_at) VALUES (%s,%s,%s)", (email, otp, expires))
        db.commit()
        send_otp_email(email, otp)
        return jsonify({'message': 'OTP sent to your email'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@auth_bp.route('/reset-password', methods=['POST'])
def reset_password():
    data         = request.json
    email        = data.get('email','').strip().lower()
    otp          = data.get('otp','')
    new_password = data.get('new_password','')
    db = get_db()
    cursor = db.cursor(dictionary=True)
    try:
        cursor.execute(
            "SELECT * FROM otps WHERE email=%s AND otp_code=%s AND used=0 AND expires_at>NOW() ORDER BY id DESC LIMIT 1",
            (email, otp)
        )
        record = cursor.fetchone()
        if not record:
            return jsonify({'error': 'Invalid or expired OTP'}), 400
        cursor.execute("UPDATE users SET password_hash=%s WHERE email=%s",
                       (generate_password_hash(new_password), email))
        cursor.execute("UPDATE otps SET used=1 WHERE id=%s", (record['id'],))
        db.commit()
        return jsonify({'message': 'Password reset successful'})
    except Exception as e:
        db.rollback()
        return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

# ── USER MANAGEMENT (Admin only) ────────────────────────────
from utils.roles import role_required as _rr

@auth_bp.route('/users', methods=['GET'])
@_rr('admin')
def list_users():
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT id, name, email, role, is_active, created_at FROM users ORDER BY created_at DESC")
        return jsonify(cursor.fetchall())
    finally:
        cursor.close()

@auth_bp.route('/users/<int:uid>/role', methods=['PUT'])
@_rr('admin')
def change_role(uid):
    role = request.json.get('role')
    if role not in ('staff','manager','admin'):
        return jsonify({'error': 'Invalid role'}), 400
    db = get_db(); cursor = db.cursor()
    try:
        cursor.execute("UPDATE users SET role=%s WHERE id=%s", (role, uid))
        db.commit(); return jsonify({'message': f'Role updated to {role}'})
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()

@auth_bp.route('/users/<int:uid>/toggle', methods=['PUT'])
@_rr('admin')
def toggle_user(uid):
    db = get_db(); cursor = db.cursor(dictionary=True)
    try:
        cursor.execute("SELECT is_active FROM users WHERE id=%s", (uid,))
        u = cursor.fetchone()
        if not u: return jsonify({'error': 'User not found'}), 404
        new_status = 0 if u['is_active'] else 1
        cursor.execute("UPDATE users SET is_active=%s WHERE id=%s", (new_status, uid))
        db.commit(); return jsonify({'message': 'Active' if new_status else 'Disabled'})
    except Exception as e:
        db.rollback(); return jsonify({'error': str(e)}), 500
    finally:
        cursor.close()
