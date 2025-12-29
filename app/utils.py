"""
Utility functions for the Smart Attendance System
"""

import os
import uuid
import hashlib
import json
import re
import string
import random
import tempfile
from datetime import datetime, timedelta
from werkzeug.utils import secure_filename
from werkzeug.security import generate_password_hash, check_password_hash
from PIL import Image
import numpy as np
import cv2
import logging
from typing import Dict, List, Tuple, Optional, Any, Union

logger = logging.getLogger(__name__)


class FileUtils:
    """Utility functions for file operations"""
    
    @staticmethod
    def allowed_file(filename: str, allowed_extensions: set) -> bool:
        """Check if file extension is allowed"""
        return '.' in filename and \
               filename.rsplit('.', 1)[1].lower() in allowed_extensions
    
    @staticmethod
    def generate_unique_filename(original_filename: str, prefix: str = '') -> str:
        """Generate a unique filename with timestamp and UUID"""
        ext = original_filename.rsplit('.', 1)[1].lower() if '.' in original_filename else ''
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        unique_id = str(uuid.uuid4())[:8]
        
        if prefix:
            prefix = f"{prefix}_"
        
        if ext:
            return f"{prefix}{timestamp}_{unique_id}.{ext}"
        else:
            return f"{prefix}{timestamp}_{unique_id}"
    
    @staticmethod
    def save_uploaded_file(file, upload_folder: str, student_id: str = None, 
                          file_type: str = 'profile') -> Tuple[bool, str, str]:
        """
        Save uploaded file with proper naming and organization
        
        Returns: (success, message, file_path)
        """
        try:
            if file.filename == '':
                return False, 'No file selected', ''
            
            # Generate secure filename
            original_filename = secure_filename(file.filename)
            
            # Create directory structure
            if student_id:
                upload_dir = os.path.join(upload_folder, file_type, student_id)
            else:
                upload_dir = os.path.join(upload_folder, file_type)
            
            os.makedirs(upload_dir, exist_ok=True)
            
            # Generate unique filename
            filename = FileUtils.generate_unique_filename(original_filename, file_type)
            file_path = os.path.join(upload_dir, filename)
            
            # Save file
            file.save(file_path)
            
            # For images, check if we can open it
            if file_type in ['profile', 'classroom']:
                try:
                    with Image.open(file_path) as img:
                        img.verify()
                except Exception as e:
                    os.remove(file_path)
                    return False, f'Invalid image file: {str(e)}', ''
            
            return True, 'File uploaded successfully', file_path
            
        except Exception as e:
            logger.error(f"Error saving file: {str(e)}")
            return False, f'Error saving file: {str(e)}', ''
    
    @staticmethod
    def resize_image(image_path: str, max_size: Tuple[int, int] = (800, 800)) -> bool:
        """Resize image while maintaining aspect ratio"""
        try:
            with Image.open(image_path) as img:
                # Convert to RGB if necessary
                if img.mode in ('RGBA', 'LA', 'P'):
                    rgb_img = Image.new('RGB', img.size, (255, 255, 255))
                    rgb_img.paste(img, mask=img.split()[-1] if img.mode == 'RGBA' else None)
                    img = rgb_img
                
                # Calculate new dimensions
                width, height = img.size
                max_width, max_height = max_size
                
                if width > max_width or height > max_height:
                    # Calculate scaling factor
                    width_ratio = max_width / width
                    height_ratio = max_height / height
                    ratio = min(width_ratio, height_ratio)
                    
                    new_width = int(width * ratio)
                    new_height = int(height * ratio)
                    
                    # Resize image
                    img = img.resize((new_width, new_height), Image.Resampling.LANCZOS)
                    
                    # Save resized image (overwrite original)
                    img.save(image_path, 'JPEG', quality=85, optimize=True)
                
                return True
                
        except Exception as e:
            logger.error(f"Error resizing image {image_path}: {str(e)}")
            return False
    
    @staticmethod
    def compress_image(image_path: str, quality: int = 85) -> bool:
        """Compress image to reduce file size"""
        try:
            with Image.open(image_path) as img:
                # Save with compression
                img.save(image_path, 'JPEG', quality=quality, optimize=True)
                return True
        except Exception as e:
            logger.error(f"Error compressing image {image_path}: {str(e)}")
            return False
    
    @staticmethod
    def delete_file(file_path: str) -> bool:
        """Safely delete a file"""
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
            return False
        except Exception as e:
            logger.error(f"Error deleting file {file_path}: {str(e)}")
            return False
    
    @staticmethod
    def get_file_info(file_path: str) -> Dict[str, Any]:
        """Get information about a file"""
        try:
            if not os.path.exists(file_path):
                return {'exists': False}
            
            stat_info = os.stat(file_path)
            
            info = {
                'exists': True,
                'size_bytes': stat_info.st_size,
                'size_mb': round(stat_info.st_size / (1024 * 1024), 2),
                'created': datetime.fromtimestamp(stat_info.st_ctime).isoformat(),
                'modified': datetime.fromtimestamp(stat_info.st_mtime).isoformat(),
                'path': file_path,
                'filename': os.path.basename(file_path),
                'directory': os.path.dirname(file_path)
            }
            
            # Add image-specific info
            if file_path.lower().endswith(('.jpg', '.jpeg', '.png', '.gif')):
                try:
                    with Image.open(file_path) as img:
                        info.update({
                            'is_image': True,
                            'width': img.width,
                            'height': img.height,
                            'format': img.format,
                            'mode': img.mode
                        })
                except:
                    info['is_image'] = False
            
            return info
        except Exception as e:
            logger.error(f"Error getting file info: {str(e)}")
            return {'exists': False, 'error': str(e)}


