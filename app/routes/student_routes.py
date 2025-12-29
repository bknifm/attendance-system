from flask import Blueprint, request, jsonify, render_template, flash, redirect, url_for, send_file
from flask_login import login_required, current_user
from app import db
from app.models import Student, StudentPaper, StudentTraining, Attendance, LeaveApplication
from app.database import DatabaseService
from app.auth import role_required
from app.config import Config
import os
import json
from datetime import datetime, date
from werkzeug.utils import secure_filename
import logging

student_bp = Blueprint('student', __name__, template_folder='../templates')
logger = logging.getLogger(__name__)

def allowed_file(filename):
    return '.' in filename and \
           filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS

@student_bp.route('/dashboard')
@login_required
def dashboard():
    """Student dashboard"""
    if current_user.role == 'student':
        # Get student attendance summary
        student = Student.query.filter_by(student_id=current_user.student_id).first()
        if not student:
            return redirect(url_for('auth.logout'))
        
        # Get recent attendance
        recent_attendance = Attendance.query.filter_by(
            student_id=student.student_id
        ).order_by(Attendance.attendance_date.desc()).limit(10).all()
        
        # Get leave applications
        leave_applications = LeaveApplication.query.filter_by(
            student_id=student.student_id
        ).order_by(LeaveApplication.applied_at.desc()).limit(5).all()
        
        # Get papers
        papers = StudentPaper.query.filter_by(student_id=student.student_id).all()
        
        return render_template('students/dashboard.html',
                             student=student,
                             recent_attendance=recent_attendance,
                             leave_applications=leave_applications,
                             papers=papers)
    
    elif current_user.role == 'program_cell':
        return redirect(url_for('student.manage_students'))
    
    elif current_user.role == 'faculty':
        return redirect(url_for('attendance.take_attendance'))
    
    else:
        return redirect(url_for('auth.logout'))

@student_bp.route('/manage')
@login_required
@role_required('program_cell')
def manage_students():
    """Manage students page"""
    students = DatabaseService.get_all_students()
    next_student_id = DatabaseService.get_next_student_id()
    
    return render_template('students/list.html',
                         students=students,
                         next_student_id=next_student_id,
                         papers=Config.PAPERS)

@student_bp.route('/add', methods=['GET', 'POST'])
@login_required
@role_required('program_cell')
def add_student():
    """Add new student"""
    if request.method == 'POST':
        try:
            # Get form data
            student_id = request.form.get('student_id', '').strip()
            name = request.form.get('student_name', '').strip()
            email = request.form.get('email', '').strip()
            phone = request.form.get('phone', '').strip()
            batch = request.form.get('batch', '').strip()
            course = request.form.get('course', '').strip()
            paper_selection_mode = request.form.get('paper_selection_mode', '').strip()
            
            # Validate required fields
            if not all([student_id, name, batch, course, paper_selection_mode]):
                flash('Please fill all required fields', 'error')
                return redirect(url_for('student.add_student'))
            
            # Check if student already exists
            existing = DatabaseService.get_student(student_id)
            if existing:
                flash(f'Student ID {student_id} already exists', 'error')
                return redirect(url_for('student.add_student'))
            
            # Handle paper selection
            papers_to_add = []
            if paper_selection_mode == 'single':
                paper_code = request.form.get('paper_code', '').strip()
                paper_name = request.form.get('paper_name', '').strip()
                if paper_code and paper_name:
                    papers_to_add.append({'code': paper_code, 'name': paper_name})
            elif paper_selection_mode == 'multiple':
                selected_papers = request.form.getlist('selected_papers[]')
                for paper_code in selected_papers:
                    if paper_code in Config.PAPERS:
                        papers_to_add.append({
                            'code': paper_code,
                            'name': Config.PAPERS[paper_code]
                        })
            elif paper_selection_mode == 'all':
                for paper_code, paper_name in Config.PAPERS.items():
                    papers_to_add.append({'code': paper_code, 'name': paper_name})
            
            if not papers_to_add:
                flash('Please select at least one paper', 'error')
                return redirect(url_for('student.add_student'))
            
            # Handle file uploads
            image_paths = {}
            image_types = ['front', 'left', 'right', 'top', 'bottom']
            
            for image_type in image_types:
                field_name = f'profile_image_{image_type}'
                if field_name in request.files:
                    file = request.files[field_name]
                    if file and file.filename and allowed_file(file.filename):
                        # Create upload directory
                        upload_dir = os.path.join(
                            Config.UPLOAD_FOLDER,
                            'profiles',
                            student_id
                        )
                        os.makedirs(upload_dir, exist_ok=True)
                        
                        # Generate secure filename
                        filename = secure_filename(
                            f"profile_{image_type}_{datetime.now().strftime('%Y%m%d_%H%M%S')}_{student_id}.jpg"
                        )
                        file_path = os.path.join(upload_dir, filename)
                        
                        # Save file
                        file.save(file_path)
                        image_paths[f'profile_image_{image_type}'] = file_path
            
            # Check if front image is uploaded (required)
            if 'profile_image_front' not in image_paths:
                flash('Front profile image is required', 'error')
                return redirect(url_for('student.add_student'))
            
            # Create student
            student, user = DatabaseService.create_student(
                student_id=student_id,
                name=name,
                email=email,
                phone=phone,
                batch=batch,
                course=course,
                image_paths=image_paths
            )
            
            # Enroll in papers
            for paper in papers_to_add:
                DatabaseService.enroll_student_in_paper(
                    student_id=student_id,
                    paper_code=paper['code'],
                    paper_name=paper['name']
                )
            
            # Initialize leave quotas
            academic_year = datetime.now().year
            DatabaseService.initialize_leave_quotas(student_id, str(academic_year))
            
            flash(f'Student {name} added successfully. Username: {user.username}, Password: Ajnifm@123', 'success')
            return redirect(url_for('student.manage_students'))
            
        except Exception as e:
            logger.error(f"Error adding student: {str(e)}")
            flash(f'Error adding student: {str(e)}', 'error')
            return redirect(url_for('student.add_student'))
    
    # GET request - show form
    next_student_id = DatabaseService.get_next_student_id()
    return render_template('students/add.html',
                         next_student_id=next_student_id,
                         papers=Config.PAPERS)

