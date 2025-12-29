/**
 * Students Management JavaScript
 * Handles student CRUD operations, validation, and UI interactions
 */

// DOM Elements
let currentStudentId = null;

// Initialize event listeners
function initializeEventListeners() {
    // Student form validation
    const addStudentForm = document.getElementById('addStudentForm');
    const editStudentForm = document.getElementById('editStudentForm');
    
    if (addStudentForm) {
        addStudentForm.addEventListener('submit', validateStudentForm);
    }
    
    if (editStudentForm) {
        editStudentForm.addEventListener('submit', validateStudentForm);
    }
    
    // Student photo preview
    const photoInput = document.getElementById('photo');
    if (photoInput) {
        photoInput.addEventListener('change', previewPhoto);
    }
    
    // Student search and filter
    const searchInput = document.getElementById('searchInput');
    const searchButton = document.getElementById('searchButton');
    const filterDropdown = document.getElementById('filterDropdown');
    
    if (searchInput && searchButton) {
        searchButton.addEventListener('click', performSearch);
        searchInput.addEventListener('keypress', (e) => {
            if (e.key === 'Enter') {
                performSearch();
            }
        });
    }
    
    if (filterDropdown) {
        const filterItems = filterDropdown.querySelectorAll('.dropdown-item[data-filter]');
        filterItems.forEach(item => {
            item.addEventListener('click', (e) => {
                e.preventDefault();
                const filter = e.target.getAttribute('data-filter');
                applyFilter(filter);
            });
        });
    }
    
    // Student deletion
    const deleteButtons = document.querySelectorAll('.delete-student');
    deleteButtons.forEach(button => {
        button.addEventListener('click', (e) => {
            e.preventDefault();
            const studentId = button.getAttribute('data-id');
            const studentName = button.getAttribute('data-name');
            showDeleteConfirmation(studentId, studentName);
        });
    });
    
    // Export functionality
    const exportBtn = document.getElementById('exportBtn');
    if (exportBtn) {
        exportBtn.addEventListener('click', exportStudentsToCSV);
    }
    
    // Form auto-save (for edit form)
    if (editStudentForm) {
        setupAutoSave(editStudentForm);
    }
    
    // Student ID validation
    const studentIdInput = document.getElementById('student_id');
    if (studentIdInput) {
        studentIdInput.addEventListener('blur', validateStudentId);
    }
    
    // Email validation
    const emailInput = document.getElementById('email');
    if (emailInput) {
        emailInput.addEventListener('blur', validateEmail);
    }
    
    // Phone number formatting
    const phoneInput = document.getElementById('phone');
    if (phoneInput) {
        phoneInput.addEventListener('input', formatPhoneNumber);
    }
    
    // Bulk actions
    setupBulkActions();
}

// Validate student form
function validateStudentForm(event) {
    event.preventDefault();
    
    const form = event.target;
    const formData = new FormData(form);
    let isValid = true;
    const errors = [];
    
    // Required fields validation
    const requiredFields = ['student_id', 'first_name', 'last_name', 'email', 'course', 'year'];
    requiredFields.forEach(field => {
        const input = form.querySelector(`[name="${field}"]`);
        if (input && !input.value.trim()) {
            isValid = false;
            errors.push(`${field.replace('_', ' ')} is required`);
            highlightError(input, true);
        } else if (input) {
            highlightError(input, false);
        }
    });
    
    // Email validation
    const email = form.querySelector('[name="email"]');
    if (email && email.value.trim()) {
        const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
        if (!emailRegex.test(email.value.trim())) {
            isValid = false;
            errors.push('Please enter a valid email address');
            highlightError(email, true);
        } else {
            highlightError(email, false);
        }
    }
    
    // Student ID format validation
    const studentId = form.querySelector('[name="student_id"]');
    if (studentId && studentId.value.trim()) {
        const idRegex = /^[A-Za-z0-9\-_]+$/;
        if (!idRegex.test(studentId.value.trim())) {
            isValid = false;
            errors.push('Student ID can only contain letters, numbers, hyphens, and underscores');
            highlightError(studentId, true);
        } else {
            highlightError(studentId, false);
        }
    }
    
    // Year validation
    const year = form.querySelector('[name="year"]');
    if (year && year.value) {
        const yearValue = parseInt(year.value);
        if (yearValue < 1 || yearValue > 4) {
            isValid = false;
            errors.push('Year must be between 1 and 4');
            highlightError(year, true);
        } else {
            highlightError(year, false);
        }
    }
    
    if (!isValid) {
        showErrors(errors);
        return false;
    }
    
    // If all validations pass, submit the form
    form.submit();
}

