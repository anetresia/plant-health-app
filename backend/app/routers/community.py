from datetime import date, datetime, timezone
import hashlib
import hmac
import re

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Response, UploadFile
from pydantic import ValidationError
from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.auth import current_user
from app.database import get_db
from app.models.person import Person
from app.models.plant import Plant
from app.models.plant_check import PlantCheck
from app.schemas.community import CommunityCard, CommunityDetail, CommunityPage, CommunitySnapshot
from app.schemas.plant_check import PlantAIResult
from app.services.community_photo import normalize_community_photo

router = APIRouter(tags=["Community"])
NO_STORE = {"Cache-Control": "private, no-store", "X-Content-Type-Options": "nosniff"}
PRIVATE_TEXT = re.compile(
    r"\b[\w.!#$%&'*+/=?^`{|}~-]+@[\w-]+(?:\.[\w-]+)+\b"
    r"|\beyJ[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\.[A-Za-z0-9_-]+\b"
    r"|\bAIza[A-Za-z0-9_-]{35}\b"
    r"|\b(?:password|api[ _-]?key|access[ _-]?token)\s*[:=]\s*\S+",
    re.IGNORECASE,
)


def visible_checks(db, person):
    return db.query(PlantCheck).join(Plant).filter(
        Plant.owner_id.is_not(None), Plant.owner_id != person.id,
        PlantCheck.community_shared_at.is_not(None),
        PlantCheck.analysis_status == "completed",
    )


def owner_check(db, person, check_id):
    row = db.query(PlantCheck, Plant.name).join(Plant).filter(
        PlantCheck.id == check_id, Plant.owner_id == person.id
    ).with_for_update().first()
    if row is None:
        raise HTTPException(404, "Assessment not found.")
    return row


def photo_digest(photo):
    return hashlib.sha256(photo).hexdigest()


def snapshot_for(check, name):
    try:
        if check.analysis_status != "completed" or not check.ai_result:
            raise ValueError
        return CommunitySnapshot(
            plant_name=name, symptoms=check.symptoms, check_date=check.check_date,
            assessment=PlantAIResult.model_validate_json(check.ai_result),
        )
    except (ValidationError, ValueError) as error:
        raise HTTPException(409, "Only completed checks with a valid assessment can be shared.") from error


@router.get("/explore", response_model=CommunityPage)
def explore(response: Response, q: str = Query("", max_length=120),
            from_date: date | None = None, to_date: date | None = None,
            cursor: str | None = Query(None, max_length=60), limit: int = Query(12, ge=1, le=24),
            db: Session = Depends(get_db), person: Person = Depends(current_user)):
    response.headers.update(NO_STORE)
    if from_date and to_date and from_date > to_date:
        raise HTTPException(422, "Choose a start date on or before the end date.")
    snapshot = PlantCheck.community_snapshot
    query = visible_checks(db, person)
    if q.strip():
        terms = (snapshot["plant_name"].as_string(), snapshot["symptoms"].as_string(),
                 snapshot["assessment"]["possible_issue"].as_string())
        query = query.filter(or_(*(field.icontains(q.strip(), autoescape=True) for field in terms)))
    if from_date:
        query = query.filter(PlantCheck.check_date >= from_date)
    if to_date:
        query = query.filter(PlantCheck.check_date <= to_date)
    if cursor:
        try:
            time, check_id = cursor.rsplit(",", 1)
            timestamp, last_id = datetime.fromisoformat(time), int(check_id)
            if timestamp.tzinfo or last_id < 1:
                raise ValueError
        except ValueError as error:
            raise HTTPException(422, "Invalid Explore cursor.") from error
        query = query.filter(or_(PlantCheck.community_shared_at < timestamp,
                                 and_(PlantCheck.community_shared_at == timestamp, PlantCheck.id < last_id)))
    rows = query.with_entities(
        PlantCheck.id, snapshot, PlantCheck.community_image.is_not(None), PlantCheck.community_shared_at,
    ).order_by(PlantCheck.community_shared_at.desc(), PlantCheck.id.desc()).limit(limit + 1).all()
    cards = []
    for check_id, data, photo, _ in rows[:limit]:
        approved = CommunitySnapshot.model_validate(data)
        description = " ".join(approved.assessment.explanation.split())
        if len(description) > 180:
            description = description[:177].rstrip() + "..."
        cards.append(CommunityCard(
            id=check_id, plant_name=approved.plant_name, possible_issue=approved.assessment.possible_issue,
            description=description, check_date=approved.check_date, has_image=photo,
        ))
    next_cursor = None
    if len(rows) > limit:
        last = rows[limit - 1]
        next_cursor = f"{last[3].isoformat()},{last[0]}"
    return CommunityPage(items=cards, next_cursor=next_cursor)


