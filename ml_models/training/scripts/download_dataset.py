import os
import sys

try:
    from roboflow import Roboflow
except ImportError:
    print("Error: 'roboflow' library not found. Run 'pip install roboflow' first.")
    sys.exit(1)

# --- CONFIGURATION ---
# Replace with your actual Roboflow API Key
API_KEY = "u2ahDssJkmLgU71shBtw"
WORKSPACE = "aait-lntzs"
PROJECT = "maize-detection-7j880"
VERSION = 1
# ---------------------

def download():
    print(f"Connecting to Roboflow workspace: {WORKSPACE}...")
    rf = Roboflow(api_key=API_KEY)
    
    print(f"Loading project: {PROJECT}...")
    project = rf.workspace(WORKSPACE).project(PROJECT)
    
    print(f"Downloading version: {VERSION} (Format: yolov8)...")
    dataset = project.version(VERSION).download("yolov8")
    
    print("\n✅ Dataset downloaded successfully!")
    print(f"Location: {dataset.location}")
    print("\nNext steps:")
    print("1. Find the 'data.yaml' file inside the downloaded folder.")
    print("2. Check the paths inside 'data.yaml'.")
    print("3. You can now run the training script using this dataset.")

if __name__ == "__main__":
    download()
