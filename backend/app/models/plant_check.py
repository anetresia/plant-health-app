from sqlalchemy import Column, Date, DateTime, String, ForeignKey, Integer, Text, JSON, LargeBinary, Index
from sqlalchemy.dialects.mysql import LONGBLOB
from sqlalchemy.orm import deferred
from app.database import Base


class PlantCheck(Base):
    __tablename__ = "plant_checks"

    id = Column(Integer, primary_key=True)

    plant_id = Column(
        Integer,
        ForeignKey("plants.id"),
        nullable=False
    )

    symptoms = Column(Text, nullable=False)

    ai_result = Column(
        Text,
        nullable=True
    )

    check_date = Column(
        Date,
        nullable=False
    )
    analysis_status = Column(String(20), nullable=False, server_default="awaiting")
    analysis_started_at = Column(DateTime, nullable=True)
    request_id = Column(String(36), unique=True, nullable=True)

    community_shared_at = Column(DateTime, nullable=True)
    community_snapshot = deferred(Column(JSON(none_as_null=True), nullable=True))
    community_image = deferred(Column(LargeBinary().with_variant(LONGBLOB(), "mysql"), nullable=True))

    __table_args__ = (Index("ix_plant_checks_community", "community_shared_at", "id"),)
