from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

PlantLabel = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]


class PlantCreate(BaseModel):
    name: PlantLabel
    plant_type: PlantLabel
    location: Location | None = None


class PlantResponse(PlantCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    owner_name: str
