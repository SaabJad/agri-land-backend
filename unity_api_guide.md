# Unity ↔ Backend: Full API Integration Guide

> **Source-verified** against actual code as of 2026-06-20. No assumptions.
> Uvicorn is running right now at `http://0.0.0.0:8000`.

---

## 1. Base URL

The server is running **on my PC** right now. It binds to all interfaces (`0.0.0.0:8000`), so you reach it over the local network at:

```
http://192.168.1.13:8000
```

> **Same network required.** This only works if your machine and mine are on the same Wi-Fi/LAN. If you're not on the same network, I need to either run ngrok or deploy to Railway/Render — let me know and I'll do that.

### Interactive Docs (Swagger UI)
```
http://192.168.1.13:8000/docs
```
You can test every endpoint live from the browser there — no client needed.

---

## 2. Auth

**There is no token-based auth enforced right now.**

- No `Authorization: Bearer ...` header needed
- No API key needed
- Just pass `user_id` (integer) directly — either in the JSON body or as a query parameter depending on the endpoint
- All data is keyed by `user_id`, so use the correct one for your test account

| Test User | Value |
|-----------|-------|
| `user_id` | `15` |
| `farm_id` | `31` |
| `plot_id` (integer DB key) | `10` |
| `external_plot_id` (string Unity ID) | `"P-001"` |

---

## 3. Endpoints You Need — With Full Request & Response Examples

### 3a. Farm & Plot Data (Structural Layout)

---

#### `GET /api/v1/unity/farms/{farm_id}`

**What:** Returns the farm layout exactly as Unity needs it — plot positions, dimensions, crop info, soil type. **No** AI-computed data here.

**Request:**
```http
GET http://192.168.1.13:8000/api/v1/unity/farms/31
```
No body. No headers required.

**Response:**
```json
{
  "farm": {
    "farmId": "F-001",
    "name": "Unity Demo Farm",
    "location": {
      "country": null,
      "region": null,
      "district": null,
      "latitude": null,
      "longitude": null
    },
    "dimensions": {
      "width": 200.0,
      "length": 150.0,
      "unit": "meters"
    },
    "defaultSoil": {
      "type": "LOAMY",
      "state": "MOIST"
    }
  },
  "plots": [
    {
      "plotId": "P-001",
      "position": { "x": 0.0, "y": 0.0, "z": 0.0 },
      "dimensions": { "width": 40.0, "length": 30.0, "unit": "meters" },
      "soil": { "useDefault": true },
      "status": "active",
      "crop": {
        "type": "Maize",
        "variety": "Hybrid-X",
        "plantingDate": "2024-04-15",
        "spacing": { "rowSpacingCm": 75.0, "plantSpacingCm": 20.0 },
        "irrigation": { "method": "drip", "lastIrrigationDate": "2024-05-01" },
        "fertilization": { "nitrogenLevel": "medium" }
      }
    }
  ]
}
```

---

#### `GET /api/v1/unity/farms/{farm_id}/computed`

**What:** Returns only the AI-computed agronomy data (growth stage, weather snapshot, GDD). Poll this separately from layout — it updates in the background.

**Request:**
```http
GET http://192.168.1.13:8000/api/v1/unity/farms/31/computed
```

**Response:**
```json
{
  "computed": {
    "plots": [
      {
        "plotId": "P-001",
        "growth": {
          "stage": "Vegetative",
          "confidence": 0.87,
          "daysSincePlanting": 420
        },
        "weather": {
          "tmax": 28.4,
          "tmin": 18.1,
          "humidity": 68,
          "rainfall": 7.2
        },
        "agronomy": {
          "gdd": 13.3,
          "cumulativeGdd": 2180.0
        }
      }
    ]
  }
}
```

> **Important:** If a plot was just created and the background task hasn't finished, `growth`/`weather`/`agronomy` will be empty `{}`. Wait ~2 seconds after POST, then fetch.

---

#### `GET /api/v1/unity/farms/{farm_id}/full`

**What:** Layout + computed merged in a single request. Use this if you want everything in one call.

**Request:**
```http
GET http://192.168.1.13:8000/api/v1/unity/farms/31/full
```

**Response:** Combines both responses above — has both `"farm"`, `"plots"` (with crop/soil data), and `"computed"` key at top level.

---

#### `GET /api/v1/unity/farms/?user_id=15`

**What:** List all farms (with their DB integer IDs) for a user. Use this to find `farm_id` after creation.

**Request:**
```http
GET http://192.168.1.13:8000/api/v1/unity/farms/?user_id=15
```

**Response:**
```json
[
  {
    "farm_id": 31,
    "farm_identifier": "F-001",
    "name": "Unity Demo Farm",
    "plots": [
      { "id": 10, "plot_identifier": "P-001" }
    ]
  }
]
```

