from datetime import date

from pydantic import BaseModel, ConfigDict, Field

from app.schemas.plant_check import PlantAIResult


class CommunitySnapshot(BaseModel):
    model_config = ConfigDict(extra="forbid")
    plant_name: str = Field(min_length=1, max_length=100)
    symptoms: str = Field(min_length=1)
    check_date: date
    assessment: PlantAIResult


class CommunityCard(BaseModel):
    id: int
    plant_name: str
    possible_issue: str
    description: str
    check_date: date
    has_image: bool


class CommunityDetail(CommunitySnapshot):
    id: int
    has_image: bool


class CommunityPage(BaseModel):
    items: list[CommunityCard]
    next_cursor: str | None = None
