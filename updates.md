# Required Schema Updates (Phase 1)

Based on the frontend data structure in `dataformat.md`, here is a detailed breakdown of what needs to be changed in our backend models and schemas. 

## 1. Farm Model Changes (`app/models/farm.py` & `app/schemas/farm.py`)

### Current State:
*   `id` (Integer)
*   `name` (String)
*   `location_lat` (Float), `location_lng` (Float), `address` (String)
*   `total_area_sqm` (Float)

### Required Updates:
*   **`farmId`**: The frontend sends a string like `"F001"`. We should probably keep our integer `id` as the primary key but add a `farm_identifier` (String) field to match their ID, or ensure the frontend uses our integer IDs.
*   **`location`**: The frontend sends a nested object `{"country": "...", "region": "...", "district": "...", "latitude": ..., "longitude": ...}`. 
    *   *Change:* We should replace `address` with `country`, `region`, and `district` string columns. We can use Pydantic aliases to map the nested `location` object to these flat database columns (or use a JSON column).
*   **`dimensions`**: The frontend sends `{"width": ..., "length": ..., "unit": "meters"}`.
    *   *Change:* We need to replace `total_area_sqm` with `width` (Float), `length` (Float), and `dimension_unit` (String) columns. We can calculate the area dynamically if needed.
*   **`defaultSoil`**: The frontend sends `{"type": "LOAMY", "state": "MOIST"}`.
    *   *Change:* Add a new `default_soil` column. Since it contains multiple fields, a `JSON` column in PostgreSQL is the best fit here to allow flexibility.

## 2. Plot Model Changes (`app/models/plot.py` & `app/schemas/farm.py`)

### Current State:
*   `plot_identifier` (String)
*   `position_x`, `position_y`, `position_z` (Float)
*   `soil_type` (Enum), `area_sqm` (Float)
*   `crop_type` (Enum), `planting_date` (DateTime)
*   `plot_metadata` (JSON)

### Required Updates:
*   **`plotId`**: Maps perfectly to our `plot_identifier`. We just need to ensure the Pydantic schema uses an alias `plotId` to accept the frontend key.
*   **`position`**: Frontend sends a nested object.
    *   *Change:* We can keep `position_x`, `position_y`, `position_z` in the database, but update the Pydantic schema to accept and parse the nested `{"x": ..., "y": ..., "z": ...}` object into these flat fields.
*   **`dimensions`**: Similar to the Farm model.
    *   *Change:* Replace `area_sqm` with `width`, `length`, and `dimension_unit`. 
*   **`soil`**: Frontend sends `{"useDefault": true/false, "type": "...", "state": "..."}`.
    *   *Change:* Replace the simple `soil_type` Enum with a `soil_details` `JSON` column to store this full object.
*   **`status`**: Frontend sends `"active"`.
    *   *Change:* Add a `status` (String or Enum) column.
*   **`crop`**: Frontend sends a deeply nested object including `type`, `variety`, `plantingDate`, `spacing`, `irrigation`, and `fertilization`.
    *   *Change:* Replace the current `crop_type` and `planting_date` fields with a single `crop_details` `JSON` column. This prevents us from creating 10+ new columns for every minor crop detail and keeps the DB schema clean.

## 3. Computed / AI Data 

### Current State:
We have a generic `plot_metadata` JSON column.

### Required Updates:
The frontend expects to store `growth`, `weather`, and `agronomy` data per plot. 
*   *Change:* We can easily store these nested objects directly inside the existing `plot_metadata` JSON column. Pydantic schemas will need to be updated to validate these specific nested structures (e.g., `plot_metadata.growth.stage`).

---

## Strategy Summary
To avoid breaking the backend:
1.  **JSON Columns:** We will heavily utilize PostgreSQL's `JSON` type for complex nested data (like `crop`, `soil`, `defaultSoil`) instead of creating dozen of new relational tables.
2.  **Pydantic Aliases:** We will use Pydantic's `alias` feature (e.g., `Field(alias="farmId")`) so the API can consume the exact JSON the frontend sends, while we store it using our snake_case Python conventions internally.
3.  **Alembic:** We will write an Alembic migration script to drop the old columns (`area_sqm`, `address`) and add the new ones (`width`, `length`, `crop_details`, etc.) safely.

---

## ✅ Implementation Log (Phase 1 Database / API Alignment)

**Step 1: Update Farm Database Model (`app/models/farm.py`)**
- Renamed `external_farm_id` to `farm_identifier`.
- Removed `address` and `total_area_sqm`.
- Renamed `unit` to `dimension_unit`.
- Renamed `default_soil_json` to `default_soil` (JSON column).

**Step 2: Update Plot Database Model (`app/models/plot.py`)**
- Removed `area_sqm` and added `dimension_unit`.
- Removed Enum `soil_type` and replaced it with a generic `soil_details` JSON column.
- Removed Enum `crop_type`, `crop_json`, `planting_date`, and `expected_harvest_date`, and replaced them with a single `crop_details` JSON column.

**Step 3: Update Pydantic Schemas (`app/schemas/farm.py`)**
- Added `alias` parameter to Pydantic Fields (e.g. `alias="farmId"`, `alias="defaultSoil"`).
- Implemented `@model_validator(mode='before')` to parse the nested frontend JSON payloads (like `location`, `dimensions`, and `position`) and automatically flatten them into the new root-level Python attributes prior to validation.

**Step 4: Database Migration (Done)**
- Successfully generated and applied the Alembic migration (`alembic upgrade head`) to update PostgreSQL.

---

## ✅ Implementation Log (Phase 3 Diagnosis System)

