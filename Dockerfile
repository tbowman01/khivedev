# KhiveDev Docker Image
FROM python:3.11-slim

# Set working directory
WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    git \
    curl \
    build-essential \
    && rm -rf /var/lib/apt/lists/*

# Install uv for fast Python package management
RUN pip install uv

# Copy khivedev project
COPY khivedev /app

# Install dependencies
RUN uv pip install --system -e .[dev,all]

# Create directories for logs and data
RUN mkdir -p /tmp/khivedev \
    && mkdir -p /app/logs \
    && mkdir -p /app/data

# Expose port for Streamlit
EXPOSE 8501

# Set environment variables
ENV PYTHONPATH=/app/src
ENV KHIVEDEV_LOG_PATH=/tmp/khivedev_hook_events.log
ENV STREAMLIT_SERVER_HEADLESS=true
ENV STREAMLIT_SERVER_ENABLE_CORS=false
ENV STREAMLIT_SERVER_ENABLE_XSRF_PROTECTION=false

# Default command (can be overridden in docker-compose)
CMD ["streamlit", "run", "src/khivedev/frontend/streamlit_dashboard.py", "--server.port=8501", "--server.address=0.0.0.0"]