class ValidationUtils:
    """Utility functions for validation"""
    
    @staticmethod
    def validate_email(email: str) -> Tuple[bool, str]:
        """Validate email address"""
        if not email:
            return True, ''  # Empty email is allowed
        
        pattern = r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$'
        if re.match(pattern, email):
            return True, ''
        else:
            return False, 'Invalid email format'
    
    @staticmethod
    def validate_phone(phone: str) -> Tuple[bool, str]:
        """Validate phone number"""
        if not phone:
            return True, ''  # Empty phone is allowed
        
        # Remove spaces, dashes, and parentheses
        cleaned = re.sub(r'[\s\-\(\)]', '', phone)
        
        # Check if it's all digits and reasonable length
        if cleaned.isdigit() and 10 <= len(cleaned) <= 15:
            return True, ''
        else:
            return False, 'Phone number must be 10-15 digits'
    
    @staticmethod
    def validate_student_id(student_id: str) -> Tuple[bool, str]:
        """Validate student ID format"""
        if not student_id:
            return False, 'Student ID is required'
        
        # Allow alphanumeric with optional hyphens/underscores
        if re.match(r'^[A-Za-z0-9_\-]+$', student_id):
            return True, ''
        else:
            return False, 'Student ID can only contain letters, numbers, hyphens, and underscores'
    
    @staticmethod
    def validate_name(name: str) -> Tuple[bool, str]:
        """Validate person name"""
        if not name or len(name.strip()) < 2:
            return False, 'Name must be at least 2 characters'
        
        # Allow letters, spaces, hyphens, and apostrophes
        if re.match(r'^[A-Za-z\s\-\'\.]+$', name):
            return True, ''
        else:
            return False, 'Name can only contain letters, spaces, hyphens, apostrophes, and periods'
    
    @staticmethod
    def validate_password(password: str) -> Tuple[bool, str]:
        """Validate password strength"""
        if len(password) < 8:
            return False, 'Password must be at least 8 characters'
        
        if not any(c.isupper() for c in password):
            return False, 'Password must contain at least one uppercase letter'
        
        if not any(c.islower() for c in password):
            return False, 'Password must contain at least one lowercase letter'
        
        if not any(c.isdigit() for c in password):
            return False, 'Password must contain at least one number'
        
        if not any(c in string.punctuation for c in password):
            return False, 'Password must contain at least one special character'
        
        return True, ''
    
    @staticmethod
    def validate_date(date_str: str, date_format: str = '%Y-%m-%d') -> Tuple[bool, str, Optional[datetime]]:
        """Validate date string"""
        try:
            date_obj = datetime.strptime(date_str, date_format)
            return True, '', date_obj
        except ValueError:
            return False, f'Invalid date format. Expected {date_format}', None
    
    @staticmethod
    def validate_time(time_str: str) -> Tuple[bool, str]:
        """Validate time string (HH:MM format)"""
        pattern = r'^([0-1]?[0-9]|2[0-3]):[0-5][0-9]$'
        if re.match(pattern, time_str):
            return True, ''
        else:
            return False, 'Invalid time format. Expected HH:MM (24-hour format)'


