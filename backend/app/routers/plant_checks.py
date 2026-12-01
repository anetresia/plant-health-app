from uuid import UUID
from sqlalchemy.exc import IntegrityError
from datetime import datetime, timedelta, timezone
from starlette.concurrency import run_in_threadpool
from app.auth import current_user
from app.models.analysis_request import AnalysisRequest
from app.models.person import Person
from app.routers.plants import owned_plant

import json
from datetime import date
from typing import Optional

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    UploadFile,
    File,
    Form,
)
from pydantic import ValidationError
from sqlalchemy.orm import Session

from app.database import get_db
from app.models.plant import Plant
from app.models.plant_check import PlantCheck
from app.schemas.plant_check import (
    PlantAIResult,
    PlantCheckResponse,
)
from app.services.service import (
    analyze_plant,
    PlantImageValidationError,
)

router = APIRouter(
    prefix="/plant-checks",
    tags=["Plant Checks"],
)

MAX_IMAGE_SIZE = 5 * 1024 * 1024

ALLOWED_IMAGE_TYPES = {
    "image/jpeg": b"\xff\xd8\xff",
    "image/png": b"\x89PNG\r\n\x1a\n",
    "image/webp": b"RIFF",
}

PLANT_SYMPTOM_KEYWORDS = {
    "yellow", "yellowing", "brown", "spots", "spot",
    "curl", "curling", "curled", "wilting", "wilt",
    "drooping", "dry", "drying", "holes", "hole",
    "insects", "insect", "pests", "pest", "aphids",
    "fungus", "fungal", "mold", "mildew", "rot",
    "rotting", "black", "white", "powder", "sticky",
    "stunted", "discoloration", "discolored", "dying",
    "decay", "leaves", "leaf", "stem", "root", "roots",
    "flowers", "flower", "fruit", "blight", "lesions",
    "damage", "damaged", "growth", "falling", "fallen",
    "burnt", "burning",
}


# --------------------------------------------------
# SYMPTOM VALIDATION
# --------------------------------------------------

def validate_symptoms(symptoms: str):
    words = set(
        symptoms.lower()
        .replace(",", " ")
        .replace(".", " ")
        .replace("-", " ")
        .split()
    )

    if len(symptoms.strip()) < 5:
        raise HTTPException(
            status_code=422,
            detail="Please describe your plant symptoms.",
        )

    if not words.intersection(PLANT_SYMPTOM_KEYWORDS):
        raise HTTPException(
            status_code=422,
            detail=(
                "Describe plant symptoms such as yellow leaves, "
                "curling leaves, or brown spots."
            ),
        )


# --------------------------------------------------
# IMAGE VALIDATION
# --------------------------------------------------

async def validate_image(image: Optional[UploadFile]):
    """
    An image is required for plant health analysis.
    Validate file type, size, and file signature.
    """

    if image is None or not image.filename:
        print("[IMAGE CHECK] FAILED: No image uploaded.")

        raise HTTPException(
            status_code=400,
            detail=(
                "Please upload an image of your selected plant "
                "before starting the analysis."
            ),
        )

    content_type = (image.content_type or "").lower()


    if content_type not in ALLOWED_IMAGE_TYPES:
        print("[IMAGE CHECK] FAILED: Unsupported image format.")

        raise HTTPException(
            status_code=400,
            detail=(
                "Unsupported image format. "
                "Please upload a JPG, PNG, or WebP image."
            ),
        )

    image_bytes = await image.read(MAX_IMAGE_SIZE + 1)

    if not image_bytes:
        print("[IMAGE CHECK] FAILED: Empty image.")

        raise HTTPException(
            status_code=400,
            detail="The uploaded image is empty.",
        )

    if len(image_bytes) > MAX_IMAGE_SIZE:
        print("[IMAGE CHECK] FAILED: Image exceeds 5 MB.")

        raise HTTPException(
            status_code=413,
            detail="Image size must not exceed 5 MB.",
        )

    expected_signature = ALLOWED_IMAGE_TYPES[content_type]

    if not image_bytes.startswith(expected_signature):
        print(
            "[IMAGE CHECK] FAILED: File signature does not match."
        )

        raise HTTPException(
            status_code=400,
            detail=(
                "The uploaded file does not match its image type."
            ),
        )

    if content_type == "image/webp":
        if len(image_bytes) < 12 or image_bytes[8:12] != b"WEBP":
            print("[IMAGE CHECK] FAILED: Invalid WebP image.")

            raise HTTPException(
                status_code=400,
                detail="The uploaded WebP image is invalid.",
            )

    print(
        f"[IMAGE CHECK] Basic validation passed. "
        f"Received {len(image_bytes)} bytes."
    )

    return image_bytes, content_type


# --------------------------------------------------
# DATABASE RESULT HELPERS
# --------------------------------------------------

def parse_ai_result(value):
    if not value:
        return None

    try:
        result = json.loads(value)

        if not isinstance(result, dict):
            return None

        return PlantAIResult.model_validate(
            result
        ).model_dump()

    except (
        json.JSONDecodeError,
        ValidationError,
        TypeError,
    ):
        return None


def build_plant_check_response(check: PlantCheck):
    return {
        "id": check.id,
        "community_shared": check.community_shared_at is not None,
        "status": "completed" if check.ai_result else (
            "failed" if check.analysis_status == "analyzing" and check.analysis_started_at
            and check.analysis_started_at < datetime.now(timezone.utc).replace(tzinfo=None) - timedelta(minutes=5)
            else check.analysis_status
        ),
        "plant_id": check.plant_id,
        "symptoms": check.symptoms,
        "ai_result": parse_ai_result(check.ai_result),
        "check_date": check.check_date,
    }