@router.get("/explore/{check_id}", response_model=CommunityDetail)
def explore_detail(check_id: int, response: Response, db: Session = Depends(get_db),
                   person: Person = Depends(current_user)):
    response.headers.update(NO_STORE)
    row = visible_checks(db, person).filter(PlantCheck.id == check_id).with_entities(
        PlantCheck.community_snapshot, PlantCheck.community_image.is_not(None),
    ).first()
    if row is None:
        raise HTTPException(404, "Shared assessment not found.", headers=NO_STORE)
    return CommunityDetail(id=check_id, has_image=row[1], **row[0])


@router.get("/explore/{check_id}/image")
def explore_image(check_id: int, db: Session = Depends(get_db),
                  person: Person = Depends(current_user)):
    row = visible_checks(db, person).filter(PlantCheck.id == check_id).with_entities(
        PlantCheck.community_image,
    ).first()
    if row is None or row[0] is None:
        raise HTTPException(404, "Shared photo not found.", headers=NO_STORE)
    return Response(content=row[0], media_type="image/jpeg", headers=NO_STORE)


@router.put("/plant-checks/{check_id}/community-share", status_code=204, response_class=Response)
def publish(check_id: int, preview: str = Form(..., max_length=32768),
            confirmed: bool = Form(...), photo_approved: bool = Form(False),
            image: UploadFile | None = File(None),
            image_digest: str | None = Form(None, pattern=r"^[a-f0-9]{64}$"),
            db: Session = Depends(get_db), person: Person = Depends(current_user)):
    if not confirmed or photo_approved != (image is not None):
        raise HTTPException(422, "Confirm the preview and separately approve any shared photo.")
    check, name = owner_check(db, person, check_id)
    current = snapshot_for(check, name)
    try:
        approved = CommunitySnapshot.model_validate_json(preview)
    except ValidationError as error:
        raise HTTPException(422, "The sharing preview is invalid.") from error
    if approved != current:
        raise HTTPException(409, "The assessment changed. Reopen the preview and confirm again.")
    public_text = (
        approved.plant_name, approved.symptoms, approved.assessment.possible_issue,
        approved.assessment.explanation, *approved.assessment.care_suggestions,
    )
    if any(PRIVATE_TEXT.search(value) for value in public_text):
        raise HTTPException(422, "This assessment contains contact information or a credential. Keep it private.")
    photo = None
    if image:
        if image_digest is None:
            raise HTTPException(422, "Confirm the photo in the sharing preview.")
        raw = image.file.read(5 * 1024 * 1024 + 1)
        if len(raw) > 5 * 1024 * 1024 or not hmac.compare_digest(photo_digest(raw), image_digest):
            raise HTTPException(422, "The image differs from the approved preview or exceeds 5 MB.")
        image.file.seek(0)
        photo = normalize_community_photo(image)
    check.community_snapshot = approved.model_dump(mode="json")
    check.community_image = photo
    check.community_shared_at = datetime.now(timezone.utc).replace(tzinfo=None)
    db.commit()
    return Response(status_code=204, headers=NO_STORE)


@router.delete("/plant-checks/{check_id}/community-share", status_code=204, response_class=Response)
def unpublish(check_id: int, db: Session = Depends(get_db), person: Person = Depends(current_user)):
    check, _ = owner_check(db, person, check_id)
    check.community_shared_at = None
    check.community_snapshot = None
    check.community_image = None
    db.commit()
    return Response(status_code=204, headers=NO_STORE)
