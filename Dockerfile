FROM python:3.11-slim

WORKDIR /app

# Copy dependency spec first (layer cache optimization)
COPY pyproject.toml .

# Install pinned dependencies
RUN pip install --no-cache-dir numpy==1.26.4 pandas==2.2.2 pytest==8.2.0

# Copy source
COPY . .

# Default: run simulation + tests
CMD ["sh", "-c", "pytest tests/ -v && python main.py"]
