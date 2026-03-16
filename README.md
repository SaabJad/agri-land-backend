# agri-land-backend
Backend API for Agri-Land virtual farm assistant - AI-powered farming support system

AI-powered farming assistance system with real-time 3D simulation, voice interaction, and explainable recommendations.


# Create venv
python -m venv venv

# Activate
# On macOS/Linux:
source venv/bin/activate
# On Windows:
venv\Scripts\activate


# Install Dependencies

pip install -r requirements.txt


# Setup Environment Variables

cp .env.example .env


docker-compose up -d postgres redis

# Verify they're running
docker-compose ps

# Run Database Migrations

alembic upgrade head


# Start Development Server

## Option 1: Run Locally (Manual)

Ensure the virtual environment is active and database is running (`docker-compose up -d postgres redis`).

```bash
uvicorn app.main:app --reload
```

Server runs at: http://localhost:8000

## Option 2: Run with Docker (Recommended)

Run the entire stack (Database, Redis, and Backend API) in containers:

```bash
docker-compose up --build
```

The API will be available at http://localhost:8000


**API Documentation:**
- Swagger UI: http://localhost:8000/api/docs
- ReDoc: http://localhost:8000/api/redoc
- OpenAPI JSON: http://localhost:8000/api/openapi.json

## 📁 Project Structure 
farm-assistant-backend/
├── app/
│   ├── api/v1/          # API endpoints
│   ├── core/            # Config, security, database
│   ├── models/          # SQLAlchemy models
│   ├── schemas/         # Pydantic schemas
│   └── services/        # Business logic
├── alembic/             # Database migrations
├── tests/               # Test files
├── docs/                # Documentation
│   └── api-spec.yaml    # OpenAPI specification
└── ml_models/           # ML training & models
# System Architecture
┌─────────────────┐
│   Web App       │  ← React + Unity WebGL
│   (Farmers)     │     - 3D Simulation
│                 │     - What-If Panel
└────────┬────────┘     - Excel Import
         │
         │ HTTPS/WebSocket
         ▼
┌─────────────────┐
│   Backend API   │  ← FastAPI (Python)
│                 │     - REST + WebSocket
│                 │     - JWT Auth
└────────┬────────┘     - Simulation Engine
         │              - ML Serving
         │
    ┌────┴────┬──────────┬─────────┐
    ▼         ▼          ▼         ▼
┌────────┐ ┌─────┐  ┌────────┐ ┌──────────┐
│Postgres│ │Redis│  │Weather │ │Azure     │
│        │ │     │  │API     │ │Speech    │
└────────┘ └─────┘  └────────┘ └──────────┘

         ▲
         │ HTTPS
         │
┌─────────────────┐
│   Mobile App    │  ← React Native
│   (Farmers)     │     - Voice Input
│                 │     - Notifications
└─────────────────┘     - Quick Status

# Running Tests

pytest


# API Documentation

See `docs/api-spec.yaml` for the complete OpenAPI specification.

**Key endpoints:**
- `POST /api/v1/auth/register` - User registration
- `POST /api/v1/auth/login` - User login
- `GET /api/v1/farms` - List farms
- `POST /api/v1/farms/{id}/import-layout` - Import Excel layout
- `POST /api/v1/whatif/simulate` - Run what-if scenarios

# License

MIT License - see LICENSE file

