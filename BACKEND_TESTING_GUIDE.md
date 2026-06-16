# Agri-Land Backend Testing Guide

## 1. Project Summary

- Agri-Land is an AI Farm Advisor platform.
- The main experience is Farmer <-> AI Farm Advisor.
- The backend database is the source of truth for farms, plots, crops, soil, irrigation, fertilization, computed data, and diagnosis history.
- Unity consumes backend-generated farm data through Unity-ready payload endpoints.
- Image diagnosis is a tool inside the assistant, not the main workflow.
- Voice chat supports English, Arabic, and Lebanese dialect through `en`, `ar`, and `leb`.
- Gemini is the preferred LLM provider, with deterministic fallback when Gemini is unavailable or not configured.

## 2. Completed Backend Phases

- Phase 1: stabilization, tolerant `DEBUG` parsing, `farm_identifier` generation, null backfill, and regression tests.
- Phase 2: Unity payload generation, Unity layout endpoint, computed payload endpoint, and structural/computed data separation.
- Phase 3A: safe farm/plot mutation consistency, nested JSON deep merge, partial updates, and Unity payload synchronization.
- Phase 3B: persistent AI assistant sessions/messages, live farm context retrieval, intent detection, and `POST /api/v1/ai/chat`.
- Phase 3C: image diagnosis tool integration, `POST /api/v1/ai/chat/image`, and preserved legacy diagnosis/detection flows.
- Phase 3D: optional LLM provider integration with Gemini/OpenAI/Anthropic and deterministic fallback.
- Voice foundation: `POST /api/v1/ai/chat/voice` with `en`, `ar`, and `leb`.

## 3. Environment Setup

- Gemini mode example:

```env
LLM_PROVIDER=gemini
GEMINI_API_KEY=YOUR_GEMINI_API_KEY_HERE
GEMINI_MODEL=gemini-3.5-flash
LLM_HISTORY_LIMIT=10
```

- Deterministic mode example:

```env
LLM_PROVIDER=deterministic
LLM_HISTORY_LIMIT=10
```

- Never commit real `.env` values.
- Use `.env.example` for placeholders.
- If Gemini fails, the backend should fall back to deterministic responses.

## 4. Start And Verify Backend

- Start API:

```bash
uvicorn app.main:app --reload
```

- Open Swagger:

```text
http://127.0.0.1:8000/docs
```

- Run full tests:

```bash
python -m pytest
```

- Check Alembic:

```bash
python -m alembic current
python -m alembic heads
```

- Expected latest known status:

```text
75 passed
Alembic current = head
```

## 5. Recommended Manual Test Flow

- Create a user.
- Create a farm through the Unity ingestion endpoint.
- Fetch Unity layout and computed payloads.
- Ask the AI Farm Advisor about crops and plots.
- Test voice transcript chat in English, Arabic, and Lebanese.
- Ask about a plant problem without an image and confirm `requires_image=true`.
- Upload an image through the assistant image endpoint.
- Patch farm and plot data.
- Fetch Unity layout again and confirm updates are reflected.
- Delete a plot and confirm Unity returns the remaining plots only.

## 6. User Tests

- Create user:

```http
POST /api/v1/users/
```

```json
{
  "email": "farmer@example.com",
  "password": "password123",
  "full_name": "Demo Farmer"
}
```

- Expected:

```text
User is created and response includes an internal user id.
Use this user id in later requests.
```

## 7. Unity Farm Tests

- Create farm from Unity contract:

```http
POST /api/v1/unity/farms/?user_id=1
```

