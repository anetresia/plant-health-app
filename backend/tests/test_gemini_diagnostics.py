import os
import unittest
from types import SimpleNamespace
from unittest.mock import call, patch

from google.genai.errors import ClientError, ServerError
from httpx import ConnectError, ReadTimeout

with patch.dict(os.environ, {"GEMINI_API_KEY": "mock-provider-key"}):
    from app.services import service


class GeminiDiagnosticsTest(unittest.TestCase):
    def test_transport_retries_keep_backoff_and_separate_exception_types(self):
        failures = [
            ServerError(503, {"error": {"status": "UNAVAILABLE", "message": "private-image-content"}}),
            ReadTimeout("private-token"),
            ConnectError("private-key"),
        ]
        with (patch.object(service.client.models, "generate_content", side_effect=failures) as generate,
              patch.object(service.time, "sleep") as sleep,
              self.assertLogs(service.logger, level="INFO") as records):
            with self.assertRaisesRegex(RuntimeError, "temporarily unavailable"):
                service._call_gemini([], stage="image_verification")
        self.assertEqual(generate.call_count, 3)
        self.assertEqual(sleep.call_args_list, [call(2), call(4)])
        self.assertIn("stage=image_verification attempt=1/3 category=provider_server_error exception=ServerError http_status=503 provider_status=UNAVAILABLE", records.output[0])
        self.assertIn("category=read_timeout exception=ReadTimeout http_status=-", records.output[1])
        self.assertIn("category=connection_error exception=ConnectError http_status=-", records.output[2])
        self.assertTrue(records.output[0].endswith("retry=yes"))
        self.assertTrue(records.output[2].endswith("retry=no"))
        self.assertNotIn("private-", "\n".join(records.output))

    def test_quota_reason_is_logged_without_provider_message_or_metadata(self):
        quota = ClientError(429, {"error": {
            "status": "RESOURCE_EXHAUSTED", "message": "private-account@example.test",
            "details": [{"@type": "type.googleapis.com/google.rpc.ErrorInfo",
                         "reason": "RATE_LIMIT_EXCEEDED", "metadata": {"key": "private-value"}}],
        }})
        with (patch.object(service.client.models, "generate_content",
                           side_effect=[quota, SimpleNamespace(text='{"ok": true}')]),
              patch.object(service.time, "sleep") as sleep,
              self.assertLogs(service.logger, level="INFO") as records):
            self.assertEqual(service._call_gemini([], stage="plant_health_assessment"), {"ok": True})
        sleep.assert_called_once_with(2)
        self.assertIn("stage=plant_health_assessment", records.output[0])
        self.assertIn("http_status=429 provider_status=RESOURCE_EXHAUSTED provider_reason=RATE_LIMIT_EXCEEDED", records.output[0])
        self.assertIn("http_status=200", records.output[1])
        self.assertNotIn("private-", "\n".join(records.output))

    def test_invalid_request_does_not_retry_and_redacts_unknown_provider_values(self):
        failure = ClientError(400, {"error": {"status": "private-status", "details": [
            {"@type": "type.googleapis.com/google.rpc.ErrorInfo", "reason": "private-reason"},
        ]}})
        with (patch.object(service.client.models, "generate_content", side_effect=failure) as generate,
              patch.object(service.time, "sleep") as sleep,
              self.assertLogs(service.logger) as records):
            with self.assertRaisesRegex(RuntimeError, "could not complete"):
                service._call_gemini([], stage="image_verification")
        generate.assert_called_once()
        sleep.assert_not_called()
        self.assertIn("category=invalid_request exception=ClientError http_status=400 provider_status=- provider_reason=-", records.output[0])
        self.assertTrue(records.output[0].endswith("retry=no"))

    def test_invalid_json_retains_immediate_retry(self):
        with (patch.object(service.client.models, "generate_content",
                           side_effect=[SimpleNamespace(text="private-invalid-json"), SimpleNamespace(text="{}")]),
              patch.object(service.time, "sleep") as sleep,
              self.assertLogs(service.logger, level="INFO") as records):
            self.assertEqual(service._call_gemini([], stage="image_verification"), {})
        sleep.assert_not_called()
        self.assertIn("category=invalid_response exception=JSONDecodeError http_status=200", records.output[0])
        self.assertTrue(records.output[0].endswith("retry=yes"))
        self.assertNotIn("private-invalid-json", "\n".join(records.output))