---

#### `POST /api/v1/unity/farms/?user_id=15`

**What:** Create a new farm + plots from Unity. Returns the integer `farm_id` and per-plot `id` values Unity needs.

**Request:**
```http
POST http://192.168.1.13:8000/api/v1/unity/farms/?user_id=15
Content-Type: application/json
```
```json
{
  "farm": {
    "farmId": "MY-FARM-01",
    "name": "My Test Farm",
    "location": {
      "country": "Lebanon",
      "region": "Bekaa",
      "district": "Zahle",
      "latitude": 33.85,
      "longitude": 35.9
    },
    "dimensions": { "width": 200, "length": 150, "unit": "meters" },
    "defaultSoil": { "type": "LOAMY", "state": "MOIST" }
  },
  "plots": [
    {
      "plotId": "P01",
      "position": { "x": 0, "y": 0, "z": 0 },
      "dimensions": { "width": 40, "length": 30, "unit": "meters" },
      "soil": { "useDefault": true },
      "status": "active",
      "crop": {
        "type": "Maize",
        "variety": "Hybrid-A",
        "plantingDate": "2026-03-01",
        "spacing": { "rowSpacingCm": 75, "plantSpacingCm": 20 },
        "irrigation": { "method": "drip", "lastIrrigationDate": "2026-04-10" },
        "fertilization": { "nitrogenLevel": "medium" }
      }
    }
  ]
}
```

**Response (HTTP 201):**
```json
{
  "success": true,
  "message": "Farm and plots created successfully",
  "farm_id": 45,
  "farm_identifier": "MY-FARM-01",
  "plots": [
    { "id": 22, "plot_identifier": "P01" }
  ]
}
```

> **Important:** Save `farm_id: 45` and each plot `id: 22`. Those integers are what you use for all future API calls. The string `"P01"` is echoed back via the `plotId` field in layout/computed responses.

---

### 3b. Disease Detection & Classification

> The detection pipeline is **corn-specific** — it first detects whether a corn plant is in the image, then classifies it. This uses YOLO object detection + a separate ML classifier.

---

#### `POST /api/v1/detection/analyze` — Single Image

**What:** Upload one plant image → get disease/pest classification.

**How to send the image:** **Multipart form upload** (`multipart/form-data`). **Not base64.** Send as a file field named `file`.

**Request:**
```http
POST http://192.168.1.13:8000/api/v1/detection/analyze
Content-Type: multipart/form-data

[file field: "file" = <image bytes>]
```