```json
{
  "farm": {
    "farmId": "F001",
    "name": "Farah Farm",
    "location": {
      "country": "Lebanon",
      "region": "Bekaa",
      "district": "Zahle",
      "latitude": 33.85,
      "longitude": 35.9
    },
    "dimensions": {
      "width": 500,
      "length": 300,
      "unit": "meters"
    },
    "defaultSoil": {
      "type": "LOAMY",
      "state": "MOIST"
    }
  },
  "plots": [
    {
      "plotId": "P01",
      "position": {
        "x": 0,
        "y": 0,
        "z": 0
      },
      "dimensions": {
        "width": 50,
        "length": 50,
        "unit": "meters"
      },
      "soil": {
        "useDefault": true
      },
      "status": "active",
      "crop": {
        "type": "maize",
        "variety": "Hybrid_A",
        "plantingDate": "2026-03-01",
        "spacing": {
          "rowSpacingCm": 75,
          "plantSpacingCm": 20
        },
        "irrigation": {
          "method": "drip",
          "lastIrrigationDate": "2026-04-10"
        },
        "fertilization": {
          "nitrogenLevel": "medium"
        }
      }
    }
  ]
}
```

- Fetch Unity layout:

```http
GET /api/v1/unity/farms/{farm_id}
```

- Expected:

```json
{
  "farm": {
    "farmId": "F001",
    "name": "Farah Farm"
  },
  "plots": [
    {
      "plotId": "P01",
      "soil": {
        "useDefault": true
      }
    }
  ]
}
```

- Fetch computed data:

```http
GET /api/v1/unity/farms/{farm_id}/computed
```

- Expected:

```json
{
  "computed": {
    "plots": [
      {
        "plotId": "P01",
        "growth": {},
        "weather": {},
        "agronomy": {}
      }
    ]
  }
}
```

- Fetch full payload:

```http
GET /api/v1/unity/farms/{farm_id}/full
```

- Expected:

```text
Response includes structural Unity layout and computed data without mixing computed fields into the base layout.
```

## 8. Farm And Plot Mutation Tests

- Patch farm:

```http
PATCH /api/v1/farms/{farm_id}
```

```json
{
  "name": "Updated Farah Farm",
  "location": {
    "region": "North",
    "district": "Batroun"
  },
  "dimensions": {
    "width": 520,
    "length": 310,
    "unit": "meters"
  },
  "defaultSoil": {
    "state": "DRY"
  }
}
```

- Expected:

```text
Farm updates are reflected in GET /api/v1/unity/farms/{farm_id}.
Partial nested updates preserve existing fields where supported.
```

- Patch plot:

```http
PATCH /api/v1/farms/{farm_id}/plots/{plot_id}
```

```json
{
  "position": {
    "x": 10,
    "y": 0,
    "z": 15
  },
  "dimensions": {
    "width": 60,
    "length": 55,
    "unit": "meters"
  },
  "soil": {
    "useDefault": false,
    "type": "CLAY",
    "state": "MOIST"
  },
  "crop": {
    "irrigation": {
      "lastIrrigationDate": "2026-04-15"
    }
  },
  "status": "active"
}
```

- Expected:

```text
Plot updates are reflected in GET /api/v1/unity/farms/{farm_id}.
Partial crop and soil updates should not erase unrelated nested values.
```

- Delete plot:

```http
DELETE /api/v1/farms/{farm_id}/plots/{plot_id}
```

- Expected:

```text
Deleted plot no longer appears in Unity layout.
If no plots remain, Unity layout returns "plots": [].
```

## 9. AI Farm Advisor Tests

- Ask current crops:

```http
POST /api/v1/ai/chat
```

```json
{
  "user_id": 1,
  "message": "What crops do I currently have?",
  "language": "en",
  "session_id": null,
  "farm_id": null,
  "plot_id": null
}
```

- Expected:

```text
Response lists crops that actually exist in the database.
Response includes session_id, message_id, intent, context_used, requires_image, and suggested_actions.
```

- Continue a session:

```json
{
  "user_id": 1,
  "session_id": 1,
  "message": "Tell me about plot P01.",
  "language": "en",
  "farm_id": null,
  "plot_id": null
}
```

- Expected:

```text
Response uses the existing assistant session and stores the new user/assistant messages.
```

- Ask unavailable data:

```json
{
  "user_id": 1,
  "message": "What is the soil pH of plot P01?",
  "language": "en",
  "session_id": null,
  "farm_id": null,
  "plot_id": null
}
```

