from flask import Blueprint, request, jsonify, render_template, flash, redirect, url_for
from flask_login import login_required, current_user
from app import db
from app.models import LeaveApplication, LeaveType, StudentLeaveQuota, Student
from app.database import DatabaseService
from app.auth import role_required
import os
from datetime import datetime
from werkzeug.utils import secure_filename
import logging

leave_bp = Blueprint('leave', __name__, template_folder='../templates')
logger = logging.getLogger(__name__)

@leave_bp.route('/apply', methods=['GET', 'POST'])
@login_required
@role_required('student')
def apply_leave():
    """Apply for leave page"""
    if request.method == 'POST':
        try:
            student_id = current_user.student_id
            leave_type = request.form.get('leave_type', '').strip()
            from_date = request.form.get('from_date', '').strip()
            from_session = request.form.get('from_session', '').strip()
            to_date = request.form.get('to_date', '').strip()
            to_session = request.form.get('to_session', '').strip()
            reason = request.form.get('reason', '').strip()
            
            # Validate required fields
            if not all([leave_type, from_date, from_session, to_date, to_session]):
                flash('All required fields must be filled', 'error')
                return redirect(url_for('leave.apply_leave'))
            
            # Handle medical certificate upload
            medical_certificate_path = None
            if 'medical_certificate' in request.files:
                file = request.files['medical_certificate']
                if file and file.filename:
                    # Check if medical certificate is required for this leave type
                    leave_type_record = LeaveType.query.filter_by(code=leave_type).first()
                    if leave_type_record and leave_type_record.requires_medical_certificate:
                        # Create upload directory
                        upload_dir = os.path.join(
                            'app', 'uploads', 'medical_certificates'
                        )
                        os.makedirs(upload_dir, exist_ok=True)
                        
                        # Generate secure filename
                        filename = secure_filename(
                            f"medical_{student_id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                            f"{os.path.splitext(file.filename)[1]}"
                        )
                        file_path = os.path.join(upload_dir, filename)
                        
                        # Save file
                        file.save(file_path)
                        medical_certificate_path = file_path
            
            # Apply for leave
            leave = DatabaseService.apply_leave(
                student_id=student_id,
                leave_type=leave_type,
                from_date=from_date,
                from_session=from_session,
                to_date=to_date,
                to_session=to_session,
                reason=reason,
                medical_certificate_path=medical_certificate_path
            )
            
            if leave:
                flash('Leave application submitted successfully', 'success')
                return redirect(url_for('student.dashboard'))
            else:
                flash('Error submitting leave application', 'error')
                
        except Exception as e:
            logger.error(f"Error applying for leave: {str(e)}")
            flash(f'Error: {str(e)}', 'error')
    
    # GET request - show form
    leave_types = LeaveType.query.filter_by(is_active=True).all()
    
    # Get student leave quotas
    student_id = current_user.student_id
    quotas = DatabaseService.get_student_leave_quotas(student_id)
    
    return render_template('leave/apply.html',
                         leave_types=leave_types,
                         quotas=quotas)

