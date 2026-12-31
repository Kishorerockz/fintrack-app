# Frontend Build Stage
FROM node:20-alpine as frontend-build

WORKDIR /app

# Copy package files
COPY package*.json ./

# Install dependencies (including dev dependencies for build)
RUN npm ci

# Copy source files and configuration
COPY src ./src
COPY public ./public
COPY index.html ./
COPY vite.config.js ./
COPY jsconfig.json ./

# Build frontend for production
RUN npm run build

# Backend Stage
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements and install Python dependencies
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy ALL backend files (filtered by .dockerignore)
COPY . .

# Copy built frontend from frontend-build stage
COPY --from=frontend-build /app/dist ./static

# Create a non-root user for security
RUN groupadd -r appuser && useradd -r -g appuser appuser
RUN chown -R appuser:appuser /app

# Switch to non-root user
USER appuser

# Expose port
EXPOSE 5000

# Environment variables
ENV FLASK_APP=app_api.py
ENV PYTHONUNBUFFERED=1

# Run with gunicorn using the config file
CMD ["sh", "-c", "python migrate_postgres.py && gunicorn -c gunicorn.conf.py app_api:app"]
