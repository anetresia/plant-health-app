"""Administrative recovery for profiles that predate password authentication."""
import argparse
from getpass import getpass

from app.auth import hash_password
from app.database import SessionLocal
from app.models.person import Person
from app.models.plant import Plant


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    enroll = commands.add_parser("enroll")
    enroll.add_argument("person_id", type=int)
    assign = commands.add_parser("assign")
    assign.add_argument("person_id", type=int)
    assign.add_argument("plant_id", type=int)
    args = parser.parse_args()

    with SessionLocal() as db:
        person = db.query(Person).filter_by(id=args.person_id).with_for_update().first()
        if not person:
            parser.error("Profile ID does not exist.")
        if args.command == "enroll":
            if person.password_hash:
                parser.error("Profile already has a password.")
            password = getpass("Password for the verified profile: ")
            if not 12 <= len(password) <= 128:
                parser.error("Password must be between 12 and 128 characters.")
            person.password_hash = hash_password(password)
        else:
            plant = db.query(Plant).filter_by(id=args.plant_id).with_for_update().first()
            if not plant or plant.owner_id is not None:
                parser.error("Plant must exist and be currently unassigned.")
            if not person.password_hash:
                parser.error("Enroll the verified profile before assigning plants.")
            plant.owner_id = person.id
        db.commit()


if __name__ == "__main__":
    main()
