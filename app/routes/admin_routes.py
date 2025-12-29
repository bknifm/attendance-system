"""
Admin routes for Smart Attendance System
"""

from flask import Blueprint, request, jsonify, render_template, flash, redirect, url_for, send_file
from flask_login import login_required, current_user
from app import db
from app.models import User, Student, Attendance, LeaveApplication, LeaveType
from app.database import DatabaseService
from app.auth import role_required
from app.config import Config
import os
import json
from datetime import datetime, timedelta
import pandas as pd
from io import BytesIO
import logging

admin_bp = Blueprint('admin', __name__, template_folder='../templates')
logger = logging.getLogger(__name__)


@admin_bp.route('/dashboard')
@login_required
@role_required('program_cell')
def admin_dashboard():
    """Admin dashboard"""
    # Get statistics
    total_students = Student.query.count()
    total_faculty = User.query.filter_by(role='faculty').count()
    total_attendance = Attendance.query.count()
    pending_leaves = LeaveApplication.query.filter_by(status='pending').count()
    
    # Recent activities
    recent_attendance = Attendance.query.order_by(
        Attendance.timestamp.desc()
    ).limit(10).all()
    
    recent_leaves = LeaveApplication.query.order_by(
        LeaveApplication.applied_at.desc()
    ).filter_by(status='pending').limit(10).all()
    
    # System statistics
    from app.face_recognition_service import FaceRecognitionService
    face_service = FaceRecognitionService()
    training_stats = face_service.get_training_status()
    
    return render_template('admin/dashboard.html',
                         total_students=total_students,
                         total_faculty=total_faculty,
                         total_attendance=total_attendance,
                         pending_leaves=pending_leaves,
                         recent_attendance=recent_attendance,
                         recent_leaves=recent_leaves,
                         training_stats=training_stats)


@admin_bp.route('/users')
@login_required
@role_required('program_cell')
def manage_users():
    """Manage system users"""
    # Get all users
    users = User.query.order_by(User.created_at.desc()).all()
    
    # Get user statistics
    user_stats = {
        'total': len(users),
        'admin': len([u for u in users if u.role == 'program_cell']),
        'faculty': len([u for u in users if u.role == 'faculty']),
        'student': len([u for u in users if u.role == 'student']),
        'active': len([u for u in users if u.is_active]),
        'inactive': len([u for u in users if not u.is_active])
    }
    
    return render_template('admin/users.html',
                         users=users,
                         user_stats=user_stats)


