import os
import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import Session
from sqlalchemy.pool import StaticPool

from app import account_limits
from app.config import cors_origins, validate_environment
from app.database import Base, get_db
from app.request_limits import MAX_ACCOUNT_BODY_BYTES

with patch.dict(os.environ, {"APP_ENV": "test", "CORS_ORIGINS": "http://127.0.0.1:5173",
                             "GEMINI_API_KEY": "mock-provider-key"}):
    from app.main import app


class DeploymentSecurityTest(unittest.TestCase):
    def setUp(self):
        environment = patch.dict(os.environ, {"APP_ENV": "test", "ALLOW_SIGNUPS": "true",
                                             "JWT_SECRET": "test-only-signing-secret-at-least-32-bytes"})
        environment.start()
        self.addCleanup(environment.stop)
        limiter = patch.object(account_limits, "account_limiter", account_limits.AccountLimiter())
        limiter.start()
        self.addCleanup(limiter.stop)
        self.engine = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(self.engine.dispose)
        Base.metadata.create_all(self.engine)

        def test_db():
            with Session(self.engine) as session:
                yield session

        app.dependency_overrides[get_db] = test_db
        self.addCleanup(app.dependency_overrides.clear)
        self.client = TestClient(app, client=("192.0.2.5", 5000))
        self.addCleanup(self.client.close)

    def test_readiness_checks_schema_and_sanitizes_connection_errors(self):
        self.assertEqual(self.client.get("/ready").json(), {"status": "ready"})
        empty = create_engine("sqlite://", poolclass=StaticPool, connect_args={"check_same_thread": False})
        self.addCleanup(empty.dispose)

        def empty_db():
            with Session(empty) as session:
                yield session

        app.dependency_overrides[get_db] = empty_db
        response = self.client.get("/ready")
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response.json(), {"detail": "Database is not ready."})

    def test_signup_switch_and_source_rate_limit(self):
        profile = {"name": "Test", "password": "synthetic test password"}
        with patch.dict(os.environ, {"ALLOW_SIGNUPS": "false"}):
            response = self.client.post("/persons/", json={**profile, "email": "closed@example.org"})
            self.assertEqual(response.status_code, 403)
        with patch("app.routers.person.hash_password", return_value="test-hash"):
            for n in range(5):
                result = self.client.post("/persons/", json={**profile, "email": f"user{n}@example.org"})
                self.assertEqual(result.status_code, 201, result.text)
            limited = self.client.post("/persons/", json={**profile, "email": "extra@example.org"},
                                       headers={"X-Forwarded-For": "198.51.100.11"})
        self.assertEqual(limited.status_code, 429)
        self.assertGreater(int(limited.headers["Retry-After"]), 0)

    def test_login_limit_applies_across_source_addresses_before_hashing(self):
        credentials = {"email": "missing@example.org", "password": "synthetic test password"}
        with patch("app.routers.person.hash_password", return_value="test-hash") as hashing:
            for _ in range(8):
                result = self.client.post("/persons/login", json=credentials)
                self.assertEqual(result.status_code, 401)
            with TestClient(app, client=("192.0.2.9", 5000)) as second:
                result = second.post("/persons/login", json=credentials)
            self.assertEqual(result.status_code, 429)
            self.assertEqual(hashing.call_count, 8)

    def test_body_limits_cover_declared_and_streamed_requests(self):
        payload = b"x" * (MAX_ACCOUNT_BODY_BYTES + 1)
        headers = {"Content-Type": "application/json", "Origin": "http://127.0.0.1:5173"}
        declared = self.client.post("/persons/login", content=payload, headers=headers)
        streamed = self.client.post("/persons/login", content=iter([payload[:100], payload[100:]]),
                                    headers=headers)
        for response in (declared, streamed):
            self.assertEqual(response.status_code, 413, response.text)
            self.assertEqual(response.headers["Access-Control-Allow-Origin"], headers["Origin"])

    def test_production_configuration_refuses_missing_values_and_unsafe_origins(self):
        with patch.dict(os.environ, {"APP_ENV": "production"}, clear=True):
            with self.assertRaisesRegex(RuntimeError, "Missing production settings"):
                validate_environment()
        production = {"APP_ENV": "production", "DB_HOST": "database.internal", "DB_PORT": "3306",
                      "DB_NAME": "plantcare", "DB_USER": "plantcare", "DB_PASSWORD": "placeholder-db",
                      "JWT_SECRET": "test-only-signing-secret-at-least-32-bytes",
                      "GEMINI_API_KEY": "placeholder-gemini", "CORS_ORIGINS": " https://plant.example.test/ "}
        with patch.dict(os.environ, production, clear=True):
            validate_environment()
            self.assertEqual(cors_origins(), ["https://plant.example.test"])
            with patch.dict(os.environ, {"CORS_ORIGINS": "*"}):
                with self.assertRaises(RuntimeError):
                    validate_environment()
            with patch.dict(os.environ, {"CORS_ORIGINS": "http://localhost:5173"}):
                with self.assertRaises(RuntimeError):
                    validate_environment()

    def test_cors_allows_existing_methods_but_rejects_other_origins(self):
        headers = {"Origin": "http://127.0.0.1:5173", "Access-Control-Request-Method": "PUT",
                   "Access-Control-Request-Headers": "authorization,content-type"}
        allowed = self.client.options("/plant-checks/1/community-share", headers=headers)
        self.assertEqual(allowed.status_code, 200)
        self.assertEqual(allowed.headers["Access-Control-Allow-Origin"], headers["Origin"])
        denied = self.client.options("/plant-checks/1/community-share",
                                     headers={**headers, "Origin": "https://other.example.test"})
        self.assertEqual(denied.status_code, 400)
        self.assertNotIn("Access-Control-Allow-Origin", denied.headers)
