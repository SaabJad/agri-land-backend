# Agri-Land Backend — README

## Overview

Agri-Land Backend is the **central AI-powered system** for a multi-platform farming assistant.

It serves **two clients using a single backend**:

### 🌐 Web Application (Unity + React)

* 3D farm visualization (Unity WebGL)
* Full farm management (React)
* AI insights + growth simulation
* Voice + image-based interaction

### 📱 Mobile Application (React Native / React Mobile)

* No Unity
* Lightweight farm management
* Image-based AI diagnosis
* Voice/text AI assistant
* Quick farm insights

---

## 🧠 Backend Role

The backend is the **single source of truth** for:

* Farms & plots
* Crop & soil data
* AI predictions (growth, disease, insects)
* Diagnosis sessions (AI conversations)
* Image processing
* User interactions (text + voice input)

It must be:

* frontend-agnostic
* stable and versioned
* scalable for AI workloads
* safe for future extensions

---

# 🏗️ System Architecture

```text id="arch_final"
Unity Web App     →\
React Web App      → →  BACKEND (FastAPI v1) → AI MODELS → DATABASE
React Mobile App   →/
```

---

## ⚙️ Core Design Principles

### 1. Single API Contract

* Fixed JSON structure for farms and plots
* No dynamic schema changes
* Versioned API: `/api/v1`

---

### 2. Backend owns intelligence

* AI models are triggered and managed by backend
* Clients never run AI logic directly

---

### 3. Separation of concerns

* API layer → endpoints
* Service layer → business logic
* AI layer → model execution
* DB layer → storage

---

### 4. Async AI processing

* Growth and weather computation runs in background
* Image diagnosis handled per request + session

---

# 📦 Main Data Flow

## 1. Farm Creation Flow

```text id="flow_1"
Unity / React Client
        ↓
POST /api/v1/farms
        ↓
Backend Validation (Pydantic)
        ↓
Database Storage (Farms + Plots)
        ↓
Store raw_input_json
        ↓
Trigger AI Computation (async)
        ↓
Return farm + plots + computed data
```

---

## 2. AI Computation Flow

* Triggered after farm creation
* Runs per plot
* Stores results in:

```text id="ai_storage"
plot_metadata.ai
```

Includes:

* growth stage
* weather data
* agronomy metrics (GDD, moisture, etc.)

---

## 3. Diagnosis Flow (Image + AI)

```text id="diag_flow"
Image Upload → AI Model → Prediction → Session Created → Q&A Loop → Confidence Update
```

---

# 📌 API Structure

## Base URL

```
/api/v1
```

---

## Core Endpoints

### Farms

```
POST   /farms
GET    /farms/{id}
PATCH  /farms/{id}
DELETE /farms/{id}
```

---

### Plots

```
PATCH  /plots/{id}
DELETE /plots/{id}
```

---

### Diagnosis (AI Image + Q&A)

```
POST /plots/{plot_id}/diagnosis
POST /diagnosis-sessions/{session_id}/messages
```

---

### Farm AI Assistant

```
POST /ai/farm-chat
```

This endpoint is separate from the image-diagnosis assistant.
It answers questions using the metadata that actually exists in the backend for:

* user
* farms
* plots
* diagnosis sessions/messages
* computed JSON metadata such as `plot_metadata.ai`

If a requested farm/plot field is missing, the assistant explicitly says the data is not available instead of inventing a value.

---

# 📊 Data Model Summary

## Farm

* external_farm_id (from Unity/React)
* name
* location (optional)
* dimensions (width, length)
* default_soil
* raw_input_json

---

## Plot

* external_plot_id
* position (x, y, z)
* dimensions
* crop data
* soil data
* status
* plot_metadata (AI results)

---

## AI Computed Data (inside plot_metadata)

```json id="ai_example"
{
  "ai": {
    "growth": {
      "stage": "V6",
      "confidence": 0.84,
      "daysSincePlanting": 42
    },
    "weather": {
      "tmax": 27.3,
      "tmin": 16.1,
      "rainfall": 3.2
    },
    "agronomy": {
      "gdd": 12.5,
      "cumulativeGdd": 410.7
    }
  }
}
```

---

## Diagnosis System

### diagnosis_sessions

Tracks full AI interaction lifecycle:

* initial prediction
* final prediction
* confidence evolution
* status

---

### diagnosis_messages

Stores:

* AI questions
* user responses
* language (en/ar/arabizi)

---

## Farm Assistant Context

