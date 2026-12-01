import hmac

from fastapi import APIRouter, Depends, HTTPException, Request
from pydantic import BaseModel, EmailStr, Field
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.account_limits import limit_account_request
from app.config import registration_enabled
from app.auth import current_user, hash_password, secret, token_for
from app.database import get_db
from app.models.person import Person
from app.schemas.person import PersonResponse

router = APIRouter(prefix="/persons", tags=["Persons"])


class Credentials(BaseModel):
    email: EmailStr
    password: str = Field(min_length=12, max_length=128)


class Registration(Credentials):
    name: str = Field(min_length=1, max_length=100)


@router.post("/", response_model=PersonResponse, status_code=201)
def register(data: Registration, request: Request, db: Session = Depends(get_db)):
    if not registration_enabled():
        raise HTTPException(403, "Account registration is currently closed.")
    limit_account_request(request, "register", data.email)
    secret()
    if not data.name.strip():
        raise HTTPException(422, "Enter your name.")
    person = Person(name=data.name.strip(), email=data.email.lower(),
                    password_hash=hash_password(data.password))
    db.add(person)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(409, "Unable to register with this email.")
    return person


@router.post("/login")
def login(data: Credentials, request: Request, db: Session = Depends(get_db)):
    limit_account_request(request, "login", data.email)
    person = db.query(Person).filter(Person.email == data.email.lower()).first()
    stored = (person.password_hash if person else None)
    salt = stored.split(":")[0] if stored else "00" * 16
    candidate = hash_password(data.password, salt)
    if not stored or not hmac.compare_digest(candidate, stored):
        raise HTTPException(401, "Invalid email or password.")
    return {**PersonResponse.model_validate(person).model_dump(),
            "access_token": token_for(person)}


@router.get("/me", response_model=PersonResponse)
def me(person: Person = Depends(current_user)):
    return person
