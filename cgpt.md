# Plan.md — Backend Architecture & Unity Integration (Final Version)

## 0. Purpose of This Document

This document defines the **official backend contract and implementation plan** for integrating:

* Unity frontend (farm visualization + data entry)
* FastAPI backend (data validation + storage + AI orchestration)
* AI services (growth prediction, disease/insect detection)

The goal is:

> Accept Unity-generated farm JSON → store safely → compute AI insights → return structured results
> without breaking existing backend functionality.

---

# 1. System Overview

## 1.1 Main Components

### Frontend (Unity)

* Collects farm + plot data via guided UI
* Sends **one structured JSON payload**
* Requests AI analysis (growth, disease, insect detection)

### Backend (FastAPI)

* Validates incoming JSON (Pydantic)
* Stores structured + flexible data
* Triggers AI computations
* Manages diagnosis sessions
* Returns Unity-ready responses

### AI Layer

* Growth stage prediction
* Weather/agronomy estimation
* Disease / insect detection
* Conversational diagnosis system

---

# 2. API Versioning Strategy

All endpoints MUST use:

```
/api/v1/
```

This ensures:

* backward compatibility
* safe future upgrades
* no Unity breakage

---

# 3. Core Data Contract (Unity → Backend)

## 3.1 Required JSON Structure

### FARM

* farm.farmId
* farm.name
* farm.dimensions.width
* farm.dimensions.length
* farm.defaultSoil.type
* farm.defaultSoil.state

### PLOTS

Each plot:

* plots[].plotId
* plots[].position.x
* plots[].position.y
* plots[].position.z
* plots[].dimensions.width
* plots[].dimensions.length
* plots[].crop.type
* plots[].crop.plantingDate

---

## 3.2 Optional Fields

### Farm optional:

* farm.location

### Plot optional:

* plots[].crop.variety
* plots[].crop.spacing
* plots[].crop.irrigation
* plots[].crop.fertilization
* plots[].soil
* plots[].status

---

## 3.3 Strict Rule

> Field names are FIXED. No dynamic schema changes allowed.

---

# 4. ID Strategy

## 4.1 Rule

* Backend generates internal DB IDs
* Unity provides external identifiers only

### Example:

* farmId = "F001"
* plotId = "P01"

---

## 4.2 Storage Pattern

| Type             | Source  |
| ---------------- | ------- |
| internal_id      | backend |
| external_farm_id | Unity   |
| external_plot_id | Unity   |

---

## 4.3 Plot Operations Supported

* Create
* Update (PATCH)
* Delete

---

# 5. Submission Flow

## 5.1 Primary Flow (Unity → Backend)

### Endpoint

```
POST /api/v1/farms
```

### Payload

* farm object
* plots array

---

## 5.2 Backend Processing Steps

1. Receive JSON payload
2. Validate using Pydantic
3. Create farm record
4. Create plot records
5. Store raw_input_json
6. Trigger AI computation (async)
7. Save computed results
8. Return structured response

---

## 5.3 Update Flow (Future)

```
PATCH /api/v1/farms/{farm_id}
PATCH /api/v1/plots/{plot_id}
DELETE /api/v1/plots/{plot_id}
```

---

# 6. Pydantic Schema Design

## 6.1 Key Principles

* Match Unity JSON exactly using aliases
* Keep backend snake_case internally
* Use Optional fields for flexibility
* Enable safe parsing of nested structures

---

## 6.2 Schema Structure

### Core Schemas

* LocationSchema
* DimensionsSchema
* SoilSchema
* PositionSchema
* CropSchema
* FarmSchema
* PlotSchema
* FarmCreateRequest

---

## 6.3 Example Rule

```python
farmId → farm_id (alias mapping)
```

---

## 6.4 Validation Strategy

* Reject missing required fields
* Allow optional nested structures
* Normalize only before AI processing

---

# 7. Database Design

## 7.1 Farms Table

### Stored Fields

* id (internal)
* external_farm_id
* user_id
* name
* country / region / district
* latitude / longitude
* width / length / unit
* default_soil_json
* raw_input_json
* created_at
* updated_at

---

## 7.2 Plots Table

### Stored Fields

