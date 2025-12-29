// Global application JavaScript

// CSRF token handling
function getCSRFToken() {
    return document.querySelector('meta[name="csrf-token"]')?.getAttribute('content') || '';
}

// AJAX setup with CSRF
$.ajaxSetup({
    beforeSend: function(xhr, settings) {
        if (!/^(GET|HEAD|OPTIONS|TRACE)$/i.test(settings.type)) {
            xhr.setRequestHeader("X-CSRFToken", getCSRFToken());
        }
    }
});

// Notification system
function showNotification(message, type = 'info', duration = 5000) {
    // Remove existing notifications
    $('.custom-notification').remove();
    
    const icon = {
        'success': 'check-circle',
        'error': 'exclamation-triangle',
        'warning': 'exclamation-circle',
        'info': 'info-circle'
    }[type] || 'info-circle';
    
    const alertClass = {
        'success': 'alert-success',
        'error': 'alert-danger',
        'warning': 'alert-warning',
        'info': 'alert-info'
    }[type] || 'alert-info';
    
    const notification = $(`
        <div class="custom-notification alert ${alertClass} alert-dismissible fade show">
            <i class="fas fa-${icon} me-2"></i>
            ${message}
            <button type="button" class="btn-close" data-bs-dismiss="alert"></button>
        </div>
    `);
    
    notification.css({
        'position': 'fixed',
        'top': '20px',
        'right': '20px',
        'z-index': '9999',
        'min-width': '300px',
        'box-shadow': '0 4px 12px rgba(0,0,0,0.15)',
        'border-radius': '10px'
    });
    
    $('body').append(notification);
    
    setTimeout(() => {
        notification.alert('close');
    }, duration);
}

// Form validation
function validateEmail(email) {
    const re = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    return re.test(email);
}

function validatePhone(phone) {
    const re = /^[\+]?[1-9][\d]{0,15}$/;
    return re.test(phone.replace(/[\s\-\(\)]/g, ''));
}

// File validation
function validateFile(file, maxSizeMB = 10, allowedTypes = ['image/jpeg', 'image/png', 'image/jpg']) {
    if (!file) return { valid: false, message: 'No file selected' };
    
    if (file.size > maxSizeMB * 1024 * 1024) {
        return { 
            valid: false, 
            message: `File too large. Maximum size is ${maxSizeMB}MB.` 
        };
    }
    
    if (!allowedTypes.includes(file.type)) {
        return { 
            valid: false, 
            message: 'Invalid file type. Allowed types: ' + allowedTypes.join(', ') 
        };
    }
    
    return { valid: true, message: 'File is valid' };
}

// Date formatting
function formatDate(date, format = 'YYYY-MM-DD') {
    const d = new Date(date);
    const year = d.getFullYear();
    const month = String(d.getMonth() + 1).padStart(2, '0');
    const day = String(d.getDate()).padStart(2, '0');
    
    if (format === 'YYYY-MM-DD') {
        return `${year}-${month}-${day}`;
    } else if (format === 'DD/MM/YYYY') {
        return `${day}/${month}/${year}`;
    }
    
    return date;
}

// Time formatting
function formatTime(time) {
    if (!time) return '';
    
    if (typeof time === 'string') {
        // If it's already in HH:MM format
        if (time.includes(':')) {
            return time;
        }
        // If it's a Date object string
        const d = new Date(time);
        return `${String(d.getHours()).padStart(2, '0')}:${String(d.getMinutes()).padStart(2, '0')}`;
    }
    
    // If it's a Date object
    if (time instanceof Date) {
        return `${String(time.getHours()).padStart(2, '0')}:${String(time.getMinutes()).padStart(2, '0')}`;
    }
    
    return time;
}

// Loading indicator
function showLoading(element, text = 'Loading...') {
    const originalHtml = $(element).html();
    $(element)
        .prop('disabled', true)
        .data('original-html', originalHtml)
        .html(`
            <span class="spinner-border spinner-border-sm me-2" role="status"></span>
            ${text}
        `);
}

function hideLoading(element) {
    const originalHtml = $(element).data('original-html');
    $(element)
        .prop('disabled', false)
        .html(originalHtml);
}

// Confirmation dialog
function confirmAction(message, callback) {
    if (confirm(message)) {
        callback();
    }
}

// Camera utilities
async function startCamera(videoElementId) {
    try {
        const video = document.getElementById(videoElementId);
        
        const constraints = {
            video: {
                facingMode: 'environment',
                width: { ideal: 1280 },
                height: { ideal: 720 }
            },
            audio: false
        };
        
        const stream = await navigator.mediaDevices.getUserMedia(constraints);
        video.srcObject = stream;
        video.style.display = 'block';
        
        return stream;
    } catch (err) {
        console.error('Error accessing camera:', err);
        throw err;
    }
}

function stopCamera(stream) {
    if (stream) {
        stream.getTracks().forEach(track => track.stop());
    }
}

