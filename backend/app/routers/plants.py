from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import or_
from sqlalchemy.orm import Session

from app.auth import current_user
from app.database import get_db
from app.models.person import Person
from app.models.plant import Plant
from app.models.plant_check import PlantCheck
from app.schemas.plant import PlantCreate, PlantResponse

router = APIRouter(prefix="/plants", tags=["Plants"])


def owned_plant(db, plant_id, owner_id):
    plant = db.query(Plant).filter_by(id=plant_id, owner_id=owner_id).first()
    if not plant:
        raise HTTPException(404, "Plant not found.")
    return plant


@router.post("/", response_model=PlantResponse, status_code=201)
def add_plant(data: PlantCreate, db: Session = Depends(get_db),
              person: Person = Depends(current_user)):
    plant = Plant(**data.model_dump(), owner_id=person.id, owner_name=person.name)
    db.add(plant)
    db.commit()
    return plant


@router.get("/", response_model=list[PlantResponse])
def list_plants(search: str = "", db: Session = Depends(get_db),
                person: Person = Depends(current_user)):
    query = db.query(Plant).filter_by(owner_id=person.id)
    if search.strip():
        term = search.strip()[:100]
        query = query.filter(or_(Plant.name.contains(term, autoescape=True),
                                 Plant.plant_type.contains(term, autoescape=True),
                                 Plant.location.contains(term, autoescape=True)))
    return query.order_by(Plant.id.desc()).all()


@router.put("/{plant_id}", response_model=PlantResponse)
def edit_plant(plant_id: int, data: PlantCreate, db: Session = Depends(get_db),
               person: Person = Depends(current_user)):
    plant = owned_plant(db, plant_id, person.id)
    for field, value in data.model_dump().items():
        setattr(plant, field, value)
    db.commit()
    return plant


@router.delete("/{plant_id}")
def delete_plant(plant_id: int, db: Session = Depends(get_db),
                 person: Person = Depends(current_user)):
    plant = owned_plant(db, plant_id, person.id)
    db.query(PlantCheck).filter_by(plant_id=plant.id).delete()
    db.delete(plant)
    db.commit()
    return {"message": "Plant and its health checks deleted."}
