/**
 * Attendance Management JavaScript
 * Handles facial recognition, attendance marking, and session management
 */

// Global variables
let videoStream = null;
let recognitionInterval = null;
let attendanceData = {
    present: [],
    absent: [],
    unknown: []
};
let sessionId = null;
let isRecognitionRunning = false;

// DOM Elements
const video = document.getElementById('video');
const canvas = document.getElementById('canvas');
const startCameraBtn = document.getElementById('startCamera');
const stopCameraBtn = document.getElementById('stopCamera');
const startRecognitionBtn = document.getElementById('startRecognition');
const stopRecognitionBtn = document.getElementById('stopRecognition');
const saveAttendanceBtn = document.getElementById('saveAttendance');
const attendanceLog = document.getElementById('attendanceLog');
const emptyLog = document.getElementById('emptyLog');
const attendanceCount = document.getElementById('attendanceCount');
const attendanceStatus = document.getElementById('attendanceStatus');
const faceCount = document.getElementById('faceCount');
const detectedFaces = document.getElementById('detectedFaces');
const recognizedFaces = document.getElementById('recognizedFaces');
const unknownFaces = document.getElementById('unknownFaces');
const confidenceAvg = document.getElementById('confidenceAvg');
const markPresentBtn = document.getElementById('markPresent');
const markAbsentBtn = document.getElementById('markAbsent');
const manualStudentSelect = document.getElementById('manualStudent');
const autoCaptureToggle = document.getElementById('autoCapture');

// Initialize camera
async function initializeCamera() {
    try {
        const constraints = {
            video: {
                width: { ideal: 640 },
                height: { ideal: 480 },
                facingMode: 'user'
            },
            audio: false
        };

        videoStream = await navigator.mediaDevices.getUserMedia(constraints);
        video.srcObject = videoStream;
        
        startCameraBtn.disabled = true;
        stopCameraBtn.disabled = false;
        startRecognitionBtn.disabled = false;
        
        showNotification('Camera started successfully', 'success');
        updateStatus('Camera active - Ready for recognition', 'status-success');
        
    } catch (error) {
        console.error('Error accessing camera:', error);
        showNotification('Failed to access camera: ' + error.message, 'error');
        updateStatus('Camera access failed', 'status-error');
    }
}

// Stop camera
function stopCamera() {
    if (videoStream) {
        videoStream.getTracks().forEach(track => track.stop());
        video.srcObject = null;
        videoStream = null;
    }
    
    stopRecognition();
    
    startCameraBtn.disabled = false;
    stopCameraBtn.disabled = true;
    startRecognitionBtn.disabled = true;
    stopRecognitionBtn.disabled = true;
    saveAttendanceBtn.disabled = true;
    
    showNotification('Camera stopped', 'info');
    updateStatus('Camera stopped', 'status-recognizing');
    
    // Clear canvas
    const ctx = canvas.getContext('2d');
    ctx.clearRect(0, 0, canvas.width, canvas.height);
}

// Start facial recognition
function startRecognition() {
    if (!videoStream) {
        showNotification('Please start camera first', 'warning');
        return;
    }
    
    isRecognitionRunning = true;
    startRecognitionBtn.disabled = true;
    stopRecognitionBtn.disabled = false;
    saveAttendanceBtn.disabled = false;
    
    updateStatus('Recognition in progress...', 'status-success');
    
    // Set up recognition interval
    recognitionInterval = setInterval(async () => {
        await processFrame();
    }, 2000); // Process every 2 seconds
    
    showNotification('Facial recognition started', 'success');
}

// Stop facial recognition
function stopRecognition() {
    if (recognitionInterval) {
        clearInterval(recognitionInterval);
        recognitionInterval = null;
    }
    
    isRecognitionRunning = false;
    startRecognitionBtn.disabled = false;
    stopRecognitionBtn.disabled = true;
    
    updateStatus('Recognition stopped', 'status-recognizing');
    showNotification('Facial recognition stopped', 'info');
}