class ImageProcessingUtils:
    """Utility functions for image processing"""
    
    @staticmethod
    def preprocess_image_for_face_recognition(image_path: str) -> Optional[np.ndarray]:
        """Preprocess image for face recognition"""
        try:
            # Read image
            image = cv2.imread(image_path)
            if image is None:
                logger.error(f"Cannot read image: {image_path}")
                return None
            
            # Convert to RGB (OpenCV uses BGR)
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            
            # Optional: Enhance image quality
            # 1. Convert to grayscale for histogram equalization
            gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
            
            # 2. Apply CLAHE (Contrast Limited Adaptive Histogram Equalization)
            clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
            enhanced_gray = clahe.apply(gray)
            
            # 3. Convert back to color
            enhanced_image = cv2.cvtColor(enhanced_gray, cv2.COLOR_GRAY2BGR)
            enhanced_image = cv2.cvtColor(enhanced_image, cv2.COLOR_BGR2RGB)
            
            return enhanced_image
            
        except Exception as e:
            logger.error(f"Error preprocessing image {image_path}: {str(e)}")
            return None
    
    @staticmethod
    def detect_faces_opencv(image: np.ndarray) -> List[Tuple[int, int, int, int]]:
        """Detect faces using OpenCV's Haar Cascade"""
        try:
            # Convert to grayscale
            gray = cv2.cvtColor(image, cv2.COLOR_RGB2GRAY)
            
            # Load Haar Cascade classifier
            cascade_path = cv2.data.haarcascades + 'haarcascade_frontalface_default.xml'
            face_cascade = cv2.CascadeClassifier(cascade_path)
            
            if face_cascade.empty():
                logger.error("Failed to load Haar Cascade classifier")
                return []
            
            # Detect faces
            faces = face_cascade.detectMultiScale(
                gray,
                scaleFactor=1.1,
                minNeighbors=5,
                minSize=(30, 30),
                flags=cv2.CASCADE_SCALE_IMAGE
            )
            
            return [(int(x), int(y), int(w), int(h)) for (x, y, w, h) in faces]
            
        except Exception as e:
            logger.error(f"Error detecting faces with OpenCV: {str(e)}")
            return []
    
    @staticmethod
    def crop_faces(image: np.ndarray, face_locations: List[Tuple[int, int, int, int]]) -> List[np.ndarray]:
        """Crop faces from image"""
        cropped_faces = []
        
        for (x, y, w, h) in face_locations:
            # Add some padding around the face
            padding = 20
            x_start = max(0, x - padding)
            y_start = max(0, y - padding)
            x_end = min(image.shape[1], x + w + padding)
            y_end = min(image.shape[0], y + h + padding)
            
            face_crop = image[y_start:y_end, x_start:x_end]
            cropped_faces.append(face_crop)
        
        return cropped_faces
    
    @staticmethod
    def save_face_crops(image_path: str, face_crops: List[np.ndarray], 
                       output_dir: str) -> List[str]:
        """Save cropped faces to disk"""
        saved_paths = []
        
        for i, face_crop in enumerate(face_crops):
            try:
                # Generate filename
                original_name = os.path.splitext(os.path.basename(image_path))[0]
                filename = f"{original_name}_face_{i+1}.jpg"
                output_path = os.path.join(output_dir, filename)
                
                # Convert BGR to RGB for saving
                rgb_face = cv2.cvtColor(face_crop, cv2.COLOR_RGB2BGR)
                
                # Save image
                cv2.imwrite(output_path, rgb_face)
                saved_paths.append(output_path)
                
            except Exception as e:
                logger.error(f"Error saving face crop {i}: {str(e)}")
        
        return saved_paths


