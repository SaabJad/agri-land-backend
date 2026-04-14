import logging
from ultralytics import YOLO
import os

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def train_corn_detector():
    """
    Script to train the YOLOv8 model for corn detection.
    
    Make sure your dataset is prepared and structured as follows:
    datasets/
     └── corn_farms/
          ├── images/
          │    ├── train/
          │    └── val/
          └── labels/
               ├── train/
               └── val/
    """
    # 1. Ensure the datset config exists
    yaml_path = os.path.join(os.path.dirname(__file__), "corn.yaml")
    
    if not os.path.exists(yaml_path):
        logger.error(f"Dataset config not found at: {yaml_path}")
        logger.info("Please create a 'corn.yaml' file outlining your dataset path.")
        return

    logger.info("Loading pretrained YOLOv8 Nano model...")
    # Load a pretrained model (vital for good features and transfer learning)
    model = YOLO('yolov8n.pt')

    logger.info("Starting training process...")
    
    # Train the model
    # Adjust 'batch' according to your GPU memory (16 is a safe default)
    # The output will be saved inside: ml_models/saved_models/corn_detector/weights/best.pt
    model.train(
        data=yaml_path,
        epochs=100,
        imgsz=640,
        batch=16,
        project='ml_models/saved_models',
        name='corn_detector'
    )
    
    logger.info("Training complete! Your best model is saved at:")
    logger.info("ml_models/saved_models/corn_detector/weights/best.pt")

if __name__ == "__main__":
    train_corn_detector()
