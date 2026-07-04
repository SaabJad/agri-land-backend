# Agri-Land: Backend Engineering, AI Integration, and Voice Pipeline
## A Technical Report on Design Decisions, Experiments, and Implementation

**Author:** Jad Saab  
**Project:** Agri-Land — AI-Powered Agricultural Advisory Platform  
**Date:** June 2026  
**Branch:** `unity-backend-setup`

---

## Table of Contents

1. [Project Overview and Context](#1-project-overview-and-context)
2. [System Architecture](#2-system-architecture)
3. [Technology Stack Decisions](#3-technology-stack-decisions)
4. [Backend API Design and Evolution](#4-backend-api-design-and-evolution)
5. [Unity Integration — Schema Design and Payload Contract](#5-unity-integration--schema-design-and-payload-contract)
6. [Database Design and Schema Evolution](#6-database-design-and-schema-evolution)
7. [AI Detection Model — Experiments, Failures, and Final Solution](#7-ai-detection-model--experiments-failures-and-final-solution)
8. [The Chatbot and LLM Integration](#8-the-chatbot-and-llm-integration)
9. [Voice Pipeline — ASR, TTS, and the Full Round-Trip](#9-voice-pipeline--asr-tts-and-the-full-round-trip)
10. [Anti-Hallucination Architecture](#10-anti-hallucination-architecture)
11. [Challenges, Bugs, and Lessons Learned](#11-challenges-bugs-and-lessons-learned)
12. [Testing and Validation](#12-testing-and-validation)
13. [Summary and Outcomes](#13-summary-and-outcomes)

---

## 1. Project Overview and Context

Agri-Land is an AI-powered agricultural advisory platform designed to serve farmers through multiple client interfaces simultaneously: a Unity WebGL 3D farm visualization, a React web dashboard, and a React Native mobile application. The core vision was that a single backend should act as the "intelligence engine" — the single source of truth for all farm data, AI computations, conversational advisory, disease detection, and voice interactions.

My contribution covers the entire backend system: the FastAPI server, the database schema, the Unity data contract, the AI chatbot and LLM integration, the plant disease detection pipeline including model training experiments, and the voice pipeline encompassing automatic speech recognition (ASR) and text-to-speech (TTS). This report documents not only what was built and why, but also what was attempted, what failed, and the reasoning behind each pivot.

The project operates under a fundamental principle that shaped every technical decision: **the AI must never invent data**. If the farm record does not contain a particular measurement, growth stage, or weather reading, the system must say so explicitly rather than generate a plausible-sounding hallucination. This constraint turned out to be one of the most important architectural decisions in the entire system.

---

## 2. System Architecture

The architecture follows a strict separation of concerns. Three client applications — Unity, React web, and React Native — all consume a single versioned REST API served by a FastAPI backend. The backend is backed by a PostgreSQL relational database using asynchronous access through SQLAlchemy 2.0 and asyncpg, with Redis used for caching farm context between requests.

```
┌────────────┐    ┌────────────────┐    ┌─────────────────┐
│  Unity     │    │  React Web     │    │  React Native   │
│  (WebGL)   │    │  (Dashboard)   │    │  (Mobile)       │
└─────┬──────┘    └───────┬────────┘    └────────┬────────┘
      │                   │                       │
      └───────────────────┼───────────────────────┘
                          │ HTTP/REST /api/v1/
              ┌───────────▼──────────────┐
              │     FastAPI Backend       │
              │   (Uvicorn, async)        │
              ├───────────────────────────┤
              │  AI Advisor (Gemini LLM)  │
              │  Detection (YOLOv8m)      │
              │  Classification (ResNet)  │
              │  Voice (Whisper + TTS)    │
              └────────┬─────────────────┘
                       │
            ┌──────────┴──────────┐
            │                     │
     ┌──────▼──────┐    ┌────────▼──────┐
     │  PostgreSQL  │    │     Redis      │
     │   (primary)  │    │   (caching)    │
     └─────────────┘    └───────────────┘
```

All endpoints live under `/api/v1/` — a deliberate versioning strategy adopted from the start so that future clients using `/api/v2/` could coexist without breaking Unity or web clients already deployed.

---

## 3. Technology Stack Decisions

### 3.1 FastAPI over Django or Flask

The choice of FastAPI was driven by three factors. First, it is async-first by design, which is critical when the backend needs to await database queries, external LLM API calls, and voice transcription concurrently without blocking. Second, it generates OpenAPI (Swagger) documentation automatically from Pydantic schemas — this was invaluable when coordinating with the Unity team on the exact JSON contract. Third, Pydantic's alias system (`Field(alias="farmId")`) allows the API to accept Unity-formatted camelCase JSON and map it automatically to Python snake_case internals, eliminating a manual translation layer.

Flask was rejected because it is synchronous by default and async support in Flask is retrofitted rather than native. Django was rejected because its ORM is synchronous and its opinionated project structure would have required more adaptation effort than a greenfield FastAPI setup.

### 3.2 PostgreSQL over SQLite or MongoDB

PostgreSQL was selected for four reasons: JSONB column support, relational integrity with foreign keys and cascading deletes, native async support via asyncpg, and production-readiness for Railway deployment. SQLite was considered for early development but was dismissed because it does not support concurrent async writes and lacks the JSONB type, which was critical for storing the flexible Unity farm payload, crop details, soil configurations, and AI-computed metadata as structured JSON within relational rows. MongoDB was briefly considered for its native document storage but was rejected because the core data (users, farms, plots, sessions) has a well-understood relational structure, and forcing a document store onto a relational problem would have complicated queries and foreign key integrity.

### 3.3 SQLAlchemy 2.0 with asyncpg

SQLAlchemy 2.0 was chosen over raw SQL because it provides type-safe ORM models, Alembic migration management, and native async session support via `AsyncSession`. The combination of SQLAlchemy for schema definition and Alembic for migration versioning proved extremely valuable during the frequent schema evolution phases, where fields like `crop_type` (Enum) became `crop_details` (JSONB) without data loss.

### 3.4 Redis for Caching

Redis was introduced to cache farm context between AI advisor requests. When a farmer sends multiple messages in a session, rebuilding the entire farm context from the database on every request is wasteful. Redis stores the serialized farm context with a TTL so that repeated questions in a session do not re-query every plot, every diagnosis history entry, and every computed AI record from PostgreSQL each time.

### 3.5 Docker and Docker Compose

The entire development environment was containerized with Docker Compose from the start, running PostgreSQL and Redis as services alongside the FastAPI backend. This decision paid off when coordinating with other team members — the `docker-compose up` command gave every contributor the exact same environment without manual database setup.

---

## 4. Backend API Design and Evolution

### 4.1 The Initial Structure

The initial backend was a relatively simple CRUD server for farms and plots. The early endpoints were:

- `POST /api/v1/farms` — create a farm
- `GET /api/v1/farms/{farm_id}` — get a farm
- `PATCH /api/v1/farms/{farm_id}` — update a farm
- `DELETE /api/v1/farms/{farm_id}/plots/{plot_id}` — delete a plot

These early endpoints used synchronous SQLAlchemy sessions, which caused a critical bug discovered partway through development when the database layer was migrated to async. The bug manifested as `greenlet_spawn` errors — SQLAlchemy's async session was being used like a synchronous session, causing DB operations to silently fail or raise obscure runtime exceptions. The fix required rewriting every database query from `db.query(...).filter(...).first()` to `await db.execute(select(...))` and replacing `db.commit()` with `await db.commit()`. This was a significant refactor but a valuable lesson in async SQLAlchemy.

### 4.2 Unity-Specific Endpoint Separation

As the Unity integration requirements became clearer, a decision was made to create a dedicated `/api/v1/unity/farms/` route namespace rather than adapting the existing generic `/farms/` endpoints. The reasoning was that Unity required a specific payload contract — structured, computed, and full variants of the farm data — that was orthogonal to the generic CRUD operations used by the React web client. Mixing them into the same endpoints would have created confusing optional-parameter proliferation.

The Unity-specific endpoints are:

| Endpoint | Purpose |
|---|---|
| `POST /api/v1/unity/farms/?user_id=X` | Create farm + plots from Unity JSON |
| `GET /api/v1/unity/farms/?user_id=X` | List all farms for a user |
| `GET /api/v1/unity/farms/{farm_id}` | Structural layout only (no AI data) |
| `GET /api/v1/unity/farms/{farm_id}/computed` | AI-computed data only |
| `GET /api/v1/unity/farms/{farm_id}/full` | Both structural and computed |

The separation between the structural payload (farm dimensions, plot positions, crop types, soil details) and the computed payload (growth stage, weather, agronomy) was a deliberate design choice: Unity's 3D visualization needs the structural data immediately after farm creation, while the AI computations are triggered as background tasks and may not be ready yet. Returning them as separate endpoints avoids the client needing to parse partially-populated fields.

### 4.3 Phase-by-Phase API Evolution

The API grew through a series of defined phases, each adding a layer of capability without breaking existing endpoints:

**Phase 1 — Foundation**: Stabilized Pydantic schema validation, fixed `farm_identifier` null handling that was crashing response serialization, and established the first stable regression test suite.

**Phase 2 — Unity Integration**: Added the Unity-specific endpoint namespace, implemented the separation of structural vs. computed payloads, and ensured empty farms returned `plots: []` rather than `null`.

**Phase 3A — Farm/Plot Mutations**: Added PATCH endpoints with deep JSON merge — the critical design point being that partial updates to nested fields like `crop_details` or `soil_details` must not overwrite the existing JSON; instead they deep-merge at the field level. This prevented the common bug where sending `{"irrigation": {...}}` would wipe out `spacing` and `fertilization` from the existing record.

**Phase 3B — AI Advisor Sessions**: Added persistent `assistant_sessions` and `assistant_messages` tables, the `POST /api/v1/ai/chat` endpoint, intent detection, farm context snapshots stored alongside messages, and the deterministic grounded response system.

**Phase 3C — Image Diagnosis Tool**: Added `POST /api/v1/ai/chat/image` for sending both a plant photo and a text question in one request. The image is run through the detection pipeline, and the result is injected as a tool call result into the assistant message, then referenced in the natural language response.

**Phase 3D — LLM Provider Abstraction**: Introduced the Gemini integration behind a provider abstraction layer, with a deterministic fallback that guarantees the server never crashes due to a missing API key or an LLM failure.

---

## 5. Unity Integration — Schema Design and Payload Contract

### 5.1 The Data Contract Problem

Unity sends farm and plot data as a structured JSON payload with camelCase keys. The backend stores data in PostgreSQL with snake_case column names. Bridging these without a manual translation layer was the core schema engineering challenge.

The solution was Pydantic's `Field(alias=...)` decorator combined with `populate_by_name = True`. Every schema class accepts both the alias (Unity's camelCase) and the Python name (snake_case), so the same schema works for both incoming Unity JSON and internal Python code:

```python
class FarmSchema(BaseModel):
    farm_id: str = Field(alias="farmId")
    name: str
    location: Optional[LocationSchema] = None
    dimensions: DimensionsSchema
    default_soil: DefaultSoilSchema = Field(alias="defaultSoil")

    class Config:
        populate_by_name = True
```

Unity sends `farmId`, Pydantic maps it to `farm_id`, and the SQLAlchemy model stores it as `farm_identifier`. The mapping is unambiguous at every layer.

### 5.2 Nested Schema Hierarchy

The payload schema mirrors the nested structure Unity generates:

```
FarmCreateRequest
├── farm: FarmSchema
│   ├── farmId (string, e.g. "F001")
│   ├── name
│   ├── location: LocationSchema (optional)
│   │   ├── country, region, district
│   │   └── latitude, longitude
│   ├── dimensions: DimensionsSchema
│   │   ├── width, length, unit
│   └── defaultSoil: DefaultSoilSchema
│       └── type, state
└── plots: List[PlotSchema]
    └── each plot:
        ├── plotId (string, e.g. "P01")
        ├── position: PositionSchema (x, y, z)
        ├── dimensions: DimensionsSchema
        ├── soil: SoilSchema (optional, may use useDefault:true)
        ├── status (active/inactive)
        └── crop: CropSchema
            ├── type, variety, plantingDate
            ├── spacing: SpacingSchema (rowSpacingCm, plantSpacingCm)
            ├── irrigation: IrrigationSchema
            └── fertilization: FertilizationSchema
```

A particularly interesting edge case was the soil schema: Unity can send either `{"useDefault": true}` (plot inherits the farm's default soil) or `{"type": "CLAY", "state": "DRY"}` (plot-specific override). The `SoilSchema` handles this by making all fields `Optional` and using the alias `useDefault` → `use_default`. A `@model_validator` normalizes the `"meters"` vs `"m"` unit discrepancy that Unity was sending inconsistently.

### 5.3 ID Strategy — External vs. Internal

One of the most important design decisions was establishing a dual-ID strategy. Unity identifies farms as `"F001"` and plots as `"P01"` — human-readable string identifiers chosen by the Unity client. The backend generates its own auto-incremented integer primary keys. Both are stored:

- `Farm.farm_identifier` — Unity's `farmId` (string, stored as-is)
- `Farm.id` — PostgreSQL auto-increment (integer, used for foreign keys)
- `Plot.external_plot_id` — Unity's `plotId`
- `Plot.id` — PostgreSQL auto-increment

The farm creation response returns both: `{"farm_id": 7, "farm_identifier": "F001", "plots": [...]}`. Unity uses the internal integer ID for subsequent API calls (which is stable and faster for lookups), while human-readable identifiers are used in AI context serialization so the LLM can refer to plots as "P01" rather than "7".

### 5.4 Raw Payload Preservation

Every incoming Unity payload is stored verbatim in `Farm.raw_input_json`. This was an intentional safety net: if the schema evolves, or if a client-side field was inadvertently stripped during Pydantic validation, the original payload is always recoverable. It also serves as an audit log.

### 5.5 Background AI Computation After Farm Creation

After a farm is successfully created and committed to the database, background tasks are triggered for each plot:

```python
for p_data in plot_response_data:
    background_tasks.add_task(compute_plot_ai_data, p_data["id"])
```

FastAPI's `BackgroundTasks` mechanism runs these after the HTTP response is returned, so farm creation feels instant to Unity while growth stage estimation, weather simulation, and agronomy computation proceed asynchronously. Results are written into `plot.plot_metadata["ai"]`.

---

## 6. Database Design and Schema Evolution

### 6.1 The Initial Schema (and Its Problems)

The initial database schema was designed for a simple farm management CRUD application. The `Plot` model had an `area_sqm` float column, a `crop_type` Enum, a `soil_type` Enum, and a `planting_date` DateTime. This worked fine for a toy application but was fundamentally mismatched with the real-world Unity payload, which sends deeply nested crop details including spacing, irrigation schedule, fertilization history, and more.

Storing all of this in rigid Enum columns was untenable. The required change was significant: replace the simple typed columns with JSONB columns.

### 6.2 The Schema Rewrite

The migration strategy was documented in `updates.md` before a single line of code was changed, ensuring the team understood the implications. The key changes were:

| Old Column | New Column | Reason |
|---|---|---|
| `crop_type` (Enum) | `crop_details` (JSONB) | Unity sends a full nested crop object |
| `soil_type` (Enum) | `soil_details` (JSONB) | Unity sends `{useDefault, type, state}` |
| `area_sqm` (Float) | `width`, `length`, `dimension_unit` | Unity sends separate dimensions |
| `address` (String) | `country`, `region`, `district` | Unity sends structured location |
| `total_area_sqm` | removed | Computed from width × length if needed |

The Alembic migrations for these changes were written and applied in sequence, preserving all existing data. Each migration was given a descriptive name: `phase_1_schema_alignment`, `unity_fields`, `diagnosis_models`, `farm_identifier_required`, `assistant_sessions`.

### 6.3 The Eight-Table Final Schema

By the end of development, the database comprised eight tables:

**users** — farmer accounts with email, hashed password, full name, and accessibility settings stored as JSON.

**farms** — farm records with both the Unity-provided `farm_identifier` (string) and the internal auto-increment `id`. Location, dimensions, and default soil are stored in flat columns and a JSONB column respectively. The full Unity payload is in `raw_input_json`.

**plots** — individual field parcels within farms. Each plot stores its Unity `external_plot_id`, 3D position coordinates, dimensions, and all crop and soil details in JSONB columns. AI-computed data lives in `plot_metadata["ai"]`, and chatbot memory in `plot_metadata["chatbot_memory"]`.

**diagnosis_sessions** — tracks a single image-based disease/pest diagnosis. Stores the initial ML prediction and confidence, the refined final prediction after user Q&A, and the status (pending → in_progress → completed → failed).

**diagnosis_messages** — individual messages within a diagnosis session, each with a role (user/ai/system), content, and language tag.

**assistant_sessions** — persistent AI Farm Advisor conversation sessions per user. Supports multiple named sessions with a status (active/closed).

**assistant_messages** — individual turns in an advisor session. Stores the role (user/assistant/system/tool), content, detected intent, a snapshot of the farm context at the time of the message, and any tool call results (e.g., image diagnosis results) in `tool_calls_json`.

**detection_logs** — logs every run of the YOLOv8 + ResNet detection pipeline with the image filename, whether corn was detected, confidence score, bounding box coordinates, and the full classification result JSON.

---

## 7. AI Detection Model — Experiments, Failures, and Final Solution

This section describes the most iterative and experimental part of the project: training and tuning the corn disease detection model. The journey went through four major experimental phases before converging on a final solution.

### 7.1 What the Model Needs to Do

The detection pipeline operates in two layers:

1. **Layer 1 — Corn Detection (YOLO)**: Given a farmer-uploaded photograph of their field, detect whether corn is present and extract the corn region as a cropped bounding box. This is necessary because the field image may contain soil, sky, equipment, or mixed crops — the classifier needs to see only the corn plant.

2. **Layer 2 — Disease/Pest Classification (ResNet18)**: Given the cropped corn region, classify whether it exhibits disease symptoms (Northern Leaf Blight, Gray Leaf Spot, Blight, Rust, etc.) or pest damage, and identify the specific condition.

The two-layer approach was a deliberate architectural choice: a single model trained to simultaneously detect corn AND classify the disease would require a specialized multi-task dataset. By separating detection from classification, each model could be trained on independently available datasets.

### 7.2 Experiment 1 — YOLOv8s with the First Dataset (~5,700 images, ~50 epochs)

**Dataset**: Sourced from Roboflow. The dataset contained approximately 5,700 images of corn crops, predominantly close-up macro shots of individual corn plants and leaves. The original dataset had four sub-classes distinguishing healthy corn from infected corn with various conditions. These were remapped to a single `class 0: corn` using a `remap_labels.py` script — the goal of Layer 1 is purely region extraction, not classification, so sub-class distinctions were irrelevant.

**Model**: YOLOv8s (small variant), chosen for its balance of speed and accuracy, trained for approximately 50 epochs.

**Results**:
- mAP50: `0.808` ✅
- Precision: `0.881` ✅
- Recall: `0.689` ❌

**Problem**: The model achieved good precision — when it detected corn, it was usually right. But the recall of `0.689` was unacceptably low: the model was failing to detect corn in a significant fraction of images. Analysis revealed the cause: the training dataset was almost entirely macro shots taken at close range. When farmers upload wide-angle field photos, aerial shots, or images taken from a standing position looking down at the crop, the model failed to recognize corn in those contexts. The model had learned to identify corn leaves up close but not corn plants from a distance.

**Conclusion**: The dataset was the bottleneck, not the model architecture. The solution had to involve a more diverse dataset.

### 7.3 Experiment 2 — YOLOv8s with a Merged Dataset (~17,700 images)

**Dataset**: Added a second dataset (`maize-detection-o1nck-5`) containing approximately 900+ images of wider field views, aerial perspectives, and distance shots. A `merge_datasets.py` script was written to combine the two datasets, handle filename collisions, and apply consistent label remapping across all 19,000+ label files. The merged dataset resulted in approximately 17,704 training images — a threefold increase.

**Model**: YOLOv8s (same small variant), same ~50 epochs.

**Results**: The recall improvement was marginal. The model still struggled with wide-angle detection despite the additional diverse images. The hypothesis was that the YOLOv8s architecture, while capable of learning the task, lacked the representational capacity to handle both close-up and wide-angle corn detection simultaneously with high recall. The small model's parameter count was the limiting factor, not the dataset size.

**Conclusion**: Model architecture upgrade required. This was the turning point that led to switching from YOLOv8s to YOLOv8m.

### 7.4 Experiment 3 — YOLOv8m with the First Dataset (~5,700 images, ~50 epochs)

**Decision**: Rather than continuing to iterate on dataset composition, the experiment was restructured to hold the dataset constant (the original 5,700-image dataset) and change the model architecture to YOLOv8m (medium variant). YOLOv8m has roughly twice the parameters of YOLOv8s, a deeper feature extraction network, and a larger model file (~50 MB vs ~22 MB). The trade-off is slower training time (~7-8 hours vs ~4 hours on an RTX 3060 6GB) and reduced batch size (4 instead of 8 to fit within 6GB VRAM).

A thermal management issue emerged during training: prolonged GPU computation on the RTX 3060 caused thermal throttling. A `CooldownCallback` was introduced in the training script to pause between epochs and allow GPU temperature to stabilize before proceeding.

**Results**:
- mAP50: improved toward `0.840`–`0.870`
- Precision: `0.880`–`0.910`
- **Recall: significantly improved**, clearing the `0.73`–`0.78` range

This was the breakthrough. YOLOv8m with the original dataset produced better recall than YOLOv8s with the larger merged dataset. The model's deeper architecture could represent the variance in corn appearance that the smaller model could not.

**Conclusion**: YOLOv8m with the original 5,700-image dataset was a strong candidate. This became the baseline model (v4 in the internal versioning).

### 7.5 Experiment 4 — YOLOv8m with a Third Additional Dataset

**Goal**: Test whether adding a moderately sized third dataset could push recall even further. The third dataset was intentionally chosen to be moderate in size — not as large as the merged dataset — to test whether quality and diversity of new images mattered more than raw volume.

**Results**: Recall did not improve meaningfully beyond the YOLOv8m + first dataset result. The addition of the third dataset produced comparable metrics without a clear uplift.

**Conclusion**: YOLOv8m trained on the original 5,700-image dataset with ~50 epochs was the best-performing configuration. The decision was made to use this model — saved as `corn_detector.pt` at approximately 52 MB — as the production model in the Agri-Land pipeline.

### 7.6 Final Model in Production

The final detection model is loaded once at startup (not per request) and used to process all incoming images:

```python
if _ML_AVAILABLE and os.path.exists(MODEL_PATH):
    model = YOLO(MODEL_PATH)
```

Detection runs on the resized 640×640 input, and bounding box coordinates are scaled back to the original image dimensions before returning results. Images that do not meet the confidence threshold (0.5) return `{"is_corn": False}`, and the classifier is not invoked. Only detections above threshold proceed to the ResNet18 classification stage.

Multiple specialist ResNet18 classifiers were trained for different condition categories: general disease symptoms (v2), pest-related symptoms (v3), blight/rust/gray-leaf-spot specialist (v4), and Northern Leaf Blight specialist (v5). An insect classifier (`best_insect_model_v3.pt`) handles the pest identification path. All models use ImageNet mean/std normalization and 224×224 RGB input.

### 7.7 Graceful Degradation

Because the ML stack (PyTorch, OpenCV, Ultralytics) is heavy and may not be installed in all deployment environments, the detection module uses lazy imports and a mock fallback:

```python
try:
    import numpy as np
    import cv2
    from ultralytics import YOLO
    _ML_AVAILABLE = True
except ImportError:
    _ML_AVAILABLE = False
```

If ML dependencies are absent, the detection endpoint returns a mock result that maintains the correct JSON schema, allowing the rest of the system to function. This was critical during development phases where the ML stack was being set up independently of the API development.

---

## 8. The Chatbot and LLM Integration

### 8.1 Why an LLM Was Needed

The original diagnosis system was a rule-based conversational flow: upload an image, get a prediction, answer a series of predefined yes/no questions, receive a treatment recommendation. This worked for the narrow case of disease diagnosis but was not extensible to the broader farm advisory questions farmers ask: "When should I irrigate next?", "What is the current growth stage of my corn?", "Should I apply nitrogen fertilizer now?". A rule-based system would require enumerated rules for every conceivable question, which is intractable.

The solution was to route advisory questions through a large language model with carefully injected farm context — the farmer's actual crop types, planting dates, soil details, location, and computed growth data — so the LLM could reason about real data rather than hypothetical examples.

### 8.2 Why Gemini

Google's Gemini was chosen as the LLM provider for three specific reasons.

**Cost**: Gemini's API provides a free tier with sufficient quota for development and testing. OpenAI's GPT-4 requires paid API access from the first request. Anthropic's Claude API, while excellent, was also paid from the start. For a student project where development iteration is frequent and LLM calls are numerous, a free tier was practically essential. Gemini's free tier supported thousands of requests per day, which was more than sufficient.

**Documentation**: Google's `google-genai` Python SDK had clear, well-structured documentation for async usage, content generation configuration, and conversation history formatting. The async client (`client.aio.models.generate_content`) integrated cleanly with FastAPI's async event loop without requiring a thread executor.

**Implementation Simplicity**: The Gemini API uses a message format where conversation history is passed as a list of `{"role": "user"/"model", "parts": [{"text": "..."}]}` objects. This is straightforward to construct from the stored assistant message history and required no complex prompt formatting beyond prepending the system context to the first user message (Gemini does not accept a separate system role in its standard API; system content is prepended to the first user turn).

### 8.3 The Provider Abstraction

Rather than hardcoding Gemini throughout the codebase, a provider abstraction layer was built in `llm_provider.py`. The `LLM_PROVIDER` environment variable controls which provider is active:

- `deterministic` or `mock` — no LLM call; the assistant uses rule-based grounded responses (default and safe)
- `gemini` — calls the Gemini API; falls back to deterministic if the key is missing or the call fails

The invariant documented in the module is: **this module never raises an exception to the caller**. Any failure — missing API key, network timeout, empty response, unknown error — results in returning `None`, and the assistant service falls back to its deterministic response path. This guarantees the server never returns a 500 error because an LLM call failed.

```python
async def generate_farm_response(...) -> Optional[LLMProviderResult]:
    ...
    try:
        response = await client.aio.models.generate_content(...)
        answer = response.text.strip()
        if not answer:
            return None  # empty response → deterministic fallback
        return LLMProviderResult(answer=answer, provider="gemini", ...)
    except Exception as exc:
        log.warning("Gemini call failed: %s — falling back", exc)
        return None
```

The temperature is set to `0.2` — very low — to minimize creative improvisation and keep responses grounded to the provided farm context. The max output tokens is `1200`, enough for a substantive advisory answer but not so long that responses become overwhelming for a farmer.

### 8.4 Configuration

```
LLM_PROVIDER=gemini          # or deterministic
GEMINI_API_KEY=<key>
GEMINI_MODEL=gemini-2.0-flash
```

The model was initially set to `gemini-3.5-flash` in early development but updated to `gemini-2.0-flash` as the Gemini model family evolved. Both are fast, low-latency models suitable for conversational advisory; the 2.0 variant was preferred for its improved instruction-following on structured prompts.

### 8.5 Intent Detection

Before calling the LLM, the assistant service performs keyword-based intent detection on the incoming message. This lightweight classification step determines what kind of question the farmer is asking:

| Intent | Example Trigger Phrases |
|---|---|
| `image_diagnosis_request` | "what disease", "what's wrong with my plant" |
| `plant_problem` | "leaves turning yellow", "pest", "spots" |
| `irrigation_advice` | "when to water", "irrigation" |
| `fertilization_advice` | "nitrogen", "fertilizer", "when to apply" |
| `what_if_scenario` | "what if I", "what would happen" |
| `crop_planning` | "what to plant", "best crop" |
| `unity_visualization_request` | "show me", "visualize" |
| `farm_status` | "how is my farm", "farm status" |

If the intent is `plant_problem` or `image_diagnosis_request` but no image is attached, the response includes `requires_image: true` and a prompt for the farmer to use the `/ai/chat/image` endpoint. This prevents the LLM from speculating about disease conditions without visual evidence.

### 8.6 Conversation History

Every message is persisted in the `assistant_messages` table. When a new message arrives in an existing session, the prior messages (up to `LLM_HISTORY_LIMIT=10` turns) are loaded and passed to the LLM as conversation history. This allows the farmer to refer back to earlier topics ("what did you say about irrigation?") without the assistant losing context.

---

## 9. Voice Pipeline — ASR, TTS, and the Full Round-Trip

### 9.1 The Voice Vision

The voice feature was designed to allow farmers to interact with the AI Farm Advisor entirely by voice — speaking a question in English, Arabic, or Lebanese dialect, receiving an AI-generated answer, and hearing it spoken aloud. This is particularly important for accessibility: many farmers in the target regions may prefer voice over typing, and Arabic/Lebanese audio interaction reduces the barrier of keyboard language switching.

The implementation went through multiple iterations, each discovering practical limitations of the available libraries.

### 9.2 Automatic Speech Recognition — Whisper

For speech-to-text (ASR), OpenAI's Whisper was chosen via the `faster-whisper` library. Whisper is an open-source multilingual ASR model trained on 680,000 hours of multilingual audio, with strong performance on both English and Arabic. The `faster-whisper` implementation uses CTranslate2 for optimized CPU inference, making it viable on server hardware without a dedicated GPU.

The `base` model size was selected as a balance between accuracy and inference speed. Larger models (`small`, `medium`, `large`) offer higher accuracy but take longer to process audio, which is unacceptable in a conversational context. The `base` model provides good-enough Arabic and English recognition for agricultural advisory vocabulary.

```python
model = WhisperModel("base", device="cpu", compute_type="int8")
segments, _ = model.transcribe(
    audio_path,
    beam_size=5,
    language=whisper_language,  # "en", "ar", or None for auto-detect
)
text = " ".join(segment.text.strip() for segment in segments).strip()
```

A practical challenge with Whisper was the first-run model download. On the first invocation, Whisper downloads the model weights from Hugging Face (~145 MB for `base`). This download can timeout in production if the server is cold-started in an environment without caching. The warning messages from Hugging Face about missing `HF_TOKEN` were non-fatal but noisy — logged appropriately so operators could distinguish them from real errors.

**Lebanese Arabic handling**: Whisper does not have a separate language code for Lebanese Arabic (`leb`). When the `voice_language` is `leb`, the transcription hint is mapped to `ar` (Arabic) — Lebanese speakers use Arabic orthography and Whisper handles the dialectal variance well enough for the advisory use case. The LLM is then instructed separately to respond in Lebanese dialect.

**Fallback**: If `faster-whisper` fails for any reason (missing package, model download failure, audio format incompatibility), the code falls back to Google's Speech Recognition API via the `SpeechRecognition` library. This requires network access, but it reliably handles common audio formats and acts as a safety net.

```python
try:
    # Primary: faster-whisper
    from faster_whisper import WhisperModel
    ...
except Exception:
    # Fallback: Google Speech Recognition
    import speech_recognition as sr
    recognizer = sr.Recognizer()
    text = recognizer.recognize_google(audio, language=google_language)
```

### 9.3 The Three Voice Endpoints

Three progressively more capable voice endpoints were built:

**`POST /api/v1/ai/chat/voice`** — The simplest: accepts a pre-transcribed text `transcript` alongside a `voice_language` flag. The transcript is routed directly into the same advisor pipeline as a text message. This endpoint was built first as a foundation — it verifies that the advisor session, LLM provider, and response generation all work correctly before adding the complexity of audio processing.

**`POST /api/v1/ai/chat/voice/audio`** — Accepts a binary audio file upload (`multipart/form-data`) alongside the `user_id`, `voice_language`, and optional session context. The audio is transcribed using Whisper (or the Google fallback), and the transcript is fed into the advisor pipeline. The response is JSON containing the transcript, the AI answer, session metadata, and any suggested actions.

**`POST /api/v1/ai/chat/voice/audio/speak`** — The full voice round-trip. Audio in → transcript → AI answer → audio out. This endpoint returns a streaming `audio/mpeg` response rather than JSON, so the client receives synthesized speech directly. Two custom headers carry metadata: `X-Transcript` (the transcribed text, percent-encoded for HTTP header safety) and `X-Session-Id`.

### 9.4 Text-to-Speech Evolution

The TTS component went through the most iterations of any part of the voice pipeline, as multiple libraries were tried before a working solution was established.

**Attempt 1 — pyttsx3**: The initial TTS solution was `pyttsx3`, a local text-to-speech library that uses the operating system's built-in TTS engine (SAPI on Windows, NSSpeechSynthesizer on macOS). It was selected for its simplicity — no API key, no network call, no external service. The critical flaw was Arabic support: `pyttsx3` with Windows SAPI does not support Arabic voices by default, and even when an Arabic voice was installed, the quality was robotic and unintelligible. It was retained for English fallback but abandoned as the primary Arabic TTS.

**Attempt 2 — edge-tts**: Microsoft's Edge TTS was tried next. The `edge-tts` library accesses Microsoft's cloud TTS engine (the same one used in Edge browser's read-aloud feature) without requiring an API key, using an undocumented websocket protocol. Voice quality was dramatically better than pyttsx3 — particularly the Arabic voice `ar-EG-SalmaNeural`, which produced natural, clear Egyptian Arabic speech. Lebanese Arabic maps to the Egyptian Arabic voice for practical reasons (there is no Microsoft Neural voice specifically for Lebanese dialect at the time of implementation).

The main challenge with `edge-tts` was its async nature — the `Communicate.save()` method is a coroutine, and calling it from within an async FastAPI handler that itself might already be running in a specific event loop required care:

```python
async def _create_tts_audio(self, text: str, audio_path: str, voice: str) -> None:
    import edge_tts
    communicate = edge_tts.Communicate(text=text, voice=voice)
    await communicate.save(audio_path)
```

`edge-tts` became the primary TTS for the `VoiceAssistant.synthesize_speech_bytes()` method, used in the `/speak` endpoint's non-ElevenLabs path.

**Attempt 3 — ElevenLabs**: ElevenLabs was integrated as a premium TTS option, configurable via `ELEVENLABS_API_KEY`. ElevenLabs produces the most natural-sounding voice synthesis available but requires a paid API account. The integration was built as an optional first-try path: if the `ELEVENLABS_API_KEY` is configured, the `/speak` endpoint attempts ElevenLabs first; if it fails (or the key is absent), it falls through to the gTTS fallback.

```python
if settings.ELEVENLABS_API_KEY:
    try:
        client = ElevenLabs(api_key=settings.ELEVENLABS_API_KEY)
        audio_generator = client.text_to_speech.convert(
            voice_id=voice_id,
            text=clean_answer,
            model_id="eleven_multilingual_v2",
            voice_settings=VoiceSettings(stability=0.5, similarity_boost=0.75, ...)
        )
        audio_bytes = b"".join(audio_generator)
        audio_buffer = io.BytesIO(audio_bytes)
    except Exception as e:
        logger.warning(f"ElevenLabs TTS failed, falling back to gTTS: {e}")
```

The ElevenLabs model `eleven_multilingual_v2` was chosen because it supports Arabic synthesis, which most ElevenLabs models do not. The voice settings were tuned for a calm, professional advisory tone (stability 0.5, style 0.3) appropriate for agricultural guidance.

**Attempt 4 — gTTS (Google Text-to-Speech)**: The final fallback in the `/speak` endpoint is `gTTS` (Google Text-to-Speech), Google's simple cloud TTS library. It requires no API key (it uses the same text-to-speech infrastructure as Google Translate), supports both English (`lang="en"`) and Arabic (`lang="ar"`), and returns MP3 audio. It was chosen as the guaranteed fallback because it is reliable, widely available, and has no credential requirements:

```python
from gtts import gTTS
gtts_lang = _GTTS_LANG_MAP.get(voice_language, "en")
audio_buffer = io.BytesIO()
tts = gTTS(text=clean_answer, lang=gtts_lang)
tts.write_to_fp(audio_buffer)
```

The voice quality of gTTS is adequate for informational content but lacks the naturalness of edge-tts or ElevenLabs.

### 9.5 Markdown Stripping Before TTS

A subtle but important engineering detail: the AI advisor produces Markdown-formatted responses (headers with `#`, bullet points with `-`, bold text with `**`). These are appropriate for rendering in a chat UI but produce gibberish when read aloud by a TTS engine ("hashtag hashtag What to do next, asterisk asterisk Apply fungicide asterisk asterisk").

A `strip_markdown()` function was written to clean the AI response before TTS synthesis:

```python
def strip_markdown(text: str) -> str:
    text = re.sub(r'#{1,6}\s*', '', text)           # remove headers
    text = re.sub(r'\*{1,3}([^*]+)\*{1,3}', r'\1', text)  # remove bold/italic
    text = re.sub(r'`[^`]+`', '', text)              # remove code
    text = re.sub(r'^\s*[\*\-]\s+', '', text, flags=re.MULTILINE)  # remove bullets
    text = re.sub(r'\n{2,}', '. ', text)             # paragraph breaks → pauses
    text = re.sub(r'\n', ', ', text)                 # line breaks → commas
    return text.strip()
```

This produces clean prose suitable for TTS synthesis. Paragraph breaks become sentence-ending periods (natural pause), and line breaks become commas (brief pause between list items).

### 9.6 HTTP Header Safety for Arabic Transcripts

Another edge case discovered in testing: the `X-Transcript` response header needed to carry the transcribed Arabic text back to the client, but HTTP headers must be encodable as ISO-8859-1 (latin-1). Arabic characters are outside this range and would cause the server to raise an encoding error.

The solution was percent-encoding using `urllib.parse.quote` with a custom safe character set preserving all printable ASCII (so English text passes through unchanged) while encoding everything outside that range:

```python
_HEADER_SAFE = "".join(chr(c) for c in range(0x20, 0x7F))

headers={
    "X-Transcript": _urlquote(transcript, safe=_HEADER_SAFE),
    "X-Session-Id": session_id_out,
}
```

English transcripts remain human-readable in the headers; Arabic transcripts are safely percent-encoded.

---

## 10. Anti-Hallucination Architecture

### 10.1 The Core Problem with LLMs in Agricultural Advisory

Large language models are trained on vast amounts of text and will, by default, generate fluent and confident-sounding answers even when they have no factual basis. In a general-purpose chatbot this is annoying; in an agricultural advisory system it is potentially harmful. A farmer acting on a hallucinated "Your corn is in the V6 growth stage" when the backend actually has no growth data for that plot could make incorrect irrigation or fertilization decisions.

The anti-hallucination approach was therefore not an afterthought but a foundational design constraint, and it shaped the entire LLM integration architecture.

### 10.2 The System Prompt Contract

The LLM system prompt was written with explicit, numbered rules that the model is instructed to follow without exception:

```
STRICT GROUNDING RULES (MUST follow — no exceptions):
1. You ONLY use data from the FARM CONTEXT section below for farm-specific answers.
2. You NEVER invent crop types, plot names, plot IDs, measurements, dates, soil
   values, weather readings, or any farm quantities.
3. If a piece of information is missing from the FARM CONTEXT, say exactly:
   "I don't have that information in your farm records yet."
4. You do not fabricate weather data, growth stages, or agronomy values.
5. If the farmer asks about a plot or crop that is not in the FARM CONTEXT,
   say it does not appear in their current farm records.
6. General agronomic advice (not farm-specific) must be clearly labeled:
   "General advice: ..."
```

The temperature setting of `0.2` amplifies this: at very low temperature, the model strongly favors its most likely token predictions given the prompt, which are grounded completions rather than creative extrapolations.

### 10.3 Farm Context Serialization

Before each LLM call, the farmer's actual data is serialized from the database into a compact JSON structure and injected into the system prompt under the `FARM CONTEXT` section. Internal database IDs are stripped from this context (they are meaningless to the LLM), but agronomically meaningful fields are included:

```json
{
  "farmer": {"name": "Ahmad"},
  "farms": [{
    "farmId": "F001",
    "name": "North Field",
    "plots": [{
      "plotId": "P01",
      "crop": {"type": "corn", "plantingDate": "2026-03-15"},
      "computed": {"growth": {"stage": "V4", "daysSincePlanting": 42}},
      "latestDiagnosis": {"prediction": "Northern Leaf Blight", "confidence": 0.87}
    }]
  }]
}
```

If `computed` is empty (AI computation has not yet run, or failed), no computed section appears in the context. The model will then correctly respond: "I don't have growth stage data for plot P01 yet."

### 10.4 Deterministic Fallback

When the LLM provider returns `None` (deterministic mode, or any failure), the assistant service generates a response using a set of grounded response templates. These templates are keyed to the detected intent and pull data from the same farm context. They are intentionally conservative — they confirm what the system knows and decline to speculate on what it does not. This ensures a baseline quality floor even when the Gemini API is unavailable.

---

## 11. Challenges, Bugs, and Lessons Learned

### 11.1 The Async SQLAlchemy Migration Bug

One of the most disruptive bugs in the project was the async/sync SQLAlchemy mismatch. Early code used synchronous patterns (`db.query(...).filter(...).first()`) with an async session object, which caused silent failures and `greenlet_spawn has not been called` errors at runtime. The fix required touching every database access point across all endpoint files.

**Lesson**: When adopting SQLAlchemy 2.0 async, the team must commit to async patterns everywhere from day one. Mixing synchronous patterns into an async codebase causes errors that are difficult to diagnose because they do not always appear immediately — sometimes they only manifest under load or in specific query paths.

### 11.2 The `farm_identifier` Null Bug

After the schema migration added `farm_identifier` as a required column, existing database records that had been created before the migration had `NULL` in this column. Querying those records through the new Pydantic response schema caused validation crashes: Pydantic saw `None` where a required string was expected.

The fix was a two-part approach: an Alembic migration that backfilled all existing `NULL` farm identifiers with a generated value (e.g., `FARM-<id>`), and a `ensure_farm_identifier()` service function that generates a stable identifier whenever a farm is created or retrieved.

**Lesson**: When adding a NOT NULL column to an existing table with data, always write a backfill migration before applying the NOT NULL constraint. Running migrations in the wrong order breaks existing records.

### 11.3 The Unity Payload Schema Evolution

Unity's JSON payload evolved several times during development, adding new optional fields (irrigation schedule, fertilization details, the `useDefault` soil flag). Each addition required updating the Pydantic schemas and potentially the database models. The `raw_input_json` storage was invaluable during these transitions: even when the Pydantic schema did not yet cover a new field, the raw data was preserved in the database for later extraction.

**Lesson**: When building against a client-provided JSON format that is still evolving, always store the raw payload alongside the validated parsed fields. This gives a recovery path when the schema definition lags behind client updates.

### 11.4 `requirements-ml.txt` Version Conflicts

The ML stack (PyTorch, OpenCV, NumPy, Ultralytics) had significant version conflicts when installed together with the FastAPI core dependencies. Specifically, NumPy 2.x introduced breaking changes in the C API that caused OpenCV to fail, and certain versions of pandas conflicted with both NumPy and PyTorch. The solution was pinning specific versions in `requirements-ml.txt`:

```
numpy<2
opencv-python<4.13
```

These were split into a separate `requirements-ml.txt` file, intentionally separate from `requirements.txt`, so the core FastAPI backend can run in environments without the heavy ML stack. This is the graceful degradation strategy: the API starts and serves all non-ML endpoints regardless of whether PyTorch, OpenCV, and Ultralytics are installed.

### 11.5 edge-tts Async Event Loop Conflicts

The `edge-tts` library is fully asynchronous. When called from within certain FastAPI async contexts, it could conflict with the existing event loop, raising `RuntimeError: This event loop is already running`. The fix was to ensure `edge-tts` synthesis is always called with `await` from within the same event loop, not by calling `asyncio.run()` (which creates a new event loop and fails if one is already running in the current thread).

### 11.6 Google Gemini Package Deprecation

The original Gemini integration used the `google-generativeai` package. During development, Google announced the migration path to the newer `google-genai` package with a different API surface. The code was updated to use `google-genai` (with `from google import genai`), but this resulted in deprecation warnings in the test output. A full migration to the new package API was documented as remaining technical debt.

### 11.7 YOLO Training — Dataset Quality vs. Quantity

The model training experiments demonstrated clearly that dataset quality and diversity outweigh dataset size for object detection. The merged 17,700-image dataset with YOLOv8s performed worse than the original 5,700-image dataset with YOLOv8m, because the model architecture change had more impact than the dataset size increase. The additional images from the second dataset introduced more variance but without the model capacity to capture it.

**Lesson**: When recall is the primary bottleneck, consider the model architecture before expanding the dataset. More images are only useful if the model can represent the additional variance they introduce.

---

## 12. Testing and Validation

### 12.1 Automated Test Suite

A pytest test suite covering 66 tests was built across the following areas:

- Farm CRUD operations (create, read, update, delete)
- Plot updates with deep JSON merge verification
- Unity payload generation (structural and computed payloads)
- Assistant session creation and message persistence
- Intent detection (keyword matching accuracy)
- Farm context serialization (compact JSON output verification)
- Voice transcription/TTS helpers (with mocked audio)
- Detection pipeline (mock and real ML paths)
- LLM provider fallback (verifying deterministic fallback when Gemini is unavailable)
- Multi-language handling (English, Arabic, Lebanese routing)

All 66 tests pass consistently. Pydantic v2 deprecation warnings (class-based `Config`) remain as known technical debt but do not affect test outcomes.

### 12.2 Manual Integration Testing

Beyond automated tests, a comprehensive manual testing guide (`BACKEND_TESTING_GUIDE.md`) was written to document the exact `curl` and Swagger UI steps for testing each endpoint, including the Unity farm creation flow, the AI advisor chat flow, the image diagnosis flow, and the voice endpoints. This guide served as both a QA checklist and documentation for other team members integrating the backend.

### 12.3 Alembic Migration Validation

Each schema change was validated by running `alembic upgrade head` on both the development and a fresh database, verifying that:
- The migration applies without errors
- Existing data is not corrupted
- Indexes and foreign keys are correctly created
- Rollback (`alembic downgrade -1`) works cleanly

The current database state is at migration `4a1c2d3e5f67` (add_assistant_sessions), which is also the head revision, meaning all migrations are applied.

---

## 13. Summary and Outcomes

### 13.1 What Was Built

The backend contribution to Agri-Land encompasses:

| Component | Status | Key Metrics |
|---|---|---|
| FastAPI REST API | Complete | 25+ endpoints, `/api/v1` versioned |
| PostgreSQL schema | Complete | 8 tables, 6 Alembic migrations |
| Unity integration | Complete | Full farm+plot payload, structural/computed separation |
| AI Farm Advisor | Complete | Persistent sessions, intent detection, context grounding |
| Gemini LLM integration | Complete | With deterministic fallback, anti-hallucination prompt |
| Plant detection (YOLO) | Complete | YOLOv8m, 52MB model, `recall > 0.73` |
| Disease classification (ResNet18) | Complete | 5 specialist models, ~45MB each |
| Voice ASR (Whisper) | Complete | `faster-whisper base`, en/ar/leb support |
| Voice TTS | Complete | ElevenLabs → gTTS fallback, Arabic + English |
| Full voice round-trip | Complete | Audio in → transcript → AI → audio out |
| Test suite | Complete | 66 passing tests |
| Docker deployment | Complete | Railway-ready configuration |

### 13.2 Key Design Decisions That Held Up Well

**Provider abstraction with invariant fallback**: The decision to make the LLM provider layer return `None` on any failure rather than raise exceptions was correct. Gemini API calls have occasional failures and latency spikes; the deterministic fallback ensures the farmer always receives a response.

**Structural vs. computed payload separation**: Keeping Unity's structural layout separate from AI-computed data was correct. Unity retrieves the structure immediately after farm creation; computed data arrives moments later via background tasks. Merging them into one payload would have created race conditions.

**JSONB for flexible nested data**: Using PostgreSQL JSONB for `crop_details`, `soil_details`, and `plot_metadata` was the right choice. The crop data structure evolved significantly (adding irrigation, fertilization, spacing sub-objects), and none of these additions required schema migrations because they were always stored as arbitrary JSON.

**Lazy ML imports with mock fallback**: The pattern of importing PyTorch and OpenCV inside try/except and falling back to mock results allowed the API to start and serve non-ML endpoints in environments without the ML stack, which was valuable during early integration phases.

### 13.3 What Would Be Done Differently

**Async from day one**: The sync-to-async migration of SQLAlchemy sessions was painful and disruptive. Starting with `AsyncSession` everywhere from the first line of code would have avoided this.

**Whisper model caching**: Currently, Whisper loads the model on each transcription request from `VoiceAssistant()`. In production, this should be a module-level global loaded once at startup, similar to how the YOLO model is handled. Loading a 145MB model per request introduces unnecessary latency.

**YOLO dataset curation before quantity**: The most valuable lesson from the detection model experiments was that thoughtful dataset curation and model architecture selection matter more than raw image count. Starting with YOLOv8m and the original dataset, rather than scaling up the dataset first, would have reached the final result faster.

### 13.4 What Remains

The backend architecture is designed for future expansion in Phase 4:

- Real weather data integration (NASA POWER API is already referenced in `ai_computation.py`)
- Real agronomy calculations (GDD, ETc, nitrogen balance) to replace the simulated values
- Full tool dispatch automation where the LLM can call internal tools rather than responding in text to tool suggestions
- Gemini Live API for real-time streaming voice conversation (currently the voice pipeline is turn-based)
- Production authentication enforcement (JWT infrastructure exists but endpoints currently accept `user_id` directly)
- Rate limiting and API key management for multi-tenant deployment

---

*This report documents the technical contribution of Jad Saab to the Agri-Land project, including all backend systems, AI integration, detection model training experiments, and voice pipeline implementation. The work represents approximately six months of iterative development with multiple failed experiments, design pivots, and incremental refinement toward a production-capable system.*
