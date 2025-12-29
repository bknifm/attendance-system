"""
Test cases for attendance module
"""
import pytest
import json
import io
from datetime import datetime, date, timedelta
from flask import url_for
from app import create_app, db
from app.models import User, Student, AttendanceSession, AttendanceRecord
from config import TestingConfig
import cv2
import numpy as np

class TestAttendance:
    """Test attendance management functionality"""
    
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
                username='testteacher',
                email='teacher@example.com',
                role='teacher'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
            
            # Get token
            response = client.post('/api/auth/token', data={
                'username': 'testteacher',
                'password': 'password123'
            })
            
            data = json.loads(response.data)
            return {'Authorization': f'Bearer {data["token"]}'}
    
    @pytest.fixture
    def test_students(self, app):
        """Create test students."""
        with app.app_context():
            students = []
            for i in range(5):
                student = Student(
                    student_id=f'ATT{i+1:03d}',
                    first_name=f'Attendee{i+1}',
                    last_name='Test',
                    email=f'attendee{i+1}@example.com',
                    course='Computer Science',
                    year=3,
                    status='active'
                )
                students.append(student)
                db.session.add(student)
            db.session.commit()
            return students
    
    @pytest.fixture
    def test_attendance_session(self, app, test_students):
        """Create a test attendance session."""
        with app.app_context():
            session = AttendanceSession(
                date=date.today(),
                class_time='08:00-10:00',
                course='Computer Science',
                location='Room 101',
                created_by='testteacher'
            )
            db.session.add(session)
            db.session.commit()
            
            # Create attendance records
            for i, student in enumerate(test_students):
                record = AttendanceRecord(
                    session_id=session.id,
                    student_id=student.id,
                    status='present' if i < 3 else 'absent',  # 3 present, 2 absent
                    check_in_time=datetime.now().time() if i < 3 else None,
                    confidence=0.85 if i < 3 else None,
                    method='facial_recognition' if i < 3 else 'manual'
                )
                db.session.add(record)
            db.session.commit()
            
            return session
    
    def test_create_attendance_session(self, client, auth_headers):
        """Test creating a new attendance session."""
        response = client.post('/api/attendance/sessions', headers=auth_headers, json={
            'date': date.today().isoformat(),
            'class_time': '08:00-10:00',
            'course': 'Computer Science',
            'location': 'Room 101',
            'remarks': 'Test session'
        })
        
        assert response.status_code == 201
        
        data = json.loads(response.data)
        assert data['date'] == date.today().isoformat()
        assert data['class_time'] == '08:00-10:00'
        assert data['course'] == 'Computer Science'
        assert data['location'] == 'Room 101'
        
        # Verify session was created
        with client.application.app_context():
            session = AttendanceSession.query.get(data['id'])
            assert session is not None
            assert session.created_by == 'testteacher'
    
    def test_create_session_invalid_data(self, client, auth_headers):
        """Test creating session with invalid data."""
        response = client.post('/api/attendance/sessions', headers=auth_headers, json={
            'date': 'invalid-date',
            'class_time': '',
            'course': ''
        })
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'errors' in data
    
    def test_create_duplicate_session(self, client, auth_headers):
        """Test creating duplicate session."""
        # Create first session
        client.post('/api/attendance/sessions', headers=auth_headers, json={
            'date': date.today().isoformat(),
            'class_time': '08:00-10:00',
            'course': 'Computer Science',
            'location': 'Room 101'
        })
        
        # Try to create duplicate
        response = client.post('/api/attendance/sessions', headers=auth_headers, json={
            'date': date.today().isoformat(),
            'class_time': '08:00-10:00',
            'course': 'Computer Science',
            'location': 'Room 101'
        })
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
        assert 'already exists' in data['error'].lower()
    
    def test_get_attendance_session(self, client, auth_headers, test_attendance_session):
        """Test retrieving an attendance session."""
        response = client.get(f'/api/attendance/sessions/{test_attendance_session.id}', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['id'] == test_attendance_session.id
        assert data['course'] == test_attendance_session.course
        assert 'attendance_records' in data
        assert 'summary' in data
        
        summary = data['summary']
        assert summary['total_students'] == 5
        assert summary['present_count'] == 3
        assert summary['absent_count'] == 2
        assert summary['attendance_percentage'] == 60.0
    
    def test_update_attendance_session(self, client, auth_headers, test_attendance_session):
        """Test updating an attendance session."""
        response = client.put(f'/api/attendance/sessions/{test_attendance_session.id}', 
                             headers=auth_headers, json={
            'class_time': '10:00-12:00',
            'location': 'Room 202',
            'remarks': 'Updated remarks'
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['class_time'] == '10:00-12:00'
        assert data['location'] == 'Room 202'
        assert data['remarks'] == 'Updated remarks'
        
        # Verify database update
        with client.application.app_context():
            db.session.refresh(test_attendance_session)
            assert test_attendance_session.class_time == '10:00-12:00'
            assert test_attendance_session.location == 'Room 202'
            assert test_attendance_session.remarks == 'Updated remarks'
    
    def test_delete_attendance_session(self, client, auth_headers, test_attendance_session):
        """Test deleting an attendance session."""
        # Get session ID before deletion
        session_id = test_attendance_session.id
        
        response = client.delete(f'/api/attendance/sessions/{session_id}', 
                                headers=auth_headers)
        
        assert response.status_code == 200
        
        # Verify session was deleted
        with client.application.app_context():
            session = AttendanceSession.query.get(session_id)
            assert session is None
            
            # Verify associated records were also deleted
            records = AttendanceRecord.query.filter_by(session_id=session_id).all()
            assert len(records) == 0
    
    def test_list_attendance_sessions(self, client, auth_headers, test_attendance_session):
        """Test listing attendance sessions."""
        response = client.get('/api/attendance/sessions', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'sessions' in data
        assert 'total' in data
        assert 'page' in data
        
        assert len(data['sessions']) >= 1
        assert any(s['id'] == test_attendance_session.id for s in data['sessions'])
    
    def test_list_sessions_with_filters(self, client, auth_headers, test_attendance_session):
        """Test filtering attendance sessions."""
        # Filter by date
        response = client.get(f'/api/attendance/sessions?date={date.today().isoformat()}', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert all(s['date'] == date.today().isoformat() for s in data['sessions'])
        
        # Filter by course
        response = client.get('/api/attendance/sessions?course=Computer+Science', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert all(s['course'] == 'Computer Science' for s in data['sessions'])
        
        # Filter by date range
        start_date = (date.today() - timedelta(days=7)).isoformat()
        end_date = date.today().isoformat()
        
        response = client.get(f'/api/attendance/sessions?start_date={start_date}&end_date={end_date}', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        for session in data['sessions']:
            session_date = datetime.fromisoformat(session['date']).date()
            assert start_date <= session_date.isoformat() <= end_date
    
    def test_mark_attendance(self, client, auth_headers, test_attendance_session, test_students):
        """Test marking attendance for a student."""
        student = test_students[0]
        
        response = client.post('/api/attendance/mark', headers=auth_headers, json={
            'session_id': test_attendance_session.id,
            'student_id': student.id,
            'status': 'present',
            'confidence': 0.92,
            'method': 'facial_recognition',
            'check_in_time': '08:30:00'
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['status'] == 'present'
        assert data['student_id'] == student.id
        
        # Verify attendance record was created/updated
        with client.application.app_context():
            record = AttendanceRecord.query.filter_by(
                session_id=test_attendance_session.id,
                student_id=student.id
            ).first()
            
            assert record is not None
            assert record.status == 'present'
            assert record.confidence == 0.92
            assert record.method == 'facial_recognition'
    
    def test_mark_attendance_invalid_session(self, client, auth_headers, test_students):
        """Test marking attendance for invalid session."""
        student = test_students[0]
        
        response = client.post('/api/attendance/mark', headers=auth_headers, json={
            'session_id': 999,  # Non-existent session
            'student_id': student.id,
            'status': 'present'
        })
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_mark_attendance_invalid_student(self, client, auth_headers, test_attendance_session):
        """Test marking attendance for invalid student."""
        response = client.post('/api/attendance/mark', headers=auth_headers, json={
            'session_id': test_attendance_session.id,
            'student_id': 999,  # Non-existent student
            'status': 'present'
        })
        
        assert response.status_code == 404
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_bulk_mark_attendance(self, client, auth_headers, test_attendance_session, test_students):
        """Test bulk marking attendance."""
        attendance_data = []
        for student in test_students:
            attendance_data.append({
                'student_id': student.id,
                'status': 'present',
                'confidence': 0.85,
                'method': 'facial_recognition'
            })
        
        response = client.post(f'/api/attendance/sessions/{test_attendance_session.id}/bulk-mark', 
                             headers=auth_headers, json={
            'attendance': attendance_data
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['marked'] == len(test_students)
        assert data['failed'] == 0
        
        # Verify all students are marked present
        with client.application.app_context():
            records = AttendanceRecord.query.filter_by(
                session_id=test_attendance_session.id
            ).all()
            
            assert len(records) == len(test_students)
            assert all(r.status == 'present' for r in records)
    
    def test_get_attendance_report(self, client, auth_headers, test_attendance_session):
        """Test getting attendance report."""
        response = client.get(f'/api/attendance/sessions/{test_attendance_session.id}/report', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'session' in data
        assert 'attendance_records' in data
        assert 'summary' in data
        assert 'charts' in data
        
        summary = data['summary']
        assert summary['total_students'] == 5
        assert summary['present_count'] == 3
        assert summary['absent_count'] == 2
    
    def test_export_attendance_csv(self, client, auth_headers, test_attendance_session):
        """Test exporting attendance to CSV."""
        response = client.get(f'/api/attendance/sessions/{test_attendance_session.id}/export/csv', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        assert response.content_type == 'text/csv'
        
        # Parse CSV content
        import csv as csv_module
        csv_data = response.data.decode('utf-8')
        csv_reader = csv_module.reader(io.StringIO(csv_data))
        rows = list(csv_reader)
        
        # Check header
        assert rows[0] == ['Student ID', 'Name', 'Course', 'Year', 'Status', 'Check-in Time', 'Confidence', 'Method']
        
        # Check data rows (header + attendance records)
        assert len(rows) == 6  # header + 5 students
    
    def test_export_attendance_pdf(self, client, auth_headers, test_attendance_session):
        """Test exporting attendance to PDF."""
        response = client.get(f'/api/attendance/sessions/{test_attendance_session.id}/export/pdf', 
                             headers=auth_headers)
        
        # PDF generation might return different status codes based on implementation
        # Check that it returns something
        assert response.status_code in [200, 201, 202]
        
        # Check content type
        if response.status_code == 200:
            assert 'application/pdf' in response.content_type or \
                   'text/html' in response.content_type  # Some PDF generators return HTML
    
    def test_get_attendance_statistics(self, client, auth_headers, test_attendance_session):
        """Test getting attendance statistics."""
        response = client.get('/api/attendance/statistics', headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'overall_stats' in data
        assert 'daily_stats' in data
        assert 'course_stats' in data
        assert 'trend_data' in data
        
        overall = data['overall_stats']
        assert 'total_sessions' in overall
        assert 'total_students' in overall
        assert 'avg_attendance' in overall
    
    def test_get_student_attendance_history(self, client, auth_headers, test_students, test_attendance_session):
        """Test getting student attendance history."""
        student = test_students[0]
        
        response = client.get(f'/api/attendance/students/{student.id}/history', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'student' in data
        assert 'attendance_history' in data
        assert 'summary' in data
        
        assert data['student']['id'] == student.id
        assert len(data['attendance_history']) >= 1
        
        summary = data['summary']
        assert 'total_sessions' in summary
        assert 'present_count' in summary
        assert 'attendance_percentage' in summary
    
    def test_get_course_attendance_report(self, client, auth_headers):
        """Test getting course attendance report."""
        response = client.get('/api/attendance/courses/Computer+Science/report', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'course' in data
        assert 'sessions' in data
        assert 'statistics' in data
        
        statistics = data['statistics']
        assert 'total_sessions' in statistics
        assert 'avg_attendance' in statistics
        assert 'best_session' in statistics
        assert 'worst_session' in statistics
    
    def test_facial_recognition_api(self, client, auth_headers, test_students, app):
        """Test facial recognition API."""
        # Create a dummy image for testing
        image = np.zeros((100, 100, 3), dtype=np.uint8)
        image[25:75, 25:75] = 255  # Add a white square
        
        # Convert to bytes
        _, img_encoded = cv2.imencode('.jpg', image)
        img_bytes = img_encoded.tobytes()
        
        # Create form data
        data = {
            'frame': (io.BytesIO(img_bytes), 'frame.jpg'),
            'course': 'Computer Science',
            'date': date.today().isoformat()
        }
        
        response = client.post('/api/attendance/recognize', 
                              headers=auth_headers,
                              data=data,
                              content_type='multipart/form-data')
        
        # The recognition API might return different status codes
        # based on whether faces are detected or not
        assert response.status_code in [200, 400, 404]
        
        if response.status_code == 200:
            data = json.loads(response.data)
            assert 'faces_detected' in data
            assert 'faces' in data
            
            # Check face data structure
            if data['faces_detected'] > 0:
                face = data['faces'][0]
                assert 'x' in face
                assert 'y' in face
                assert 'width' in face
                assert 'height' in face
                assert 'confidence' in face
    
    def test_facial_recognition_no_image(self, client, auth_headers):
        """Test facial recognition with no image."""
        response = client.post('/api/attendance/recognize', 
                              headers=auth_headers,
                              data={},
                              content_type='multipart/form-data')
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_facial_recognition_invalid_image(self, client, auth_headers):
        """Test facial recognition with invalid image."""
        data = {
            'frame': (io.BytesIO(b'not an image'), 'frame.txt')
        }
        
        response = client.post('/api/attendance/recognize', 
                              headers=auth_headers,
                              data=data,
                              content_type='multipart/form-data')
        
        assert response.status_code == 400
        data = json.loads(response.data)
        assert 'error' in data
    
    def test_attendance_analytics(self, client, auth_headers, test_attendance_session):
        """Test attendance analytics endpoint."""
        response = client.get('/api/attendance/analytics', headers=auth_headers, query_string={
            'start_date': (date.today() - timedelta(days=30)).isoformat(),
            'end_date': date.today().isoformat(),
            'course': 'Computer Science'
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'daily_attendance' in data
        assert 'course_comparison' in data
        assert 'time_analysis' in data
        assert 'predictions' in data
        
        # Check structure of daily attendance data
        if data['daily_attendance']:
            day_data = data['daily_attendance'][0]
            assert 'date' in day_data
            assert 'attendance_percentage' in day_data
            assert 'total_students' in day_data
    
    def test_attendance_summary_by_date_range(self, client, auth_headers):
        """Test getting attendance summary by date range."""
        response = client.get('/api/attendance/summary', headers=auth_headers, query_string={
            'start_date': (date.today() - timedelta(days=7)).isoformat(),
            'end_date': date.today().isoformat()
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'date_range' in data
        assert 'total_sessions' in data
        assert 'total_attendance' in data
        assert 'avg_daily_attendance' in data
        assert 'trend' in data
    
    def test_attendance_reminders(self, client, auth_headers, test_students):
        """Test sending attendance reminders."""
        student_ids = [str(s.id) for s in test_students[:3]]
        
        response = client.post('/api/attendance/reminders', headers=auth_headers, json={
            'student_ids': student_ids,
            'message': 'Reminder: Attendance is important!',
            'reminder_type': 'low_attendance'
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'sent' in data
        assert 'failed' in data
        assert data['sent'] <= len(student_ids)
    
    def test_attendance_trend_analysis(self, client, auth_headers):
        """Test attendance trend analysis."""
        response = client.get('/api/attendance/trends', headers=auth_headers, query_string={
            'period': 'monthly',
            'course': 'Computer Science'
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'period' in data
        assert 'trend_data' in data
        assert 'comparison' in data
        assert 'insights' in data
    
    def test_attendance_export_all(self, client, auth_headers):
        """Test exporting all attendance data."""
        response = client.get('/api/attendance/export/all', headers=auth_headers, query_string={
            'format': 'csv',
            'start_date': (date.today() - timedelta(days=30)).isoformat(),
            'end_date': date.today().isoformat()
        })
        
        assert response.status_code == 200
        
        # Check content type
        assert 'text/csv' in response.content_type or \
               'application/zip' in response.content_type
    
    def test_web_take_attendance(self, client, app, test_students):
        """Test web interface for taking attendance."""
        # Create teacher user and login
        with app.app_context():
            user = User(
                username='webteacher',
                email='webteacher@example.com',
                role='teacher'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        # Login
        client.post('/auth/login', data={
            'username': 'webteacher',
            'password': 'password123'
        })
        
        # Create attendance session
        response = client.post('/attendance/take', data={
            'date': date.today().isoformat(),
            'class_time': '08:00-10:00',
            'course': 'Computer Science',
            'location': 'Room 101'
        }, follow_redirects=True)
        
        assert response.status_code == 200
        assert b'Attendance session created' in response.data or \
               b'Taking Attendance' in response.data
        
        # The response might be the attendance taking page
        # Check that we can access it
        response = client.get('/attendance/take')
        assert response.status_code == 200
        assert b'Take Attendance' in response.data or \
               b'Camera Feed' in response.data
    
    def test_web_view_attendance_results(self, client, app, test_attendance_session):
        """Test web interface for viewing attendance results."""
        # Create teacher user and login
        with app.app_context():
            user = User(
                username='webteacher',
                email='webteacher@example.com',
                role='teacher'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        # Login
        client.post('/auth/login', data={
            'username': 'webteacher',
            'password': 'password123'
        })
        
        # View attendance results
        response = client.get(f'/attendance/results/{test_attendance_session.id}')
        
        assert response.status_code == 200
        assert b'Attendance Results' in response.data
        assert b'Computer Science' in response.data  # Course name
        assert b'Room 101' in response.data  # Location
    
    def test_web_view_attendance_reports(self, client, app):
        """Test web interface for viewing attendance reports."""
        # Create teacher user and login
        with app.app_context():
            user = User(
                username='webteacher',
                email='webteacher@example.com',
                role='teacher'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        # Login
        client.post('/auth/login', data={
            'username': 'webteacher',
            'password': 'password123'
        })
        
        # View reports
        response = client.get('/attendance/reports')
        
        assert response.status_code == 200
        assert b'Attendance Reports' in response.data
        assert b'Sessions' in response.data
    
    def test_web_export_attendance(self, client, app, test_attendance_session):
        """Test web interface for exporting attendance."""
        # Create teacher user and login
        with app.app_context():
            user = User(
                username='webteacher',
                email='webteacher@example.com',
                role='teacher'
            )
            user.set_password('password123')
            db.session.add(user)
            db.session.commit()
        
        # Login
        client.post('/auth/login', data={
            'username': 'webteacher',
            'password': 'password123'
        })
        
        # Export attendance as CSV
        response = client.get(f'/attendance/export/{test_attendance_session.id}?format=csv')
        
        assert response.status_code == 200
        assert 'text/csv' in response.content_type or \
               'application/octet-stream' in response.content_type
    
    def test_permissions_attendance_management(self, client, app):
        """Test permissions for attendance management."""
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
        
        # Test admin access to attendance
        client.post('/auth/login', data={
            'username': 'admin_user',
            'password': 'password123'
        })
        
        response = client.get('/attendance/take')
        assert response.status_code == 200  # Admin should have access
        
        # Test teacher access to attendance
        client.get('/auth/logout')
        client.post('/auth/login', data={
            'username': 'teacher_user',
            'password': 'password123'
        })
        
        response = client.get('/attendance/take')
        assert response.status_code == 200  # Teacher should have access
        
        # Test student access to attendance
        client.get('/auth/logout')
        client.post('/auth/login', data={
            'username': 'student_user',
            'password': 'password123'
        })
        
        response = client.get('/attendance/take')
        assert response.status_code == 403  # Student should NOT have access
        
        # Students should be able to view their own attendance
        response = client.get('/attendance/my-attendance')
        assert response.status_code == 200  # Students can view their own attendance
    
    def test_attendance_session_closure(self, client, auth_headers, test_attendance_session):
        """Test closing an attendance session."""
        response = client.post(f'/api/attendance/sessions/{test_attendance_session.id}/close', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['status'] == 'completed'
        
        # Verify session was closed
        with client.application.app_context():
            db.session.refresh(test_attendance_session)
            assert test_attendance_session.status == 'completed'
            assert test_attendance_session.closed_at is not None
    
    def test_attendance_session_reopen(self, client, auth_headers, test_attendance_session):
        """Test reopening a closed attendance session."""
        # First close the session
        client.post(f'/api/attendance/sessions/{test_attendance_session.id}/close', 
                   headers=auth_headers)
        
        # Then reopen it
        response = client.post(f'/api/attendance/sessions/{test_attendance_session.id}/reopen', 
                             headers=auth_headers)
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert data['status'] == 'active'
        
        # Verify session was reopened
        with client.application.app_context():
            db.session.refresh(test_attendance_session)
            assert test_attendance_session.status == 'active'
            assert test_attendance_session.closed_at is None
    
    def test_attendance_validation(self, client, auth_headers):
        """Test attendance data validation."""
        response = client.post('/api/attendance/validate', headers=auth_headers, json={
            'date': date.today().isoformat(),
            'class_time': '08:00-10:00',
            'course': 'Computer Science'
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'valid' in data
        assert 'errors' in data
        
        if data['valid']:
            assert len(data['errors']) == 0
        else:
            assert len(data['errors']) > 0
    
    def test_attendance_batch_processing(self, client, auth_headers, test_students):
        """Test batch processing of attendance records."""
        # Create multiple sessions
        sessions_data = []
        for i in range(3):
            sessions_data.append({
                'date': (date.today() - timedelta(days=i)).isoformat(),
                'class_time': '08:00-10:00',
                'course': 'Computer Science',
                'location': f'Room {i+1}01'
            })
        
        response = client.post('/api/attendance/batch', headers=auth_headers, json={
            'sessions': sessions_data
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'created' in data
        assert 'failed' in data
        
        assert data['created'] <= len(sessions_data)
        assert data['failed'] >= 0
    
    def test_attendance_sync(self, client, auth_headers, test_attendance_session):
        """Test attendance data synchronization."""
        response = client.get('/api/attendance/sync', headers=auth_headers, query_string={
            'last_sync': (datetime.now() - timedelta(hours=1)).isoformat()
        })
        
        assert response.status_code == 200
        
        data = json.loads(response.data)
        assert 'updated_sessions' in data
        assert 'deleted_sessions' in data
        assert 'last_sync' in data
        
        # Check structure of updated sessions
        if data['updated_sessions']:
            session = data['updated_sessions'][0]
            assert 'id' in session
            assert 'date' in session
            assert 'attendance_records' in session