// Process video frame for facial recognition
async function processFrame() {
    if (!videoStream) return;
    
    const ctx = canvas.getContext('2d');
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    
    // Draw video frame to canvas
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    
    try {
        // Convert canvas to blob for sending to server
        canvas.toBlob(async (blob) => {
            const formData = new FormData();
            formData.append('frame', blob, 'frame.jpg');
            
            // Add session data
            const course = document.getElementById('course').value;
            const date = document.getElementById('date').value;
            
            if (course && date) {
                formData.append('course', course);
                formData.append('date', date);
            }
            
            // Send to recognition API
            const response = await fetch('/api/attendance/recognize', {
                method: 'POST',
                body: formData
            });
            
            if (response.ok) {
                const data = await response.json();
                handleRecognitionResults(data);
            }
        }, 'image/jpeg', 0.8);
        
    } catch (error) {
        console.error('Error processing frame:', error);
    }
}

// Handle recognition results from server
function handleRecognitionResults(data) {
    const ctx = canvas.getContext('2d');
    
    // Clear previous drawings
    ctx.clearRect(0, 0, canvas.width, canvas.height);
    ctx.drawImage(video, 0, 0, canvas.width, canvas.height);
    
    // Update face count
    faceCount.textContent = `${data.faces_detected || 0} faces`;
    detectedFaces.textContent = data.faces_detected || 0;
    
    // Draw bounding boxes and process recognized faces
    if (data.faces && data.faces.length > 0) {
        let recognizedCount = 0;
        let unknownCount = 0;
        let totalConfidence = 0;
        
        data.faces.forEach(face => {
            // Draw bounding box
            ctx.strokeStyle = face.confidence >= 0.7 ? '#28a745' : '#dc3545';
            ctx.lineWidth = 2;
            ctx.strokeRect(face.x, face.y, face.width, face.height);
            
            // Draw label
            ctx.fillStyle = face.confidence >= 0.7 ? '#28a745' : '#dc3545';
            ctx.font = '14px Arial';
            ctx.fillText(
                `${face.student_name || 'Unknown'} (${Math.round(face.confidence * 100)}%)`,
                face.x,
                face.y > 20 ? face.y - 5 : face.y + 20
            );
            
            if (face.student_id && face.confidence >= 0.7) {
                recognizedCount++;
                totalConfidence += face.confidence;
                
                // Auto-capture if enabled
                if (autoCaptureToggle.checked) {
                    markAttendance(face.student_id, 'present', face.confidence);
                }
            } else {
                unknownCount++;
            }
        });
        
        recognizedFaces.textContent = recognizedCount;
        unknownFaces.textContent = unknownCount;
        
        // Update confidence average
        const avgConfidence = recognizedCount > 0 ? 
            Math.round((totalConfidence / recognizedCount) * 100) : 0;
        confidenceAvg.textContent = `${avgConfidence}%`;
    }
}

// Mark attendance for a student
async function markAttendance(studentId, status, confidence = null) {
    // Check if already marked
    if (attendanceData.present.some(s => s.student_id === studentId) || 
        attendanceData.absent.some(s => s.student_id === studentId)) {
        return; // Already marked
    }
    
    try {
        const response = await fetch('/api/attendance/mark', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                student_id: studentId,
                status: status,
                confidence: confidence,
                course: document.getElementById('course').value,
                date: document.getElementById('date').value,
                class_time: document.getElementById('class_time').value
            })
        });
        
        if (response.ok) {
            const data = await response.json();
            
            // Update local data
            if (status === 'present') {
                attendanceData.present.push({
                    student_id: studentId,
                    student_name: data.student_name,
                    time: new Date().toLocaleTimeString(),
                    confidence: confidence
                });
            } else {
                attendanceData.absent.push({
                    student_id: studentId,
                    student_name: data.student_name,
                    time: new Date().toLocaleTimeString()
                });
            }
            
            // Update UI
            updateAttendanceLog();
            updateAttendanceCount();
            
            showNotification(`Marked ${data.student_name} as ${status}`, 'success');
        }
    } catch (error) {
        console.error('Error marking attendance:', error);
        showNotification('Failed to mark attendance', 'error');
    }
}

