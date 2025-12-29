import face_recognition
import numpy as np
import cv2
import pickle
import json
import os
from datetime import datetime
from app import db
from app.models import FaceEncoding, StudentTraining
from app.database import DatabaseService
import logging

logger = logging.getLogger(__name__)

class FaceRecognitionService:
    def __init__(self, model='hog', detection_confidence=0.7):
        """
        Initialize face recognition service
        
        Args:
            model: 'hog' (faster, less accurate) or 'cnn' (slower, more accurate)
            detection_confidence: Minimum confidence for face detection
        """
        self.model = model
        self.detection_confidence = detection_confidence
        self.known_face_encodings = []
        self.known_face_ids = []
        self.load_known_faces()
    
    def load_known_faces(self):
        """Load all known face encodings from database"""
        try:
            encodings_data = DatabaseService.get_face_encodings()
            
            self.known_face_encodings = []
            self.known_face_ids = []
            
            for data in encodings_data:
                self.known_face_encodings.append(data['encoding'])
                self.known_face_ids.append(data['student_id'])
            
            logger.info(f"Loaded {len(self.known_face_encodings)} face encodings for "
                       f"{len(set(self.known_face_ids))} students")
            
        except Exception as e:
            logger.error(f"Error loading known faces: {str(e)}")
            self.known_face_encodings = []
            self.known_face_ids = []
    
    def train_student_face(self, student_id, image_path, angle='front'):
        """
        Train face recognition for a student
        
        Args:
            student_id: Student ID
            image_path: Path to the image file
            angle: Image angle (front, left, right, top, bottom)
        
        Returns:
            dict: Training result
        """
        try:
            # Load image
            image = face_recognition.load_image_file(image_path)
            
            # Detect faces
            face_locations = face_recognition.face_locations(
                image, model=self.model
            )
            
            if len(face_locations) == 0:
                return {
                    'success': False,
                    'message': 'No face detected in the image',
                    'angle': angle
                }
            
            # Get face encodings
            face_encodings = face_recognition.face_encodings(
                image, face_locations
            )
            
            if len(face_encodings) == 0:
                return {
                    'success': False,
                    'message': 'Could not generate face encoding',
                    'angle': angle
                }
            
            # Use the first face found (assuming one student per image)
            face_encoding = face_encodings[0]
            
            # Save to database
            encoding_record = DatabaseService.save_face_encoding(
                student_id=student_id,
                encoding=face_encoding,
                source_image=image_path,
                angle=angle,
                confidence=1.0  # Default confidence for training images
            )
            
            # Reload known faces
            self.load_known_faces()
            
            return {
                'success': True,
                'message': f'Face trained successfully for {angle} angle',
                'angle': angle,
                'face_location': face_locations[0],
                'encoding_id': encoding_record.id,
                'student_id': student_id
            }
            
        except Exception as e:
            logger.error(f"Error training face for student {student_id}: {str(e)}")
            return {
                'success': False,
                'message': f'Training error: {str(e)}',
                'angle': angle
            }
    
    def train_student_multiple_angles(self, student_id, image_paths):
        """
        Train student with multiple angle images
        
        Args:
            student_id: Student ID
            image_paths: dict of {angle: image_path}
        
        Returns:
            dict: Training results
        """
        results = {}
        
        for angle, image_path in image_paths.items():
            if image_path and os.path.exists(image_path):
                result = self.train_student_face(student_id, image_path, angle)
                results[angle] = result
        
        # Update overall training status
        success_count = sum(1 for r in results.values() if r['success'])
        
        DatabaseService.update_training_status(
            student_id=student_id,
            is_trained=success_count > 0,
            face_count=success_count
        )
        
        return results
    
    def recognize_faces(self, image_path, tolerance=0.6):
        """
        Recognize faces in an image
        
        Args:
            image_path: Path to the image file
            tolerance: How much distance between faces to consider it a match.
                      Lower is more strict. 0.6 is typical.
        
        Returns:
            list: Recognized faces with student IDs and confidence
        """
        try:
            # Load image
            image = face_recognition.load_image_file(image_path)
            
            # Detect faces
            face_locations = face_recognition.face_locations(
                image, model=self.model
            )
            
            if len(face_locations) == 0:
                return []
            
            # Get face encodings
            face_encodings = face_recognition.face_encodings(
                image, face_locations
            )
            
            if len(face_encodings) == 0:
                return []
            
            recognized_faces = []
            
            for i, face_encoding in enumerate(face_encodings):
                # Compare with known faces
                matches = face_recognition.compare_faces(
                    self.known_face_encodings,
                    face_encoding,
                    tolerance=tolerance
                )
                
                face_distances = face_recognition.face_distance(
                    self.known_face_encodings,
                    face_encoding
                )
                
                # Find the best match
                best_match_index = None
                best_distance = 1.0  # Maximum distance
                
                for j, match in enumerate(matches):
                    if match and face_distances[j] < best_distance:
                        best_match_index = j
                        best_distance = face_distances[j]
                
                if best_match_index is not None:
                    confidence = 1.0 - best_distance
                    recognized_faces.append({
                        'student_id': self.known_face_ids[best_match_index],
                        'confidence': confidence,
                        'face_location': face_locations[i],
                        'distance': best_distance
                    })
                else:
                    recognized_faces.append({
                        'student_id': None,
                        'confidence': 0,
                        'face_location': face_locations[i],
                        'distance': 1.0
                    })
            
            return recognized_faces
            
        except Exception as e:
            logger.error(f"Error recognizing faces: {str(e)}")
            return []
    
    def process_classroom_photos(self, photo_paths, students):
        """
        Process multiple classroom photos and identify students
        
        Args:
            photo_paths: dict of {angle: image_path}
            students: list of student objects
        
        Returns:
            dict: Recognized students with confidence scores
        """
        recognized_students = {}
        student_ids = [s.student_id for s in students]
        
        for angle, image_path in photo_paths.items():
            if not image_path or not os.path.exists(image_path):
                continue
            
            recognized_faces = self.recognize_faces(image_path)
            
            for face in recognized_faces:
                student_id = face['student_id']
                confidence = face['confidence']
                
                if student_id and student_id in student_ids:
                    if student_id not in recognized_students:
                        recognized_students[student_id] = {
                            'angles': [],
                            'confidences': [],
                            'avg_confidence': 0
                        }
                    
                    recognized_students[student_id]['angles'].append(angle)
                    recognized_students[student_id]['confidences'].append(confidence)
        
        # Calculate average confidence for each student
        for student_id, data in recognized_students.items():
            if data['confidences']:
                data['avg_confidence'] = sum(data['confidences']) / len(data['confidences'])
        
        return recognized_students
    
    def get_training_status(self, student_id=None):
        """
        Get training status for student(s)
        
        Args:
            student_id: Optional student ID for specific student
        
        Returns:
            dict: Training statistics
        """
        try:
            if student_id:
                # Get specific student
                training = StudentTraining.query.filter_by(student_id=student_id).first()
                if training:
                    return {
                        'student_id': student_id,
                        'trained': training.is_trained,
                        'face_count': training.face_count,
                        'last_trained': training.last_trained.isoformat() if training.last_trained else None
                    }
                else:
                    return {
                        'student_id': student_id,
                        'trained': False,
                        'face_count': 0,
                        'last_trained': None
                    }
            else:
                # Get overall statistics
                total_students = db.session.query(Student).count()
                trained_students = db.session.query(StudentTraining).filter_by(is_trained=True).count()
                
                return {
                    'total_students': total_students,
                    'trained_students': trained_students,
                    'trained_percentage': round((trained_students / total_students * 100), 2) if total_students > 0 else 0
                }
                
        except Exception as e:
            logger.error(f"Error getting training status: {str(e)}")
            return {
                'error': str(e)
            }
    
    def has_trained_faces(self, student_id):
        """Check if student has trained faces"""
        training = StudentTraining.query.filter_by(student_id=student_id).first()
        return training.is_trained if training else False
    
    def validate_image_for_training(self, image_path):
        """
        Validate image for face training
        
        Args:
            image_path: Path to image file
        
        Returns:
            dict: Validation result
        """
        try:
            # Check file exists
            if not os.path.exists(image_path):
                return {
                    'valid': False,
                    'message': 'Image file not found'
                }
            
            # Check file size
            file_size = os.path.getsize(image_path)
            if file_size < 10240:  # 10KB
                return {
                    'valid': False,
                    'message': 'Image file too small (min 10KB)'
                }
            if file_size > 5242880:  # 5MB
                return {
                    'valid': False,
                    'message': 'Image file too large (max 5MB)'
                }
            
            # Try to load image
            image = cv2.imread(image_path)
            if image is None:
                return {
                    'valid': False,
                    'message': 'Invalid image file'
                }
            
            height, width = image.shape[:2]
            
            # Check resolution
            if width < 100 or height < 100:
                return {
                    'valid': False,
                    'message': 'Image resolution too low (min 100x100 pixels)'
                }
            
            # Check aspect ratio
            aspect_ratio = width / height
            if aspect_ratio < 0.5 or aspect_ratio > 2.0:
                return {
                    'valid': False,
                    'warning': 'Image aspect ratio may not be suitable for face recognition',
                    'valid': True  # Still valid but with warning
                }
            
            # Try face detection
            rgb_image = cv2.cvtColor(image, cv2.COLOR_BGR2RGB)
            face_locations = face_recognition.face_locations(rgb_image, model=self.model)
            
            if len(face_locations) == 0:
                return {
                    'valid': False,
                    'message': 'No face detected in image'
                }
            
            if len(face_locations) > 1:
                return {
                    'valid': False,
                    'message': 'Multiple faces detected. Please use image with single face.'
                }
            
            return {
                'valid': True,
                'message': 'Image is suitable for training',
                'width': width,
                'height': height,
                'file_size': file_size,
                'face_count': len(face_locations)
            }
            
        except Exception as e:
            return {
                'valid': False,
                'message': f'Validation error: {str(e)}'
            }