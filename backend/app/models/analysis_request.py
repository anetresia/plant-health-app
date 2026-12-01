from sqlalchemy import Column, DateTime, ForeignKey, Integer
from sqlalchemy import Index

from app.database import Base


class AnalysisRequest(Base):
    __tablename__ = "analysis_requests"
    __table_args__ = (Index("ix_analysis_requests_person_time", "person_id", "started_at"),)

    id = Column(Integer, primary_key=True)
    person_id = Column(Integer, ForeignKey("persons.id"), nullable=False)
    started_at = Column(DateTime, nullable=False)