- Expected:

```text
Assistant clearly says soil pH is not available if it is not stored.
It must not invent a pH value.
```

- Ask plant problem without image:

```json
{
  "user_id": 1,
  "message": "My maize leaves have yellow spots. What should I do?",
  "language": "en",
  "session_id": null,
  "farm_id": null,
  "plot_id": null
}
```

- Expected:

```json
{
  "requires_image": true
}
```

## 10. Voice Chat Tests

- English voice transcript:

```http
POST /api/v1/ai/chat/voice
```

```json
{
  "user_id": 1,
  "session_id": null,
  "transcript": "What should I plant in this plot?",
  "voice_language": "en",
  "farm_id": null,
  "plot_id": null
}
```

- Arabic voice transcript:

```json
{
  "user_id": 1,
  "session_id": null,
  "transcript": "ما هي حالة المزرعة؟",
  "voice_language": "ar",
  "farm_id": null,
  "plot_id": null
}
```

- Lebanese voice transcript:

```json
{
  "user_id": 1,
  "session_id": null,
  "transcript": "شو لازم ازرع بهالأرض؟",
  "voice_language": "leb",
  "farm_id": null,
  "plot_id": null
}
```

- Expected:

```text
Voice chat uses the same AI Farm Advisor sessions.
English replies should be in English.
Arabic replies should be in Arabic.
Lebanese replies should be in Lebanese Arabic dialect, not formal MSA.
If Gemini fails, deterministic fallback should still return a safe answer.
```

## 11. Image Diagnosis Tool Tests

- Assistant image chat:

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/ai/chat/image" \
  -F "user_id=1" \
  -F "message=Check this plant image" \
  -F "language=en" \
  -F "plot_id=1" \
  -F "diagnosis_type=symptom" \
  -F "image=@leaf.jpg;type=image/jpeg"
```

- Expected:

```text
Image diagnosis tool runs through the assistant.
Assistant explains the result naturally.
Tool result is stored in assistant message tool metadata.
Existing diagnosis endpoints remain available.
```

- Legacy plot diagnosis:

```bash
curl -X POST "http://127.0.0.1:8000/api/v1/plots/1/diagnosis" \
  -F "image=@leaf.jpg;type=image/jpeg" \
  -F "diagnosis_type=symptom" \
  -F "language=en"
```

- Continue legacy diagnosis session:

```http
POST /api/v1/diagnosis-sessions/{session_id}/messages
```

```json
{
  "role": "user",
  "content": "yes",
  "language": "en"
}
```

## 12. Legacy AI Endpoint Test

- Legacy farm chat:

```http
POST /api/v1/ai/farm-chat
```

```json
{
  "user_id": 1,
  "message": "Compare my plots.",
  "language": "en",
  "farm_id": 1,
  "plot_id": null
}
```

- Expected:

```text
Endpoint still works for backward compatibility.
Prefer POST /api/v1/ai/chat for new clients.
```

## 13. Important ID Notes

- `user_id` is the internal database user id.
- `farm_id` in endpoint paths is the internal database farm id.
- `farm.farmId` is the external Unity farm identifier stored as `farm_identifier`.
- `plot_id` in endpoint paths is the internal database plot id.
- `plots[].plotId` is the external Unity plot identifier stored as `external_plot_id`.
- Use IDs returned from creation responses when testing follow-up calls.

## 14. Troubleshooting Checks

- If AI answers look generic, confirm the user has farms and plots in the database.
- If Gemini is not being used, confirm `LLM_PROVIDER=gemini` and `GEMINI_API_KEY` are set.
- If Gemini fails, confirm the backend still returns deterministic fallback instead of crashing.
- If image diagnosis returns mock ML output, confirm ML dependencies such as OpenCV, Torch, and YOLO-related packages are installed.
- If Unity layout misses updated values, re-check whether the update used internal `farm_id`/`plot_id` instead of external `farmId`/`plotId`.
- If a field is missing from the database, the assistant should say it is unavailable instead of inventing data.
