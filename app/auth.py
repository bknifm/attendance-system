from flask_login import login_user, logout_user, current_user, login_required
from flask import session, request, jsonify, current_app
from functools import wraps
import jwt
from datetime import datetime, timedelta
from app.models import User

class Auth:
    @staticmethod
    def authenticate(username, password):
        """Authenticate user and return user object"""
        user = User.query.filter_by(username=username).first()
        if user and user.check_password(password) and user.is_active:
            user.last_login = datetime.utcnow()
            return user
        return None
    
    @staticmethod
    def generate_token(user_id, role):
        """Generate JWT token"""
        payload = {
            'user_id': user_id,
            'role': role,
            'exp': datetime.utcnow() + current_app.config['JWT_ACCESS_TOKEN_EXPIRES']
        }
        return jwt.encode(payload, current_app.config['JWT_SECRET_KEY'], algorithm='HS256')
    
    @staticmethod
    def verify_token(token):
        """Verify JWT token"""
        try:
            payload = jwt.decode(token, current_app.config['JWT_SECRET_KEY'], 
                               algorithms=['HS256'])
            return payload
        except jwt.ExpiredSignatureError:
            return None
        except jwt.InvalidTokenError:
            return None

def role_required(*roles):
    """Decorator to check user role"""
    def wrapper(f):
        @wraps(f)
        @login_required
        def decorated_function(*args, **kwargs):
            if current_user.role not in roles:
                if request.accept_mimetypes.accept_json:
                    return jsonify({'error': 'Unauthorized'}), 403
                # For HTML requests, redirect or show error
                from flask import render_template
                return render_template('403.html'), 403
            return f(*args, **kwargs)
        return decorated_function
    return wrapper

def api_token_required(f):
    """Decorator for API token authentication"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')
        
        if not auth_header:
            return jsonify({'error': 'Missing authorization header'}), 401
        
        try:
            token = auth_header.split(' ')[1]  # Bearer token
            payload = Auth.verify_token(token)
            
            if not payload:
                return jsonify({'error': 'Invalid or expired token'}), 401
            
            # Add user info to request context
            request.user_id = payload['user_id']
            request.user_role = payload['role']
            
        except Exception as e:
            return jsonify({'error': 'Invalid authorization header'}), 401
        
        return f(*args, **kwargs)
    return decorated_function