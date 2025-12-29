# Use Python 3.9 slim image
FROM python:3.9-slim

# Set environment variables
ENV PYTHONDONTWRITEBYTECODE=1
ENV PYTHONUNBUFFERED=1
ENV FLASK_ENV=production

# Set work directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    g++ \
    libgl1-mesa-glx \
    libglib2.0-0 \
    libsm6 \
    libxext6 \
    libxrender-dev \
    libpq-dev \
    curl \
    && rm -rf /var/lib/apt/lists/*

# Install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create upload directories
RUN mkdir -p app/uploads/profiles \
    app/uploads/classroom \
    app/uploads/medical_certificates \
    logs

# Set permissions
RUN chmod -R 755 app/uploads
RUN chmod -R 755 logs

# Create non-root user
RUN useradd -m -u 1000 flaskuser
RUN chown -R flaskuser:flaskuser /app
USER flaskuser

# Expose port
EXPOSE 5000

# Run the application
CMD ["gunicorn", "--config", "gunicorn_config.py", "run:app"]