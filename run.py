#!/usr/bin/env python3
"""
Main application runner for Smart Attendance System
"""

import os
import sys
from app import create_app
from app.config import Config

def check_dependencies():
    """Check if all required dependencies are available"""
    required_dirs = [
        'app',
        'app/templates',
        'app/static',
        'app/uploads'
    ]
    
    for dir_path in required_dirs:
        if not os.path.exists(dir_path):
            print(f"Error: Directory '{dir_path}' not found")
            return False
    
    required_files = [
        'requirements.txt',
        '.env'
    ]
    
    for file_path in required_files:
        if not os.path.exists(file_path):
            print(f"Warning: File '{file_path}' not found")
    
    return True

def create_default_admin():
    """Create default admin user if not exists"""
    from app import db
    from app.models import User
    
    with app.app_context():
        admin = User.query.filter_by(username='admin').first()
        if not admin:
            admin = User(
                username='admin',
                email='admin@example.com',
                role='program_cell',
                name='Administrator'
            )
            admin.set_password('admin123')
            db.session.add(admin)
            db.session.commit()
            print("Created default admin user: admin / admin123")

def create_sample_data():
    """Create sample data for testing"""
    from app import db
    from app.models import LeaveType
    
    with app.app_context():
        # Create default leave types
        leave_types = [
            ('CL', 'Casual Leave', 12, False),
            ('ML', 'Medical Leave', 15, True),
            ('EL', 'Earned Leave', 30, False),
            ('SL', 'Study Leave', 10, False)
        ]
        
        for code, name, max_days, requires_medical in leave_types:
            existing = LeaveType.query.filter_by(code=code).first()
            if not existing:
                leave_type = LeaveType(
                    code=code,
                    name=name,
                    max_days_per_year=max_days,
                    requires_medical_certificate=requires_medical
                )
                db.session.add(leave_type)
        
        db.session.commit()
        print("Created sample leave types")

if __name__ == '__main__':
    # Check dependencies
    if not check_dependencies():
        print("Please run setup.py first to install dependencies")
        sys.exit(1)
    
    # Create application
    app = create_app(os.getenv('FLASK_ENV') or 'default')
    
    # Create default admin and sample data
    with app.app_context():
        create_default_admin()
        create_sample_data()
    
    # Run application
    print("Starting Smart Attendance System...")
    print(f"Environment: {app.config['ENV']}")
    print(f"Debug mode: {app.config['DEBUG']}")
    print(f"Database: {app.config['SQLALCHEMY_DATABASE_URI'].split('@')[-1] if '@' in app.config['SQLALCHEMY_DATABASE_URI'] else 'Local'}")
    print(f"Server running on: http://{app.config.get('SERVER_NAME', 'localhost:5000')}")
    print("Press Ctrl+C to stop")
    
    app.run(
        host=os.getenv('FLASK_HOST', '0.0.0.0'),
        port=int(os.getenv('FLASK_PORT', 5000)),
        debug=app.config['DEBUG']
    )