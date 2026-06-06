import os
import tempfile
import unittest

from fastapi.testclient import TestClient


class ApiTests(unittest.TestCase):
    def test_health_does_not_expose_secret_values(self) -> None:
        os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="screen-guardian-test-")
        from app.api import create_app

        client = TestClient(create_app())

        response = client.get("/health")

        self.assertEqual(response.status_code, 200)
        body = response.json()
        self.assertIn(body["nvidia_api_key"], {"set", "missing"})
        self.assertNotIn("nvapi-", str(body))

    def test_demo_classify_blocks_unsafe_text(self) -> None:
        os.environ["DATA_DIR"] = tempfile.mkdtemp(prefix="screen-guardian-test-")
        from app.api import create_app

        client = TestClient(create_app())

        response = client.post(
            "/demo-classify",
            json={
                "session_id": "s1",
                "child_profile_id": "c1",
                "age_band": "8_12",
                "url": "https://example.com",
                "title": "Example",
                "visible_text": "content with violence",
            },
        )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["action"], "block")


if __name__ == "__main__":
    unittest.main()
