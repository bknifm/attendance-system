from flask import Blueprint, request, jsonify, render_template, flash, redirect, url_for
from flask_login import login_required, current_user
from app import db
from app.models import Student, StudentPaper, Attendance
from app.database import DatabaseService
from app.face_recognition_service import FaceRecognitionService
from app.auth import role_required
from app.config import Config
import os
from datetime import datetime, date
from werkzeug.utils import secure_filename
import logging
import json

attendance_bp = Blueprint('attendance', __name__, template_folder='../templates')
logger = logging.getLogger(__name__)

@attendance_bp.route('/take')
@login_required
@role_required('faculty', 'program_cell')
def take_attendance():
    """Take attendance page"""
    # Get available batches, courses, and papers
    batches = db.session.query(Student.batch).distinct().all()
    courses = db.session.query(Student.course).distinct().all()
    
    return render_template('attendance/take.html',
                         batches=[b[0] for b in batches],
                         courses=[c[0] for c in courses],
                         papers=Config.PAPERS)

@attendance_bp.route('/process', methods=['POST'])
@login_required
@role_required('faculty', 'program_cell')
def process_attendance():
    """Process attendance from uploaded photos"""
    try:
        # Get form data
        batch = request.form.get('batch', '').strip()
        course = request.form.get('course', '').strip()
        paper_code = request.form.get('paper_code', '').strip()
        paper_name = request.form.get('paper_name', '').strip()
        attendance_date = request.form.get('attendance_date', '').strip()
        class_timing_from = request.form.get('class_timing_from', '').strip()
        class_timing_to = request.form.get('class_timing_to', '').strip()
        overwrite_existing = request.form.get('overwrite_existing') == '1'
        recorded_by = current_user.name
        
        # Validate required fields
        if not all([batch, course, paper_code, paper_name, attendance_date,
                   class_timing_from, class_timing_to]):
            return jsonify({
                'success': False,
                'message': 'All required fields must be filled'
            }), 400
        
        # Get students for this class
        students = DatabaseService.get_students_by_batch_course_and_paper(
            batch, course, paper_code
        )
        
        if not students:
            return jsonify({
                'success': False,
                'message': f'No students found for {batch} - {course} - {paper_code}'
            }), 400
        
        # Handle uploaded photos
        photo_paths = {}
        angles = ['front', 'left', 'right']
        
        for angle in angles:
            field_name = f'image_{angle}'
            if field_name in request.files:
                file = request.files[field_name]
                if file and file.filename:
                    # Create upload directory
                    upload_dir = os.path.join(
                        Config.UPLOAD_FOLDER,
                        'classroom'
                    )
                    os.makedirs(upload_dir, exist_ok=True)
                    
                    # Generate secure filename
                    filename = secure_filename(
                        f"classroom_{batch}_{paper_code}_{angle}_"
                        f"{datetime.now().strftime('%Y%m%d_%H%M%S')}.jpg"
                    )
                    file_path = os.path.join(upload_dir, filename)
                    
                    # Save file
                    file.save(file_path)
                    photo_paths[angle] = file_path
        
        if not photo_paths:
            return jsonify({
                'success': False,
                'message': 'No classroom photos uploaded'
            }), 400
        
        # Initialize face recognition service
        face_service = FaceRecognitionService()
        
        # Process classroom photos
        recognized_students = face_service.process_classroom_photos(photo_paths, students)
        
        # Calculate class duration
        from_time = datetime.strptime(class_timing_from, '%H:%M').time()
        to_time = datetime.strptime(class_timing_to, '%H:%M').time()
        class_duration = DatabaseService.get_class_duration(from_time, to_time)
        
        # Mark attendance for each student
        results = []
        present_count = 0
        leave_count = 0
        absent_count = 0
        not_trained_count = 0
        skipped_count = 0
        
        for student in students:
            student_id = student.student_id
            student_name = student.name
            
            # Check for existing attendance
            existing = Attendance.query.filter_by(
                student_id=student_id,
                attendance_date=attendance_date,
                paper_code=paper_code
            ).first()
            
            if existing and not overwrite_existing:
                results.append({
                    'student_id': student_id,
                    'name': student_name,
                    'status': existing.status,
                    'confidence': existing.confidence,
                    'photo_source': existing.photo_source,
                    'skipped': True,
                    'reason': f'Already marked as {existing.status}'
                })
                skipped_count += 1
                continue
            
            # Check if student has trained faces
            is_trained = face_service.has_trained_faces(student_id)
            confidence = None
            photo_source = list(photo_paths.values())[0] if photo_paths else None
            reason = ''
            
            if not is_trained:
                not_trained_count += 1
                reason = 'Face not trained in system'
                status = 'absent'
            elif student_id in recognized_students:
                # Student recognized
                recognition_data = recognized_students[student_id]
                confidence = recognition_data['avg_confidence']
                reason = f"Recognized in {len(recognition_data['angles'])} " \
                        f"angle(s) with {confidence:.1%} confidence"
                status = 'present'
                present_count += 1
            else:
                # Student trained but not recognized
                if DatabaseService.is_student_on_leave(student_id, attendance_date):
                    status = 'leave'
                    leave_count += 1
                    reason = 'On approved leave'
                else:
                    status = 'absent'
                    absent_count += 1
                    reason = 'Not found in classroom photos'
            
            # Save attendance
            attendance = DatabaseService.mark_attendance(
                student_id=student_id,
                batch=batch,
                course=course,
                paper_code=paper_code,
                paper_name=paper_name,
                attendance_date=attendance_date,
                class_timing_from=from_time,
                class_timing_to=to_time,
                photo_source=photo_source,
                status=status,
                class_duration=class_duration,
                confidence=confidence,
                recorded_by=recorded_by
            )
            
            results.append({
                'student_id': student_id,
                'name': student_name,
                'status': status,
                'confidence': confidence,
                'photo_source': photo_source,
                'skipped': False,
                'reason': reason,
                'is_trained': is_trained
            })
        
        # Calculate statistics
        total_students = len(students)
        trained_students = total_students - not_trained_count
        recognition_rate = round((present_count / trained_students * 100), 1) if trained_students > 0 else 0
        
        summary = {
            'total_students': total_students,
            'trained_students': trained_students,
            'not_trained_students': not_trained_count,
            'present': present_count,
            'leave': leave_count,
            'absent': absent_count,
            'skipped': skipped_count,
            'recognition_rate': f'{recognition_rate}%',
            'photos_analyzed': len(photo_paths),
            'recognized_students': len(recognized_students)
        }
        
        return jsonify({
            'success': True,
            'message': f'Attendance processed successfully. '
                      f'Present: {present_count}, Leave: {leave_count}, '
                      f'Absent: {absent_count}, Skipped: {skipped_count}',
            'results': results,
            'summary': summary,
            'photos_count': len(photo_paths)
        })
        
    except Exception as e:
        logger.error(f"Error processing attendance: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error processing attendance: {str(e)}'
        }), 500

