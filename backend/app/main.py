from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import select, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import cors_origins, validate_environment
from app.database import get_db
from app.models.analysis_request import AnalysisRequest
from app.models.person import Person
from app.models.plant import Plant
from app.models.plant_check import PlantCheck
from app.request_limits import RequestBodyLimit
from app.routers.community import router as community_router
from app.routers.person import router as person_router
from app.routers.plant_checks import router as plant_checks_router
from app.routers.plants import router as plants_router


@asynccontextmanager
async def lifespan(_app):
    validate_environment()
    yield


app = FastAPI(title="AI Plant Health Analysis System", version="1.0.0", lifespan=lifespan)


@app.exception_handler(RequestValidationError)
async def invalid_request(_request: Request, error: RequestValidationError):
    fields = ", ".join(".".join(map(str, item["loc"][1:])) for item in error.errors())
    return JSONResponse(status_code=422, content={"detail": f"Check these fields: {fields}."})


app.add_middleware(RequestBodyLimit)
app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins(),
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type"],
    allow_credentials=False,
)

app.include_router(person_router)
app.include_router(plants_router)
app.include_router(plant_checks_router)
app.include_router(community_router)


@app.get("/")
def home():
    return {"message": "AI Plant Health API is running"}


@app.get("/ready")
def readiness(db: Session = Depends(get_db)):
    try:
        db.execute(text("SELECT 1"))
        for model in (Person, Plant, PlantCheck, AnalysisRequest):
            db.execute(select(model.__table__).limit(0))
    except SQLAlchemyError:
        raise HTTPException(503, "Database is not ready.") from None
    return {"status": "ready"}
