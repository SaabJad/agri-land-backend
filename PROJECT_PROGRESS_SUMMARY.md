# Agri-Land Progress Summary

## Project Vision

- Agri-Land is an AI Farm Advisor platform.
- The primary experience is Farmer <-> AI Farm Advisor.
- The assistant uses live farm data from the backend database.
- Image diagnosis is a tool inside the advisor workflow.
- Unity consumes backend farm data as the source of truth.
- The AI must not invent farm data that is missing.

## Current Status

- Backend is stable enough for continued phased development.
- User, farm, plot, Unity, diagnosis, detection, voice, and AI advisor paths are present.
- Persistent AI advisor sessions and messages are implemented.
- Unity structural payloads and computed payloads are separated.
- Existing diagnosis and detection endpoints are preserved.

## Phase 1 Complete

- DEBUG parsing was stabilized.
- `farm_identifier` null handling was fixed.
- New farms receive stable farm identifiers.
- Existing null farm identifiers were backfilled through migration.
- Farm retrieval no longer triggers response validation crashes.
- Regression tests are present.

## Phase 2 Complete

- Unity-ready farm layout generation is implemented.
- `GET /api/v1/unity/farms/{farm_id}` is present.
- `GET /api/v1/unity/farms/{farm_id}/computed` is present.
- `GET /api/v1/unity/farms/{farm_id}/full` is present.
- Structural farm data remains separate from computed AI/agronomy data.
- Empty farms return `plots: []`.
- No fake computed agronomy values are generated.

## Phase 3A Complete

- Farm and plot mutation consistency helpers are present.
- Partial farm updates are supported.
- Partial plot updates are supported.
- Nested crop, soil, and metadata updates are deep-merged.
- Unity payloads stay consistent after farm/plot updates.
- Plot deletion is reflected in Unity payloads.

## Phase 3B Complete

- `assistant_sessions` persistence is present.
- `assistant_messages` persistence is present.
- `POST /api/v1/ai/chat` is present.
- Assistant conversations are persisted.
- Farm context snapshots are stored with messages.
- Deterministic grounded responses are available.
- Missing farm data is reported instead of invented.

## Phase 3C Complete

- Assistant image diagnosis tooling is present.
- `POST /api/v1/ai/chat/image` is present.
- Existing diagnosis endpoints are preserved.
- Existing detection endpoints are preserved.
- Diagnosis tool results are stored in assistant message tool call data.
- Plant-problem chat without an image returns `requires_image: true`.

## Phase 3D Complete

- Optional LLM provider abstraction is present.
- Deterministic fallback remains the safe default.
- OpenAI, Anthropic, and Gemini provider paths are present.
- Tool registry is present.
- Grounded prompt builder is present.
- Conversation history support is present.
- Missing or failing provider configuration falls back safely.
- No Phase 3D migration was needed.

## Important Endpoints

- `POST /api/v1/ai/chat`
- `POST /api/v1/ai/chat/image`
- `POST /api/v1/ai/farm-chat`
- `POST /api/v1/unity/farms/`
- `GET /api/v1/unity/farms/{farm_id}`
- `GET /api/v1/unity/farms/{farm_id}/computed`
- `GET /api/v1/unity/farms/{farm_id}/full`
- `POST /api/v1/plots/{plot_id}/diagnosis`
- `POST /api/v1/diagnosis-sessions/{session_id}/messages`
- `/api/v1/detection/*`
- `/api/v1/users/*`
- `/api/v1/farms/*`

## Current Test Status

- Full pytest was run successfully.
- `66 passed`.
- Warnings remain for Pydantic v2 class-based config.
- Warnings remain for deprecated `google-generativeai`.
- Warning remains for future Python 3.10 support in Google API dependencies.

## Current Migration Status

- Alembic current revision is `4a1c2d3e5f67`.
- Alembic head revision is `4a1c2d3e5f67`.
- Database migration state is current with head.

## Technical Debt

- Pydantic v2 deprecation warnings remain.
- Google Gemini package should eventually move from `google-generativeai` to `google-genai`.
- Some Arabic strings may still contain mojibake.
- Detection module cleanup is still pending.
- `ml_predictions.py` may be stale.
- Frontend, mobile, and Unity client usage has not been fully audited.
- Route cleanup is intentionally postponed until client usage is verified.

## Remaining Work

- Add richer assistant tool orchestration.
- Connect image diagnosis more deeply into advisor decision flows.
- Add real weather and agronomy tools.
- Add what-if scenario tooling.
- Improve multilingual assistant quality.
- Audit and clean stale routes only after client usage is known.
- Continue hardening production auth and authorization.

## Recommended Next Session

- Start Phase 4 planning around advisor tool orchestration.
- Prioritize weather lookup, agronomy calculations, and Unity scenario tools.
- Keep deterministic fallback and no-hallucination rules intact.
- Avoid deleting legacy endpoints until React, React Native, and Unity usage is audited.
