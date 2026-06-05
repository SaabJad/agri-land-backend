{
  "farm": {
    "farmId": "F001",
    "name": "Large Demo Farm",
    "location": {
      "country": "Lebanon",
      "region": "Bekaa",
      "district": "Zahle",
      "latitude": 33.85,
      "longitude": 35.9
    },
    "dimensions": {
      "width": 300,
      "length": 220,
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
      "position": { "x": 20, "y": 0, "z": 20 },
      "dimensions": { "width": 90, "length": 70, "unit": "meters" },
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
    },
    {
      "plotId": "P02",
      "position": { "x": 130, "y": 0, "z": 20 },
      "dimensions": { "width": 130, "length": 70, "unit": "meters" },
      "soil": {
        "useDefault": false,
        "type": "CLAY",
        "state": "DRY"
      },
      "status": "active",
      "crop": {
        "type": "maize",
        "variety": "Hybrid_B",
        "plantingDate": "2026-03-05",
        "spacing": {
          "rowSpacingCm": 75,
          "plantSpacingCm": 25
        },
        "irrigation": {
          "method": "sprinkler",
          "lastIrrigationDate": "2026-04-12"
        },
        "fertilization": {
          "nitrogenLevel": "low"
        }
      }
    },
    {
      "plotId": "P03",
      "position": { "x": 20, "y": 0, "z": 115 },
      "dimensions": { "width": 110, "length": 80, "unit": "meters" },
      "soil": {
        "useDefault": false,
        "type": "SAND",
        "state": "WET"
      },
      "status": "active",
      "crop": {
        "type": "maize",
        "variety": "Hybrid_C",
        "plantingDate": "2026-03-10",
        "spacing": {
          "rowSpacingCm": 80,
          "plantSpacingCm": 25
        },
        "irrigation": {
          "method": "furrow",
          "lastIrrigationDate": "2026-04-13"
        },
        "fertilization": {
          "nitrogenLevel": "high"
        }
      }
    },
    {
      "plotId": "P04",
      "position": { "x": 155, "y": 0, "z": 115 },
      "dimensions": { "width": 105, "length": 80, "unit": "meters" },
      "soil": {
        "useDefault": false,
        "type": "LOAMY",
        "state": "DRY"
      },
      "status": "active",
      "crop": {
        "type": "maize",
        "variety": "Hybrid_D",
        "plantingDate": "2026-03-15",
        "spacing": {
          "rowSpacingCm": 70,
          "plantSpacingCm": 20
        },
        "irrigation": {
          "method": "drip",
          "lastIrrigationDate": "2026-04-14"
        },
        "fertilization": {
          "nitrogenLevel": "medium"
        }
      }
    }
  ]
}


for the farm 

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
      "position": { "x": 0, "y": 0, "z": 0 },
      "dimensions": { "width": 50, "length": 50 },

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

data brought by an ai model so we'll call it computed data
{
  "computed": {
    "plots": [
      {
        "plotId": "P01",

        "growth": {
          "stage": "V6",
          "confidence": 0.84,
          "daysSincePlanting": 42
        },

        "weather": {
          "tmax": 27.3,
          "tmin": 16.1,
          "humidity": 63,
          "rainfall": 3.2,
          "tempAvg7Days": 22.1,
          "rainLast7Days": 8.4
        },

        "agronomy": {
          "gdd": 12.5,
          "cumulativeGdd": 410.7,
          "evapotranspiration": 4.3,
          "soilMoisture": 0.35
        }
      }
    ]
  }
}