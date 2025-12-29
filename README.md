# Smart Attendance System

A comprehensive Python-based web application for automated attendance tracking using face recognition technology.

## Features

- **Multi-role Authentication**: Program Cell, Faculty, and Student roles
- **Face Recognition**: Automated student identification using uploaded photos
- **Student Management**: Add, edit, and manage student profiles
- **Attendance Tracking**: Mark attendance using classroom photos
- **Leave Management**: Student leave applications and approvals
- **Reports & Analytics**: Generate attendance reports and statistics
- **Mobile Responsive**: Works on all devices
- **API Support**: RESTful API for integration

## Technology Stack

- **Backend**: Flask (Python)
- **Database**: PostgreSQL
- **Face Recognition**: OpenCV, face_recognition library
- **Cache & Sessions**: Redis
- **Task Queue**: Celery
- **Web Server**: Gunicorn
- **Reverse Proxy**: Nginx
- **Containerization**: Docker & Docker Compose

## Quick Start

### Prerequisites

- Python 3.9+
- PostgreSQL 13+
- Redis 6+
- Docker & Docker Compose (optional)

### Installation

#### Option 1: Using Docker (Recommended)

```bash
# Clone the repository
git clone <repository-url>
cd smart-attendance-system

# Copy environment file
cp .env.example .env
# Edit .env with your configuration

# Start with Docker Compose
docker-compose up -d

# Access the application
# Web Interface: http://localhost:5000
# Default Admin: admin / admin123