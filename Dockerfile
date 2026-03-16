FROM python:3.11-slim

# Set working directory
WORKDIR /app

# No system dependencies needed:
# - asyncpg  : pure Python PostgreSQL driver (no libpq needed)
# - psycopg2-binary : bundles its own libpq statically
# - bcrypt   : ships prebuilt wheels for linux/amd64

# Copy requirements
COPY requirements.txt .

# Install Python dependencies
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Expose port
EXPOSE 8000

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]