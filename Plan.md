# Implementation Plan: Unity Integration & AI Architecture

This document translates the requirements from the official architecture document (`cgpt.md`) into an actionable implementation plan for our backend. The goal is to safely implement the new Unity data structures, the new AI pipelines, and the diagnosis system without breaking existing endpoints.

## Phase 1: Foundation (Schemas & API Entry Point)
**Priority:** Establish the exact data contract with Unity.
*   **Task 1.1: Create/Update Pydantic Schemas:** 
    *   Create nested Pydantic models (e.g., `LocationSchema`, `DimensionsSchema`, `CropSchema`, `SoilSchema`) that use `Field(alias="...")` to exactly match the Unity JSON keys (like `farmId`, `defaultSoil`) while keeping internal Python snake_case.
    *   Create `FarmCreateRequest` schema that accepts the full payload (farm object + plots array).
*   **Task 1.2: Create the Main Endpoint:**
    *   Implement `POST /api/v1/farms` endpoint to receive the new `FarmCreateRequest`.
    *   Implement validation to ensure required fields are present and optional fields default correctly.

## Phase 2: Core Storage (Database Models & Migrations)
**Priority:** Safely store the Unity data in the relational database.
*   **Task 2.1: Update `Farm` SQLAlchemy Model:**
    *   Add `external_farm_id` (String).
    *   Add flat columns for location (`country`, `region`, `district`, `latitude`, `longitude`).
    *   Add flat columns for dimensions (`width`, `length`, `unit`).
    *   Add `default_soil_json` (JSONB) and `raw_input_json` (JSONB).
*   **Task 2.2: Update `Plot` SQLAlchemy Model:**
    *   Add `external_plot_id` (String) and `status` (String).
    *   Update `crop_type` and `soil_type` to use JSONB columns: `crop_json` and `soil_json`.
    *   Ensure `plot_metadata` (JSONB) exists for future AI data.
*   **Task 2.3: Alembic Migrations:**
    *   Generate and apply Alembic migrations for these schema changes safely.
*   **Task 2.4: Save Logic:**
    *   Update the `POST /api/v1/farms` endpoint logic to physically save the Farm and its associated Plots to the database, including storing the exact `raw_input_json`.
    *   Return a structured, Unity-ready response.

## Phase 3: Computed AI (Growth & Weather)
**Priority:** Orchestrate background AI tasks after data entry.
*   **Task 3.1: Async AI Trigger:**
    *   Implement background tasks that trigger after successful farm/plot creation.
*   **Task 3.2: AI Computation:**
    *   Simulate or integrate the computation for `growth`, `weather`, and `agronomy` data based on the stored plot coordinates and crop details.
*   **Task 3.3: Storage:**
    *   Save these computed results back into the `Plot` table under `plot_metadata.ai`.

## Phase 4: Diagnosis System Pipeline (Images & Chat)
**Priority:** Build the infrastructure for the conversational image diagnosis feature.
*   **Task 4.1: Database Tables:**
    *   Create SQLAlchemy models for `DiagnosisSession` and `DiagnosisMessage`.
    *   Apply Alembic migrations.
*   **Task 4.2: Diagnosis Endpoint:**
    *   Create `POST /api/v1/plots/{plot_id}/diagnosis` endpoint.
    *   Implement `multipart/form-data` handling to securely receive and store the uploaded image.

## Phase 5: AI Integration (Disease/Insect Models)
**Priority:** Connect the ML models and interactive conversation loop.
*   **Task 5.1: Initial Prediction:**
    *   Integrate the ML models to process the image and generate the initial disease/insect prediction and confidence score.
*   **Task 5.2: Interactive Refinement Loop:**
    *   Implement the Q&A logic where the AI asks follow-up questions in the user's language (en, ar, arabizi).
    *   Store messages exactly as sent (no pre-storage normalization) in `DiagnosisMessage`.
    *   Update the `DiagnosisSession` confidence scores iteratively as the user answers.

## Golden Test Scenarios
Before deploying any phase, we must validate against these scenarios:
1.  **Flow 1:** Create a Farm with exactly 1 plot (verify validation, DB storage, and JSON structure).
2.  **Flow 2:** Create a Farm with multiple plots.
3.  **Flow 3:** Full Image upload + Diagnosis session loop.
