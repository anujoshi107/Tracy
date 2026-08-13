# Start from a lightweight Python 3.11 environment. Configure Python appropriately for containers. Work inside /app. Copy and install Tracy's Python dependencies. 
# Copy the backend source code. Prepare directories for Chroma and uploaded documents. Declare port 8000 as the backend port.
# When a container starts, launch Uvicorn and run the FastAPI application on port 8000.
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

COPY . .
RUN mkdir -p /app/data/chroma /app/app/uploads

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