In Unity (C#), this means using `UnityWebRequest` with a `MultipartFormDataSection`:
```csharp
var form = new List<IMultipartFormSection>();
form.Add(new MultipartFormFileSection("file", imageBytes, "photo.jpg", "image/jpeg"));
var request = UnityWebRequest.Post(url + "/api/v1/detection/analyze", form);
```

**Response — Success (corn detected + classified):**
```json
{
  "detection_id": "b8f3e2c1-4a6d-4e91-b32f-9d7a1c5e8f20",
  "is_corn": true,
  "confidence": 0.94,
  "bounding_box": {
    "x1": 122.4,
    "y1": 88.0,
    "x2": 410.7,
    "y2": 390.2
  },
  "classification_result": {
    "class": "Common_Rust",
    "confidence": 0.91,
    "label": "Common Rust",
    "severity": "moderate"
  },
  "message": "Corn detected and analyzed.",
  "timestamp": "2026-06-20T17:45:00.123456"
}
```

**Response — Failure (no corn detected or error):**
```json
{
  "is_corn": false,
  "message": "No clear corn region detected.",
  "suggestion": "Please take a closer image of your corn crop."
}
```

> **Classification result shape:** The exact fields inside `classification_result` depend on the classifier model output. At minimum expect `class` (the disease/pest name) and `confidence`. The `detection_id` can be used later to retrieve the logged result.

---

#### `POST /api/v1/detection/analyze-batch` — Multiple Images

**What:** Upload multiple images at once. Returns an array of results (same shape as single).

**Request:**
```http
POST http://192.168.1.13:8000/api/v1/detection/analyze-batch
Content-Type: multipart/form-data

[files field: "files" = [image1.jpg, image2.jpg, ...]]
```

**Response:** Array of `DetectionResponse` or `DetectionErrorResponse` objects, one per image, in submission order.

---

#### `GET /api/v1/detection/results/{detection_id}`

**What:** Retrieve a previously stored detection log by its UUID.

**Request:**
```http
GET http://192.168.1.13:8000/api/v1/detection/results/b8f3e2c1-4a6d-4e91-b32f-9d7a1c5e8f20
```

**Response:** The full `DetectionLog` DB record including all bbox coordinates, filename, timestamp, and classification result JSON.

---

### 3c. AI Chatbot (Farm Advisor)

The AI advisor is context-aware — when you pass `farm_id` and/or `plot_id`, the AI automatically loads that plot's crop, soil, irrigation, disease history, and weather data before answering.

---

#### `POST /api/v1/ai/chat` — Text Chat (Primary Endpoint)

**What:** Send a text question, get a grounded AI answer in the context of the specified farm/plot.

**Request:**
```http
POST http://192.168.1.13:8000/api/v1/ai/chat
Content-Type: application/json
```
```json
{
  "user_id": 15,
  "message": "My corn leaves have yellow spots. What should I do?",
  "language": "en",
  "farm_id": 31,
  "plot_id": 10,
  "session_id": null
}
```

> **`session_id`:** Pass `null` on the first message to start a new conversation. The response gives you a `session_id` — pass that back in subsequent messages to maintain context.

> **`language`:** `"en"` (English) | `"ar"` (Arabic) | `"leb"` (Lebanese Arabic)

**Response:**
```json
{
  "session_id": 42,
  "message_id": 101,
  "answer": "Based on your Maize plot P-001, the yellow spots you describe are consistent with Common Rust (Puccinia sorghi), which was detected on this plot previously with 99% confidence. I recommend applying a fungicide like Mancozeb...",
  "intent": "disease_diagnosis",
  "context_used": {
    "farms_count": 1,
    "plots_count": 1,
    "farm_ids": ["31"],
    "plot_ids": ["10"]
  },
  "requires_image": false,
  "suggested_actions": [
    "Upload a photo for visual confirmation",
    "Check irrigation schedule"
  ]
}
```

> **`requires_image: true`** means the AI thinks a photo would help. Prompt the user to take a photo and use `POST /ai/chat/image` instead.

---

#### `POST /api/v1/ai/chat/image` — Text + Photo

**What:** Send a question **plus an image** of the plant. The backend runs image diagnosis and feeds the result into the AI's answer.

**Request:** `multipart/form-data`

```http
POST http://192.168.1.13:8000/api/v1/ai/chat/image
Content-Type: multipart/form-data

user_id=15
message=What disease is this?
language=en
farm_id=31
plot_id=10
session_id=42
diagnosis_type=symptom
image=<file bytes>
```

**Fields:**
| Field | Type | Required | Notes |
|-------|------|----------|-------|
| `user_id` | int (form) | ✅ | |
| `message` | string (form) | ✅ | |
| `image` | file (multipart) | ✅ | JPEG/PNG |
| `language` | string (form) | ❌ | default `"en"` |
| `session_id` | int (form) | ❌ | for continuing a conversation |
| `farm_id` | int (form) | ❌ | recommended |
| `plot_id` | int (form) | ❌ | recommended |
| `diagnosis_type` | string (form) | ❌ | `"symptom"` (default) or `"insect"` |

**Response:** Same shape as `/ai/chat` above.

---

#### `POST /api/v1/ai/chat/voice/audio` — Audio In, JSON Out

**What:** Upload a WAV/MP3 voice recording → backend transcribes it → AI answers → returns JSON (same as text chat, plus the transcript).

**Request:** `multipart/form-data`
```
user_id=15
audio=<audio file bytes>
voice_language=en
farm_id=31
plot_id=10
session_id=42
```

**Response:**
```json
{
  "session_id": 42,
  "message_id": 102,
  "answer": "Based on your farm data, the recommended action is...",
  "intent": "crop_advice",
  "context_used": { "farms_count": 1, "plots_count": 1, "farm_ids": ["31"], "plot_ids": ["10"] },
  "requires_image": false,
  "suggested_actions": [],
  "transcript": "What should I do about my corn crop today?",
  "voice_language": "en"
}
```

---

#### `POST /api/v1/ai/chat/voice/audio/speak` — Audio In, Audio Out

**What:** Full voice round-trip. Upload voice → transcribe → AI answers → returns `audio/mpeg` speech.

**Request:** Same multipart form fields as `/audio` above.

**Response:** `audio/mpeg` binary stream (MP3 audio file).

Response headers:
- `X-Transcript: What should I do about my corn crop today?` — the transcribed input
- `X-Session-Id: 42` — the session ID used

Play the response bytes directly as audio in Unity.

---

### 3d. What-If / Scenario Predictions

**There is no dedicated what-if endpoint.** This feature is not implemented in the backend.

However, the AI chatbot handles it conversationally. Frame your question as a prompt:

```json
{
  "user_id": 15,
  "message": "What would happen to my yield if I switched from drip to sprinkler irrigation for plot P01?",
  "farm_id": 31,
  "plot_id": 10
}
```

The AI will use the plot's actual data (crop type, current irrigation method, soil type, growth stage) to answer. This is the only what-if capability available right now. A structured prediction endpoint can be added — let me know if this is a blocker.

---

## 4. Image Upload Format — Summary

| Endpoint | Upload method | Field name | Content-Type |
|----------|-------------|------------|-------------|
| `/detection/analyze` | Multipart form file | `file` | `multipart/form-data` |
| `/detection/analyze-batch` | Multipart form files | `files` | `multipart/form-data` |
| `/ai/chat/image` | Multipart form file | `image` | `multipart/form-data` |
| `/ai/chat/voice/audio` | Multipart form file | `audio` | `multipart/form-data` |
| `/ai/chat/voice/audio/speak` | Multipart form file | `audio` | `multipart/form-data` |

**No endpoint accepts base64.** All image/audio data must be sent as a real file in `multipart/form-data`. In Unity, use `MultipartFormFileSection` / `MultipartFormDataSection`.

---

## 5. Database Access

**Go through the API. Do not connect directly to Postgres.**

- The connection string is local-only (`localhost:5432`) and not exposed externally
- All the data you need is exposed through the REST API
- The API handles loading related data, so you won't need to write SQL joins

---

## 6. Data Model — Unity IDs ↔ Database IDs

```
User (user_id: int)
 └── Farm (farm_id: int)
      ├── farm_identifier: string  ← Unity's "farmId" (e.g. "MY-FARM-01")
      └── Plot (plot_id: int)      ← DB auto-increment integer
           ├── external_plot_id: string  ← Unity's "plotId" (e.g. "P01")
           └── plot_identifier: string   ← same value, secondary column
```

### The ID mapping rule

| What Unity uses | Backend column | Used in |
|----------------|---------------|---------|
| `farmId` (string) | `farm.farm_identifier` | Creation only; internal calls use integer `farm.id` |
| `plotId` (string, e.g. `"P01"`) | `plot.external_plot_id` | Returned in layout/computed responses as `"plotId"` |
| `farm_id` (integer) | `farm.id` | URL path params for all GET/PUT/DELETE |
| `plot_id` (integer) | `plot.id` | URL path params, JSON body for AI chat |

### Workflow for first-time setup

1. Call `POST /api/v1/unity/farms/?user_id=15` with your full `farm_structure.json` payload
2. Save the returned integer `farm_id` and each plot's integer `id`
3. Use those integers for all subsequent API calls
4. The string `plotId` values (`"P01"`, `"P02"`, etc.) will round-trip correctly in layout/computed responses — Unity can match by those strings

---

## 7. Quick Reference — All Endpoints You Need

| # | Method | Path | What it does | Auth |
|---|--------|------|-------------|------|
| 1 | GET | `/api/v1/unity/farms/?user_id=` | List farms + plot IDs | `user_id` query param |
| 2 | POST | `/api/v1/unity/farms/?user_id=` | Create farm + plots | `user_id` query param |
| 3 | GET | `/api/v1/unity/farms/{farm_id}` | Structural layout (crop, soil, positions) | none |
| 4 | GET | `/api/v1/unity/farms/{farm_id}/computed` | AI data (growth stage, weather, GDD) | none |
| 5 | GET | `/api/v1/unity/farms/{farm_id}/full` | Layout + AI data combined | none |
| 6 | POST | `/api/v1/detection/analyze` | Disease/pest detection (single image) | none |
| 7 | POST | `/api/v1/detection/analyze-batch` | Batch detection | none |
| 8 | POST | `/api/v1/ai/chat` | Text chatbot | `user_id` in body |
| 9 | POST | `/api/v1/ai/chat/image` | Image + text chatbot | `user_id` in form |
| 10 | POST | `/api/v1/ai/chat/voice/audio` | Voice in → JSON out | `user_id` in form |
| 11 | POST | `/api/v1/ai/chat/voice/audio/speak` | Voice in → audio/mpeg out | `user_id` in form |

---

## Notes on What's NOT There Yet

| Feature | Status |
|---------|--------|
| JWT / Bearer token auth | Token utilities exist in code but **not wired to any endpoint** |
| What-if / scenario prediction endpoint | **Not implemented** — use chatbot prompt as workaround |
| Plant height estimation | **Not computed** — not in backend |
| Evapotranspiration (ET) | **Not computed** — not in backend |
| NDVI / LAI | **Not computed** — not in backend |
| Numeric soil moisture % | **Not stored** — only state string (MOIST/DRY/WET) |
| 7-day weather averages | **Not stored** — only single-day snapshot |
| Insect-specific detection | `/detection/analyze` is corn-disease focused; `/ai/chat/image` with `diagnosis_type=insect` routes to AI interpretation |