@leave_bp.route('/api/apply', methods=['POST'])
@login_required
@role_required('student')
def api_apply_leave():
    """API endpoint to apply for leave"""
    try:
        student_id = current_user.student_id
        data = request.get_json()
        
        leave_type = data.get('leave_type', '').strip()
        from_date = data.get('from_date', '').strip()
        from_session = data.get('from_session', '').strip()
        to_date = data.get('to_date', '').strip()
        to_session = data.get('to_session', '').strip()
        reason = data.get('reason', '').strip()
        
        # Validate
        if not all([leave_type, from_date, from_session, to_date, to_session]):
            return jsonify({
                'success': False,
                'message': 'All required fields must be filled'
            }), 400
        
        # Apply for leave
        leave = DatabaseService.apply_leave(
            student_id=student_id,
            leave_type=leave_type,
            from_date=from_date,
            from_session=from_session,
            to_date=to_date,
            to_session=to_session,
            reason=reason
        )
        
        if leave:
            return jsonify({
                'success': True,
                'message': 'Leave application submitted successfully',
                'leave_id': leave.id
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Error submitting leave application'
            }), 500
        
    except Exception as e:
        logger.error(f"API error applying for leave: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@leave_bp.route('/applications')
@login_required
def view_applications():
    """View leave applications"""
    if current_user.role == 'student':
        student_id = current_user.student_id
        applications = LeaveApplication.query.filter_by(
            student_id=student_id
        ).order_by(LeaveApplication.applied_at.desc()).all()
    else:
        # For faculty/program_cell - view all pending applications
        applications = LeaveApplication.query.filter_by(
            status='pending'
        ).order_by(LeaveApplication.applied_at.desc()).all()
    
    return render_template('leave/applications.html',
                         applications=applications)

@leave_bp.route('/api/applications', methods=['GET'])
@login_required
def api_get_applications():
    """API endpoint to get leave applications"""
    try:
        if current_user.role == 'student':
            student_id = current_user.student_id
            applications = LeaveApplication.query.filter_by(
                student_id=student_id
            ).order_by(LeaveApplication.applied_at.desc()).all()
        else:
            # Get all applications for admin/faculty
            status = request.args.get('status')
            query = LeaveApplication.query
            
            if status:
                query = query.filter_by(status=status)
            
            applications = query.order_by(LeaveApplication.applied_at.desc()).all()
        
        applications_data = []
        for app in applications:
            student = Student.query.filter_by(student_id=app.student_id).first()
            applications_data.append({
                'id': app.id,
                'student_id': app.student_id,
                'student_name': student.name if student else 'Unknown',
                'leave_type': app.leave_type.name if app.leave_type else '',
                'from_date': app.from_date.isoformat(),
                'from_session': app.from_session,
                'to_date': app.to_date.isoformat(),
                'to_session': app.to_session,
                'reason': app.reason,
                'status': app.status,
                'applied_at': app.applied_at.isoformat() if app.applied_at else None,
                'reviewed_at': app.reviewed_at.isoformat() if app.reviewed_at else None,
                'review_notes': app.review_notes
            })
        
        return jsonify({
            'success': True,
            'applications': applications_data,
            'count': len(applications_data)
        })
        
    except Exception as e:
        logger.error(f"API error getting applications: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@leave_bp.route('/api/applications/<int:application_id>/review', methods=['POST'])
@login_required
@role_required('program_cell', 'faculty')
def api_review_application(application_id):
    """API endpoint to review leave application"""
    try:
        data = request.get_json()
        status = data.get('status', '').strip()  # approved or rejected
        review_notes = data.get('review_notes', '').strip()
        
        if status not in ['approved', 'rejected']:
            return jsonify({
                'success': False,
                'message': 'Invalid status. Must be "approved" or "rejected"'
            }), 400
        
        application = LeaveApplication.query.get(application_id)
        if not application:
            return jsonify({
                'success': False,
                'message': 'Application not found'
            }), 404
        
        # Update application
        application.status = status
        application.review_notes = review_notes
        application.reviewed_by = current_user.name
        application.reviewed_at = datetime.utcnow()
        
        # If approved, update leave quotas
        if status == 'approved':
            # Calculate leave days
            from_date = application.from_date
            to_date = application.to_date
            leave_days = (to_date - from_date).days + 1
            
            # Adjust for sessions
            if application.from_session == 'afternoon':
                leave_days -= 0.5
            if application.to_session == 'morning':
                leave_days -= 0.5
            
            # Update quota
            quota = StudentLeaveQuota.query.filter_by(
                student_id=application.student_id,
                leave_type_id=application.leave_type_id
            ).first()
            
            if quota:
                quota.used_days += leave_days
                quota.remaining_days = quota.total_days - quota.used_days
        
        db.session.commit()
        
        return jsonify({
            'success': True,
            'message': f'Application {status} successfully'
        })
        
    except Exception as e:
        db.session.rollback()
        logger.error(f"API error reviewing application: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500