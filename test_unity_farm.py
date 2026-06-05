import requests
import json

url = "http://localhost:8001/api/v1/unity/farms/?user_id=1"
payload = {
    "farm": {
        "farmId": "F-TEST-500",
        "name": "Test Farm",
        "dimensions": {"width": 100, "length": 100},
        "defaultSoil": {"type": "LOAMY", "state": "MOIST"}
    },
    "plots": [
        {
            "plotId": "P-TEST-01",
            "position": {"x": 0, "y": 0, "z": 0},
            "dimensions": {"width": 10, "length": 10},
            "crop": {"type": "Maize", "plantingDate": "2024-01-01"}
        }
    ]
}

try:
    response = requests.post(url, json=payload)
    print(f"Status Code: {response.status_code}")
    print(f"Response: {response.text}")
except Exception as e:
    print(f"Error: {e}")
