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

# ML dependencies for the disease/insect detection endpoints (requirements-ml.txt also lists
# voice-feature packages — edge-tts/faster-whisper/pyttsx3/playsound/sounddevice — that are a
# separate, not-yet-requested feature and risk failing to install on a headless container with
# no audio device, so only the detection-relevant subset is installed here.
#
# torch/torchvision are installed from PyTorch's CPU-only index first: the default PyPI wheel
# pulls multi-gigabyte NVIDIA CUDA libraries that are useless on Railway's CPU-only containers
# and would bloat both image size and build time for no benefit. Installing the CPU build first
# means later installs (ultralytics depends on torch) see it already satisfied and don't try to
# replace it with the CUDA version.
#
# ultralytics depends on regular opencv-python (not -headless) itself, so pip installs it
# regardless of which opencv variant is requested explicitly — fighting that dependency
# resolution is fragile, so instead just install the system library opencv-python actually
# needs (libGL.so.1) directly. Standard fix for "ultralytics on a slim Debian image".
RUN apt-get update && apt-get install -y --no-install-recommends libgl1 libglib2.0-0 \
    && rm -rf /var/lib/apt/lists/*

RUN pip install --no-cache-dir torch torchvision --index-url https://download.pytorch.org/whl/cpu
RUN pip install --no-cache-dir ultralytics pillow "numpy<2" pyyaml

# Growth-stage tabular model (rf_v4.pkl is the only one actually loaded — xgboost is not
# installed since nothing in the code loads xgb_v4.pkl). Pure-Python/wheel packages, no CUDA or
# system libraries needed, unlike torch above. scikit-learn pinned to match the exact version
# the delivered .pkl was trained with (confirmed via InconsistentVersionWarning under 1.4.0).
RUN pip install --no-cache-dir scikit-learn==1.8.0 joblib==1.3.2

# Copy application code
COPY . .

# Expose port
EXPOSE 8000

# Run the application
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]