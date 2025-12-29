from app import db
from app.models import User, Student, StudentTraining, StudentPaper, Attendance, \
                      LeaveType, StudentLeaveQuota, LeaveApplication, FaceEncoding
from datetime import datetime, date
import json

class DatabaseService:
    
    # User Management
    @staticmethod
    def create_user(username, email, password, role, name, student_id=None):
        """Create a new user"""
        user = User(
            username=username,
            email=email,
            role=role,
            name=name,
            student_id=student_id
        )
        user.set_password(password)
        db.session.add(user)
        db.session.commit()
        return user
    
    @staticmethod
    def get_user_by_id(user_id):
        """Get user by ID"""
        return User.query.get(user_id)
    
    @staticmethod
    def get_user_by_username(username):
        """Get user by username"""
        return User.query.filter_by(username=username).first()
    
    @staticmethod
    def get_user_by_email(email):
        """Get user by email"""
        return User.query.filter_by(email=email).first()
    
    # Student Management
    @staticmethod
    def create_student(student_id, name, email, phone, batch, course, image_paths=None):
        """Create a new student"""
        student = Student(
            student_id=student_id,
            name=name,
            email=email,
            phone=phone,
            batch=batch,
            course=course
        )
        
        # Set image paths if provided
        if image_paths:
            for field, path in image_paths.items():
                setattr(student, field, path)
        
        db.session.add(student)
        
        # Create training status record
        training = StudentTraining(student_id=student_id)
        db.session.add(training)
        
        # Create user account for student
        username = student_id
        password = 'Ajnifm@123'
        user = DatabaseService.create_user(
            username=username,
            email=email if email else f'{student_id}@example.com',
            password=password,
            role='student',
            name=name,
            student_id=student_id
        )
        
        db.session.commit()
        return student, user
    
    @staticmethod
    def get_student(student_id):
        """Get student by ID"""
        return Student.query.filter_by(student_id=student_id).first()
    
    @staticmethod
    def get_all_students():
        """Get all students with training status"""
        students = Student.query.all()
        result = []
        for student in students:
            student_dict = student.to_dict()
            training = student.training_status
            if training:
                student_dict['trained'] = training.is_trained
                student_dict['face_count'] = training.face_count
                student_dict['last_trained'] = training.last_trained
            else:
                student_dict['trained'] = False
                student_dict['face_count'] = 0
            result.append(student_dict)
        return result
    
    @staticmethod
    def update_student(student_id, **kwargs):
        """Update student information"""
        student = DatabaseService.get_student(student_id)
        if not student:
            return None
        
        for key, value in kwargs.items():
            if hasattr(student, key):
                setattr(student, key, value)
        
        student.updated_at = datetime.utcnow()
        db.session.commit()
        return student
    
    @staticmethod
    def delete_student(student_id):
        """Delete student and related records"""
        student = DatabaseService.get_student(student_id)
        if not student:
            return False
        
        # Delete related records (cascade should handle most)
        db.session.delete(student)
        db.session.commit()
        return True
    
    # Paper Management
    @staticmethod
    def enroll_student_in_paper(student_id, paper_code, paper_name):
        """Enroll student in a paper"""
        # Check if already enrolled
        existing = StudentPaper.query.filter_by(
            student_id=student_id,
            paper_code=paper_code
        ).first()
        
        if existing:
            return existing
        
        paper = StudentPaper(
            student_id=student_id,
            paper_code=paper_code,
            paper_name=paper_name
        )
        db.session.add(paper)
        db.session.commit()
        return paper
    
    @staticmethod
    def get_student_papers(student_id):
        """Get all papers for a student"""
        return StudentPaper.query.filter_by(student_id=student_id).all()
    
    @staticmethod
    def remove_student_from_paper(student_id, paper_code):
        """Remove student from a paper"""
        paper = StudentPaper.query.filter_by(
            student_id=student_id,
            paper_code=paper_code
        ).first()
        
        if paper:
            db.session.delete(paper)
            db.session.commit()
            return True
        return False
    
    # Attendance Management
    @staticmethod
    def mark_attendance(student_id, batch, course, paper_code, paper_name,
                       attendance_date, class_timing_from, class_timing_to,
                       photo_source, status, class_duration, confidence=None,
                       recorded_by='system'):
        """Mark student attendance"""
        # Check for existing attendance
        existing = Attendance.query.filter_by(
            student_id=student_id,
            attendance_date=attendance_date,
            paper_code=paper_code
        ).first()
        
        if existing:
            # Update existing record
            existing.status = status
            existing.confidence = confidence
            existing.photo_source = photo_source
            existing.recorded_by = recorded_by
            existing.timestamp = datetime.utcnow()
            attendance = existing
        else:
            # Create new record
            attendance = Attendance(
                student_id=student_id,
                batch=batch,
                course=course,
                paper_code=paper_code,
                paper_name=paper_name,
                attendance_date=attendance_date,
                class_timing_from=class_timing_from,
                class_timing_to=class_timing_to,
                photo_source=photo_source,
                status=status,
                class_duration=class_duration,
                confidence=confidence,
                recorded_by=recorded_by
            )
            db.session.add(attendance)
        
        db.session.commit()
        return attendance
    
    @staticmethod
    def get_attendance_by_student_and_date(student_id, date, paper_code=None):
        """Get attendance for student on specific date"""
        query = Attendance.query.filter_by(
            student_id=student_id,
            attendance_date=date
        )
        
        if paper_code:
            query = query.filter_by(paper_code=paper_code)
        
        return query.all()
    
    @staticmethod
    def get_class_attendance(batch, course, paper_code, attendance_date):
        """Get attendance for entire class"""
        return Attendance.query.filter_by(
            batch=batch,
            course=course,
            paper_code=paper_code,
            attendance_date=attendance_date
        ).all()
    
    # Training Status
    @staticmethod
    def update_training_status(student_id, is_trained, face_count=None, encodings=None):
        """Update student training status"""
        training = StudentTraining.query.filter_by(student_id=student_id).first()
        
        if not training:
            training = StudentTraining(student_id=student_id)
            db.session.add(training)
        
        training.is_trained = is_trained
        
        if face_count is not None:
            training.face_count = face_count
        
        if encodings is not None:
            training.set_encodings(encodings)
        
        training.last_trained = datetime.utcnow()
        db.session.commit()
        return training
    
    # Face Encoding Management
    @staticmethod
    def save_face_encoding(student_id, encoding, source_image=None, angle=None, confidence=None):
        """Save face encoding"""
        import json
        import numpy as np
        
        encoding_list = encoding.tolist() if hasattr(encoding, 'tolist') else encoding
        
        face_encoding = FaceEncoding(
            student_id=student_id,
            encoding=json.dumps(encoding_list),
            source_image=source_image,
            angle=angle,
            confidence=confidence
        )
        
        db.session.add(face_encoding)
        
        # Update training status
        training = StudentTraining.query.filter_by(student_id=student_id).first()
        if training:
            training.face_count = FaceEncoding.query.filter_by(student_id=student_id).count()
            training.is_trained = training.face_count > 0
            training.last_trained = datetime.utcnow()
        
        db.session.commit()
        return face_encoding
    
    @staticmethod
    def get_face_encodings(student_id=None):
        """Get face encodings for student(s)"""
        query = FaceEncoding.query
        
        if student_id:
            query = query.filter_by(student_id=student_id)
        
        encodings = []
        for record in query.all():
            import json
            import numpy as np
            encoding = json.loads(record.encoding)
            encodings.append({
                'student_id': record.student_id,
                'encoding': np.array(encoding),
                'id': record.id,
                'source_image': record.source_image,
                'angle': record.angle,
                'confidence': record.confidence
            })
        
        return encodings
    
    # Leave Management
    @staticmethod
    def apply_leave(student_id, leave_type, from_date, from_session, to_date,
                   to_session, reason, medical_certificate_path=None):
        """Apply for leave"""
        leave_type_record = LeaveType.query.filter_by(code=leave_type).first()
        if not leave_type_record:
            return None
        
        leave = LeaveApplication(
            student_id=student_id,
            leave_type_id=leave_type_record.id,
            from_date=from_date,
            from_session=from_session,
            to_date=to_date,
            to_session=to_session,
            reason=reason,
            medical_certificate_path=medical_certificate_path
        )
        
        db.session.add(leave)
        db.session.commit()
        return leave
    
    @staticmethod
    def get_student_leave_quotas(student_id):
        """Get leave quotas for student"""
        return StudentLeaveQuota.query.filter_by(student_id=student_id).all()
    
    @staticmethod
    def initialize_leave_quotas(student_id, academic_year):
        """Initialize leave quotas for student"""
        leave_types = LeaveType.query.filter_by(is_active=True).all()
        
        for leave_type in leave_types:
            quota = StudentLeaveQuota.query.filter_by(
                student_id=student_id,
                leave_type_id=leave_type.id,
                academic_year=academic_year
            ).first()
            
            if not quota:
                quota = StudentLeaveQuota(
                    student_id=student_id,
                    leave_type_id=leave_type.id,
                    total_days=leave_type.max_days_per_year,
                    remaining_days=leave_type.max_days_per_year,
                    academic_year=academic_year
                )
                db.session.add(quota)
        
        db.session.commit()
        return True
    
    # Utility Methods
    @staticmethod
    def get_students_by_batch_course_and_paper(batch, course, paper_code):
        """Get students enrolled in specific batch, course, and paper"""
        # Get all students in batch and course
        students = Student.query.filter_by(batch=batch, course=course).all()
        
        # Filter students enrolled in the paper
        enrolled_students = []
        for student in students:
            paper = StudentPaper.query.filter_by(
                student_id=student.student_id,
                paper_code=paper_code
            ).first()
            
            if paper:
                enrolled_students.append(student)
        
        return enrolled_students
    
    @staticmethod
    def get_next_student_id():
        """Generate next student ID"""
        last_student = Student.query.order_by(Student.id.desc()).first()
        if last_student and last_student.student_id.isdigit():
            next_id = int(last_student.student_id) + 1
            return str(next_id)
        else:
            # Generate timestamp-based ID
            return str(int(datetime.utcnow().timestamp()))
    
    @staticmethod
    def is_student_on_leave(student_id, date):
        """Check if student is on leave on specific date"""
        leave = LeaveApplication.query.filter(
            LeaveApplication.student_id == student_id,
            LeaveApplication.from_date <= date,
            LeaveApplication.to_date >= date,
            LeaveApplication.status == 'approved'
        ).first()
        
        return leave is not None
    
    @staticmethod
    def get_class_duration(from_time, to_time):
        """Calculate class duration in hours"""
        from_dt = datetime.combine(date.today(), from_time)
        to_dt = datetime.combine(date.today(), to_time)
        duration = (to_dt - from_dt).total_seconds() / 3600
        return round(duration, 2)