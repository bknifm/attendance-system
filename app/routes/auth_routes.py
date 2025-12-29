from flask import Blueprint, request, jsonify, render_template, redirect, url_for, flash
from flask_login import login_user, logout_user, current_user, login_required
from app import db
from app.models import User
from app.auth import Auth
import logging

auth_bp = Blueprint('auth', __name__, template_folder='../templates')
logger = logging.getLogger(__name__)

@auth_bp.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('student.dashboard'))
    
    if request.method == 'POST':
        try:
            username = request.form.get('username', '').strip()
            password = request.form.get('password', '').strip()
            
            if not username or not password:
                flash('Username and password are required', 'error')
                return render_template('login.html')
            
            user = Auth.authenticate(username, password)
            
            if user:
                login_user(user)
                next_page = request.args.get('next')
                
                # Redirect based on role
                if user.role == 'program_cell':
                    return redirect(next_page or url_for('student.manage_students'))
                elif user.role == 'faculty':
                    return redirect(next_page or url_for('attendance.take_attendance'))
                elif user.role == 'student':
                    return redirect(next_page or url_for('student.view_attendance'))
                else:
                    return redirect(next_page or url_for('student.dashboard'))
            else:
                flash('Invalid username or password', 'error')
                
        except Exception as e:
            logger.error(f"Login error: {str(e)}")
            flash('Login error. Please try again.', 'error')
    
    return render_template('login.html')

@auth_bp.route('/logout')
@login_required
def logout():
    logout_user()
    flash('You have been logged out.', 'success')
    return redirect(url_for('auth.login'))

@auth_bp.route('/api/login', methods=['POST'])
def api_login():
    """API endpoint for login (returns JWT token)"""
    try:
        data = request.get_json()
        username = data.get('username')
        password = data.get('password')
        
        if not username or not password:
            return jsonify({'success': False, 'message': 'Username and password required'}), 400
        
        user = Auth.authenticate(username, password)
        
        if user:
            token = Auth.generate_token(user.id, user.role)
            return jsonify({
                'success': True,
                'message': 'Login successful',
                'token': token,
                'user': user.to_dict()
            })
        else:
            return jsonify({'success': False, 'message': 'Invalid credentials'}), 401
            
    except Exception as e:
        logger.error(f"API login error: {str(e)}")
        return jsonify({'success': False, 'message': 'Login error'}), 500

@auth_bp.route('/api/verify', methods=['POST'])
def api_verify():
    """Verify JWT token"""
    try:
        data = request.get_json()
        token = data.get('token')
        
        if not token:
            return jsonify({'success': False, 'message': 'Token required'}), 400
        
        payload = Auth.verify_token(token)
        
        if payload:
            user = User.query.get(payload['user_id'])
            if user:
                return jsonify({
                    'success': True,
                    'message': 'Token valid',
                    'user': user.to_dict()
                })
        
        return jsonify({'success': False, 'message': 'Invalid token'}), 401
        
    except Exception as e:
        logger.error(f"Token verification error: {str(e)}")
        return jsonify({'success': False, 'message': 'Verification error'}), 500