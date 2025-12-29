"""
Routes initialization file
"""
from flask import Blueprint

# Create blueprints
auth_bp = Blueprint('auth', __name__)
students_bp = Blueprint('students', __name__, url_prefix='/students')
attendance_bp = Blueprint('attendance', __name__, url_prefix='/attendance')
main_bp = Blueprint('main', __name__)

# Import routes
from app.routes import auth_routes, student_routes, attendance_routes, main_routes