class SecurityUtils:
    """Utility functions for security"""
    
    @staticmethod
    def generate_api_key(length: int = 32) -> str:
        """Generate a secure API key"""
        chars = string.ascii_letters + string.digits
        return ''.join(random.choice(chars) for _ in range(length))
    
    @staticmethod
    def generate_secure_token(length: int = 64) -> str:
        """Generate a secure random token"""
        return secrets.token_urlsafe(length)
    
    @staticmethod
    def hash_data(data: str) -> str:
        """Hash data using SHA-256"""
        return hashlib.sha256(data.encode()).hexdigest()
    
    @staticmethod
    def sanitize_input(input_str: str) -> str:
        """Sanitize user input to prevent XSS"""
        # Remove HTML tags
        clean = re.sub(r'<[^>]+>', '', input_str)
        # Escape special characters
        clean = clean.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
        clean = clean.replace('"', '&quot;').replace("'", '&#x27;')
        return clean.strip()
    
    @staticmethod
    def validate_session_token(token: str, secret_key: str) -> Tuple[bool, Dict]:
        """Validate session token"""
        try:
            # Simple validation - in production use JWT or similar
            parts = token.split('.')
            if len(parts) != 3:
                return False, {}
            
            # Check signature
            data_part = f"{parts[0]}.{parts[1]}"
            expected_signature = SecurityUtils.hash_data(data_part + secret_key)
            
            if parts[2] == expected_signature[:len(parts[2])]:
                # Decode payload
                import base64
                import json
                payload_json = base64.b64decode(parts[1] + '==').decode('utf-8')
                payload = json.loads(payload_json)
                
                # Check expiration
                if 'exp' in payload:
                    exp_time = datetime.fromtimestamp(payload['exp'])
                    if datetime.now() > exp_time:
                        return False, {}
                
                return True, payload
            else:
                return False, {}
                
        except Exception as e:
            logger.error(f"Error validating token: {str(e)}")
            return False, {}


class DateUtils:
    """Utility functions for date and time operations"""
    
    @staticmethod
    def get_academic_year(date_obj: Optional[datetime] = None) -> str:
        """Get academic year based on date"""
        if date_obj is None:
            date_obj = datetime.now()
        
        year = date_obj.year
        month = date_obj.month
        
        # Assuming academic year starts in August
        if month >= 8:  # August to December
            return f"{year}-{year + 1}"
        else:  # January to July
            return f"{year - 1}-{year}"
    
    @staticmethod
    def format_duration(seconds: int) -> str:
        """Format duration in seconds to human-readable format"""
        hours = seconds // 3600
        minutes = (seconds % 3600) // 60
        secs = seconds % 60
        
        if hours > 0:
            return f"{hours}h {minutes}m {secs}s"
        elif minutes > 0:
            return f"{minutes}m {secs}s"
        else:
            return f"{secs}s"
    
    @staticmethod
    def get_week_range(date_obj: datetime) -> Tuple[datetime, datetime]:
        """Get start and end of week for a given date"""
        start = date_obj - timedelta(days=date_obj.weekday())
        end = start + timedelta(days=6)
        return start, end
    
    @staticmethod
    def get_month_range(date_obj: datetime) -> Tuple[datetime, datetime]:
        """Get start and end of month for a given date"""
        start = datetime(date_obj.year, date_obj.month, 1)
        if date_obj.month == 12:
            end = datetime(date_obj.year + 1, 1, 1) - timedelta(days=1)
        else:
            end = datetime(date_obj.year, date_obj.month + 1, 1) - timedelta(days=1)
        return start, end