* id (internal)
* farm_id (FK)
* external_plot_id
* x / y / z
* width / length
* status
* crop_type
* crop_json
* soil_json
* plot_metadata
* created_at
* updated_at

---

## 7.3 JSON Usage Rules

| Field          | Purpose             |
| -------------- | ------------------- |
| crop_json      | full crop object    |
| soil_json      | soil configuration  |
| plot_metadata  | AI computed outputs |
| raw_input_json | full Unity payload  |

---

# 8. Computed Data System

## 8.1 AI Outputs

Each plot can receive:

* growth stage
* weather estimates
* agronomy metrics
* GDD values

---

## 8.2 Storage Location

Stored inside:

```
plot_metadata.ai
```

---

## 8.3 Example

```json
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
      "humidity": 63,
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

## 8.4 Important Rule

> Never overwrite user-provided data (crop_json, soil_json)

---

# 9. Diagnosis System (AI Conversation Layer)

## 9.1 Purpose

Supports:

* disease detection
* insect detection
* interactive AI Q&A refinement

---

## 9.2 Tables

### diagnosis_sessions

* id
* plot_id
* type (disease/insect)
* initial_prediction
* final_prediction
* confidence_initial
* confidence_final
* status
* confidence_history_json
* created_at
* updated_at

---

### diagnosis_messages

* id
* session_id
* sender (ai/user)
* message
* language
* created_at

---

## 9.3 Flow

1. Image uploaded
2. Initial AI prediction generated
3. Session created
4. AI asks follow-up questions
5. User responds
6. Confidence updates
7. Final result stored

---

# 10. Image Diagnosis API

## Endpoint

```
POST /api/v1/plots/{plot_id}/diagnosis
```

## Request Type

* multipart/form-data

## Fields

* image
* diagnosis_type (disease | insect)
* language (en | ar | arabizi)

---

## Flow

1. Store image
2. Run AI model
3. Create diagnosis session
4. Save initial prediction
5. Return:

   * prediction
   * confidence
   * first question (if needed)

---

# 11. Error Handling Standard

## Format

```json
{
  "success": false,
  "error": {
    "code": "VALIDATION_ERROR",
    "message": "Farm width is required.",
    "details": {}
  }
}
```

---

## Rules

* Backend logs technical details
* Frontend shows user-friendly messages
* All endpoints follow same format

---

# 12. Language Handling

Supported:

* English (en)
* Arabic (ar)
* Arabizi
* Mixed

---

## Rules

* Store original text exactly as sent
* Do NOT normalize before storage
* Normalize only before AI processing

---

# 13. Compatibility Strategy

## Mapper Layer

Convert Unity payload → internal backend format:

* farm.external_farm_id
* plots[]
* raw_input_json preserved

---

## Key Rule

> Never break existing endpoints during migration

---

# 14. AI Execution Strategy

## 14.1 Growth & Weather

* Triggered after farm creation
* Runs asynchronously
* Stored in plot_metadata.ai

---

## 14.2 Diagnosis AI

* Runs per image upload
* Session-based refinement
* Updates confidence iteratively

---

# 15. Implementation Phases

## Phase 1 — Foundation

* Pydantic schemas
* /api/v1/farms endpoint

## Phase 2 — Core Storage

* farms + plots tables
* raw_input_json storage

## Phase 3 — Computed AI

* growth + weather computation
* plot_metadata.ai

## Phase 4 — Diagnosis System

* sessions + messages
* image pipeline

## Phase 5 — AI Integration

* disease/insect models
* full Q&A refinement loop

---

# 16. Golden Test Scenarios

Before production:

### Flow 1

* Farm + 1 plot creation

### Flow 2

* Farm + multiple plots creation

### Flow 3

* Image upload + diagnosis session

Each must include:

* request JSON
* response JSON
* error case

---

# 17. Backend Priority Order

1. Pydantic schemas
2. POST /api/v1/farms
3. Save farm + plots
4. Store raw_input_json
5. Return Unity-ready response
6. Add computed AI data
7. Add diagnosis system

---

# Final Statement

This architecture ensures:

* Unity compatibility
* scalable AI integration
* safe database evolution
* separation of concerns
* future-proof API design