The farm assistant builds context dynamically from the current SQLAlchemy models and JSON columns instead of assuming a fixed metadata schema.

Current grounded sources include:

* `users`
* `farms`
* `plots`
* `diagnosis_sessions`
* `diagnosis_messages`
* `farms.default_soil`
* `farms.raw_input_json`
* `plots.soil_details`
* `plots.crop_details`
* `plots.plot_metadata`

It also returns an internal list of available field paths so responses can stay grounded to what is really stored.

---

# 🧠 AI System

## Components

### 1. Growth Model

* calculates plant stage
* uses planting date + simulated/real data

---

### 2. Disease/Insect Detection

* image-based classification
* returns prediction + confidence

---

### 3. Conversational AI (Diagnosis)

* iterative Q&A loop
* improves confidence over time
* multilingual support

---

### 4. Farm-Aware AI Assistant

* routes farm/plot questions separately from diagnosis Q&A
* uses only current backend metadata for farm-specific answers
* labels general agronomy responses as general advice
* supports English, Arabic, Arabizi, and mixed input

---

## Farm Chat Example

Request:

```json
{
  "user_id": 1,
  "farm_id": 10,
  "plot_id": 20,
  "message": "What is the humidity for this plot?",
  "language": "en",
  "conversation_id": "conv-1"
}
```

Response:

```json
{
  "answer": "For plot P-1, the available value for `weather.humidity` is: 60.",
  "used_context_scope": {
    "user_id": 1,
    "farm_id": 10,
    "plot_id": 20,
    "diagnosis_session_id": null,
    "route": "farm"
  },
  "missing_fields": [],
  "sources": ["farms[0].plots[0].plot_metadata.ai.weather.humidity"],
  "available_fields": ["..."],
  "general_advice": false,
  "assistant_mode": "farm",
  "conversation_id": "conv-1",
  "metadata": {
    "llm_provider": "mock",
    "llm_model": "mock-farm-assistant",
    "mocked": true
  }
}
```

If a field is not stored, for example soil pH, the assistant should respond with a missing-data answer such as:

```text
I don't have soil pH data for this plot yet.
```

---

## LLM Environment Variables

Optional environment variables for the farm assistant:

* `LLM_PROVIDER`
* `LLM_MODEL`
* `LLM_API_KEY`
* `OPENAI_API_KEY`
* `ANTHROPIC_API_KEY`

If no API key is configured, the backend falls back to a safe mock LLM response so local development and demos still work.

---

# 🌍 Language Support

Supported:

* English (en)
* Arabic (ar)
* Arabizi
* Mixed input

Rules:

* store original text
* normalize only before AI processing

---

# 📁 Project Structure

```
app/
├── api/v1/          # REST endpoints
├── core/            # config, auth, db
├── models/          # SQLAlchemy models
├── schemas/         # Pydantic schemas
├── services/        # business logic
│   ├── ai/          # AI computation layer
│   ├── farms/       # farm logic
│   ├── diagnosis/   # AI conversation logic
├── utils/           # helpers
├── ml_models/       # AI models integration
├── main.py
```

---

# 🚀 Implementation Phases

## 🟢 Phase 1 — Core Backend (DONE/ACTIVE)

* Farm + Plot creation
* Pydantic schemas
* Database integration
* raw_input_json storage

---

## 🟡 Phase 2 — AI Computation Layer (DONE/ACTIVE)

* Growth stage prediction
* Weather simulation
* Background processing
* plot_metadata.ai storage

---

## 🔵 Phase 3 — Diagnosis System (NEXT)

* image upload endpoint
* AI classification (disease/insect)
* session + messaging system

---

## 🟣 Phase 4 — Multi-Client Stabilization

* unify Unity + React + Mobile API usage
* ensure consistent response format
* remove client-specific logic

---

## 🔴 Phase 5 — Production Hardening

* authentication (JWT)
* rate limiting
* caching (Redis)
* logging & monitoring
* performance optimization

---

# ⚠️ Critical Rules

* Backend must NOT depend on Unity or React
* AI must be modular and replaceable
* Never overwrite user-submitted data
* Keep computed data separate
* All clients use same API version

---

# 🎯 Final Goal

Build a **scalable AI-powered agricultural backend** that supports:

* 3D farm visualization (Unity WebGL)
* Web dashboard (React)
* Mobile AI assistant (React Native)
* Real-time AI insights and diagnosis
* Future ML model expansion

---

# 🧠 Summary

This backend is not just an API.

It is:

> the intelligence engine behind a multi-platform agricultural AI system

---