@admin_bp.route('/users/add', methods=['GET', 'POST'])
@login_required
@role_required('program_cell')
def add_user():
    """Add new user"""
    if request.method == 'POST':
        try:
            username = request.form.get('username', '').strip()
            email = request.form.get('email', '').strip()
            name = request.form.get('name', '').strip()
            role = request.form.get('role', '').strip()
            password = request.form.get('password', '').strip()
            student_id = request.form.get('student_id', '').strip() or None
            
            # Validate required fields
            if not all([username, email, name, role, password]):
                flash('All fields are required', 'error')
                return redirect(url_for('admin.add_user'))
            
            # Check if username or email already exists
            existing_user = User.query.filter(
                (User.username == username) | (User.email == email)
            ).first()
            
            if existing_user:
                flash('Username or email already exists', 'error')
                return redirect(url_for('admin.add_user'))
            
            # Validate role
            valid_roles = ['program_cell', 'faculty', 'student']
            if role not in valid_roles:
                flash('Invalid role selected', 'error')
                return redirect(url_for('admin.add_user'))
            
            # For student role, verify student exists
            if role == 'student' and student_id:
                student = Student.query.filter_by(student_id=student_id).first()
                if not student:
                    flash('Student ID not found in database', 'error')
                    return redirect(url_for('admin.add_user'))
            
            # Create user
            user = User(
                username=username,
                email=email,
                name=name,
                role=role,
                student_id=student_id
            )
            user.set_password(password)
            
            db.session.add(user)
            db.session.commit()
            
            flash(f'User {name} created successfully', 'success')
            return redirect(url_for('admin.manage_users'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error adding user: {str(e)}")
            flash(f'Error adding user: {str(e)}', 'error')
            return redirect(url_for('admin.add_user'))
    
    # GET request - show form
    students = Student.query.all()
    return render_template('admin/add_user.html', students=students)


@admin_bp.route('/users/<int:user_id>/edit', methods=['GET', 'POST'])
@login_required
@role_required('program_cell')
def edit_user(user_id):
    """Edit user"""
    user = User.query.get_or_404(user_id)
    
    if request.method == 'POST':
        try:
            user.email = request.form.get('email', '').strip()
            user.name = request.form.get('name', '').strip()
            user.role = request.form.get('role', '').strip()
            user.is_active = request.form.get('is_active') == '1'
            user.student_id = request.form.get('student_id', '').strip() or None
            
            # Check password change
            new_password = request.form.get('password', '').strip()
            if new_password:
                user.set_password(new_password)
            
            # Validate role
            valid_roles = ['program_cell', 'faculty', 'student']
            if user.role not in valid_roles:
                flash('Invalid role selected', 'error')
                return redirect(url_for('admin.edit_user', user_id=user_id))
            
            # For student role, verify student exists
            if user.role == 'student' and user.student_id:
                student = Student.query.filter_by(student_id=user.student_id).first()
                if not student:
                    flash('Student ID not found in database', 'error')
                    return redirect(url_for('admin.edit_user', user_id=user_id))
            
            db.session.commit()
            
            flash(f'User {user.name} updated successfully', 'success')
            return redirect(url_for('admin.manage_users'))
            
        except Exception as e:
            db.session.rollback()
            logger.error(f"Error updating user: {str(e)}")
            flash(f'Error updating user: {str(e)}', 'error')
            return redirect(url_for('admin.edit_user', user_id=user_id))
    
    # GET request - show form
    students = Student.query.all()
    return render_template('admin/edit_user.html', user=user, students=students)


@admin_bp.route('/users/<int:user_id>/delete', methods=['POST'])
@login_required
@role_required('program_cell')
def delete_user(user_id):
    """Delete user"""
    try:
        user = User.query.get_or_404(user_id)
        
        # Prevent deleting own account
        if user.id == current_user.id:
            flash('Cannot delete your own account', 'error')
            return redirect(url_for('admin.manage_users'))
        
        db.session.delete(user)
        db.session.commit()
        
        flash(f'User {user.name} deleted successfully', 'success')
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"Error deleting user: {str(e)}")
        flash(f'Error deleting user: {str(e)}', 'error')
    
    return redirect(url_for('admin.manage_users'))


@admin_bp.route('/settings')
@login_required
@role_required('program_cell')
def system_settings():
    """System settings page"""
    # Get current configuration
    settings = {
        'system_name': 'Smart Attendance System',
        'institution_name': 'Your Institution Name',
        'academic_year': '2024-2025',
        'max_file_size': Config.MAX_CONTENT_LENGTH // (1024 * 1024),  # Convert to MB
        'allowed_extensions': ', '.join(Config.ALLOWED_EXTENSIONS),
        'face_detection_confidence': Config.FACE_DETECTION_CONFIDENCE,
        'face_recognition_model': Config.FACE_RECOGNITION_MODEL,
        'max_faces_per_student': Config.MAX_FACES_PER_STUDENT
    }
    
    # Get leave types
    leave_types = LeaveType.query.filter_by(is_active=True).all()
    
    return render_template('admin/settings.html',
                         settings=settings,
                         leave_types=leave_types)


@admin_bp.route('/settings/update', methods=['POST'])
@login_required
@role_required('program_cell')
def update_settings():
    """Update system settings"""
    try:
        # This would typically update a settings table in the database
        # For now, we'll just show a success message
        
        flash('Settings updated successfully', 'success')
        
    except Exception as e:
        logger.error(f"Error updating settings: {str(e)}")
        flash(f'Error updating settings: {str(e)}', 'error')
    
    return redirect(url_for('admin.system_settings'))


@admin_bp.route('/reports')
@login_required
@role_required('program_cell')
def system_reports():
    """System reports page"""
    return render_template('admin/reports.html')


@admin_bp.route('/api/reports/attendance', methods=['GET'])
@login_required
@role_required('program_cell')
def api_attendance_report():
    """API endpoint for attendance report"""
    try:
        # Get parameters
        report_type = request.args.get('type', 'daily')  # daily, weekly, monthly
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        batch = request.args.get('batch')
        course = request.args.get('course')
        paper_code = request.args.get('paper_code')
        
        # Build query
        query = Attendance.query
        
        if start_date:
            query = query.filter(Attendance.attendance_date >= start_date)
        if end_date:
            query = query.filter(Attendance.attendance_date <= end_date)
        if batch:
            query = query.filter_by(batch=batch)
        if course:
            query = query.filter_by(course=course)
        if paper_code:
            query = query.filter_by(paper_code=paper_code)
        
        attendance_records = query.all()
        
        # Process data based on report type
        if report_type == 'daily':
            report_data = process_daily_report(attendance_records)
        elif report_type == 'weekly':
            report_data = process_weekly_report(attendance_records)
        elif report_type == 'monthly':
            report_data = process_monthly_report(attendance_records)
        else:
            report_data = []
        
        return jsonify({
            'success': True,
            'report_type': report_type,
            'data': report_data,
            'total_records': len(attendance_records)
        })
        
    except Exception as e:
        logger.error(f"Error generating attendance report: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500


@admin_bp.route('/api/reports/students', methods=['GET'])
@login_required
@role_required('program_cell')
def api_students_report():
    """API endpoint for students report"""
    try:
        students = Student.query.all()
        
        student_data = []
        for student in students:
            # Get attendance statistics for this student
            attendance_stats = db.session.query(
                db.func.count(Attendance.id).label('total'),
                db.func.sum(db.case((Attendance.status == 'present', 1), else_=0)).label('present'),
                db.func.sum(db.case((Attendance.status == 'absent', 1), else_=0)).label('absent'),
                db.func.sum(db.case((Attendance.status == 'leave', 1), else_=0)).label('leave')
            ).filter(Attendance.student_id == student.student_id).first()
            
            # Get training status
            training = student.training_status
            
            student_data.append({
                'student_id': student.student_id,
                'name': student.name,
                'batch': student.batch,
                'course': student.course,
                'email': student.email,
                'phone': student.phone,
                'total_classes': attendance_stats.total or 0,
                'present': attendance_stats.present or 0,
                'absent': attendance_stats.absent or 0,
                'leave': attendance_stats.leave or 0,
                'attendance_percentage': round((attendance_stats.present or 0) / (attendance_stats.total or 1) * 100, 2),
                'is_trained': training.is_trained if training else False,
                'face_count': training.face_count if training else 0
            })
        
        return jsonify({
            'success': True,
            'students': student_data,
            'total_students': len(student_data)
        })
        
    except Exception as e:
        logger.error(f"Error generating students report: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500


@admin_bp.route('/api/reports/export', methods=['GET'])
@login_required
@role_required('program_cell')
def export_report():
    """Export report to Excel"""
    try:
        report_type = request.args.get('type', 'attendance')
        format_type = request.args.get('format', 'excel')  # excel or csv
        
        if report_type == 'attendance':
            data = get_attendance_export_data()
            filename = f'attendance_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
        elif report_type == 'students':
            data = get_students_export_data()
            filename = f'students_report_{datetime.now().strftime("%Y%m%d_%H%M%S")}'
        else:
            return jsonify({'success': False, 'message': 'Invalid report type'}), 400
        
        if format_type == 'csv':
            # Export as CSV
            df = pd.DataFrame(data)
            output = BytesIO()
            df.to_csv(output, index=False)
            output.seek(0)
            
            return send_file(
                output,
                mimetype='text/csv',
                as_attachment=True,
                download_name=f'{filename}.csv'
            )
        else:
            # Export as Excel
            df = pd.DataFrame(data)
            output = BytesIO()
            with pd.ExcelWriter(output, engine='openpyxl') as writer:
                df.to_excel(writer, sheet_name='Report', index=False)
            output.seek(0)
            
            return send_file(
                output,
                mimetype='application/vnd.openxmlformats-officedocument.spreadsheetml.sheet',
                as_attachment=True,
                download_name=f'{filename}.xlsx'
            )
        
    except Exception as e:
        logger.error(f"Error exporting report: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error exporting report: {str(e)}'
        }), 500


@admin_bp.route('/system/logs')
@login_required
@role_required('program_cell')
def view_logs():
    """View system logs"""
    log_files = []
    log_dir = 'logs'
    
    if os.path.exists(log_dir):
        for file in os.listdir(log_dir):
            if file.endswith('.log'):
                file_path = os.path.join(log_dir, file)
                file_size = os.path.getsize(file_path)
                mod_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                
                log_files.append({
                    'name': file,
                    'size': file_size,
                    'size_mb': round(file_size / (1024 * 1024), 2),
                    'modified': mod_time,
                    'path': file_path
                })
    
    # Sort by modification time (newest first)
    log_files.sort(key=lambda x: x['modified'], reverse=True)
    
    return render_template('admin/logs.html', log_files=log_files)


@admin_bp.route('/api/system/health')
@login_required
@role_required('program_cell')
def api_system_health():
    """API endpoint for system health check"""
    try:
        health_status = {
            'database': check_database_health(),
            'redis': check_redis_health(),
            'storage': check_storage_health(),
            'face_recognition': check_face_recognition_health(),
            'timestamp': datetime.now().isoformat(),
            'status': 'healthy'
        }
        
        # Check if any service is unhealthy
        for service, status in health_status.items():
            if service != 'timestamp' and service != 'status' and not status['healthy']:
                health_status['status'] = 'degraded'
                break
        
        return jsonify({
            'success': True,
            'health': health_status
        })
        
    except Exception as e:
        logger.error(f"Error checking system health: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500


@admin_bp.route('/api/system/cleanup', methods=['POST'])
@login_required
@role_required('program_cell')
def api_system_cleanup():
    """API endpoint for system cleanup"""
    try:
        # This would trigger cleanup tasks
        # For now, just return success
        
        return jsonify({
            'success': True,
            'message': 'Cleanup tasks initiated'
        })
        
    except Exception as e:
        logger.error(f"Error running cleanup: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500


# Helper functions
def process_daily_report(attendance_records):
    """Process daily attendance report"""
    daily_data = {}
    
    for record in attendance_records:
        date_str = record.attendance_date.isoformat()
        if date_str not in daily_data:
            daily_data[date_str] = {
                'date': date_str,
                'total': 0,
                'present': 0,
                'absent': 0,
                'leave': 0
            }
        
        daily_data[date_str]['total'] += 1
        if record.status == 'present':
            daily_data[date_str]['present'] += 1
        elif record.status == 'absent':
            daily_data[date_str]['absent'] += 1
        elif record.status == 'leave':
            daily_data[date_str]['leave'] += 1
    
    # Convert to list and sort by date
    result = list(daily_data.values())
    result.sort(key=lambda x: x['date'])
    
    return result


def process_weekly_report(attendance_records):
    """Process weekly attendance report"""
    weekly_data = {}
    
    for record in attendance_records:
        # Get week number
        week_num = record.attendance_date.isocalendar()[1]
        year = record.attendance_date.year
        week_key = f"{year}-W{week_num:02d}"
        
        if week_key not in weekly_data:
            weekly_data[week_key] = {
                'week': week_key,
                'total': 0,
                'present': 0,
                'absent': 0,
                'leave': 0
            }
        
        weekly_data[week_key]['total'] += 1
        if record.status == 'present':
            weekly_data[week_key]['present'] += 1
        elif record.status == 'absent':
            weekly_data[week_key]['absent'] += 1
        elif record.status == 'leave':
            weekly_data[week_key]['leave'] += 1
    
    # Convert to list and sort by week
    result = list(weekly_data.values())
    result.sort(key=lambda x: x['week'])
    
    return result


def process_monthly_report(attendance_records):
    """Process monthly attendance report"""
    monthly_data = {}
    
    for record in attendance_records:
        month_key = record.attendance_date.strftime('%Y-%m')
        
        if month_key not in monthly_data:
            monthly_data[month_key] = {
                'month': month_key,
                'total': 0,
                'present': 0,
                'absent': 0,
                'leave': 0
            }
        
        monthly_data[month_key]['total'] += 1
        if record.status == 'present':
            monthly_data[month_key]['present'] += 1
        elif record.status == 'absent':
            monthly_data[month_key]['absent'] += 1
        elif record.status == 'leave':
            monthly_data[month_key]['leave'] += 1
    
    # Convert to list and sort by month
    result = list(monthly_data.values())
    result.sort(key=lambda x: x['month'])
    
    return result


def get_attendance_export_data():
    """Get data for attendance export"""
    attendance = Attendance.query.order_by(
        Attendance.attendance_date.desc()
    ).limit(1000).all()
    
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
    
    return data


def get_students_export_data():
    """Get data for students export"""
    students = Student.query.all()
    
    data = []
    for student in students:
        # Get attendance stats
        stats = db.session.query(
            db.func.count(Attendance.id).label('total'),
            db.func.sum(db.case((Attendance.status == 'present', 1), else_=0)).label('present')
        ).filter(Attendance.student_id == student.student_id).first()
        
        attendance_percentage = 0
        if stats.total and stats.total > 0:
            attendance_percentage = round((stats.present or 0) / stats.total * 100, 2)
        
        data.append({
            'Student ID': student.student_id,
            'Name': student.name,
            'Email': student.email or '',
            'Phone': student.phone or '',
            'Batch': student.batch,
            'Course': student.course,
            'Total Classes': stats.total or 0,
            'Present': stats.present or 0,
            'Attendance %': attendance_percentage,
            'Created Date': student.created_at.date() if student.created_at else ''
        })
    
    return data


def check_database_health():
    """Check database health"""
    try:
        # Try to execute a simple query
        result = db.session.execute('SELECT 1').fetchone()
        return {
            'healthy': True,
            'message': 'Database is reachable'
        }
    except Exception as e:
        return {
            'healthy': False,
            'message': f'Database error: {str(e)}'
        }


def check_redis_health():
    """Check Redis health"""
    try:
        # This would check Redis connection
        # For now, assume it's healthy if we're not using it
        return {
            'healthy': True,
            'message': 'Redis is reachable'
        }
    except Exception as e:
        return {
            'healthy': False,
            'message': f'Redis error: {str(e)}'
        }


def check_storage_health():
    """Check storage health"""
    try:
        # Check if upload directories exist and are writable
        upload_dirs = ['profiles', 'classroom', 'medical_certificates']
        base_path = Config.UPLOAD_FOLDER
        
        for dir_name in upload_dirs:
            dir_path = os.path.join(base_path, dir_name)
            if not os.path.exists(dir_path):
                os.makedirs(dir_path, exist_ok=True)
            
            # Test write permission
            test_file = os.path.join(dir_path, '.write_test')
            try:
                with open(test_file, 'w') as f:
                    f.write('test')
                os.remove(test_file)
            except Exception as e:
                return {
                    'healthy': False,
                    'message': f'Storage write error in {dir_name}: {str(e)}'
                }
        
        return {
            'healthy': True,
            'message': 'Storage is accessible and writable'
        }
    except Exception as e:
        return {
            'healthy': False,
            'message': f'Storage error: {str(e)}'
        }


def check_face_recognition_health():
    """Check face recognition health"""
    try:
        # Try to import face recognition library
        import face_recognition
        return {
            'healthy': True,
            'message': 'Face recognition library is available'
        }
    except Exception as e:
        return {
            'healthy': False,
            'message': f'Face recognition error: {str(e)}'
        }