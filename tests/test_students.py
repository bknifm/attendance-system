"""
Test cases for students module
"""
import pytest
import io
import json
from datetime import datetime, date
from flask import url_for
from app import create_app, db
from app.models import User, Student, AttendanceSession
from config import TestingConfig
import csv

class TestStudents:
    """Test student management functionality"""
    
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
    def auth_headers(self, client, app):
        """Get authentication headers for API requests."""
        with app.app_context():
            user = User(
                username='testadmin',
                email='admin@example.com',
                role='admin'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
            
            # Get token
            response = client.post('/api/auth/token', data={
                'username': 'testadmin',
                'password': 'password123'
            })
            
            data = json.loads(response.data)
            return {'Authorization': f'Bearer {data["token"]}'}
    
    @pytest.fixture
    def test_student(self, app):
        """Create a test student."""
        with app.app_context():
            student = Student(
                student_id='S001',
                first_name='John',
                last_name='Doe',
                email='john.doe@example.com',
                course='Computer Science',
                year=3,
                status='active'
            )
            db.session.add(student)
            db.session.commit()
            return student
    
    @pytest.fixture
    def test_students(self, app):
        """Create multiple test students."""
        with app.app_context():
            students = []
            for i in range(10):
                student = Student(
                    student_id=f'S{i+1:03d}',
                    first_name=f'Student{i+1}',
                    last_name='Test',
                    email=f'student{i+1}@example.com',
                    course='Computer Science',
                    year=(i % 4) + 1,
                    status='active' if i < 8 else 'inactive'
                )
                students.append(student)
                db.session.add(student)
            db.session.commit()
            return students
    
    def test_add_student(self, client, auth_headers):
        """Test adding a new student."""
        response = client.post('/api/students', headers=auth_headers, json={
            'student_id': 'S100',
            'first_name': 'Jane',
            'last_name': 'Smith',
            'email': 'jane.smith@example.com',
            'course': 'Mathematics',
            'year': 2,
            'status': 'active'
        })
        
        assert response.status_code == 201
        
        data = json.loads(response.data)
        assert data['student_id'] == 'S100'
        assert data['first_name'] == 'Jane'
        
        # Verify student was created in database
        with client.application.app_context():
            student = Student.query.filter_by(student_id='S100').first()
            assert student is not None
            assert student.email == 'jane.smith@example.com'
    
    def test_add_student_duplicate_id(self, client, auth_headers, test_student):
        """Test adding student with duplicate ID."""
        response = client.post('/api/students', headers=auth_headers, json={
            'student_id': 'S001',  # Duplicate ID
            'first_name': 'New',
            'last_name': 'Student',
            'email': 'new@example.com',
            'course': 'Physics',
            'year': 1,
            'status': 'active'
        })
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
        assert 'Student ID already exists' in data['error']
    
    def test_add_student_duplicate_email(self, client, auth_headers, test_student):
        """Test adding student with duplicate email."""
        response = client.post('/api/students', headers=auth_headers, json={
            'student_id': 'S100',
            'first_name': 'New',
            'last_name': 'Student',
            'email': 'john.doe@example.com',  # Duplicate email
            'course': 'Physics',
            'year': 1,
            'status': 'active'
        })
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
        assert 'Email already exists' in data['error']
    
    def test_add_student_invalid_data(self, client, auth_headers):
        """Test adding student with invalid data."""
        response = client.post('/api/students', headers=auth_headers, json={
            'student_id': '',  # Empty ID
            'first_name': 'John',
            'last_name': 'Doe',
            'email': 'invalid-email',  # Invalid email
            'course': '',
            'year': 5,  # Invalid year
            'status': 'invalid'  # Invalid status
        })
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'errors' in data
    
    def test_get_student(self, client, auth_headers, test_student):
        """Test retrieving a student."""
        response = client.get(f'/api/students/{test_student.id}', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['student_id'] == 'S001'
        assert data['first_name'] == 'John'
        assert data['last_name'] == 'Doe'
    
    def test_get_nonexistent_student(self, client, auth_headers):
        """Test retrieving a non-existent student."""
        response = client.get('/api/students/999', headers=auth_headers)
        
        assert response.status_code == 404
    
    def test_update_student(self, client, auth_headers, test_student):
        """Test updating a student."""
        response = client.put(f'/api/students/{test_student.id}', headers=auth_headers, json={
            'first_name': 'Jonathan',
            'last_name': 'Doe-Smith',
            'email': 'jonathan@example.com',
            'course': 'Software Engineering',
            'year': 4,
            'status': 'active'
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['first_name'] == 'Jonathan'
        assert data['last_name'] == 'Doe-Smith'
        assert data['course'] == 'Software Engineering'
        assert data['year'] == 4
        
        # Verify database update
        with client.application.app_context():
            db.session.refresh(test_student)
            assert test_student.first_name == 'Jonathan'
            assert test_student.email == 'jonathan@example.com'
    
    def test_update_student_partial(self, client, auth_headers, test_student):
        """Test partial update of a student."""
        response = client.patch(f'/api/students/{test_student.id}', headers=auth_headers, json={
            'first_name': 'Johnny',
            'email': 'johnny@example.com'
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['first_name'] == 'Johnny'
        assert data['email'] == 'johnny@example.com'
        # Other fields should remain unchanged
        assert data['last_name'] == 'Doe'
        assert data['course'] == 'Computer Science'
    
    def test_delete_student(self, client, auth_headers, test_student):
        """Test deleting a student."""
        response = client.delete(f'/api/students/{test_student.id}', headers=auth_headers)
        
        assert response.status_code == 200
        
        # Verify student was deleted
        with client.application.app_context():
            student = Student.query.get(test_student.id)
            assert student is None
    
    def test_list_students(self, client, auth_headers, test_students):
        """Test listing all students."""
        response = client.get('/api/students', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'students' in data
        assert 'total' in data
        assert 'page' in data
        assert 'per_page' in data
        
        assert len(data['students']) == min(10, len(test_students))
        assert data['total'] == len(test_students)
    
    def test_list_students_pagination(self, client, auth_headers, test_students):
        """Test student list pagination."""
        response = client.get('/api/students?page=2&per_page=5', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['page'] == 2
        assert data['per_page'] == 5
        assert len(data['students']) == 5
    
    def test_list_students_filtering(self, client, auth_headers, test_students):
        """Test filtering students."""
        # Filter by course
        response = client.get('/api/students?course=Computer+Science', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert all(s['course'] == 'Computer Science' for s in data['students'])
        
        # Filter by year
        response = client.get('/api/students?year=3', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert all(s['year'] == 3 for s in data['students'])
        
        # Filter by status
        response = client.get('/api/students?status=inactive', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert all(s['status'] == 'inactive' for s in data['students'])
        
        # Filter by multiple criteria
        response = client.get('/api/students?course=Computer+Science&year=2&status=active', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        for student in data['students']:
            assert student['course'] == 'Computer Science'
            assert student['year'] == 2
            assert student['status'] == 'active'
    
    def test_list_students_search(self, client, auth_headers, test_students):
        """Test searching students."""
        # Search by name
        response = client.get('/api/students?search=Student1', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert any('Student1' in s['first_name'] for s in data['students'])
        
        # Search by student ID
        response = client.get('/api/students?search=S005', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert any(s['student_id'] == 'S005' for s in data['students'])
        
        # Search by email
        response = client.get('/api/students?search=student3@example.com', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert any('student3@example.com' in s['email'] for s in data['students'])
    
    def test_list_students_sorting(self, client, auth_headers, test_students):
        """Test sorting students."""
        # Sort by last name ascending
        response = client.get('/api/students?sort=last_name&order=asc', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        last_names = [s['last_name'] for s in data['students']]
        assert last_names == sorted(last_names)
        
        # Sort by year descending
        response = client.get('/api/students?sort=year&order=desc', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        years = [s['year'] for s in data['students']]
        assert years == sorted(years, reverse=True)
        
        # Sort by multiple fields
        response = client.get('/api/students?sort=course,year,last_name', headers=auth_headers)
        
        assert response.status_code == 200
    
    def test_export_students_csv(self, client, auth_headers, test_students):
        """Test exporting students to CSV."""
        response = client.get('/api/students/export/csv', headers=auth_headers)
        
        assert response.status_code == 200
        assert response.content_type == 'text/csv'
        
        # Parse CSV content
        csv_data = response.data.decode('utf-8')
        csv_reader = csv.reader(io.StringIO(csv_data))
        rows = list(csv_reader)
        
        # Check header
        assert rows[0] == ['Student ID', 'First Name', 'Last Name', 'Email', 'Course', 'Year', 'Status']
        
        # Check data rows (header + students)
        assert len(rows) == len(test_students) + 1
    
    def test_export_students_filtered(self, client, auth_headers, test_students):
        """Test exporting filtered students."""
        response = client.get('/api/students/export/csv?course=Computer+Science&year=2', 
                            headers=auth_headers)
        
        assert response.status_code == 200
        
        csv_data = response.data.decode('utf-8')
        csv_reader = csv.reader(io.StringIO(csv_data))
        rows = list(csv_reader)
        
        # Check all exported students match filter
        for row in rows[1:]:  # Skip header
            assert row[4] == 'Computer Science'  # Course
            assert row[5] == '2'  # Year
    
    def test_bulk_import_students(self, client, auth_headers):
        """Test bulk importing students from CSV."""
        # Create CSV content
        csv_content = """Student ID,First Name,Last Name,Email,Course,Year,Status
S101,Alice,Johnson,alice@example.com,Mathematics,1,active
S102,Bob,Williams,bob@example.com,Physics,2,active
S103,Charlie,Brown,charlie@example.com,Chemistry,3,inactive"""
        
        data = {
            'file': (io.BytesIO(csv_content.encode()), 'students.csv')
        }
        
        response = client.post('/api/students/import', 
                              headers=auth_headers,
                              data=data,
                              content_type='multipart/form-data')
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['imported'] == 3
        assert data['failed'] == 0
        
        # Verify students were imported
        with client.application.app_context():
            students = Student.query.filter(Student.student_id.in_(['S101', 'S102', 'S103'])).all()
            assert len(students) == 3
    
    def test_bulk_import_duplicates(self, client, auth_headers, test_student):
        """Test bulk import with duplicate students."""
        csv_content = f"""Student ID,First Name,Last Name,Email,Course,Year,Status
{test_student.student_id},Duplicate,Student,duplicate@example.com,Biology,1,active
S104,New,Student,new@example.com,Mathematics,2,active"""
        
        data = {
            'file': (io.BytesIO(csv_content.encode()), 'students.csv')
        }
        
        response = client.post('/api/students/import', 
                              headers=auth_headers,
                              data=data,
                              content_type='multipart/form-data')
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['imported'] == 1  # Only one new student
        assert data['failed'] == 1  # One duplicate failed
    
    def test_bulk_import_invalid_csv(self, client, auth_headers):
        """Test bulk import with invalid CSV."""
        csv_content = """Invalid,Header,Row
Data1,Data2,Data3"""
        
        data = {
            'file': (io.BytesIO(csv_content.encode()), 'students.csv')
        }
        
        response = client.post('/api/students/import', 
                              headers=auth_headers,
                              data=data,
                              content_type='multipart/form-data')
        
        assert response.status_code == 400
        
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_bulk_update_students(self, client, auth_headers, test_students):
        """Test bulk updating students."""
        student_ids = [str(s.id) for s in test_students[:3]]
        
        response = client.post('/api/students/bulk-update', headers=auth_headers, json={
            'student_ids': student_ids,
            'updates': {
                'course': 'Updated Course',
                'year': 4,
                'status': 'inactive'
            }
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['updated'] == 3
        
        # Verify updates
        with client.application.app_context():
            updated_students = Student.query.filter(Student.id.in_(student_ids)).all()
            for student in updated_students:
                assert student.course == 'Updated Course'
                assert student.year == 4
                assert student.status == 'inactive'
    
    def test_bulk_delete_students(self, client, auth_headers, test_students):
        """Test bulk deleting students."""
        student_ids = [str(s.id) for s in test_students[:3]]
        original_count = len(test_students)
        
        response = client.post('/api/students/bulk-delete', headers=auth_headers, json={
            'student_ids': student_ids
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['deleted'] == 3
        
        # Verify deletion
        with client.application.app_context():
            remaining_students = Student.query.filter(Student.id.in_(student_ids)).all()
            assert len(remaining_students) == 0
            
            total_students = Student.query.count()
            assert total_students == original_count - 3
    
    def test_student_statistics(self, client, auth_headers, test_students, app):
        """Test getting student statistics."""
        # Create some attendance records
        with app.app_context():
            session = AttendanceSession(
                date=date.today(),
                class_time='08:00-10:00',
                course='Computer Science',
                location='Room 101'
            )
            db.session.add(session)
            db.session.commit()
        
        response = client.get('/api/students/statistics', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'total_students' in data
        assert 'active_students' in data
        assert 'inactive_students' in data
        assert 'courses_distribution' in data
        assert 'years_distribution' in data
        assert 'attendance_stats' in data
        
        assert data['total_students'] == len(test_students)
    
    def test_student_attendance_history(self, client, auth_headers, test_student, app):
        """Test getting student attendance history."""
        # Create attendance records
        with app.app_context():
            session = AttendanceSession(
                date=date.today(),
                class_time='08:00-10:00',
                course='Computer Science',
                location='Room 101'
            )
            db.session.add(session)
            db.session.commit()
        
        response = client.get(f'/api/students/{test_student.id}/attendance', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'student' in data
        assert 'attendance_records' in data
        assert 'summary' in data
        
        assert data['student']['id'] == test_student.id
        assert 'total_sessions' in data['summary']
        assert 'present_count' in data['summary']
        assert 'absent_count' in data['summary']
        assert 'attendance_percentage' in data['summary']
    
    def test_student_photo_upload(self, client, auth_headers, test_student):
        """Test uploading student photo."""
        # Create a dummy image file
        image_data = b'fake image data'
        data = {
            'photo': (io.BytesIO(image_data), 'student_photo.jpg')
        }
        
        response = client.post(f'/api/students/{test_student.id}/photo', 
                              headers=auth_headers,
                              data=data,
                              content_type='multipart/form-data')
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'photo_url' in data
        
        # Verify photo URL was saved
        with client.application.app_context():
            db.session.refresh(test_student)
            assert test_student.photo_url is not None
    
    def test_student_photo_invalid_file(self, client, auth_headers, test_student):
        """Test uploading invalid file as photo."""
        data = {
            'photo': (io.BytesIO(b'not an image'), 'student.txt')
        }
        
        response = client.post(f'/api/students/{test_student.id}/photo', 
                              headers=auth_headers,
                              data=data,
                              content_type='multipart/form-data')
        
        assert response.status_code == 400
        
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_student_photo_too_large(self, client, auth_headers, test_student):
        """Test uploading photo that's too large."""
        # Create a large dummy image
        large_image = b'x' * (5 * 1024 * 1024 + 1)  # 5MB + 1 byte
        
        data = {
            'photo': (io.BytesIO(large_image), 'large_photo.jpg')
        }
        
        response = client.post(f'/api/students/{test_student.id}/photo', 
                              headers=auth_headers,
                              data=data,
                              content_type='multipart/form-data')
        
        assert response.status_code == 400
        
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_generate_student_id(self, client, auth_headers):
        """Test generating a unique student ID."""
        response = client.get('/api/students/generate-id', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'student_id' in data
        assert isinstance(data['student_id'], str)
        assert len(data['student_id']) > 0
    
    def test_check_student_id_available(self, client, auth_headers):
        """Test checking if student ID is available."""
        response = client.get('/api/students/check-id/NEW001', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'available' in data
        assert data['available'] is True
    
    def test_check_student_id_taken(self, client, auth_headers, test_student):
        """Test checking if student ID is taken."""
        response = client.get(f'/api/students/check-id/{test_student.student_id}', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'available' in data
        assert data['available'] is False
    
    def test_validate_student_data(self, client, auth_headers):
        """Test validating student data."""
        response = client.post('/api/students/validate', headers=auth_headers, json={
            'student_id': 'VALID001',
            'email': 'valid@example.com',
            'year': 2
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'valid' in data
        assert data['valid'] is True
        assert 'errors' in data
        assert len(data['errors']) == 0
    
    def test_validate_student_data_invalid(self, client, auth_headers):
        """Test validating invalid student data."""
        response = client.post('/api/students/validate', headers=auth_headers, json={
            'student_id': '',  # Empty
            'email': 'invalid-email',  # Invalid format
            'year': 5  # Invalid year
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'valid' in data
        assert data['valid'] is False
        assert 'errors' in data
        assert len(data['errors']) > 0
    
    def test_web_add_student(self, client, app):
        """Test web interface for adding student."""
        # Create admin user and login
        with app.app_context():
            user = User(
                username='webadmin',
                email='webadmin@example.com',
                role='admin'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        # Login
        client.post('/auth/login', data={
            'username': 'webadmin',
            'password': 'password123'
        })
        
        # Add student via web form
        response = client.post('/students/add', data={
            'student_id': 'WEB001',
            'first_name': 'Web',
            'last_name': 'Student',
            'email': 'web@example.com',
            'course': 'Web Development',
            'year': 3,
            'status': 'active'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Student added successfully' in response.data
        
        # Verify student was created
        with app.app_context():
            student = Student.query.filter_by(student_id='WEB001').first()
            assert student is not None
            assert student.first_name == 'Web'
    
    def test_web_edit_student(self, client, app, test_student):
        """Test web interface for editing student."""
        # Create admin user and login
        with app.app_context():
            user = User(
                username='webadmin',
                email='webadmin@example.com',
                role='admin'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        # Login
        client.post('/auth/login', data={
            'username': 'webadmin',
            'password': 'password123'
        })
        
        # Edit student via web form
        response = client.post(f'/students/edit/{test_student.id}', data={
            'student_id': 'UPDATED001',
            'first_name': 'Updated',
            'last_name': 'Student',
            'email': 'updated@example.com',
            'course': 'Updated Course',
            'year': 4,
            'status': 'inactive'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Student updated successfully' in response.data
        
        # Verify student was updated
        with app.app_context():
            db.session.refresh(test_student)
            assert test_student.student_id == 'UPDATED001'
            assert test_student.first_name == 'Updated'
            assert test_student.course == 'Updated Course'
            assert test_student.status == 'inactive'
    
    def test_web_delete_student(self, client, app, test_student):
        """Test web interface for deleting student."""
        # Create admin user and login
        with app.app_context():
            user = User(
                username='webadmin',
                email='webadmin@example.com',
                role='admin'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        # Login
        client.post('/auth/login', data={
            'username': 'webadmin',
            'password': 'password123'
        })
        
        # Delete student
        response = client.post(f'/students/delete/{test_student.id}', 
                              follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Student deleted successfully' in response.data
        
        # Verify student was deleted
        with app.app_context():
            student = Student.query.get(test_student.id)
            assert student is None
    
    def test_web_view_students(self, client, app, test_students):
        """Test web interface for viewing students."""
        # Create admin user and login
        with app.app_context():
            user = User(
                username='webadmin',
                email='webadmin@example.com',
                role='admin'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        # Login
        client.post('/auth/login', data={
            'username': 'webadmin',
            'password': 'password123'
        })
        
        # View students list
        response = client.get('/students')
        
        assert response.status_code == 200
        assert b'Students Management' in response.data
        
        # Check that student data is displayed
        for student in test_students[:5]:  # Check first few students
            assert student.student_id.encode() in response.data
            assert student.first_name.encode() in response.data
    
    def test_permissions_student_management(self, client, app):
        """Test permissions for student management."""
        # Create users with different roles
        with app.app_context():
            admin = User(
                username='admin_user',
                email='admin@example.com',
                role='admin'
            )
            admin.set_password('password123')
            
            teacher = User(
                username='teacher_user',
                email='teacher@example.com',
                role='teacher'
            )
            teacher.set_password('password123')
            
            student_user = User(
                username='student_user',
                email='student@example.com',
                role='student'
            )
            student_user.set_password('password123')
            
            db.session.add_all([admin, teacher, student_user])
            db.session.commit()
        
        # Test admin access
        client.post('/auth/login', data={
            'username': 'admin_user',
            'password': 'password123'
        })
        
        response = client.get('/students')
        assert response.status_code == 200  # Admin should have access
        
        # Test teacher access
        client.get('/auth/logout')
        client.post('/auth/login', data={
            'username': 'teacher_user',
            'password': 'password123'
        })
        
        response = client.get('/students')
        assert response.status_code == 200  # Teacher should have access
        
        # Test student access
        client.get('/auth/logout')
        client.post('/auth/login', data={
            'username': 'student_user',
            'password': 'password123'
        })
        
        response = client.get('/students')
        assert response.status_code == 403  # Student should NOT have access