function capturePhoto(videoElementId, canvasElementId) {
    const video = document.getElementById(videoElementId);
    const canvas = document.getElementById(canvasElementId);
    const context = canvas.getContext('2d');
    
    canvas.width = video.videoWidth;
    canvas.height = video.videoHeight;
    context.drawImage(video, 0, 0, canvas.width, canvas.height);
    
    return canvas.toDataURL('image/jpeg', 0.8);
}

// File upload
function uploadFile(url, file, data = {}, progressCallback = null) {
    return new Promise((resolve, reject) => {
        const formData = new FormData();
        formData.append('file', file);
        
        // Append additional data
        for (const key in data) {
            formData.append(key, data[key]);
        }
        
        const xhr = new XMLHttpRequest();
        
        if (progressCallback) {
            xhr.upload.addEventListener('progress', progressCallback);
        }
        
        xhr.onreadystatechange = function() {
            if (xhr.readyState === 4) {
                if (xhr.status === 200) {
                    try {
                        const response = JSON.parse(xhr.responseText);
                        resolve(response);
                    } catch (e) {
                        resolve(xhr.responseText);
                    }
                } else {
                    reject(new Error(`Upload failed: ${xhr.status}`));
                }
            }
        };
        
        xhr.onerror = function() {
            reject(new Error('Network error'));
        };
        
        xhr.open('POST', url, true);
        xhr.send(formData);
    });
}

// Data export
function exportToCSV(data, filename) {
    if (!data || data.length === 0) {
        showNotification('No data to export', 'warning');
        return;
    }
    
    // Convert data to CSV
    const headers = Object.keys(data[0]);
    const csvRows = [];
    
    // Add headers
    csvRows.push(headers.join(','));
    
    // Add data rows
    for (const row of data) {
        const values = headers.map(header => {
            const value = row[header];
            // Handle values that contain commas or quotes
            if (typeof value === 'string' && (value.includes(',') || value.includes('"'))) {
                return `"${value.replace(/"/g, '""')}"`;
            }
            return value;
        });
        csvRows.push(values.join(','));
    }
    
    const csv = csvRows.join('\n');
    const blob = new Blob([csv], { type: 'text/csv' });
    const url = window.URL.createObjectURL(blob);
    
    const a = document.createElement('a');
    a.href = url;
    a.download = filename || `export_${new Date().toISOString().split('T')[0]}.csv`;
    document.body.appendChild(a);
    a.click();
    document.body.removeChild(a);
    window.URL.revokeObjectURL(url);
}

// Data import
function importFromCSV(file) {
    return new Promise((resolve, reject) => {
        const reader = new FileReader();
        
        reader.onload = function(e) {
            try {
                const csv = e.target.result;
                const lines = csv.split('\n');
                
                if (lines.length < 2) {
                    reject(new Error('CSV file is empty or has no headers'));
                    return;
                }
                
                const headers = lines[0].split(',').map(h => h.trim());
                const data = [];
                
                for (let i = 1; i < lines.length; i++) {
                    if (lines[i].trim() === '') continue;
                    
                    const values = lines[i].split(',');
                    const row = {};
                    
                    for (let j = 0; j < headers.length; j++) {
                        let value = values[j] || '';
                        // Remove quotes if present
                        if (value.startsWith('"') && value.endsWith('"')) {
                            value = value.substring(1, value.length - 1);
                        }
                        row[headers[j]] = value.trim();
                    }
                    
                    data.push(row);
                }
                
                resolve(data);
            } catch (error) {
                reject(error);
            }
        };
        
        reader.onerror = function() {
            reject(new Error('Error reading file'));
        };
        
        reader.readAsText(file);
    });
}

// Search functionality
function searchTable(tableId, searchTerm) {
    const table = document.getElementById(tableId);
    if (!table) return;
    
    const rows = table.getElementsByTagName('tr');
    const searchLower = searchTerm.toLowerCase();
    
    for (let i = 1; i < rows.length; i++) { // Start from 1 to skip header
        const row = rows[i];
        let text = '';
        
        // Get all cell text
        const cells = row.getElementsByTagName('td');
        for (let j = 0; j < cells.length; j++) {
            text += cells[j].textContent.toLowerCase() + ' ';
        }
        
        if (text.includes(searchLower)) {
            row.style.display = '';
        } else {
            row.style.display = 'none';
        }
    }
}

// Pagination helper
function paginate(items, page, perPage) {
    const totalPages = Math.ceil(items.length / perPage);
    const start = (page - 1) * perPage;
    const end = start + perPage;
    
    return {
        items: items.slice(start, end),
        currentPage: page,
        totalPages: totalPages,
        totalItems: items.length,
        hasNext: page < totalPages,
        hasPrevious: page > 1
    };
}

// Initialize tooltips
$(function () {
    $('[data-bs-toggle="tooltip"]').tooltip();
});

// Initialize popovers
$(function () {
    $('[data-bs-toggle="popover"]').popover();
});