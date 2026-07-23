# DeskNotes Server — Dockerfile
FROM python:3.10-slim

WORKDIR /app

# Copy only what's needed for the server
COPY server/ ./server/
COPY frontend/ ./frontend/

# Expose the DeskNotes API port
EXPOSE 8765

# Default command
CMD ["python", "server/main.py", "--port", "8765"]
