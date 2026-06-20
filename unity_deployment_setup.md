# Backend Deployment & Setup Guide (for Unity Teammate)

> **Verified directly from actual codebase configuration.** Last audit: June 20, 2026.

---

## 1. Repo Access
The code is already in a GitHub repository:
```
https://github.com/SaabJad/agri-land-backend
```
> 👤 **Action for you (the project owner):** Add your teammate as a collaborator on GitHub settings so they can pull the latest changes.

---

## 2. Secrets Audit
- **Status:** ✅ Clean. No Gemini (`GEMINI_API_KEY`) or ElevenLabs (`ELEVENLABS_API_KEY`) API keys are hardcoded in the `.py` files.
- All service modules read keys dynamically from the environment via the unified config layer (`app/core/config.py`).
- The `.env` file is in the `.gitignore` so your private credentials won't be pushed.

---

## 3. Environment Variables (`.env.example`)
An updated `.env.example` has been created in the root of the repository. Here is the configuration template:

```env
# Application Configuration
DEBUG=true
APP_NAME="Agri-Land API"
APP_VERSION=1.0.0

# Database Configuration
POSTGRES_USER=postgres
POSTGRES_PASSWORD=your_secure_password_here
POSTGRES_DB=agri_land
POSTGRES_HOST=localhost
POSTGRES_PORT=5432

# Security (Generate with: openssl rand -hex 32)
SECRET_KEY=generate_your_own_hex_key_here

# CORS Origins (comma-separated list)
CORS_ORIGINS=http://localhost:3000,http://localhost:19006

# Redis Configuration (For cache, tasks if needed)
REDIS_URL=redis://localhost:6379

# AI/LLM Provider configuration
# Options: gemini | deterministic | mock
LLM_PROVIDER=deterministic
LLM_HISTORY_LIMIT=10

# External APIs
GEMINI_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-3.5-flash
ELEVENLABS_API_KEY=your_elevenlabs_api_key_here
NASA_POWER_API_URL=https://power.larc.nasa.gov/api/temporal/daily/point
```

---

## 4. ML Model Files (Weights)
- **Status:** ✅ Tracked in Git. You **do not** need to download model weights from external links; cloning the repo will download them automatically.
- **Total Weights Size:** **~277 MB**.
- **Memory Recommendation:** Since PyTorch will load these ResNet/YOLO weights into RAM, ensure the hosting server (e.g., Railway) has **at least 1GB - 2GB of RAM** allocated.

### File paths & sizes:

| Model | Path in Repo | File Size | Description |
|-------|--------------|-----------|-------------|
| **Corn Detector (YOLO)** | `ml_models/agri_ai_system/models/detection/corn_detector.pt` | ~52 MB | Used to crop the image around corn regions |
| **Symptom Classifiers (ResNet18)** | `ml_models/agri_ai_system/outputs/run_v2_more_epochs/best_model_v2.pt` | ~45 MB | Primary disease symptom classifier |
| | `ml_models/agri_ai_system/outputs/run_v3_finetune_from_v2/best_model_v3.pt` | ~45 MB | Pest-related specialist |
| | `ml_models/agri_ai_system/outputs/run_v4_merge_bcg/best_model_v4.pt` | ~45 MB | Blight/rust/gray-leaf-spot specialist |
| | `ml_models/agri_ai_system/outputs/run_v5_nlb/best_model_v5.pt` | ~45 MB | Northern Leaf Blight specialist |
| **Insect Classifier (ResNet18)** | `ml_models/agri_ai_system/outputs/insect_classifier_v3/best_insect_model_v3.pt` | ~45 MB | Insect pest classifier |

---

## 5. Command to Run & Python Version

### Python version targeted:
- Target version: **Python 3.10.x** (runs on Python 3.10.11 locally).

### Commands to run:

To start the API development server locally (with hot-reloading):
```bash
uvicorn app.main:app --reload --host 0.0.0.0
```
Or directly through python:
```bash
python app/main.py
```

For production deployment (e.g. Railway):
```bash
uvicorn app.main:app --host 0.0.0.0 --port $PORT
```

---

## 6. Database Schema Initialization & Migrations

You have two ways to build/update the database:

### Option A: Automatic Creation (Development)
If `DEBUG=true` is set in your `.env` file, the app automatically checks and creates all tables on startup via `await init_db()` in `app/main.py`. This is perfect for a fast local setup against a fresh DB.

### Option B: Alembic Migrations (Production/Stable)
Alembic migrations are configured. Run this to apply all database updates sequentially:
```bash
alembic upgrade head
```
This is the recommended method on cloud platforms like Railway where you deploy alongside a managed Postgres database.