**Step 1: Create Diagnosis Database Models (`app/models/diagnosis.py`)**
- Created `DiagnosisSession` to track the state of an image analysis loop (initial prediction, final prediction, confidences, status).
- Created `DiagnosisMessage` to store the conversational Q&A loop (role, content, language) linked to a `DiagnosisSession`.
- Exposed these new models inside `app/models/__init__.py`.

**Step 2: Create Diagnosis Pydantic Schemas (`app/schemas/diagnosis.py`)**
- Added strict Pydantic schemas for `DiagnosisSession` and `DiagnosisMessage` to validate payload structures and serialize outgoing responses.

**Step 3: Database Migration (Done)**
- Generated and applied the `Phase 3 diagnosis models` Alembic migration to create `diagnosis_sessions` and `diagnosis_messages` tables in PostgreSQL.

**Step 4: Create API Endpoints (`app/api/v1/diagnosis.py`)**
- Created the core API endpoints for the Diagnosis workflow:
  - `POST /plots/{plot_id}/diagnosis`: Initializes a `DiagnosisSession` (with placeholders for the ML image bridging).
  - `POST /diagnosis-sessions/{session_id}/messages`: Accepts and stores user input (en/ar/arabizi) to drive the conversational AI flow.
- Successfully registered the `diagnosis.router` in the main `app/api/v1/__init__.py` file.

---

## 🐛 Bug Fix Log (Post-Review — 2026-05-05)

Found 4 runtime bugs during project review where Phase 1 schema changes were not propagated to existing files.

**Fix 1: `app/api/v1/unity_farms.py` — Stale Column Names**
- `external_farm_id` → `farm_identifier`
- `default_soil_json` → `default_soil`
- `unit` → `dimension_unit`
- `crop_json` → `crop_details`
- `soil_json` → `soil_details`
- Removed `area_sqm` assignment (column removed from DB)

**Fix 2: `app/services/ai_computation.py` — Stale Field Reference**
- `plot.crop_json` → `plot.crop_details`

**Fix 3: `app/api/v1/diagnosis.py` — Sync/Async Session Mismatch**
- Replaced `from sqlalchemy.orm import Session` with `AsyncSession`
- Replaced all `db.query(...).filter(...).first()` with `await db.execute(select(...))` pattern
- Replaced `db.commit()` / `db.refresh()` with `await db.commit()` / `await db.refresh()`

**Fix 4: `app/api/v1/farms.py` — Stale Fields in CRUD**
- Removed `address` and `total_area_sqm` from `create_farm` and `update_farm`
- Added `country`, `region`, `district`, `width`, `length`, `dimension_unit`, `default_soil`

**Verification:** All imports confirmed OK via Python import test (exit code 0).

---

## ✅ Unity Schema Alignment (2026-05-05)

Fully rewrote `app/schemas/unity.py` to exactly match `dataformat.md` payload structure.

**Changes made:**

**New Sub-Schemas Added:**
- `SpacingSchema`: `rowSpacingCm` → `row_spacing_cm`, `plantSpacingCm` → `plant_spacing_cm`
- `IrrigationSchema`: `method`, `lastIrrigationDate` → `last_irrigation_date`
- `FertilizationSchema`: `nitrogenLevel` → `nitrogen_level`
- `DefaultSoilSchema`: Farm-level soil (always has `type` + `state`)

**Updated Schemas:**
- `CropSchema`: `spacing`, `irrigation`, `fertilization` are now proper nested objects (not primitives)
- `SoilSchema`: Added `useDefault` alias → `use_default` (bool). All fields now `Optional` to support `{"useDefault": true}` with no type/state.
- `DimensionsSchema`: Auto-normalizes `"meters"` → `"m"` via `@model_validator`
- `PlotSchema`: Reordered fields to match Unity payload order: `position → dimensions → soil → status → crop`

**Verification:** Full end-to-end payload test with exact `dataformat.md` JSON — all fields parsed correctly (exit code 0).

---

## ✅ ML Pipeline Integration — Phase 5 (2026-05-07)

Connected the real `agri_ai_system` ML pipeline to the FastAPI diagnosis endpoint.

**Step 1: Created `app/services/ml_service.py`**
- Bootstraps `sys.path` with `ml_models/agri_ai_system/` before importing the pipeline modules (needed for their relative imports to resolve correctly).
- Saves uploaded image bytes to a secure `tempfile`, runs the full pipeline, cleans up the temp file in `finally`.
- Full pipeline flow:
  1. `detect_corn_only(image_path, plot_id)` → YOLOv8 corn detection, returns cropped region
  2. `classify_selected_model(crop, diagnosis_type)` → ResNet18 hybrid symptom/insect classifier
- Returns a clean, JSON-serializable dict: `status`, `label`, `confidence`, `type`, `top3`, `detection`, `message`.

**Step 2: Rewrote `app/api/v1/diagnosis.py`**
- `POST /plots/{plot_id}/diagnosis`:
  - Now accepts `multipart/form-data` with: `image` (file), `diagnosis_type` (symptom/insect), `language` (en/ar/arabizi).
  - Runs the ML pipeline in `asyncio.run_in_executor()` so it doesn't block the async event loop.
  - Falls back to a realistic mock if ML deps (torch/cv2/ultralytics) are not installed — backend stays testable without the ML environment.
  - Stores full ML output (`top3`, `source`, `note`, `detection`) in `metadata_json`.
- Added `GET /diagnosis-sessions/{session_id}` to retrieve full session state + messages.

**Step 3: Verified**
- All imports pass cleanly (exit code 0).
- Mock fallback activates correctly when `cv2` is missing (as expected on this machine).
- Real ML will activate automatically once `torch`, `cv2`, and `ultralytics` are installed.

---