// Highlight error field
function highlightError(input, hasError) {
    if (!input) return;
    
    if (hasError) {
        input.classList.add('is-invalid');
        input.classList.remove('is-valid');
    } else {
        input.classList.remove('is-invalid');
        input.classList.add('is-valid');
    }
}

// Show validation errors
function showErrors(errors) {
    // Remove existing error alerts
    const existingAlerts = document.querySelectorAll('.validation-alert');
    existingAlerts.forEach(alert => alert.remove());
    
    if (errors.length === 0) return;
    
    const alertDiv = document.createElement('div');
    alertDiv.className = 'alert alert-danger validation-alert';
    alertDiv.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        z-index: 9999;
        min-width: 300px;
        animation: slideIn 0.3s ease-out;
    `;
    
    let errorList = '<strong>Please fix the following errors:</strong><ul class="mb-0 mt-2">';
    errors.forEach(error => {
        errorList += `<li>${error}</li>`;
    });
    errorList += '</ul>';
    
    alertDiv.innerHTML = errorList;
    document.body.appendChild(alertDiv);
    
    // Auto remove after 5 seconds
    setTimeout(() => {
        if (alertDiv.parentNode) {
            alertDiv.remove();
        }
    }, 5000);
}

// Preview student photo
function previewPhoto(event) {
    const input = event.target;
    const previewContainer = document.querySelector('.student-photo-container') || 
                           document.querySelector('.student-photo');
    
    if (!previewContainer) return;
    
    if (input.files && input.files[0]) {
        const reader = new FileReader();
        
        reader.onload = function(e) {
            if (previewContainer.tagName === 'IMG') {
                previewContainer.src = e.target.result;
            } else {
                // Create image if container is not an img element
                const img = document.createElement('img');
                img.src = e.target.result;
                img.className = 'student-photo';
                img.style.maxWidth = '100%';
                previewContainer.innerHTML = '';
                previewContainer.appendChild(img);
            }
        };
        
        reader.readAsDataURL(input.files[0]);
        
        // Show file info
        const file = input.files[0];
        const fileInfo = document.createElement('div');
        fileInfo.className = 'text-muted small mt-2';
        fileInfo.textContent = `${file.name} (${formatFileSize(file.size)})`;
        
        const existingInfo = previewContainer.nextElementSibling;
        if (existingInfo && existingInfo.classList.contains('text-muted')) {
            existingInfo.remove();
        }
        
        previewContainer.parentNode.appendChild(fileInfo);
    }
}

// Format file size
function formatFileSize(bytes) {
    if (bytes === 0) return '0 Bytes';
    const k = 1024;
    const sizes = ['Bytes', 'KB', 'MB', 'GB'];
    const i = Math.floor(Math.log(bytes) / Math.log(k));
    return parseFloat((bytes / Math.pow(k, i)).toFixed(2)) + ' ' + sizes[i];
}

// Perform student search
function performSearch() {
    const searchInput = document.getElementById('searchInput');
    const searchTerm = searchInput.value.trim().toLowerCase();
    
    if (!searchTerm) {
        resetSearch();
        return;
    }
    
    const table = document.getElementById('studentsTable');
    const rows = table.querySelectorAll('tbody tr');
    let visibleCount = 0;
    
    rows.forEach(row => {
        const cells = row.querySelectorAll('td');
        let rowText = '';
        
        cells.forEach(cell => {
            rowText += cell.textContent.toLowerCase() + ' ';
        });
        
        if (rowText.includes(searchTerm)) {
            row.style.display = '';
            visibleCount++;
        } else {
            row.style.display = 'none';
        }
    });
    
    updateResultCount(visibleCount);
}

// Reset search
function resetSearch() {
    const searchInput = document.getElementById('searchInput');
    searchInput.value = '';
    
    const table = document.getElementById('studentsTable');
    const rows = table.querySelectorAll('tbody tr');
    
    rows.forEach(row => {
        row.style.display = '';
    });
    
    updateResultCount(rows.length);
}

// Apply filter to student list
function applyFilter(filter) {
    const table = document.getElementById('studentsTable');
    const rows = table.querySelectorAll('tbody tr');
    let visibleCount = 0;
    
    rows.forEach(row => {
        switch (filter) {
            case 'all':
                row.style.display = '';
                visibleCount++;
                break;
                
            case 'active':
                if (row.querySelector('.status-active')) {
                    row.style.display = '';
                    visibleCount++;
                } else {
                    row.style.display = 'none';
                }
                break;
                
            case 'inactive':
                if (row.querySelector('.status-inactive')) {
                    row.style.display = '';
                    visibleCount++;
                } else {
                    row.style.display = 'none';
                }
                break;
                
            case 'year1':
                if (row.cells[5] && row.cells[5].textContent.includes('1')) {
                    row.style.display = '';
                    visibleCount++;
                } else {
                    row.style.display = 'none';
                }
                break;
                
            case 'year2':
                if (row.cells[5] && row.cells[5].textContent.includes('2')) {
                    row.style.display = '';
                    visibleCount++;
                } else {
                    row.style.display = 'none';
                }
                break;
                
            case 'year3':
                if (row.cells[5] && row.cells[5].textContent.includes('3')) {
                    row.style.display = '';
                    visibleCount++;
                } else {
                    row.style.display = 'none';
                }
                break;
                
            case 'year4':
                if (row.cells[5] && row.cells[5].textContent.includes('4')) {
                    row.style.display = '';
                    visibleCount++;
                } else {
                    row.style.display = 'none';
                }
                break;
        }
    });
    
    updateResultCount(visibleCount);
    
    // Update dropdown button text
    const filterDropdown = document.getElementById('filterDropdown');
    const filterText = getFilterText(filter);
    filterDropdown.querySelector('.dropdown-toggle').textContent = `Filter: ${filterText}`;
}

// Get filter display text
function getFilterText(filter) {
    const filterMap = {
        'all': 'All',
        'active': 'Active',
        'inactive': 'Inactive',
        'year1': 'Year 1',
        'year2': 'Year 2',
        'year3': 'Year 3',
        'year4': 'Year 4'
    };
    
    return filterMap[filter] || 'Filter';
}

// Update result count display
function updateResultCount(count) {
    const resultCount = document.getElementById('resultCount') || 
                       document.querySelector('.card-footer span');
    
    if (resultCount) {
        resultCount.textContent = `Showing ${count} students`;
    }
}

// Show delete confirmation modal
function showDeleteConfirmation(studentId, studentName) {
    currentStudentId = studentId;
    
    const deleteModal = document.getElementById('deleteModal');
    const deleteStudentName = document.getElementById('deleteStudentName');
    const deleteForm = document.getElementById('deleteForm');
    
    if (deleteStudentName) {
        deleteStudentName.textContent = studentName;
    }
    
    if (deleteForm) {
        deleteForm.action = `/students/delete/${studentId}`;
    }
    
    // Show modal
    const modal = new bootstrap.Modal(deleteModal);
    modal.show();
}

// Export students to CSV
async function exportStudentsToCSV() {
    try {
        const response = await fetch('/api/students/export');
        
        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `students_${new Date().toISOString().split('T')[0]}.csv`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);
            
            showNotification('Students exported successfully', 'success');
        } else {
            throw new Error('Export failed');
        }
    } catch (error) {
        console.error('Export error:', error);
        showNotification('Failed to export students', 'error');
    }
}

// Validate student ID (check uniqueness)
async function validateStudentId() {
    const input = document.getElementById('student_id');
    if (!input || !input.value.trim()) return;
    
    const studentId = input.value.trim();
    
    try {
        const response = await fetch(`/api/students/check-id/${studentId}`);
        
        if (response.ok) {
            const data = await response.json();
            
            if (data.exists) {
                highlightError(input, true);
                showNotification('Student ID already exists', 'warning');
            } else {
                highlightError(input, false);
            }
        }
    } catch (error) {
        console.error('Validation error:', error);
    }
}

// Validate email format
function validateEmail() {
    const input = document.getElementById('email');
    if (!input || !input.value.trim()) return;
    
    const email = input.value.trim();
    const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
    
    if (!emailRegex.test(email)) {
        highlightError(input, true);
        showNotification('Please enter a valid email address', 'warning');
    } else {
        highlightError(input, false);
    }
}

// Format phone number
function formatPhoneNumber(event) {
    const input = event.target;
    let value = input.value.replace(/\D/g, '');
    
    if (value.length > 10) {
        value = value.substring(0, 10);
    }
    
    if (value.length >= 7) {
        value = `(${value.substring(0, 3)}) ${value.substring(3, 6)}-${value.substring(6)}`;
    } else if (value.length >= 4) {
        value = `(${value.substring(0, 3)}) ${value.substring(3)}`;
    } else if (value.length > 0) {
        value = `(${value}`;
    }
    
    input.value = value;
}

// Setup form auto-save
function setupAutoSave(form) {
    let autoSaveTimer;
    const autoSaveMessage = document.getElementById('autoSaveMessage') || 
                           createAutoSaveMessage();
    
    const inputs = form.querySelectorAll('input, textarea, select');
    inputs.forEach(input => {
        input.addEventListener('change', () => {
            clearTimeout(autoSaveTimer);
            autoSaveTimer = setTimeout(() => {
                autoSaveForm(form, autoSaveMessage);
            }, 2000);
        });
    });
}

// Auto-save form
async function autoSaveForm(form, messageElement) {
    const formData = new FormData(form);
    const studentId = form.getAttribute('action').split('/').pop();
    
    try {
        const response = await fetch(`/api/students/auto-save/${studentId}`, {
            method: 'POST',
            body: formData
        });
        
        if (response.ok) {
            messageElement.textContent = 'Auto-saved at ' + new Date().toLocaleTimeString();
            messageElement.className = 'text-success small';
            
            // Hide message after 3 seconds
            setTimeout(() => {
                messageElement.textContent = '';
            }, 3000);
        }
    } catch (error) {
        console.error('Auto-save error:', error);
        messageElement.textContent = 'Auto-save failed';
        messageElement.className = 'text-danger small';
    }
}

// Create auto-save message element
function createAutoSaveMessage() {
    const message = document.createElement('div');
    message.id = 'autoSaveMessage';
    message.className = 'text-muted small mt-2';
    message.style.fontStyle = 'italic';
    
    const form = document.querySelector('form');
    form.parentNode.appendChild(message);
    
    return message;
}

// Setup bulk actions
function setupBulkActions() {
    const selectAllCheckbox = document.getElementById('selectAll');
    const studentCheckboxes = document.querySelectorAll('.student-checkbox');
    const bulkActions = document.getElementById('bulkActions');
    const bulkDeleteBtn = document.getElementById('bulkDelete');
    const bulkExportBtn = document.getElementById('bulkExport');
    const bulkStatusSelect = document.getElementById('bulkStatus');
    
    if (selectAllCheckbox && studentCheckboxes.length > 0) {
        selectAllCheckbox.addEventListener('change', (e) => {
            studentCheckboxes.forEach(checkbox => {
                checkbox.checked = e.target.checked;
            });
            updateBulkActions();
        });
        
        studentCheckboxes.forEach(checkbox => {
            checkbox.addEventListener('change', () => {
                updateBulkActions();
                updateSelectAllCheckbox();
            });
        });
    }
    
    if (bulkDeleteBtn) {
        bulkDeleteBtn.addEventListener('click', performBulkDelete);
    }
    
    if (bulkExportBtn) {
        bulkExportBtn.addEventListener('click', performBulkExport);
    }
    
    if (bulkStatusSelect) {
        bulkStatusSelect.addEventListener('change', performBulkStatusUpdate);
    }
}

// Update bulk actions visibility
function updateBulkActions() {
    const bulkActions = document.getElementById('bulkActions');
    const selectedCount = document.querySelectorAll('.student-checkbox:checked').length;
    
    if (bulkActions) {
        if (selectedCount > 0) {
            bulkActions.style.display = 'block';
            bulkActions.querySelector('.selected-count').textContent = selectedCount;
        } else {
            bulkActions.style.display = 'none';
        }
    }
}

// Update select all checkbox
function updateSelectAllCheckbox() {
    const selectAllCheckbox = document.getElementById('selectAll');
    const studentCheckboxes = document.querySelectorAll('.student-checkbox');
    const checkedCount = document.querySelectorAll('.student-checkbox:checked').length;
    
    if (selectAllCheckbox) {
        selectAllCheckbox.checked = checkedCount === studentCheckboxes.length;
        selectAllCheckbox.indeterminate = checkedCount > 0 && checkedCount < studentCheckboxes.length;
    }
}

// Perform bulk delete
async function performBulkDelete() {
    const selectedIds = Array.from(document.querySelectorAll('.student-checkbox:checked'))
        .map(checkbox => checkbox.value);
    
    if (selectedIds.length === 0) return;
    
    if (!confirm(`Are you sure you want to delete ${selectedIds.length} student(s)?`)) {
        return;
    }
    
    try {
        const response = await fetch('/api/students/bulk-delete', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ student_ids: selectedIds })
        });
        
        if (response.ok) {
            showNotification(`${selectedIds.length} student(s) deleted successfully`, 'success');
            // Reload page after 1 second
            setTimeout(() => {
                window.location.reload();
            }, 1000);
        } else {
            throw new Error('Bulk delete failed');
        }
    } catch (error) {
        console.error('Bulk delete error:', error);
        showNotification('Failed to delete students', 'error');
    }
}

// Perform bulk export
async function performBulkExport() {
    const selectedIds = Array.from(document.querySelectorAll('.student-checkbox:checked'))
        .map(checkbox => checkbox.value);
    
    if (selectedIds.length === 0) return;
    
    try {
        const response = await fetch('/api/students/bulk-export', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ student_ids: selectedIds })
        });
        
        if (response.ok) {
            const blob = await response.blob();
            const url = window.URL.createObjectURL(blob);
            const a = document.createElement('a');
            a.href = url;
            a.download = `selected_students_${new Date().toISOString().split('T')[0]}.csv`;
            document.body.appendChild(a);
            a.click();
            document.body.removeChild(a);
            window.URL.revokeObjectURL(url);
            
            showNotification('Selected students exported successfully', 'success');
        } else {
            throw new Error('Bulk export failed');
        }
    } catch (error) {
        console.error('Bulk export error:', error);
        showNotification('Failed to export students', 'error');
    }
}

// Perform bulk status update
async function performBulkStatusUpdate(event) {
    const status = event.target.value;
    if (!status) return;
    
    const selectedIds = Array.from(document.querySelectorAll('.student-checkbox:checked'))
        .map(checkbox => checkbox.value);
    
    if (selectedIds.length === 0) {
        event.target.value = '';
        return;
    }
    
    try {
        const response = await fetch('/api/students/bulk-update-status', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
            },
            body: JSON.stringify({ 
                student_ids: selectedIds,
                status: status 
            })
        });
        
        if (response.ok) {
            showNotification(`Updated status for ${selectedIds.length} student(s)`, 'success');
            // Reload page after 1 second
            setTimeout(() => {
                window.location.reload();
            }, 1000);
        } else {
            throw new Error('Bulk update failed');
        }
    } catch (error) {
        console.error('Bulk update error:', error);
        showNotification('Failed to update student status', 'error');
    } finally {
        event.target.value = '';
    }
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

// Initialize on page load
document.addEventListener('DOMContentLoaded', () => {
    initializeEventListeners();
    
    // Add CSS animations
    const style = document.createElement('style');
    style.textContent = `
        @keyframes slideIn {
            from {
                transform: translateX(100%);
                opacity: 0;
            }
            to {
                transform: translateX(0);
                opacity: 1;
            }
        }
        
        .is-valid {
            border-color: #28a745;
            background-image: url("data:image/svg+xml,%3csvg xmlns='http://www.w3.org/2000/svg' width='8' height='8' viewBox='0 0 8 8'%3e%3cpath fill='%2328a745' d='M2.3 6.73L.6 4.53c-.4-1.04.46-1.4 1.1-.8l1.1 1.4 3.4-3.8c.6-.63 1.6-.27 1.2.7l-4 4.6c-.43.5-.8.4-1.1.1z'/%3e%3c/svg%3e");
            background-repeat: no-repeat;
            background-position: right calc(0.375em + 0.1875rem) center;
            background-size: calc(0.75em + 0.375rem) calc(0.75em + 0.375rem);
        }
    `;
    document.head.appendChild(style);
});

// Export functions for other scripts
window.studentsModule = {
    validateStudentForm,
    performSearch,
    applyFilter,
    exportStudentsToCSV,
    showNotification
};