"""Run from backend with python -m app.migrate after taking a MySQL backup."""
from sqlalchemy import inspect, text

from app.database import Base, engine
from app.models.analysis_request import AnalysisRequest
from app.models.person import Person
from app.models.plant import Plant
from app.models.plant_check import PlantCheck


def migrate():
    Base.metadata.create_all(engine)
    additions = {
        "persons": {"password_hash": "VARCHAR(255) NULL"},
        "plants": {"owner_id": "INTEGER NULL"},
        "plant_checks": {
            "analysis_status": "VARCHAR(20) NOT NULL DEFAULT 'awaiting'",
            "analysis_started_at": "DATETIME NULL",
            "request_id": "VARCHAR(36) NULL",
        },
    }
    with engine.begin() as conn:
        for table, fields in additions.items():
            existing = {column["name"] for column in inspect(conn).get_columns(table)}
            for field, definition in fields.items():
                if field not in existing:
                    conn.execute(text(f"ALTER TABLE {table} ADD COLUMN {field} {definition}"))
        if not any(fk["constrained_columns"] == ["owner_id"]
                   for fk in inspect(conn).get_foreign_keys("plants")):
            conn.execute(text(
                "ALTER TABLE plants ADD CONSTRAINT fk_plants_owner "
                "FOREIGN KEY (owner_id) REFERENCES persons(id)"
            ))
        if not any(index["column_names"] == ["request_id"] and index["unique"]
                   for index in inspect(conn).get_indexes("plant_checks")):
            conn.execute(text("CREATE UNIQUE INDEX uq_check_request ON plant_checks (request_id)"))
        conn.execute(text(
            "UPDATE plant_checks SET analysis_status = 'completed' "
            "WHERE ai_result IS NOT NULL AND analysis_status = 'awaiting'"
        ))


if __name__ == "__main__":
    migrate()
