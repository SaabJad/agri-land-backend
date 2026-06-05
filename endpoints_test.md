
## 🧪 Full System Test Scenario (End-to-End)

Follow these steps one by one to test the entire system flow.

### Step 1: Create a User
**Endpoint:** `POST /api/v1/users/`
**Body:**
```json
{
  "username": "saabjad",
  "email": "saab@example.com",
  "password": "securepassword123",
  "full_name": "Saab Jad"
}
```
**CURL:**
```bash
curl -X POST http://localhost:8000/api/v1/users/ \
  -H "Content-Type: application/json" \
  -d '{"username": "saabjad", "email": "saab@example.com", "password": "securepassword123", "full_name": "Saab Jad"}'
```

### Step 2: Create a Farm (Unity Format)
**Endpoint:** `POST /api/v1/unity/farms/?user_id=1`
**Note:** The response JSON will now include a list of `plots` with their internal IDs. **Use the "id" from the plots list for Step 3.**
**Body:**
```json
{
  "farm": {
    "farmId": "F-001",
    "name": "Unity Demo Farm",
    "location": {
      "country": "Lebanon",
      "region": "Bekaa",
      "district": "Zahle",
      "latitude": 33.85,
      "longitude": 35.9
    },
    "dimensions": {
      "width": 500.0,
      "length": 350.0,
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
      "position": { "x": 50.0, "y": 0.0, "z": 50.0 },
      "dimensions": { "width": 100.0, "length": 80.0, "unit": "m" },
      "soil": { "useDefault": true },
      "status": "active",
      "crop": {
        "type": "Maize",
        "variety": "Hybrid-X",
        "plantingDate": "2024-04-15",
        "spacing": { "rowSpacingCm": 75, "plantSpacingCm": 20 },
        "irrigation": { "method": "drip", "lastIrrigationDate": "2024-05-01" },
        "fertilization": { "nitrogenLevel": "medium" }
      }
    }
  ]
}
```
**CURL:**
```bash
curl -X POST "http://localhost:8000/api/v1/unity/farms/?user_id=1" \
  -H "Content-Type: application/json" \
  -d '{ "farm": { "farmId": "F-001", "name": "Unity Demo Farm", "location": { "country": "Lebanon", "region": "Bekaa", "district": "Zahle", "latitude": 33.85, "longitude": 35.9 }, "dimensions": { "width": 500, "length": 350, "unit": "meters" }, "defaultSoil": { "type": "LOAMY", "state": "MOIST" } }, "plots": [ { "plotId": "P-001", "position": { "x": 50, "y": 0, "z": 50 }, "dimensions": { "width": 100, "length": 80, "unit": "m" }, "soil": { "useDefault": true }, "status": "active", "crop": { "type": "Maize", "variety": "Hybrid-X", "plantingDate": "2024-04-15", "spacing": { "rowSpacingCm": 75, "plantSpacingCm": 20 }, "irrigation": { "method": "drip", "lastIrrigationDate": "2024-05-01" }, "fertilization": { "nitrogenLevel": "medium" } } } ] }'
```

### Step 2.5: Verify IDs (Optional Check)
If you missed the IDs in the previous step, use this to see all your farms and plots.
**Endpoint:** `GET /api/v1/unity/farms/?user_id=1`

**CURL:**
```bash
curl "http://localhost:8000/api/v1/unity/farms/?user_id=1"
```

---

### Step 3: Start a Diagnosis Session (Upload Image)
**Endpoint:** `POST /api/v1/plots/1/diagnosis`
**Type:** `multipart/form-data`
**Params:**
- `image`: [File Binary]
- `diagnosis_type`: `symptom` (or `insect`)
- `language`: `en` (or `ar`)

**CURL:**
```bash
curl -X POST http://localhost:8000/api/v1/plots/1/diagnosis \
  -F "image=@path/to/your/image.jpg" \
  -F "diagnosis_type=symptom" \
  -F "language=en"
```

### Step 4: Send a Chat Message (Conversational Q&A)
**Endpoint:** `POST /api/v1/diagnosis-sessions/1/messages`
**Body:**
```json
{
  "role": "user",
  "content": "I noticed the leaves are turning yellow from the edges.",
  "language": "en"
}
```
**CURL:**
```bash
curl -X POST http://localhost:8000/api/v1/diagnosis-sessions/1/messages \
  -H "Content-Type: application/json" \
  -d '{"role": "user", "content": "I noticed the leaves are turning yellow from the edges.", "language": "en"}'
```

### Step 5: Get Full Session State
**Endpoint:** `GET /api/v1/diagnosis-sessions/1`
**CURL:**
```bash
curl http://localhost:8000/api/v1/diagnosis-sessions/1
```
