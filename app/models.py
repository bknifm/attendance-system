from datetime import datetime, date
from app import db, login_manager
from flask_login import UserMixin
from werkzeug.security import generate_password_hash, check_password_hash
import json

class User(UserMixin, db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.Enum('admin', 'program_cell', 'faculty', 'student', 
                           name='user_roles'), nullable=False, default='student')
    name = db.Column(db.String(100), nullable=False)
    student_id = db.Column(db.String(50), db.ForeignKey('students.student_id'), 
                          nullable=True)
    is_active = db.Column(db.Boolean, default=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    last_login = db.Column(db.DateTime)
    
    # Relationships
    student = db.relationship('Student', backref='user', uselist=False)
    
    def set_password(self, password):
        self.password_hash = generate_password_hash(password)
    
    def check_password(self, password):
        return check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'name': self.name,
            'student_id': self.student_id,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Student(db.Model):
    __tablename__ = 'students'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), unique=True, nullable=False, index=True)
    name = db.Column(db.String(100), nullable=False)
    email = db.Column(db.String(120))
    phone = db.Column(db.String(20))
    batch = db.Column(db.String(20), nullable=False)
    course = db.Column(db.String(50), nullable=False)
    profile_image_front = db.Column(db.String(255))
    profile_image_left = db.Column(db.String(255))
    profile_image_right = db.Column(db.String(255))
    profile_image_top = db.Column(db.String(255))
    profile_image_bottom = db.Column(db.String(255))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, 
                          onupdate=datetime.utcnow)
    
    # Relationships
    papers = db.relationship('StudentPaper', backref='student', lazy='dynamic',
                           cascade='all, delete-orphan')
    training_status = db.relationship('StudentTraining', backref='student', 
                                     uselist=False, cascade='all, delete-orphan')
    attendance_records = db.relationship('Attendance', backref='student',
                                        lazy='dynamic')
    leave_applications = db.relationship('LeaveApplication', backref='student',
                                        lazy='dynamic')
    leave_quotas = db.relationship('StudentLeaveQuota', backref='student',
                                  lazy='dynamic')
    
    def to_dict(self):
        return {
            'id': self.id,
            'student_id': self.student_id,
            'name': self.name,
            'email': self.email,
            'phone': self.phone,
            'batch': self.batch,
            'course': self.course,
            'image_count': self.get_image_count(),
            'created_at': self.created_at.isoformat() if self.created_at else None
        }
    
    def get_image_count(self):
        count = 0
        fields = ['profile_image_front', 'profile_image_left', 
                 'profile_image_right', 'profile_image_top', 'profile_image_bottom']
        for field in fields:
            if getattr(self, field):
                count += 1
        return count

class StudentTraining(db.Model):
    __tablename__ = 'student_training'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), db.ForeignKey('students.student_id'),
                          nullable=False, unique=True)
    is_trained = db.Column(db.Boolean, default=False)
    face_count = db.Column(db.Integer, default=0)
    last_trained = db.Column(db.DateTime)
    face_encodings = db.Column(db.Text)  # JSON encoded face encodings
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow,
                          onupdate=datetime.utcnow)
    
    def set_encodings(self, encodings):
        self.face_encodings = json.dumps([enc.tolist() for enc in encodings])
    
    def get_encodings(self):
        if self.face_encodings:
            import numpy as np
            return [np.array(enc) for enc in json.loads(self.face_encodings)]
        return []

class StudentPaper(db.Model):
    __tablename__ = 'student_papers'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), db.ForeignKey('students.student_id'),
                          nullable=False)
    paper_code = db.Column(db.String(10), nullable=False)
    paper_name = db.Column(db.String(200), nullable=False)
    enrolled_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('student_id', 'paper_code', name='unique_student_paper'),
    )

class Attendance(db.Model):
    __tablename__ = 'attendance'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), db.ForeignKey('students.student_id'),
                          nullable=False)
    batch = db.Column(db.String(20), nullable=False)
    course = db.Column(db.String(50), nullable=False)
    paper_code = db.Column(db.String(10), nullable=False)
    paper_name = db.Column(db.String(200), nullable=False)
    attendance_date = db.Column(db.Date, nullable=False)
    class_timing_from = db.Column(db.Time, nullable=False)
    class_timing_to = db.Column(db.Time, nullable=False)
    photo_source = db.Column(db.String(255))
    status = db.Column(db.Enum('present', 'leave', 'absent', 
                              name='attendance_status'), nullable=False)
    class_duration = db.Column(db.Float, default=1.0)
    confidence = db.Column(db.Float)
    recorded_by = db.Column(db.String(100))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    __table_args__ = (
        db.UniqueConstraint('student_id', 'attendance_date', 'paper_code',
                          name='unique_daily_attendance'),
        db.Index('idx_attendance_date', 'attendance_date'),
        db.Index('idx_student_date', 'student_id', 'attendance_date'),
    )

class LeaveType(db.Model):
    __tablename__ = 'leave_types'
    
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(20), unique=True, nullable=False)
    name = db.Column(db.String(100), nullable=False)
    max_days_per_year = db.Column(db.Integer, default=10)
    requires_medical_certificate = db.Column(db.Boolean, default=False)
    is_active = db.Column(db.Boolean, default=True)

class StudentLeaveQuota(db.Model):
    __tablename__ = 'student_leave_quotas'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), db.ForeignKey('students.student_id'),
                          nullable=False)
    leave_type_id = db.Column(db.Integer, db.ForeignKey('leave_types.id'),
                            nullable=False)
    total_days = db.Column(db.Integer, default=0)
    used_days = db.Column(db.Integer, default=0)
    remaining_days = db.Column(db.Integer, default=0)
    academic_year = db.Column(db.String(10), nullable=False)
    
    # Relationships
    leave_type = db.relationship('LeaveType')
    
    __table_args__ = (
        db.UniqueConstraint('student_id', 'leave_type_id', 'academic_year',
                          name='unique_student_leave_quota'),
    )

class LeaveApplication(db.Model):
    __tablename__ = 'leave_applications'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), db.ForeignKey('students.student_id'),
                          nullable=False)
    leave_type_id = db.Column(db.Integer, db.ForeignKey('leave_types.id'),
                            nullable=False)
    from_date = db.Column(db.Date, nullable=False)
    from_session = db.Column(db.Enum('morning', 'afternoon', name='session_types'),
                           nullable=False)
    to_date = db.Column(db.Date, nullable=False)
    to_session = db.Column(db.Enum('morning', 'afternoon', name='session_types'),
                          nullable=False)
    reason = db.Column(db.Text)
    medical_certificate_path = db.Column(db.String(255))
    status = db.Column(db.Enum('pending', 'approved', 'rejected', 
                              name='leave_status'), default='pending')
    reviewed_by = db.Column(db.String(100))
    review_notes = db.Column(db.Text)
    applied_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime)
    
    # Relationships
    leave_type = db.relationship('LeaveType')

class FaceEncoding(db.Model):
    __tablename__ = 'face_encodings'
    
    id = db.Column(db.Integer, primary_key=True)
    student_id = db.Column(db.String(50), db.ForeignKey('students.student_id'),
                          nullable=False)
    encoding = db.Column(db.Text, nullable=False)  # JSON encoded
    source_image = db.Column(db.String(255))
    angle = db.Column(db.Enum('front', 'left', 'right', 'top', 'bottom',
                            name='image_angles'))
    confidence = db.Column(db.Float)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

@login_manager.user_loader
def load_user(user_id):
    return User.query.get(int(user_id))