@student_bp.route('/api/add', methods=['POST'])
@login_required
@role_required('program_cell')
def api_add_student():
    """API endpoint to add student"""
    try:
        data = request.get_json()
        
        student_id = data.get('student_id', '').strip()
        name = data.get('name', '').strip()
        email = data.get('email', '').strip()
        phone = data.get('phone', '').strip()
        batch = data.get('batch', '').strip()
        course = data.get('course', '').strip()
        papers = data.get('papers', [])
        
        # Validate
        if not all([student_id, name, batch, course]):
            return jsonify({
                'success': False,
                'message': 'Missing required fields'
            }), 400
        
        # Create student
        student, user = DatabaseService.create_student(
            student_id=student_id,
            name=name,
            email=email,
            phone=phone,
            batch=batch,
            course=course
        )
        
        # Enroll in papers
        for paper in papers:
            DatabaseService.enroll_student_in_paper(
                student_id=student_id,
                paper_code=paper.get('code'),
                paper_name=paper.get('name')
            )
        
        return jsonify({
            'success': True,
            'message': 'Student added successfully',
            'student_id': student_id,
            'username': user.username
        })
        
    except Exception as e:
        logger.error(f"API error adding student: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@student_bp.route('/<student_id>')
@login_required
def view_student(student_id):
    """View student details"""
    student = DatabaseService.get_student(student_id)
    if not student:
        flash('Student not found', 'error')
        return redirect(url_for('student.manage_students'))
    
    # Check permissions
    if current_user.role == 'student' and current_user.student_id != student_id:
        flash('Access denied', 'error')
        return redirect(url_for('student.dashboard'))
    
    # Get student data
    papers = DatabaseService.get_student_papers(student_id)
    training = student.training_status
    attendance = Attendance.query.filter_by(student_id=student_id)\
        .order_by(Attendance.attendance_date.desc()).limit(20).all()
    leave_quotas = DatabaseService.get_student_leave_quotas(student_id)
    
    return render_template('students/view.html',
                         student=student,
                         papers=papers,
                         training=training,
                         attendance=attendance,
                         leave_quotas=leave_quotas)

@student_bp.route('/api/<student_id>', methods=['GET'])
@login_required
def api_get_student(student_id):
    """API endpoint to get student details"""
    try:
        student = DatabaseService.get_student(student_id)
        if not student:
            return jsonify({'success': False, 'message': 'Student not found'}), 404
        
        student_data = student.to_dict()
        
        # Add training status
        training = student.training_status
        if training:
            student_data['trained'] = training.is_trained
            student_data['face_count'] = training.face_count
            student_data['last_trained'] = training.last_trained.isoformat() if training.last_trained else None
        
        # Add papers
        papers = DatabaseService.get_student_papers(student_id)
        student_data['papers'] = [
            {'code': p.paper_code, 'name': p.paper_name}
            for p in papers
        ]
        
        return jsonify({
            'success': True,
            'student': student_data
        })
        
    except Exception as e:
        logger.error(f"API error getting student: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@student_bp.route('/api/<student_id>/papers', methods=['GET', 'POST', 'DELETE'])
@login_required
@role_required('program_cell')
def api_manage_papers(student_id):
    """API endpoint to manage student papers"""
    try:
        student = DatabaseService.get_student(student_id)
        if not student:
            return jsonify({'success': False, 'message': 'Student not found'}), 404
        
        if request.method == 'GET':
            # Get student papers
            papers = DatabaseService.get_student_papers(student_id)
            return jsonify({
                'success': True,
                'papers': [
                    {'code': p.paper_code, 'name': p.paper_name}
                    for p in papers
                ]
            })
        
        elif request.method == 'POST':
            # Add papers
            data = request.get_json()
            papers = data.get('papers', [])
            
            for paper in papers:
                DatabaseService.enroll_student_in_paper(
                    student_id=student_id,
                    paper_code=paper.get('code'),
                    paper_name=paper.get('name')
                )
            
            return jsonify({
                'success': True,
                'message': 'Papers updated successfully'
            })
        
        elif request.method == 'DELETE':
            # Remove paper
            paper_code = request.args.get('paper_code')
            if not paper_code:
                return jsonify({'success': False, 'message': 'Paper code required'}), 400
            
            success = DatabaseService.remove_student_from_paper(student_id, paper_code)
            if success:
                return jsonify({
                    'success': True,
                    'message': 'Paper removed successfully'
                })
            else:
                return jsonify({
                    'success': False,
                    'message': 'Paper not found'
                })
    
    except Exception as e:
        logger.error(f"API error managing papers: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@student_bp.route('/api/<student_id>/train', methods=['POST'])
@login_required
@role_required('program_cell')
def api_train_student(student_id):
    """API endpoint to train student face"""
    try:
        from app.face_recognition_service import FaceRecognitionService
        
        face_service = FaceRecognitionService()
        student = DatabaseService.get_student(student_id)
        
        if not student:
            return jsonify({'success': False, 'message': 'Student not found'}), 404
        
        # Check if student has profile images
        image_paths = {}
        image_types = ['front', 'left', 'right', 'top', 'bottom']
        
        for image_type in image_types:
            field_name = f'profile_image_{image_type}'
            image_path = getattr(student, field_name, None)
            if image_path and os.path.exists(image_path):
                image_paths[image_type] = image_path
        
        if not image_paths:
            return jsonify({
                'success': False,
                'message': 'No profile images found for training'
            }), 400
        
        # Train with available images
        results = face_service.train_student_multiple_angles(student_id, image_paths)
        
        success_count = sum(1 for r in results.values() if r['success'])
        
        return jsonify({
            'success': True,
            'message': f'Trained {success_count} face(s) successfully',
            'results': results,
            'trained': success_count > 0,
            'face_count': success_count
        })
        
    except Exception as e:
        logger.error(f"API error training student: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@student_bp.route('/api/<student_id>/attendance', methods=['GET'])
@login_required
def api_get_student_attendance(student_id):
    """API endpoint to get student attendance"""
    try:
        # Check permissions
        if current_user.role == 'student' and current_user.student_id != student_id:
            return jsonify({'success': False, 'message': 'Access denied'}), 403
        
        start_date = request.args.get('start_date')
        end_date = request.args.get('end_date')
        paper_code = request.args.get('paper_code')
        
        query = Attendance.query.filter_by(student_id=student_id)
        
        if start_date:
            query = query.filter(Attendance.attendance_date >= start_date)
        if end_date:
            query = query.filter(Attendance.attendance_date <= end_date)
        if paper_code:
            query = query.filter_by(paper_code=paper_code)
        
        attendance = query.order_by(Attendance.attendance_date.desc()).all()
        
        attendance_data = []
        for record in attendance:
            attendance_data.append({
                'id': record.id,
                'date': record.attendance_date.isoformat(),
                'paper_code': record.paper_code,
                'paper_name': record.paper_name,
                'status': record.status,
                'confidence': record.confidence,
                'class_timing': f"{record.class_timing_from} - {record.class_timing_to}",
                'recorded_by': record.recorded_by,
                'timestamp': record.timestamp.isoformat() if record.timestamp else None
            })
        
        return jsonify({
            'success': True,
            'attendance': attendance_data,
            'count': len(attendance_data)
        })
        
    except Exception as e:
        logger.error(f"API error getting attendance: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500

@student_bp.route('/api/<student_id>/delete', methods=['DELETE'])
@login_required
@role_required('program_cell')
def api_delete_student(student_id):
    """API endpoint to delete student"""
    try:
        success = DatabaseService.delete_student(student_id)
        
        if success:
            return jsonify({
                'success': True,
                'message': 'Student deleted successfully'
            })
        else:
            return jsonify({
                'success': False,
                'message': 'Student not found'
            })
        
    except Exception as e:
        logger.error(f"API error deleting student: {str(e)}")
        return jsonify({
            'success': False,
            'message': f'Error: {str(e)}'
        }), 500