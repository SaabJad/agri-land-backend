import gc
import json
from pathlib import Path

import torch
import torch.nn as nn
import torch.nn.functional as F
from PIL import Image
from torchvision import transforms, models

# Restrict PyTorch to one inter-op and one intra-op thread on CPU.
# The default (all cores) spawns extra threads whose stacks eat ~8 MB each
# on Railway's shared-CPU containers, pushing us toward the 512 MB OOM limit.
# Guarded: set_num_interop_threads fails if called after parallel work already started.
try:
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
except RuntimeError:
    pass


def build_model(model_path, num_classes, device):
    model = models.resnet18(weights=None)
    model.fc = nn.Linear(model.fc.in_features, num_classes)
    model.load_state_dict(torch.load(model_path, map_location=device))
    model = model.to(device)
    model.eval()
    return model


def predict_single(model, image_tensor, class_names):
    with torch.inference_mode():
        outputs = model(image_tensor)
        probs = F.softmax(outputs, dim=1)
        top_prob, top_class = torch.max(probs, 1)
        top3_prob, top3_class = torch.topk(probs, 3)

    return {
        "top1_class": class_names[top_class.item()],
        "top1_conf": top_prob.item(),
        "top3": [
            {
                "class": class_names[top3_class[0][i].item()],
                "confidence": top3_prob[0][i].item(),
            }
            for i in range(3)
        ],
    }


def choose_final_prediction(v2_result, v3_result, v4_result, v5_result):
    v3_preferred = {"sticky_insect", "Red_spider"}
    v4_preferred = {"Blight", "Common_Rust", "Gray_Leaf_Spot"}
    v5_specialist = {"Northern_Leaf_Blight"}

    weak_classes = {"Northern_Leaf_Blight", "yellow_striped_flea_beetle"}
    lesion_cluster = {"Blight", "Common_Rust", "Gray_Leaf_Spot", "Northern_Leaf_Blight"}

    if (
        v5_result["top1_class"] in v5_specialist
        and v5_result["top1_conf"] >= 0.55
    ):
        final = {
            "source": "v5",
            "final_class": v5_result["top1_class"],
            "final_conf": v5_result["top1_conf"],
            "top3": v5_result["top3"],
            "note": "Used v5 as an NLB specialist."
        }

    elif (
        v4_result["top1_class"] in v4_preferred
        and v4_result["top1_conf"] >= 0.50
    ):
        final = {
            "source": "v4",
            "final_class": v4_result["top1_class"],
            "final_conf": v4_result["top1_conf"],
            "top3": v4_result["top3"],
            "note": "Used v4 because it performed better for the blight/rust/gray leaf spot cluster."
        }

    elif (
        v3_result["top1_class"] in v3_preferred
        and v3_result["top1_conf"] >= 0.60
    ):
        final = {
            "source": "v3",
            "final_class": v3_result["top1_class"],
            "final_conf": v3_result["top1_conf"],
            "top3": v3_result["top3"],
            "note": "Used v3 because it performed better for this pest-related class."
        }

    else:
        final = {
            "source": "v2",
            "final_class": v2_result["top1_class"],
            "final_conf": v2_result["top1_conf"],
            "top3": v2_result["top3"],
            "note": "Used v2 as the default model because it was the most balanced overall."
        }

    if final["final_class"] in weak_classes:
        final["note"] += " This class remains weak/ambiguous; treat the result cautiously."

    if final["final_class"] in lesion_cluster and len(final["top3"]) >= 2:
        top1_conf = final["top3"][0]["confidence"]
        top2_conf = final["top3"][1]["confidence"]
        if top1_conf < 0.70 and (top1_conf - top2_conf) < 0.20:
            final["note"] += " Lesion-class prediction is ambiguous; consider showing top-2 classes."

    return final


class HybridSymptomClassifier:
    def __init__(self):
        base_dir = Path(__file__).resolve().parents[2]

        self.device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
        self.image_size = 224

        self.v2_model_path = base_dir / "outputs" / "run_v2_more_epochs" / "best_model_v2.pt"
        self.v3_model_path = base_dir / "outputs" / "run_v3_finetune_from_v2" / "best_model_v3.pt"
        self.v4_model_path = base_dir / "outputs" / "run_v4_merge_bcg" / "best_model_v4.pt"
        self.v5_model_path = base_dir / "outputs" / "run_v5_nlb" / "best_model_v5.pt"

        self.class_names_path = base_dir / "outputs" / "run_v2_more_epochs" / "class_names.json"

        required_files = [
            self.v2_model_path,
            self.v3_model_path,
            self.v4_model_path,
            self.v5_model_path,
            self.class_names_path,
        ]
        for path_ in required_files:
            if not path_.exists():
                raise FileNotFoundError(f"Missing file: {path_}")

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

        self.model_v2 = build_model(self.v2_model_path, self.num_classes, self.device)
        self.model_v3 = build_model(self.v3_model_path, self.num_classes, self.device)
        self.model_v4 = build_model(self.v4_model_path, self.num_classes, self.device)
        self.model_v5 = build_model(self.v5_model_path, self.num_classes, self.device)

    def predict(self, image_path: str) -> dict:
        image = Image.open(image_path).convert("RGB")
        image_tensor = self.transform(image).unsqueeze(0).to(self.device)

        try:
            v2_result = predict_single(self.model_v2, image_tensor, self.class_names)
            v3_result = predict_single(self.model_v3, image_tensor, self.class_names)
            v4_result = predict_single(self.model_v4, image_tensor, self.class_names)
            v5_result = predict_single(self.model_v5, image_tensor, self.class_names)

            final_result = choose_final_prediction(v2_result, v3_result, v4_result, v5_result)

            return {
                "prediction": final_result["final_class"],
                "confidence": final_result["final_conf"],
                "source": final_result["source"],
                "top3": final_result["top3"],
                "note": final_result["note"],
            }
        finally:
            # Explicitly release the inference tensor so Python's GC can reclaim
            # the ~50 MB peak allocation before the next request arrives.
            del image_tensor
            gc.collect()


_classifier = None


def get_symptom_classifier():
    global _classifier
    if _classifier is None:
        _classifier = HybridSymptomClassifier()
    return _classifier


def predict_symptom_image(image_path: str) -> dict:
    classifier = get_symptom_classifier()
    return classifier.predict(image_path)