// Update attendance log display
function updateAttendanceLog() {
    if (attendanceData.present.length === 0 && attendanceData.absent.length === 0) {
        emptyLog.style.display = 'block';
        return;
    }
    
    emptyLog.style.display = 'none';
    attendanceLog.innerHTML = '';
    
    // Add present entries
    attendanceData.present.forEach(entry => {
        const logEntry = createLogEntry(entry, 'present');
        attendanceLog.appendChild(logEntry);
    });
    
    // Add absent entries
    attendanceData.absent.forEach(entry => {
        const logEntry = createLogEntry(entry, 'absent');
        attendanceLog.appendChild(logEntry);
    });
    
    // Scroll to bottom
    attendanceLog.scrollTop = attendanceLog.scrollHeight;
}

// Create a log entry element
function createLogEntry(entry, status) {
    const div = document.createElement('div');
    div.className = 'log-entry';
    
    const statusClass = status === 'present' ? 'text-success' : 'text-danger';
    const statusIcon = status === 'present' ? 'bi-check-circle' : 'bi-x-circle';
    
    div.innerHTML = `
        <div class="d-flex justify-content-between align-items-center">
            <div>
                <i class="bi ${statusIcon} ${statusClass} me-2"></i>
                <strong>${entry.student_name}</strong>
                <small class="text-muted ms-2">(${entry.student_id})</small>
            </div>
            <div>
                <small class="text-muted">${entry.time}</small>
                ${entry.confidence ? 
                    `<span class="badge bg-info ms-2">${Math.round(entry.confidence * 100)}%</span>` : 
                    ''}
            </div>
        </div>
    `;
    
    return div;
}

// Update attendance count
function updateAttendanceCount() {
    const total = attendanceData.present.length + attendanceData.absent.length;
    attendanceCount.textContent = total;
}

// Update status display
function updateStatus(message, className) {
    attendanceStatus.innerHTML = `<span class="${className}">${message}</span>`;
}

