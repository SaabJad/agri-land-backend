from core.context import get_plot_context
from core.wrappers import (
    run_detection,
    save_crop_temporarily,
    predict_symptom,
    predict_insect,
)

SYMPTOM_MIN_CONFIDENCE = 0.50
INSECT_MIN_CONFIDENCE = 0.50


def detect_corn_only(image_path, plot_id):
    context = get_plot_context(plot_id)
    detection = run_detection(image_path)

    if detection["error"]:
        return {
            "plotId": plot_id,
            "context": context,
            "detection": detection,
            "status": "error",
            "message": f"Detection error: {detection['error']}"
        }

    if not detection["is_corn"]:
        return {
            "plotId": plot_id,
            "context": context,
            "detection": detection,
            "status": "not_corn",
            "message": "No corn was detected in the uploaded image."
        }

    return {
        "plotId": plot_id,
        "context": context,
        "detection": {
            "is_corn": detection["is_corn"],
            "confidence": detection["confidence"],
            "bbox": detection["bbox"],
            "crop": detection["crop"],
        },
        "status": "corn_detected",
        "message": "Corn detected successfully."
    }


def classify_selected_model(crop, diagnosis_type):
    crop_path = save_crop_temporarily(crop)

    if diagnosis_type == "symptom":
        result = predict_symptom(crop_path)
        min_conf = SYMPTOM_MIN_CONFIDENCE
        retry_message = (
            "Symptom diagnosis confidence is too low. "
            "Please upload a closer and clearer image of the affected leaf or plant area."
        )

    elif diagnosis_type == "insect":
        result = predict_insect(crop_path)
        min_conf = INSECT_MIN_CONFIDENCE
        retry_message = (
            "Insect diagnosis confidence is too low. "
            "Please upload a closer and clearer image of the visible insect or damaged area."
        )

    else:
        return {
            "status": "invalid_diagnosis_type",
            "result": None,
            "message": "Invalid diagnosis type. Choose either 'symptom' or 'insect'."
        }

    if result["confidence"] < min_conf:
        return {
            "status": "need_closer_image",
            "result": result,
            "message": retry_message
        }

    return {
        "status": "success",
        "result": result,
        "message": "Diagnosis completed successfully."
    }