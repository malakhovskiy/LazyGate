# Use the official Python slim image for a lean production container
FROM python:3.10-slim

# Set environment variables to optimize Python runtime
ENV PYTHONUNBUFFERED=1 \
    PYTHONDONTWRITEBYTECODE=1

# Create and set the working directory
WORKDIR /app

# Copy requirements and install
COPY requirements.txt .

# Install dependencies in the container 
# (pynvml is kept but won't crash if nvidia-smi isn't mounted due to our mock_mode fallback)
RUN pip install --no-cache-dir -r requirements.txt

# Copy the remaining project files
COPY . .

# Expose the specific port the application runs on
EXPOSE 8000

# Start Uvicorn
CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "4"]
