#!/usr/bin/env python3
"""
Setup script for Smart Attendance System
"""

import os
import sys
import subprocess
import argparse
from pathlib import Path

def run_command(cmd, cwd=None):
    """Run shell command and print output"""
    print(f"Running: {cmd}")
    result = subprocess.run(cmd, shell=True, cwd=cwd, capture_output=True, text=True)
    if result.stdout:
        print(result.stdout)
    if result.stderr:
        print(f"Error: {result.stderr}")
    return result.returncode

def setup_environment():
    """Setup Python virtual environment and install dependencies"""
    print("Setting up Python virtual environment...")
    
    # Create virtual environment
    if not os.path.exists("venv"):
        run_command("python3 -m venv venv")
    
    # Activate venv and install requirements
    if sys.platform == "win32":
        pip_cmd = "venv\\Scripts\\pip"
    else:
        pip_cmd = "venv/bin/pip"
    
    # Upgrade pip
    run_command(f"{pip_cmd} install --upgrade pip")
    
    # Install requirements
    if os.path.exists("requirements.txt"):
        run_command(f"{pip_cmd} install -r requirements.txt")
    else:
        print("requirements.txt not found")
        return False
    
    return True

def setup_database():
    """Setup PostgreSQL database"""
    print("\nSetting up database...")
    
    # Check if PostgreSQL is installed
    try:
        run_command("psql --version")
    except FileNotFoundError:
        print("PostgreSQL is not installed. Please install PostgreSQL first.")
        print("Ubuntu/Debian: sudo apt-get install postgresql postgresql-contrib")
        print("macOS: brew install postgresql")
        print("Windows: Download from https://www.postgresql.org/download/windows/")
        return False
    
    # Create database and user
    print("Creating database and user...")
    
    sql_commands = [
        "CREATE DATABASE attendance_db;",
        "CREATE USER attendance_user WITH PASSWORD 'attendance_pass';",
        "GRANT ALL PRIVILEGES ON DATABASE attendance_db TO attendance_user;",
        "ALTER USER attendance_user CREATEDB;"
    ]
    
    for cmd in sql_commands:
        run_command(f'psql -U postgres -c "{cmd}"')
    
    return True

def setup_redis():
    """Setup Redis"""
    print("\nSetting up Redis...")
    
    try:
        run_command("redis-cli ping")
        print("Redis is running")
        return True
    except FileNotFoundError:
        print("Redis is not installed. Please install Redis first.")
        print("Ubuntu/Debian: sudo apt-get install redis-server")
        print("macOS: brew install redis")
        print("Windows: Download from https://github.com/MicrosoftArchive/redis/releases")
        return False

def create_env_file():
    """Create .env file from template"""
    print("\nCreating .env file...")
    
    env_template = """# Application Settings
FLASK_APP=run.py
FLASK_ENV=development
SECRET_KEY=dev-secret-key-change-in-production
DEBUG=True

# Database
DATABASE_URL=postgresql://attendance_user:attendance_pass@localhost:5432/attendance_db
DATABASE_TEST_URL=postgresql://attendance_user:attendance_pass@localhost:5432/attendance_test

# Redis
REDIS_URL=redis://localhost:6379/0

# File Upload
MAX_CONTENT_LENGTH=10485760
ALLOWED_EXTENSIONS=jpg,jpeg,png,gif,pdf
UPLOAD_FOLDER=./app/uploads

# Face Recognition
FACE_RECOGNITION_MODEL=hog
FACE_DETECTION_CONFIDENCE=0.7
MAX_FACES_PER_STUDENT=10

# Email
MAIL_SERVER=smtp.gmail.com
MAIL_PORT=587
MAIL_USE_TLS=True
MAIL_USERNAME=your-email@gmail.com
MAIL_PASSWORD=your-password

# Admin
ADMIN_EMAIL=admin@example.com
ADMIN_PASSWORD=admin123

# Security
JWT_SECRET_KEY=jwt-secret-key-change-in-production
JWT_ACCESS_TOKEN_EXPIRES=3600
SESSION_COOKIE_SECURE=False
SESSION_COOKIE_HTTPONLY=True
SESSION_COOKIE_SAMESITE=Lax
"""
    
    with open(".env", "w") as f:
        f.write(env_template)
    
    print("Created .env file. Please update with your actual values.")
    return True

