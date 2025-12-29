from celery_app import celery
from app import db
from app.models import Student, StudentTraining, Attendance
from app.face_recognition_service import FaceRecognitionService
from app.database import DatabaseService
import logging
from datetime import datetime, timedelta
import os

logger = logging.getLogger(__name__)

@celery.task(name='tasks.train_student_faces')
def train_student_faces(student_id, image_paths):
    """Background task to train student faces"""
    try:
        face_service = FaceRecognitionService()
        results = face_service.train_student_multiple_angles(student_id, image_paths)
        
        success_count = sum(1 for r in results.values() if r['success'])
        
        logger.info(f"Background training completed for {student_id}: "
                   f"{success_count} faces trained")
        
        return {
            'student_id': student_id,
            'success': True,
            'trained_faces': success_count,
            'results': results
        }
        
    except Exception as e:
        logger.error(f"Background training failed for {student_id}: {str(e)}")
        return {
            'student_id': student_id,
            'success': False,
            'error': str(e)
        }

@celery.task(name='tasks.process_batch_attendance')
def process_batch_attendance(attendance_data):
    """Background task to process batch attendance"""
    try:
        # This would process multiple attendance records in background
        # Implementation depends on specific requirements
        logger.info(f"Processing batch attendance: {len(attendance_data)} records")
        
        return {
            'success': True,
            'processed': len(attendance_data)
        }
        
    except Exception as e:
        logger.error(f"Batch attendance processing failed: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }

@celery.task(name='tasks.generate_reports')
def generate_reports(report_type, parameters):
    """Background task to generate reports"""
    try:
        from app.reports import generate_attendance_report
        
        report_data = generate_attendance_report(report_type, parameters)
        
        logger.info(f"Generated {report_type} report")
        
        return {
            'success': True,
            'report_type': report_type,
            'data': report_data
        }
        
    except Exception as e:
        logger.error(f"Report generation failed: {str(e)}")
        return {
            'success': False,
            'error': str(e)
        }

@celery.task(name='tasks.cleanup_old_files')
def cleanup_old_files(days_old=30):
    """Clean up old uploaded files"""
    try:
        from app.config import Config
        import os
        from datetime import datetime
        
        upload_dir = Config.UPLOAD_FOLDER
        cutoff_date = datetime.now() - timedelta(days=days_old)
        
        deleted_files = 0
        
        for root, dirs, files in os.walk(upload_dir):
            for file in files:
                file_path = os.path.join(root, file)
                file_time = datetime.fromtimestamp(os.path.getmtime(file_path))
                
                if file_time < cutoff_date:
                    os.remove(file_path)
                    deleted_files += 1
        
        logger.info(f"Cleaned up {deleted_files} old files")
        
        return {
            'success': True,
            'deleted_files': deleted_files
        }
        
    except Exception as e:
        logger.error(f"File cleanup failed: {str(e)}")
        return {
            'success': False,
            'error': str(e)}