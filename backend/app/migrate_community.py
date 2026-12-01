"""Add opt-in community sharing to an existing PlantCare MySQL database."""
from sqlalchemy import inspect, text

from app.database import engine

COLUMNS = {
    "community_shared_at": "DATETIME NULL",
    "community_snapshot": "JSON NULL",
    "community_image": "LONGBLOB NULL",
}


def migrate_community(database=engine):
    if database.dialect.name != "mysql":
        raise RuntimeError("The community migration requires MySQL.")
    with database.begin() as conn:
        schema = inspect(conn)
        if not schema.has_table("plant_checks"):
            raise RuntimeError("Apply the base PlantCare schema before the community migration.")
        existing = {column["name"] for column in schema.get_columns("plant_checks")}
        for column, definition in COLUMNS.items():
            if column not in existing:
                conn.execute(text(f"ALTER TABLE plant_checks ADD COLUMN {column} {definition}"))
        if not any(index["column_names"] == ["community_shared_at", "id"]
                   for index in inspect(conn).get_indexes("plant_checks")):
            conn.execute(text(
                "CREATE INDEX ix_plant_checks_community ON plant_checks (community_shared_at, id)"
            ))


if __name__ == "__main__":
    migrate_community()