def initialize_database():
    """Initialize database with tables and sample data"""
    print("\nInitializing database...")
    
    # Run database migrations
    if sys.platform == "win32":
        python_cmd = "venv\\Scripts\\python"
    else:
        python_cmd = "venv/bin/python"
    
    # Initialize migrations
    run_command(f"{python_cmd} -m flask db init")
    run_command(f"{python_cmd} -m flask db migrate -m 'Initial migration'")
    run_command(f"{python_cmd} -m flask db upgrade")
    
    # Create sample data
    run_command(f"{python_cmd} -c \"from app import create_app, db; from app.models import User, LeaveType; app = create_app(); with app.app_context(): db.create_all(); print('Database tables created')\"")
    
    return True

def create_upload_directories():
    """Create upload directories"""
    print("\nCreating upload directories...")
    
    directories = [
        "app/uploads/profiles",
        "app/uploads/classroom",
        "app/uploads/medical_certificates",
        "logs"
    ]
    
    for directory in directories:
        Path(directory).mkdir(parents=True, exist_ok=True)
        print(f"Created: {directory}")
    
    return True

def setup_ssl():
    """Setup SSL certificates (for development)"""
    print("\nSetting up SSL certificates...")
    
    ssl_dir = "ssl"
    Path(ssl_dir).mkdir(exist_ok=True)
    
    # Generate self-signed certificate for development
    print("Generating self-signed SSL certificate...")
    
    cert_cmd = f"""
    openssl req -x509 -newkey rsa:4096 -keyout {ssl_dir}/key.pem -out {ssl_dir}/cert.pem \
    -days 365 -nodes -subj "/C=US/ST=State/L=City/O=Organization/CN=localhost"
    """
    
    run_command(cert_cmd)
    
    return True

def main():
    """Main setup function"""
    parser = argparse.ArgumentParser(description="Setup Smart Attendance System")
    parser.add_argument("--skip-db", action="store_true", help="Skip database setup")
    parser.add_argument("--skip-redis", action="store_true", help="Skip Redis setup")
    parser.add_argument("--skip-ssl", action="store_true", help="Skip SSL setup")
    
    args = parser.parse_args()
    
    print("=" * 60)
    print("Smart Attendance System - Setup Script")
    print("=" * 60)
    
    # Step 1: Create upload directories
    create_upload_directories()
    
    # Step 2: Create .env file
    create_env_file()
    
    # Step 3: Setup Python environment
    if not setup_environment():
        print("Failed to setup Python environment")
        return
    
    # Step 4: Setup database
    if not args.skip_db and not setup_database():
        print("Failed to setup database")
        return
    
    # Step 5: Setup Redis
    if not args.skip_redis and not setup_redis():
        print("Failed to setup Redis")
        return
    
    # Step 6: Initialize database
    initialize_database()
    
    # Step 7: Setup SSL (optional)
    if not args.skip_ssl:
        setup_ssl()
    
    print("\n" + "=" * 60)
    print("Setup completed successfully!")
    print("=" * 60)
    print("\nNext steps:")
    print("1. Update the .env file with your actual values")
    print("2. Start the application:")
    print("   - Using Docker: docker-compose up -d")
    print("   - Manual start: python run.py")
    print("\n3. Access the application:")
    print("   - Web interface: http://localhost:5000")
    print("   - API documentation: http://localhost:5000/api/docs")
    print("\nDefault admin credentials:")
    print("   - Username: admin")
    print("   - Password: admin123")
    print("=" * 60)

if __name__ == "__main__":
    main()