# --------------------------------------------------
# CREATE PLANT CHECK
# --------------------------------------------------

@router.post(
    "/",
    response_model=PlantCheckResponse,
)
def create_plant_check(
    plant_id: int = Form(...),
    symptoms: str = Form(..., min_length=5, max_length=2000),
    check_date: date = Form(...),
    request_id: UUID | None = Form(None),
    db: Session = Depends(get_db),
    person: Person = Depends(current_user),
):
    validate_symptoms(symptoms)

    plant = (
        db.query(Plant)
        .filter(Plant.id == plant_id, Plant.owner_id == person.id)
        .first()
    )

    if not plant:
        raise HTTPException(
            status_code=404,
            detail="Plant not found.",
        )

    plant_check = PlantCheck(
        request_id=str(request_id) if request_id else None,
        plant_id=plant_id,
        symptoms=symptoms.strip(),
        check_date=check_date,
    )

    db.add(plant_check)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.query(PlantCheck).filter_by(
            plant_id=plant_id, request_id=str(request_id)
        ).first() if request_id else None
        if (existing and existing.symptoms == symptoms.strip()
                and existing.check_date == check_date):
            return build_plant_check_response(existing)
        raise HTTPException(409, "The health check could not be saved.")
    db.refresh(plant_check)

    print(
        f"[PLANT CHECK] Created check {plant_check.id} "
        f"for plant {plant_id}."
    )

    return build_plant_check_response(plant_check)


# --------------------------------------------------
# ANALYSE PLANT CHECK
# --------------------------------------------------

@router.post(
    "/{check_id}/analyze",
    response_model=PlantCheckResponse,
)
async def analyze_plant_check(
    check_id: int,
    image: Optional[UploadFile] = File(None),
    db: Session = Depends(get_db),
    person: Person = Depends(current_user),
):
    print(
        f"\n[REQUEST] Analysis requested for check {check_id}."
    )

    plant_check = (
        db.query(PlantCheck)
        .join(Plant)
        .filter(PlantCheck.id == check_id, Plant.owner_id == person.id)
        .first()
    )

    if not plant_check:
        raise HTTPException(
            status_code=404,
            detail="Plant check not found.",
        )

    validate_symptoms(plant_check.symptoms)

    plant = (
        db.query(Plant)
        .filter(Plant.id == plant_check.plant_id, Plant.owner_id == person.id)
        .first()
    )

    if not plant:
        raise HTTPException(
            status_code=404,
            detail="Plant not found.",
        )

    # Step 1: Require and validate the uploaded image.
    image_bytes, image_mime_type = await validate_image(image)

    now = datetime.now(timezone.utc).replace(tzinfo=None, microsecond=0)
    # Serialize claims and quota decisions for each account across workers.
    db.query(Person).filter_by(id=person.id).with_for_update().one()
    requests = db.query(AnalysisRequest).filter_by(person_id=person.id)
    recent = requests.filter(
        AnalysisRequest.started_at >= now - timedelta(minutes=1)
    ).with_for_update().all()
    if len(recent) >= 3:
        raise HTTPException(429, "Analysis limit reached. Try again in a minute.")
    claimed = db.query(PlantCheck).filter(
        PlantCheck.id == check_id,
        PlantCheck.ai_result.is_(None),
        (PlantCheck.analysis_started_at.is_(None)) |
        (PlantCheck.analysis_started_at < now - timedelta(seconds=15)),
        (PlantCheck.analysis_status != "analyzing") |
        (PlantCheck.analysis_started_at < now - timedelta(minutes=5)),
    ).update({"analysis_status": "analyzing", "analysis_started_at": now})
    if not claimed:
        raise HTTPException(409, "Analysis is already running or complete.")
    requests.filter(AnalysisRequest.started_at < now - timedelta(minutes=1)).delete()
    db.add(AnalysisRequest(person_id=person.id, started_at=now))
    plant_name, plant_type, symptoms = plant.name, plant.plant_type, plant_check.symptoms
    db.commit()

    try:
        raw_result = await run_in_threadpool(
            analyze_plant,
            plant_name=plant_name, plant_type=plant_type,
            symptoms=symptoms, image_bytes=image_bytes,
            image_mime_type=image_mime_type,
        )
        validated_result = PlantAIResult.model_validate(raw_result)
    except Exception as error:
        db.query(PlantCheck).filter_by(id=check_id, analysis_started_at=now).update(
            {"analysis_status": "failed"}
        )
        db.commit()
        if isinstance(error, PlantImageValidationError):
            raise HTTPException(400, str(error)) from error
        raise HTTPException(503, "Analysis is temporarily unavailable. Try again.") from error

    result = json.dumps(validated_result.model_dump(), ensure_ascii=False)
    updated = db.query(PlantCheck).filter_by(
        id=check_id, analysis_started_at=now
    ).update({"analysis_status": "completed", "ai_result": result})
    if not updated:
        raise HTTPException(409, "This health check is no longer available.")
    db.commit()
    return build_plant_check_response(db.get(PlantCheck, check_id))


# --------------------------------------------------
# GET PLANT CHECK HISTORY
# --------------------------------------------------

@router.get(
    "/plant/{plant_id}",
    response_model=list[PlantCheckResponse],
)
def get_plant_checks(
    plant_id: int,
    db: Session = Depends(get_db),
    person: Person = Depends(current_user),
):
    owned_plant(db, plant_id, person.id)
    checks = (
        db.query(PlantCheck)
        .filter(PlantCheck.plant_id == plant_id)
        .order_by(PlantCheck.check_date.desc(), PlantCheck.id.desc())
        .all()
    )

    return [
        build_plant_check_response(check)
        for check in checks
    ]
