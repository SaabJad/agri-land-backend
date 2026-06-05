# Agri-Land Backend Progress Summary

## Project Vision
Agri-Land is an AI Farm Advisor platform. The primary feature is a natural language chatbot that advises farmers using live database context without hallucinating data. Unity consumes the backend farm state to generate 3D virtual farm visualizations.

---

## Current Status
- **Backend status**: Operational (FastAPI + SQLAlchemy + Alembic).
- **AI status**: Offline ML models for disease/insect classification are mocked; optional LLM integration (Gemini/OpenAI/Anthropic) is fully implemented with a safe fallback to deterministic replies.
- **Unity status**: Normalization endpoints implemented; Unity schemas use snake_case internally but deserialize/serialize camelCase aliases for the Unity client.
- **Test status**: All 66 tests (including legacy unit tests, integration tests, and Phase 3D tests) pass.
- **Migration status**: Database schemas are aligned up to revision `4a1c2d3e5f67`.

---

## Phase 1 – Stabilization
- **Completed items**:
  * Fixed `DEBUG` environment parsing.
  * Resolved the `farm_identifier` null bug.
  * Added farm identifier auto-generation/backfill logic.
- **Outcome**: A stable database layer and backend startup logic.

---

## Phase 2 – Unity Normalization
- **Completed items**:
  * Implemented Unity serializers to map internal snake_case variables to camelCase payloads expected by Unity.
  * Created Unity-focused GET routes for farms, plots, and layout details.
- **Outcome**: A standardized payload contract that ensures backend changes do not break the Unity frontend.

---

## Phase 3A – Mutation Consistency
- **Completed items**:
  * Added helpers to safely perform nested updates on farms and plots.
  * Partial updates automatically deep-merge nested JSON instead of overriding them.
  * Ensured structural Unity layout updates immediately mirror in all computed endpoints.
- **Outcome**: Safe and consistent mutations to farm structure and metadata.

---

## Phase 3B – AI Farm Advisor Foundation
- **Completed items**:
  * Created the `assistant_sessions` and `assistant_messages` tables.
  * Implemented conversational persistence.
  * Added a live farm context retrieval service.
  * Set up deterministic, strictly grounded responses when no LLM is used.
- **Outcome**: A persistent chatbot workspace grounded in real database context.

---

## Phase 3C – Assistant Tool Integration
- **Completed items**:
  * Added the assistant tool registry framework.
  * Wired the offline plant image diagnosis system as a callable assistant tool.
  * Created a multipart chat endpoint (`/chat/image`) to accept text queries + image uploads.
  * Stored image diagnosis tool results in the database under `assistant_messages.tool_calls_json`.
- **Outcome**: The assistant can process plant photo uploads, run ML classifications, and reference outputs in conversations.

---

## Phase 3D – Optional LLM Integration
- **Completed items**:
  * Created the `tool_registry.py` service declaring `image_diagnosis` as available and 4 future stubs as coming in Phase 4.
  * Created `llm_prompt_builder.py` which compiles a grounded system prompt forbidding hallucination, a compact serialized representation of the live farm context, and tool definitions.
  * Created `llm_provider.py` which abstracts calls to OpenAI, Anthropic, and Gemini (the latter uses a lazy import of `google-generativeai` with graceful error-catching).
  * Modified `assistant_service.py` to retrieve the last 10 messages of the conversation history in chronological order, build system instructions, call the LLM provider, and seamlessly fall back to deterministic response templates if provider configs/keys are missing or if calls fail.
  * Created 11 integration tests covering all provider paths, fallbacks, tool schemas, history limits, and endpoints.
  * Installed `google-generativeai` in the Python virtual environment and updated `requirements.txt`.
- **Outcome**: Optional, grounded LLM conversational support with zero-crash deterministic fallback protection.

---

## Important Endpoints

### Farms
* `POST /api/v1/farms` — Create a farm.
* `GET /api/v1/farms/{id}` — Get farm details.
* `PATCH /api/v1/farms/{id}` — Update farm.

### Plots
* `POST /api/v1/plots` — Create a plot.
* `PATCH /api/v1/plots/{id}` — Update plot.
* `DELETE /api/v1/plots/{id}` — Delete plot.

### Unity
* `GET /api/v1/unity/farms/{farm_id}` — Get Unity-compatible farm payload.
* `GET /api/v1/unity/farms/{farm_id}/computed` — Get computed data for Unity.
* `GET /api/v1/unity/farms/{farm_id}/full` — Get full layout + computed details.

### AI (Advisor Assistant)
* `POST /api/v1/ai/chat` — JSON endpoint for text-only assistant queries.
* `POST /api/v1/ai/chat/image` — Multipart endpoint for text + image uploads.
* `POST /api/v1/ai/farm-chat` — Legacy chat endpoint.

### Diagnosis
* `POST /api/v1/plots/{plot_id}/diagnosis` — Perform standalone plant image diagnosis.

### Detection
* `POST /api/v1/detection/crop` — Standalone crop object detection.

---

## Database & Migrations
- **Current Alembic Head**: `4a1c2d3e5f67` (Add assistant sessions and messages schema).
- **Important Migrations**:
  * `2f8c9b4d6a11` — Make farm identifier required.
  * `476a7bc33eba` — Phase 1 schema alignment.
  * `817e1653f790` — Add Unity fields to farm and plot.
  * `b80a3d3aad73` — Add diagnosis models.
  * `4a1c2d3e5f67` — Add assistant sessions and messages tables.

---

## Test Status
- **Total Passing Tests**: 66 tests.
- **Coverage Areas**:
  * Unity payloads and serialization.
  * Farm and plot mutations/consistency.
  * Deterministic advisor chat logic.
  * Standalone ML diagnosis and detection routes.
  * Phase 3C Assistant tool uploads and JSON logging.
  * Phase 3D LLM routing, prompting, history limits, and fallback paths.

---

## Known Technical Debt
- User intent detection uses keyword lookup instead of semantic classification or LLM intent parsing.
- Future tools (`weather_lookup`, `growth_stage_estimator`, etc.) are declared to the LLM as stubs with status `"coming in Phase 4"` but are not yet executable.
- The assistant is limited to single-turn executions (it cannot call multiple tools in loops or execute complex reasoning trajectories).

---

## Remaining Work
1. **Connect Phase 4 Stubs**: Implement backend functions for `weather_lookup`, `growth_stage_estimator`, `agronomy_calculator`, and `unity_scenario_builder`.
2. **Implement Agentic Loop**: Upgrade the assistant chat to support multi-turn autonomous tool invocation and reasoning.
3. **Voice Integration**: Connect Whisper voice speech-to-text to the advisor's chat endpoints.
4. **Intent Detection Upgrade**: Move from keyword-based matching to LLM-based intent parsing.

---

## Recommended Next Session
Verify environment configuration (`LLM_PROVIDER`, `GEMINI_API_KEY`, etc.) in `.env` to test active Gemini API integration live, then begin Phase 4 tool implementations.
