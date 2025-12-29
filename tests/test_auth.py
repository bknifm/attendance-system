"""
Test cases for authentication module
"""
import pytest
import json
from datetime import datetime, timedelta
from flask import session
from app import create_app, db
from app.models import User
from config import TestingConfig

class TestAuth:
    """Test authentication functionality"""
    
    @pytest.fixture
    def app(self):
        """Create and configure a new app instance for each test."""
        app = create_app(TestingConfig)
        with app.app_context():
            db.create_all()
            yield app
            db.session.remove()
            db.drop_all()
    
    @pytest.fixture
    def client(self, app):
        """A test client for the app."""
        return app.test_client()
    
    @pytest.fixture
    def test_user(self, app):
        """Create a test user."""
        with app.app_context():
            user = User(
                username='testuser',
                email='test@example.com',
                role='admin'
            )
            user.set_password('testpassword')
            db.session.add(user)
            db.session.commit()
            return user
    
    def test_register_new_user(self, client):
        """Test user registration."""
        response = client.post('/auth/register', data={
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password': 'NewPassword123',
            'confirm_password': 'NewPassword123',
            'role': 'teacher'
        })
        
        assert response.status_code == 302  # Redirect after registration
        
        # Verify user was created
        with client.application.app_context():
            user = User.query.filter_by(username='newuser').first()
            assert user is not None
            assert user.email == 'newuser@example.com'
            assert user.role == 'teacher'
            assert user.check_password('NewPassword123')
    
    def test_register_existing_username(self, client, test_user):
        """Test registration with existing username."""
        response = client.post('/auth/register', data={
            'username': 'testuser',
            'email': 'different@example.com',
            'password': 'password123',
            'confirm_password': 'password123',
            'role': 'teacher'
        })
        
        assert response.status_code == 200
        assert b'Username already exists' in response.data
    
    def test_register_existing_email(self, client, test_user):
        """Test registration with existing email."""
        response = client.post('/auth/register', data={
            'username': 'differentuser',
            'email': 'test@example.com',
            'password': 'password123',
            'confirm_password': 'password123',
            'role': 'teacher'
        })
        
        assert response.status_code == 200
        assert b'Email already exists' in response.data
    
    def test_register_invalid_password(self, client):
        """Test registration with invalid password."""
        response = client.post('/auth/register', data={
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password': 'short',
            'confirm_password': 'short',
            'role': 'teacher'
        })
        
        assert response.status_code == 200
        assert b'Password must be at least 8 characters' in response.data
    
    def test_register_password_mismatch(self, client):
        """Test registration with mismatched passwords."""
        response = client.post('/auth/register', data={
            'username': 'newuser',
            'email': 'newuser@example.com',
            'password': 'Password123',
            'confirm_password': 'Different123',
            'role': 'teacher'
        })
        
        assert response.status_code == 200
        assert b'Passwords do not match' in response.data
    
    def test_login_success(self, client, test_user):
        """Test successful login."""
        response = client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        assert response.status_code == 302  # Redirect after login
        
        # Verify session
        with client.session_transaction() as sess:
            assert 'user_id' in sess
            assert sess['user_id'] == test_user.id
            assert 'username' in sess
            assert sess['username'] == test_user.username
    
    def test_login_wrong_password(self, client, test_user):
        """Test login with wrong password."""
        response = client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'wrongpassword'
        })
        
        assert response.status_code == 200
        assert b'Invalid username or password' in response.data
    
    def test_login_nonexistent_user(self, client):
        """Test login with non-existent user."""
        response = client.post('/auth/login', data={
            'username': 'nonexistent',
            'password': 'password123'
        })
        
        assert response.status_code == 200
        assert b'Invalid username or password' in response.data
    
    def test_login_inactive_user(self, client, app):
        """Test login with inactive user."""
        with app.app_context():
            user = User(
                username='inactiveuser',
                email='inactive@example.com',
                role='teacher',
                is_active=False
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        response = client.post('/auth/login', data={
            'username': 'inactiveuser',
            'password': 'password123'
        })
        
        assert response.status_code == 200
        assert b'Account is deactivated' in response.data
    
    def test_logout(self, client, test_user):
        """Test logout functionality."""
        # First login
        client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        # Then logout
        response = client.get('/auth/logout')
        
        assert response.status_code == 302  # Redirect after logout
        
        # Verify session cleared
        with client.session_transaction() as sess:
            assert 'user_id' not in sess
            assert 'username' not in sess
    
    def test_password_reset_request(self, client, test_user):
        """Test password reset request."""
        response = client.post('/auth/reset-password-request', data={
            'email': 'test@example.com'
        })
        
        assert response.status_code == 200
        assert b'Password reset email sent' in response.data
    
    def test_password_reset_request_invalid_email(self, client):
        """Test password reset request with invalid email."""
        response = client.post('/auth/reset-password-request', data={
            'email': 'nonexistent@example.com'
        })
        
        assert response.status_code == 200
        assert b'Email not found' in response.data
    
    def test_password_reset(self, client, test_user, app):
        """Test password reset with valid token."""
        # Generate reset token
        with app.app_context():
            token = test_user.get_reset_token()
        
        response = client.post(f'/auth/reset-password/{token}', data={
            'password': 'NewPassword123',
            'confirm_password': 'NewPassword123'
        })
        
        assert response.status_code == 302  # Redirect after reset
        
        # Verify password changed
        with app.app_context():
            db.session.refresh(test_user)
            assert test_user.check_password('NewPassword123')
    
    def test_password_reset_invalid_token(self, client):
        """Test password reset with invalid token."""
        response = client.post('/auth/reset-password/invalid-token', data={
            'password': 'NewPassword123',
            'confirm_password': 'NewPassword123'
        })
        
        assert response.status_code == 200
        assert b'Invalid or expired token' in response.data
    
    def test_change_password(self, client, test_user):
        """Test changing password while logged in."""
        # First login
        client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        response = client.post('/auth/change-password', data={
            'current_password': 'testpassword',
            'new_password': 'NewPassword123',
            'confirm_password': 'NewPassword123'
        })
        
        assert response.status_code == 302  # Redirect after change
        
        # Verify password changed
        with client.application.app_context():
            db.session.refresh(test_user)
            assert test_user.check_password('NewPassword123')
    
    def test_change_password_wrong_current(self, client, test_user):
        """Test changing password with wrong current password."""
        # First login
        client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        response = client.post('/auth/change-password', data={
            'current_password': 'wrongpassword',
            'new_password': 'NewPassword123',
            'confirm_password': 'NewPassword123'
        })
        
        assert response.status_code == 200
        assert b'Current password is incorrect' in response.data
    
    def test_profile_update(self, client, test_user):
        """Test updating user profile."""
        # First login
        client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        response = client.post('/auth/profile', data={
            'email': 'updated@example.com',
            'full_name': 'Updated Name',
            'phone': '+1234567890'
        })
        
        assert response.status_code == 302  # Redirect after update
        
        # Verify profile updated
        with client.application.app_context():
            db.session.refresh(test_user)
            assert test_user.email == 'updated@example.com'
            assert test_user.full_name == 'Updated Name'
            assert test_user.phone == '+1234567890'
    
    def test_require_login(self, client):
        """Test that protected routes require login."""
        response = client.get('/dashboard')
        assert response.status_code == 302  # Redirect to login
        
        response = client.get('/students')
        assert response.status_code == 302  # Redirect to login
    
    def test_role_based_access(self, client, app):
        """Test role-based access control."""
        # Create users with different roles
        with app.app_context():
            admin = User(
                username='adminuser',
                email='admin@example.com',
                role='admin'
            )
            admin.set_password('password123')
            
            teacher = User(
                username='teacheruser',
                email='teacher@example.com',
                role='teacher'
            )
            teacher.set_password('password123')
            
            student = User(
                username='studentuser',
                email='student@example.com',
                role='student'
            )
            student.set_password('password123')
            
            db.session.add_all([admin, teacher, student])
            db.session.commit()
        
        # Test admin access
        client.post('/auth/login', data={
            'username': 'adminuser',
            'password': 'password123'
        })
        
        response = client.get('/admin')
        assert response.status_code in [200, 302]  # Should have access
        
        # Test teacher access
        client.get('/auth/logout')  # Logout admin
        client.post('/auth/login', data={
            'username': 'teacheruser',
            'password': 'password123'
        })
        
        response = client.get('/admin')
        assert response.status_code == 403  # Should be forbidden
    
    def test_session_expiry(self, client, app):
        """Test session expiry."""
        app.config['PERMANENT_SESSION_LIFETIME'] = timedelta(seconds=1)
        
        # Login
        with app.app_context():
            user = User(
                username='tempuser',
                email='temp@example.com',
                role='teacher'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        client.post('/auth/login', data={
            'username': 'tempuser',
            'password': 'password123'
        })
        
        # Wait for session to expire
        import time
        time.sleep(2)
        
        # Try to access protected route
        response = client.get('/dashboard')
        assert response.status_code == 302  # Should redirect to login
    
    def test_concurrent_sessions(self, client, test_user):
        """Test handling of concurrent sessions."""
        # Login from first client
        client1 = client
        client1.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        # Login from second client (should invalidate first)
        client2 = client.application.test_client()
        response = client2.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        assert response.status_code == 302
        
        # First client should now be logged out
        response = client1.get('/dashboard')
        assert response.status_code == 302  # Redirect to login
    
    def test_brute_force_protection(self, client, test_user):
        """Test brute force protection."""
        for i in range(10):
            response = client.post('/auth/login', data={
                'username': 'testuser',
                'password': f'wrongpassword{i}'
            })
        
        # After multiple failed attempts
        response = client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        assert response.status_code == 429  # Too many requests
    
    def test_api_authentication(self, client, test_user):
        """Test API authentication with tokens."""
        # Get API token
        client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        response = client.post('/api/auth/token')
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'token' in data
        
        # Use token for API request
        headers = {'Authorization': f'Bearer {data["token"]}'}
        response = client.get('/api/students', headers=headers)
        assert response.status_code == 200
    
    def test_api_authentication_invalid_token(self, client):
        """Test API authentication with invalid token."""
        headers = {'Authorization': 'Bearer invalid-token'}
        response = client.get('/api/students', headers=headers)
        assert response.status_code == 401
    
    def test_csrf_protection(self, client, test_user):
        """Test CSRF protection on forms."""
        # Login
        client.post('/auth/login', data={
            'username': 'testuser',
            'password': 'testpassword'
        })
        
        # Try to submit form without CSRF token
        response = client.post('/auth/change-password', data={
            'current_password': 'testpassword',
            'new_password': 'NewPassword123',
            'confirm_password': 'NewPassword123'
        }, follow_redirects=False)
        
        assert response.status_code == 400  # Bad request due to missing CSRF