import os
import tempfile

from fastapi import APIRouter, UploadFile, File, Form, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from typing import List, Union
import uuid
from datetime import datetime

from .detector import run_detection
from .schemas import DetectionResponse, DetectionErrorResponse, BoundingBox
from .models import DetectionLog
from app.core.database import get_db
from ml_models.agri_ai_system.models.classification.hybrid_symptom_classifier import predict_symptom_image
from ml_models.agri_ai_system.models.classification.insect_classifier import predict_insect_image

router = APIRouter(prefix="/detection", tags=["Detection"])


def _run_classification(crop, diagnosis_type: str) -> dict:
    """
    Runs the real in-process ResNet classifier (symptom or insect) on a cropped corn region.

    The classifiers load images from a file path (Image.open), not an in-memory array, so the
    crop is written to a temp file first. Both classifier modules lazily load and cache their
    PyTorch models on first call (get_symptom_classifier/get_insect_classifier), so only the
    first request after a cold start pays the model-loading cost.
    """
    from PIL import Image

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(suffix=".jpg", delete=False) as tmp:
            tmp_path = tmp.name
        Image.fromarray(crop).save(tmp_path)

        if diagnosis_type == "insect":
            result = predict_insect_image(tmp_path)
        else:
            result = predict_symptom_image(tmp_path)

        return {"status": "ok", "diagnosis_type": diagnosis_type, **result}
    except Exception as e:
        return {"status": "error", "diagnosis_type": diagnosis_type, "message": str(e)}
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)

@router.post("/analyze", response_model=Union[DetectionResponse, DetectionErrorResponse])
async def analyze_image(
    file: UploadFile = File(...),
    diagnosis_type: str = Form(default="symptom"),
    db: AsyncSession = Depends(get_db)
):
    if diagnosis_type not in {"symptom", "insect"}:
        raise HTTPException(status_code=422, detail="diagnosis_type must be 'symptom' or 'insect'")

    image_bytes = await file.read()
    result = run_detection(image_bytes)
    filename = file.filename or "upload.jpg"

    if result.get("error") or not result.get("is_corn"):
        error_msg = result.get("error") or "No clear corn region detected."
        # Log failure
        new_log = DetectionLog(
            id=str(uuid.uuid4()),
            image_filename=filename,
            is_corn=False,
            error_message=error_msg
        )
        db.add(new_log)
        await db.commit()
        return DetectionErrorResponse(message=error_msg)

    # Proceed to classification
    classification = _run_classification(result["crop"], diagnosis_type)
    
    detection_id = str(uuid.uuid4())
    best = result["detection"]
    bbox = best["bbox"]

    # Log success to database
    new_log = DetectionLog(
        id=detection_id,
        image_filename=filename,
        is_corn=True,
        confidence=best["confidence"],
        bbox_x1=bbox["x1"],
        bbox_y1=bbox["y1"],
        bbox_x2=bbox["x2"],
        bbox_y2=bbox["y2"],
        classification_result=classification
    )
    
    db.add(new_log)
    await db.commit()

    return DetectionResponse(
        detection_id=detection_id,
        is_corn=True,
        confidence=best["confidence"],
        bounding_box=BoundingBox(**bbox),
        classification_result=classification,
        message="Corn detected and analyzed.",
        timestamp=datetime.utcnow()
    )

@router.post("/analyze-batch", response_model=List[Union[DetectionResponse, DetectionErrorResponse]])
async def analyze_batch(
    files: List[UploadFile] = File(...),
    diagnosis_type: str = Form(default="symptom"),
    db: AsyncSession = Depends(get_db)
):
    if diagnosis_type not in {"symptom", "insect"}:
        raise HTTPException(status_code=422, detail="diagnosis_type must be 'symptom' or 'insect'")

    responses = []

    for file in files:
        image_bytes = await file.read()
        filename = file.filename or "upload.jpg"
        result = run_detection(image_bytes)
        
        if result.get("error") or not result.get("is_corn"):
            error_msg = result.get("error") or "No clear corn region detected."
            new_log = DetectionLog(
                id=str(uuid.uuid4()),
                image_filename=filename,
                is_corn=False,
                error_message=error_msg
            )
            db.add(new_log)
            responses.append(DetectionErrorResponse(message=error_msg))
            continue
            
        classification = _run_classification(result["crop"], diagnosis_type)
        det_id = str(uuid.uuid4())
        best = result["detection"]
        bbox = best["bbox"]
        
        new_log = DetectionLog(
            id=det_id,
            image_filename=filename,
            is_corn=True,
            confidence=best["confidence"],
            bbox_x1=bbox["x1"],
            bbox_y1=bbox["y1"],
            bbox_x2=bbox["x2"],
            bbox_y2=bbox["y2"],
            classification_result=classification
        )
        db.add(new_log)
        
        responses.append(DetectionResponse(
            detection_id=det_id,
            is_corn=True,
            confidence=best["confidence"],
            bounding_box=BoundingBox(**bbox),
            classification_result=classification,
            message="Corn detected and analyzed.",
            timestamp=datetime.utcnow()
        ))
        
    await db.commit()
    return responses

@router.get("/results/{detection_id}")
async def get_result(
    detection_id: str,
    db: AsyncSession = Depends(get_db)
):
    result = await db.execute(select(DetectionLog).filter(DetectionLog.id == detection_id))
    log = result.scalar_one_or_none()
    
    if not log:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Detection log with id {detection_id} not found"
        )
    return log