class ReportUtils:
    """Utility functions for report generation"""
    
    @staticmethod
    def calculate_attendance_percentage(present: int, total: int) -> float:
        """Calculate attendance percentage"""
        if total == 0:
            return 0.0
        return round((present / total) * 100, 2)
    
    @staticmethod
    def get_attendance_summary(attendance_records: List[Dict]) -> Dict[str, Any]:
        """Calculate attendance summary from records"""
        summary = {
            'total': len(attendance_records),
            'present': 0,
            'absent': 0,
            'leave': 0,
            'present_percentage': 0.0,
            'absent_percentage': 0.0,
            'leave_percentage': 0.0
        }
        
        for record in attendance_records:
            status = record.get('status', '').lower()
            if status == 'present':
                summary['present'] += 1
            elif status == 'absent':
                summary['absent'] += 1
            elif status == 'leave':
                summary['leave'] += 1
        
        if summary['total'] > 0:
            summary['present_percentage'] = round((summary['present'] / summary['total']) * 100, 2)
            summary['absent_percentage'] = round((summary['absent'] / summary['total']) * 100, 2)
            summary['leave_percentage'] = round((summary['leave'] / summary['total']) * 100, 2)
        
        return summary
    
    @staticmethod
    def generate_attendance_chart_data(attendance_data: List[Dict]) -> Dict[str, Any]:
        """Prepare data for attendance charts"""
        chart_data = {
            'labels': [],
            'present': [],
            'absent': [],
            'leave': []
        }
        
        # Group by date
        date_groups = {}
        for record in attendance_data:
            date_str = record.get('date', '')
            status = record.get('status', '').lower()
            
            if date_str not in date_groups:
                date_groups[date_str] = {'present': 0, 'absent': 0, 'leave': 0}
            
            if status == 'present':
                date_groups[date_str]['present'] += 1
            elif status == 'absent':
                date_groups[date_str]['absent'] += 1
            elif status == 'leave':
                date_groups[date_str]['leave'] += 1
        
        # Sort dates
        sorted_dates = sorted(date_groups.keys())
        
        for date_str in sorted_dates:
            chart_data['labels'].append(date_str)
            chart_data['present'].append(date_groups[date_str]['present'])
            chart_data['absent'].append(date_groups[date_str]['absent'])
            chart_data['leave'].append(date_groups[date_str]['leave'])
        
        return chart_data


class EmailUtils:
    """Utility functions for email operations"""
    
    @staticmethod
    def format_email_template(template_name: str, context: Dict) -> Tuple[str, str]:
        """Format email subject and body from template"""
        templates = {
            'welcome': {
                'subject': 'Welcome to Smart Attendance System',
                'body': '''
Dear {name},

Welcome to Smart Attendance System!

Your account has been created successfully.

Account Details:
- Username: {username}
- Student ID: {student_id}
- Role: {role}

Please login at: {login_url}

Best regards,
Smart Attendance System Team
'''
            },
            'password_reset': {
                'subject': 'Password Reset Request',
                'body': '''
Dear {name},

You have requested to reset your password.

Your temporary password is: {temp_password}

Please login and change your password immediately.

Login URL: {login_url}

If you didn't request this, please ignore this email.

Best regards,
Smart Attendance System Team
'''
            },
            'leave_approved': {
                'subject': 'Leave Application Approved',
                'body': '''
Dear {name},

Your leave application has been approved.

Leave Details:
- Type: {leave_type}
- From: {from_date} ({from_session})
- To: {to_date} ({to_session})
- Reason: {reason}

Status: APPROVED

Best regards,
Smart Attendance System Team
'''
            },
            'leave_rejected': {
                'subject': 'Leave Application Rejected',
                'body': '''
Dear {name},

Your leave application has been rejected.

Leave Details:
- Type: {leave_type}
- From: {from_date} ({from_session})
- To: {to_date} ({to_session})
- Reason: {reason}

Rejection Reason: {rejection_reason}

Status: REJECTED

Best regards,
Smart Attendance System Team
'''
            }
        }
        
        if template_name not in templates:
            return '', ''
        
        template = templates[template_name]
        subject = template['subject']
        body = template['body'].format(**context)
        
        return subject, body


# Global instances for easy access
file_utils = FileUtils()
validation_utils = ValidationUtils()
image_processing_utils = ImageProcessingUtils()
security_utils = SecurityUtils()
date_utils = DateUtils()
report_utils = ReportUtils()
email_utils = EmailUtils()