// Show notification
function showNotification(message, type) {
    // Remove existing notifications
    const existingNotifications = document.querySelectorAll('.custom-notification');
    existingNotifications.forEach(notif => notif.remove());
    
    const notification = document.createElement('div');
    notification.className = `custom-notification alert alert-${type} alert-dismissible fade show`;
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 9999;
        min-width: 300px;
        animation: slideIn 0.3s ease-out;
    `;
    
    notification.innerHTML = `
        ${message}
        <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
    `;
    
    document.body.appendChild(notification);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (notification.parentNode) {
            notification.remove();
        }
    }, 5000);
}

// Save attendance session
async function saveAttendanceSession() {
    const course = document.getElementById('course').value;
    const date = document.getElementById('date').value;
    const classTime = document.getElementById('class_time').value;
    const location = document.getElementById('location').value;
    const remarks = document.getElementById('remarks').value;
    
    if (!course || !date || !classTime) {
        showNotification('Please fill in all required fields', 'warning');
        return;
    }
    
    if (attendanceData.present.length === 0 && attendanceData.absent.length === 0) {
        showNotification('No attendance data to save', 'warning');
        return;
    }
    
    try {
        const response = await fetch('/api/attendance/save', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({
                course: course,
                date: date,
                class_time: classTime,
                location: location,
                remarks: remarks,
                attendance: {
                    present: attendanceData.present,
                    absent: attendanceData.absent
                }
            })
        });
        
        if (response.ok) {
            const data = await response.json();
            sessionId = data.session_id;
            
            showNotification('Attendance session saved successfully!', 'success');
            
            // Redirect to results page after 2 seconds
            setTimeout(() => {
                window.location.href = `/attendance/results/${sessionId}`;
            }, 2000);
        }
    } catch (error) {
        console.error('Error saving attendance:', error);
        showNotification('Failed to save attendance', 'error');
    }
}

// Manual attendance marking
function setupManualMarking() {
    markPresentBtn.addEventListener('click', () => {
        const studentId = manualStudentSelect.value;
        if (!studentId) {
            showNotification('Please select a student', 'warning');
            return;
        }
        
        const studentName = manualStudentSelect.options[manualStudentSelect.selectedIndex].text;
        const studentData = {
            student_id: studentId,
            student_name: studentName.split(' - ')[1]
        };
        
        // Add to present list
        if (!attendanceData.present.some(s => s.student_id === studentId)) {
            attendanceData.present.push({
                ...studentData,
                time: new Date().toLocaleTimeString(),
                method: 'manual'
            });
            
            updateAttendanceLog();
            updateAttendanceCount();
            showNotification(`Manually marked ${studentData.student_name} as present`, 'success');
        } else {
            showNotification('Student already marked present', 'info');
        }
        
        // Reset selection
        manualStudentSelect.value = '';
    });
    
    markAbsentBtn.addEventListener('click', () => {
        const studentId = manualStudentSelect.value;
        if (!studentId) {
            showNotification('Please select a student', 'warning');
            return;
        }
        
        const studentName = manualStudentSelect.options[manualStudentSelect.selectedIndex].text;
        const studentData = {
            student_id: studentId,
            student_name: studentName.split(' - ')[1]
        };
        
        // Add to absent list
        if (!attendanceData.absent.some(s => s.student_id === studentId)) {
            attendanceData.absent.push({
                ...studentData,
                time: new Date().toLocaleTimeString(),
                method: 'manual'
            });
            
            updateAttendanceLog();
            updateAttendanceCount();
            showNotification(`Manually marked ${studentData.student_name} as absent`, 'success');
        } else {
            showNotification('Student already marked absent', 'info');
        }
        
        // Reset selection
        manualStudentSelect.value = '';
    });
}

// Initialize event listeners
function initializeEventListeners() {
    // Camera controls
    startCameraBtn.addEventListener('click', initializeCamera);
    stopCameraBtn.addEventListener('click', stopCamera);
    
    // Recognition controls
    startRecognitionBtn.addEventListener('click', startRecognition);
    stopRecognitionBtn.addEventListener('click', stopRecognition);
    
    // Save attendance
    if (saveAttendanceBtn) {
        saveAttendanceBtn.addEventListener('click', saveAttendanceSession);
    }
    
    // Manual marking
    if (markPresentBtn && markAbsentBtn) {
        setupManualMarking();
    }
    
    // Auto-capture toggle
    if (autoCaptureToggle) {
        autoCaptureToggle.addEventListener('change', (e) => {
            showNotification(
                e.target.checked ? 
                'Auto-capture enabled' : 
                'Auto-capture disabled',
                'info'
            );
        });
    }
    
    // Form validation
    const attendanceForm = document.getElementById('attendanceForm');
    if (attendanceForm) {
        attendanceForm.addEventListener('submit', (e) => {
            e.preventDefault();
            saveAttendanceSession();
        });
    }
    
    // Keyboard shortcuts
    document.addEventListener('keydown', (e) => {
        // Spacebar to toggle recognition
        if (e.code === 'Space' && videoStream) {
            e.preventDefault();
            if (isRecognitionRunning) {
                stopRecognition();
            } else {
                startRecognition();
            }
        }
        
        // Escape to stop camera
        if (e.code === 'Escape' && videoStream) {
            stopCamera();
        }
    });
}

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    initializeEventListeners();
    
    // Check for camera permissions
    if (navigator.mediaDevices && navigator.mediaDevices.getUserMedia) {
        console.log('Camera API is supported');
    } else {
        showNotification('Camera API is not supported in this browser', 'error');
        startCameraBtn.disabled = true;
    }
    
    // Initialize empty log display
    if (attendanceLog && emptyLog) {
        emptyLog.style.display = 'block';
    }
});

// Export functions for other scripts
window.attendanceModule = {
    initializeCamera,
    stopCamera,
    startRecognition,
    stopRecognition,
    markAttendance,
    saveAttendanceSession,
    showNotification
};