@attendance_bp.route('/api/class-info', methods=['POST'])
@login_required
def api_get_class_info():
    """API endpoint to get class information"""
    try:
        batch = request.form.get('batch', '').strip()
        course = request.form.get('course', '').strip()
        paper_code = request.form.get('paper_code', '').strip()
        
        if not all([batch, course, paper_code]):
            return jsonify({
                'success': False,
                'message': 'Batch, course, and paper code required'
            }), 400
        
        # Get students
        students = DatabaseService.get_students_by_batch_course_and_paper(
            batch, course, paper_code
        )
        
        if not students:
            return jsonify({
                'success': False,
                'message': 'No students found for this class'
            })
        
        # Get paper name
        paper_name = Config.PAPERS.get(paper_code, 'Unknown Paper')
        
        # Get training status
        from app.face_recognition_service import FaceRecognitionService
        face_service = FaceRecognitionService()
        training_stats = face_service.get_training_status()
        
        student_list = []
        for student in students:
            student_list.append({
                'student_id': student.student_id,
                'name': student.name,
                'email': student.email,
                'phone': student.phone
            })
        
        return jsonify({
            'success': True,
            'batch': batch,
            'course': course,
            'paper_code': paper_code,
            'paper_name': paper_name,
            'student_count': len(students),
            'students': student_list,
            'training_stats': training_stats
        })
        
    except Exception as e:
        logger.error(f"API error getting class info: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@attendance_bp.route('/reports')
@login_required
def attendance_reports():
    """Attendance reports page"""
    if current_user.role == 'student':
        return redirect(url_for('student.dashboard'))
    
    return render_template('attendance/reports.html')

@attendance_bp.route('/api/reports', methods=['GET'])
@login_required
def api_get_reports():
    """API endpoint to get attendance reports"""
    try:
        batch = request.args.get('batch')
        course = request.args.get('course')
        paper_code = request.args.get('paper_code')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        student_id = request.args.get('student_id')
        
        # Build query
        query = Attendance.query
        
        if batch:
            query = query.filter_by(batch=batch)
        if course:
            query = query.filter_by(course=course)
        if paper_code:
            query = query.filter_by(paper_code=paper_code)
        if student_id:
            query = query.filter_by(student_id=student_id)
        if start_date:
            query = query.filter(Attendance.attendance_date >= start_date)
        if end_date:
            query = query.filter(Attendance.attendance_date <= end_date)
        
        # Check permissions
        if current_user.role == 'faculty':
            # Faculty can only see their recorded attendance
            query = query.filter_by(recorded_by=current_user.name)
        
        attendance = query.order_by(Attendance.attendance_date.desc()).all()
        
        # Group by date and paper
        reports = {}
        for record in attendance:
            key = f"{record.attendance_date}_{record.paper_code}"
            if key not in reports:
                reports[key] = {
                    'date': record.attendance_date.isoformat(),
                    'paper_code': record.paper_code,
                    'paper_name': record.paper_name,
                    'batch': record.batch,
                    'course': record.course,
                    'total_students': 0,
                    'present': 0,
                    'leave': 0,
                    'absent': 0,
                    'attendance_rate': 0,
                    'students': []
                }
            
            reports[key]['total_students'] += 1
            reports[key][record.status] += 1
            
            # Calculate attendance rate (present only)
            total = reports[key]['total_students']
            present = reports[key]['present']
            reports[key]['attendance_rate'] = round((present / total * 100), 1) if total > 0 else 0
            
            reports[key]['students'].append({
                'student_id': record.student_id,
                'status': record.status,
                'confidence': record.confidence,
                'recorded_by': record.recorded_by,
                'timestamp': record.timestamp.isoformat() if record.timestamp else None
            })
        
        return jsonify({
            'success': True,
            'reports': list(reports.values()),
            'count': len(reports)
        })
        
    except Exception as e:
        logger.error(f"API error getting reports: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@attendance_bp.route('/api/export', methods=['GET'])
@login_required
@role_required('program_cell', 'faculty')
def api_export_attendance():
    """API endpoint to export attendance data"""
    try:
        import pandas as pd
        from io import BytesIO
        
        # Get parameters
        batch = request.args.get('batch')
        course = request.args.get('course')
        paper_code = request.args.get('paper_code')
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        format = request.args.get('format', 'csv')  # csv or excel
        
        # Build query
        query = Attendance.query
        
        if batch:
            query = query.filter_by(batch=batch)
        if course:
            query = query.filter_by(course=course)
        if paper_code:
            query = query.filter_by(paper_code=paper_code)
        if start_date:
            query = query.filter(Attendance.attendance_date >= start_date)
        if end_date:
            query = query.filter(Attendance.attendance_date <= end_date)
        
        attendance = query.order_by(
            Attendance.attendance_date,
            Attendance.student_id
        ).all()
        
        # Convert to DataFrame
        data = []
        for record in attendance:
            data.append({
                'Student ID': record.student_id,
                'Name': record.student.name if record.student else '',
                'Batch': record.batch,
                'Course': record.course,
                'Paper Code': record.paper_code,
                'Paper Name': record.paper_name,
                'Date': record.attendance_date,
                'Status': record.status.upper(),
                'Confidence': f"{record.confidence * 100:.1f}%" if record.confidence else 'N/A',
                'Class Timing': f"{record.class_timing_from} - {record.class_timing_to}",
                'Recorded By': record.recorded_by,
                'Timestamp': record.timestamp
            })
        
        df = pd.DataFrame(data)
        
        if format == 'excel':
            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Attendance', index=False)
            output.seek(0)
            
            from flask import send_file
            return send_file(
                output,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                as_attachment=True,
                download_name=f'attendance_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.xlsx'
            )
        else:
            # CSV format
            output = BytesIO()
            df.to_csv(output, index=False)
            output.seek(0)
            
            from flask import send_file
            return send_file(
                output,
                mimetype='text/csv',
                as_attachment=True,
                download_name=f'attendance_export_{datetime.now().strftime("%Y%m%d_%H%M%S")}.csv'
            )
        
    except Exception as e:
        logger.error(f"API error exporting attendance: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error exporting data: {str(e)}'
        }), 500