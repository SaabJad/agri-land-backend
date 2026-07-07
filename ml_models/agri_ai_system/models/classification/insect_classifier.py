import gc
import json
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image, ImageFile
from torchvision import transforms, models

ImageFile.LOAD_TRUNCATED_IMAGES = True

# Restrict PyTorch to one thread — see hybrid_symptom_classifier.py for rationale.
# Guarded: set_num_interop_threads fails if called after parallel work already started.
try:
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
except RuntimeError:
    pass


class InsectClassifier:
    def __init__(self):
        base_dir = Path(__file__).resolve().parents[2]

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.image_size = 224

        self.model_path = base_dir / "outputs" / "insect_classifier_v3" / "best_insect_model_v3.pt"
        self.class_names_path = base_dir / "outputs" / "insect_classifier_v3" / "class_names.json"

        if not self.model_path.exists():
            raise FileNotFoundError(f"Model file not found: {self.model_path}")
        if not self.class_names_path.exists():
            raise FileNotFoundError(f"Class names file not found: {self.class_names_path}")

        with open(self.class_names_path, "r") as f:
            self.class_names = json.load(f)

        self.num_classes = len(self.class_names)

        self.transform = transforms.Compose([
            transforms.Resize((self.image_size, self.image_size)),
            transforms.ToTensor(),
            transforms.Normalize(
                [0.485, 0.456, 0.406],
                [0.229, 0.224, 0.225],
            ),
        ])

        self.model = models.resnet18(weights=None)
        self.model.fc = nn.Linear(self.model.fc.in_features, self.num_classes)
        self.model.load_state_dict(torch.load(self.model_path, map_location=self.device))
        self.model = self.model.to(self.device)
        self.model.eval()

    def predict(self, image_path: str) -> dict:
        image = Image.open(image_path).convert("RGB")
        image_tensor = self.transform(image).unsqueeze(0).to(self.device)

        try:
            with torch.inference_mode():
                outputs = self.model(image_tensor)
                probs = F.softmax(outputs, dim=1)
                top_prob, top_class = torch.max(probs, 1)
                top3_prob, top3_class = torch.topk(probs, 3)

            return {
                "prediction": self.class_names[top_class.item()],
                "confidence": top_prob.item(),
                "top3": [
                    {
                        "class": self.class_names[top3_class[0][i].item()],
                        "confidence": top3_prob[0][i].item(),
                    }
                    for i in range(3)
                ],
            }
        finally:
            del image_tensor
            gc.collect()


_classifier = None


def get_insect_classifier():
    global _classifier
    if _classifier is None:
        _classifier = InsectClassifier()
    return _classifier


def predict_insect_image(image_path: str) -> dict:
    classifier = get_insect_classifier()
    return classifier.predict(image_path)
