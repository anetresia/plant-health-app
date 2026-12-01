import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

os.environ["JWT_SECRET"] = "local-test-signing-secret-for-isolated-test"
os.environ["GEMINI_API_KEY"] = "mock-provider-key"

from app.database import Base, get_db
from app.main import app


class JournalWorkflowTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", poolclass=StaticPool,
                                    connect_args={"check_same_thread": False})

        @event.listens_for(self.engine, "connect")
        def enforce_foreign_keys(connection, _record):
            connection.execute("PRAGMA foreign_keys=ON")

        Base.metadata.create_all(self.engine)
        session_factory = sessionmaker(bind=self.engine)

        def test_db():
            with session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = test_db
        self.client = TestClient(app)
        self.addCleanup(self.client.close)
        self.addCleanup(self.engine.dispose)
        self.addCleanup(app.dependency_overrides.clear)

    def sign_in(self, name):
        credentials = {"email": f"{name}@example.org", "password": "a long test password"}
        registration = self.client.post("/persons/", json={"name": name, **credentials})
        self.assertEqual(registration.status_code, 201, registration.text)
        login = self.client.post("/persons/login", json=credentials)
        self.assertEqual(login.status_code, 200, login.text)
        return {"Authorization": f"Bearer {login.json()['access_token']}"}

    def test_user_isolation_resume_and_delete(self):
        owner = self.sign_in("gardener")
        other = self.sign_in("visitor")
        plants = "/plants/"
        self.assertEqual(self.client.get(plants).status_code, 401)
        details = {"name": "Basil", "plant_type": "Herb"}
        plant = self.client.post(plants, json=details, headers=owner)
        self.assertEqual(plant.status_code, 201, plant.text)
        plant_id = plant.json()["id"]
        plant_url = f"{plants}{plant_id}"
        self.assertEqual(self.client.get(plants, headers=other).json(), [])
        self.assertEqual(self.client.put(plant_url, json=details, headers=other).status_code, 404)
        self.assertEqual(self.client.delete(plant_url, headers=other).status_code, 404)
        self.assertEqual(self.client.put(plant_url, json={**details, "location": "Kitchen"},
                                         headers=owner).json()["location"], "Kitchen")
        payload = {"plant_id": plant_id, "symptoms": "Several yellow leaves",
                   "check_date": "2026-11-30",
                   "request_id": "ac5349d8-14f3-453b-a4b1-44816c44b5be"}
        checks = "/plant-checks/"
        self.assertEqual(self.client.post(checks, data=payload, headers=other).status_code, 404)
        check = self.client.post(checks, data=payload, headers=owner)
        self.assertEqual(check.status_code, 200, check.text)
        self.assertEqual(check.json()["status"], "awaiting")
        duplicate = self.client.post(checks, data=payload, headers=owner)
        self.assertEqual(duplicate.json()["id"], check.json()["id"])

        history = f"{checks}plant/{plant_id}"
        self.assertEqual(self.client.get(history, headers=other).status_code, 404)
        self.assertEqual(len(self.client.get(history, headers=owner).json()), 1)
        analyze = f"{checks}{check.json()['id']}/analyze"
        self.assertEqual(self.client.post(analyze, headers=other).status_code, 404)
        self.assertEqual(self.client.post(analyze, headers=owner).status_code, 400)
        report = {"possible_issue": "Water stress", "explanation": "Example assessment",
                  "care_suggestions": ["Check soil moisture"], "expert_advice_needed": False}
        files = {"image": ("sample.png", b"\x89PNG\r\n\x1a\nfixture", "image/png")}
        with patch("app.routers.plant_checks.analyze_plant", return_value=report):
            result = self.client.post(analyze, headers=owner, files=files)
            self.assertEqual(result.status_code, 200, result.text)
            self.assertEqual(result.json()["status"], "completed")
            self.assertEqual(self.client.post(analyze, headers=owner, files=files).status_code, 409)
        fresh_payload = {key: value for key, value in payload.items() if key != "request_id"}
        with patch("app.routers.plant_checks.analyze_plant", side_effect=RuntimeError("provider failure")):
            for _ in range(2):
                failed_check = self.client.post(checks, data=fresh_payload, headers=owner).json()
                failed_url = f"{checks}{failed_check['id']}/analyze"
                failure = self.client.post(failed_url, headers=owner, files=files)
                self.assertEqual(failure.status_code, 503, failure.text)
                stored = self.client.get(history, headers=owner).json()[0]
                self.assertEqual(stored["status"], "failed")
            throttled_check = self.client.post(checks, data=fresh_payload, headers=owner).json()
            throttled_url = f"{checks}{throttled_check['id']}/analyze"
            self.assertEqual(self.client.post(throttled_url, headers=owner, files=files).status_code, 429)
        self.assertEqual(self.client.delete(plant_url, headers=owner).status_code, 200)
        self.assertEqual(self.client.get(history, headers=owner).status_code, 404)

    def test_community_privacy_preview_search_photo_and_unshare(self):
        from hashlib import sha256
        from io import BytesIO
        import json
        from PIL import Image, PngImagePlugin

        owner = self.sign_in("publisher")
        reader = self.sign_in("reader")
        plant = self.client.post("/plants/", json={"name": "Jade", "plant_type": "Succulent",
                                                   "location": "Private location"}, headers=owner).json()
        plant_id = plant["id"]
        report = {"possible_issue": "Water stress", "explanation": "Soil stays wet too long.",
                  "care_suggestions": ["Check the pot drainage"], "expert_advice_needed": False}
        symptoms = "Lower leaves are turning yellow."
        preview = {"plant_name": "Jade", "symptoms": symptoms, "check_date": "2026-11-30", "assessment": report}
        body = {"preview": json.dumps(preview), "confirmed": "true"}
        pending = self.client.post("/plant-checks/", headers=owner, data={
            "plant_id": plant_id, "symptoms": symptoms, "check_date": "2026-11-30",
        }).json()
        check_id = pending["id"]
        share = f"/plant-checks/{check_id}/community-share"
        detail = f"/explore/{check_id}"
        image = detail + "/image"
        analyze = f"/plant-checks/{check_id}/analyze"
        self.assertEqual(self.client.get("/explore").status_code, 401)
        self.assertEqual(self.client.get(detail, headers=reader).status_code, 404)
        self.assertEqual(self.client.get(image, headers=reader).status_code, 404)
        self.assertEqual(self.client.put(share, headers=owner, data=body).status_code, 409)
        files = {"image": ("sample.jpg", b"\xff\xd8\xfffixture", "image/jpeg")}
        with patch("app.routers.plant_checks.analyze_plant", return_value=report):
            completed = self.client.post(analyze, headers=owner, files=files)
        self.assertEqual(completed.status_code, 200, completed.text)
        self.assertFalse(completed.json()["community_shared"])
        self.assertEqual(self.client.get("/explore", headers=reader).json()["items"], [])
        self.assertEqual(self.client.put(share, headers=owner, data={**body, "confirmed":"false"}).status_code, 422)
        changed = json.dumps({**preview, "plant_name":"Changed"})
        self.assertEqual(self.client.put(share, headers=owner, data={**body, "preview":changed}).status_code, 409)
        self.assertEqual(self.client.put(share, headers=reader, data=body).status_code, 404)

        original = BytesIO()
        metadata = PngImagePlugin.PngInfo()
        metadata.add_text("private", "private image metadata")
        Image.new("RGB", (1400, 100), "green").save(original, "PNG", pnginfo=metadata)
        photo = original.getvalue()
        upload = {"image": ("approved.png", photo, "image/png")}
        self.assertEqual(self.client.put(share, headers=owner, data=body, files=upload).status_code, 422)
        self.assertEqual(self.client.put(share, headers=owner, data={
            **body,"photo_approved":"true","image_digest":"0"*64,
        }, files=upload).status_code, 422)
        shared = self.client.put(share, headers=owner, data={
            **body,"photo_approved":"true","image_digest":sha256(photo).hexdigest(),
        }, files=upload)
        self.assertEqual(shared.status_code, 204, shared.text)
        for term in ("jade", "water stress", "yellow"):
            cards = self.client.get("/explore", headers=reader, params={"q":term}).json()["items"]
            self.assertEqual(len(cards), 1, cards)
            self.assertEqual(set(cards[0]), {"id","plant_name","possible_issue","description","check_date","has_image"})
        self.assertEqual(self.client.get("/explore", headers=reader, params={"q":"%"}).json()["items"], [])
        self.assertEqual(self.client.get("/explore", headers=reader, params={"from_date":"2026-12-01"}).json()["items"], [])
        self.assertEqual(self.client.get("/explore", headers=owner).json()["items"], [])
        published = self.client.get(detail, headers=reader)
        self.assertEqual(published.json(), {**preview,"id":check_id,"has_image":True})
        self.assertIn("no-store",published.headers["cache-control"])
        self.assertEqual(self.client.get(image).status_code, 401)
        photo_response = self.client.get(image, headers=reader)
        self.assertEqual(photo_response.headers["content-type"], "image/jpeg")
        self.assertIn("no-store",photo_response.headers["cache-control"])
        with Image.open(BytesIO(photo_response.content)) as cleaned:
            self.assertEqual(cleaned.width, 1200)
            self.assertNotIn("private", cleaned.info)
            self.assertFalse(cleaned.getexif())
        self.assertEqual(self.client.put(f"/plants/{plant_id}", json={"name":"New name","plant_type":"Succulent"}, headers=owner).status_code, 200)
        self.assertEqual(self.client.get(detail, headers=reader).json()["plant_name"], "Jade")
        self.assertEqual(self.client.put(share, headers=owner, data=body).status_code, 409)
        self.assertEqual(self.client.put(f"/plants/{plant_id}", json={"name":"Hijack","plant_type":"Succulent"}, headers=reader).status_code, 404)
        self.assertEqual(self.client.delete(f"/plants/{plant_id}", headers=reader).status_code, 404)
        self.assertEqual(self.client.get(f"/plant-checks/plant/{plant_id}", headers=reader).status_code, 404)
        self.assertEqual(self.client.post(analyze, headers=reader, files=files).status_code, 404)
        self.assertEqual(self.client.delete(share, headers=reader).status_code, 404)
        self.assertEqual(self.client.delete(share, headers=owner).status_code, 204)
        self.assertEqual(self.client.get(detail, headers=reader).status_code, 404)
        self.assertEqual(self.client.get(image, headers=reader).status_code, 404)
        self.assertEqual(self.client.get("/explore", headers=reader).json()["items"], [])
        private = self.client.get(f"/plant-checks/plant/{plant_id}", headers=owner).json()[0]
        self.assertEqual(private["ai_result"], report)
        self.assertFalse(private["community_shared"])
        private_name = "reader@example.test"
        self.assertEqual(self.client.put(f"/plants/{plant_id}", json={"name":private_name,"plant_type":"Succulent"}, headers=owner).status_code, 200)
        self.assertEqual(self.client.put(share, headers=owner, data={
            **body, "preview":json.dumps({**preview,"plant_name":private_name}),
        }).status_code, 422)
        self.assertEqual(self.client.get(detail, headers=reader).status_code, 404)
        self.assertEqual(self.client.put(f"/plants/{plant_id}", json={"name":"New name","plant_type":"Succulent"}, headers=owner).status_code, 200)
        preview["plant_name"] = "New name"
        self.assertEqual(self.client.put(share, headers=owner, data={**body, "preview":json.dumps(preview)}).status_code, 204)
        self.assertFalse(self.client.get(detail, headers=reader).json()["has_image"])
        self.assertEqual(self.client.delete(f"/plants/{plant_id}", headers=owner).status_code, 200)
        self.assertEqual(self.client.get(detail, headers=reader).status_code, 404)
