"""HTTP-level tests of the FastAPI app (no real LLM or network calls)."""

import pathlib
import tempfile
import unittest
from unittest import mock

from fastapi import testclient

from app import config
from app.api import event_log
from app.api import routes
from app.main import app


class ApiTestCase(unittest.TestCase):
    """Base class: a test client and a temporary request log."""

    def setUp(self):
        self.client = testclient.TestClient(app)
        temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(temp_dir.cleanup)
        patcher = mock.patch.object(
            event_log, "LOG_FILE", pathlib.Path(temp_dir.name) / "events.jsonl"
        )
        patcher.start()
        self.addCleanup(patcher.stop)


class TestHealthAndChat(ApiTestCase):

    def test_health_check(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertIn("running", response.json()["message"])

    def test_chat_adds_image_fields_to_recommendation_rows(self):
        session_id = "image-catalog-test"
        state = {"requirements": {"brand": "Suzuki"}, "last_results": [1]}
        fake_result = {
            "reply": "Here is a matching car.",
            "cars": [{"car_id": 1, "brand": "Suzuki", "model": "Swift"}],
            "requirements": state["requirements"],
            "state": state,
            "meta": {"action": "search", "language": "en", "error": None},
        }
        with mock.patch.object(
            routes.chat_respond, "respond", return_value=fake_result
        ):
            response = self.client.post(
                "/chat", json={"session_id": session_id, "message": "test"}
            )
        self.assertEqual(response.status_code, 200)
        car = response.json()["cars"][0]
        self.assertEqual(car["image_file"], "/car-images/suzuki-swift.webp")
        self.assertIn("image_url", car)
        self.assertEqual(routes.SESSIONS.pop(session_id), state)

    def test_chat_request_is_logged(self):
        fake_result = {
            "reply": "Hi",
            "cars": [],
            "requirements": {},
            "state": {},
            "meta": {"action": "smalltalk", "llm_calls": 0, "source": "x"},
        }
        with mock.patch.object(
            routes.chat_respond, "respond", return_value=fake_result
        ):
            self.client.post(
                "/chat", json={"session_id": "log", "message": "hi"}
            )
        routes.SESSIONS.pop("log", None)
        events = event_log.read_events()
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["endpoint"], "/chat")
        self.assertEqual(events[0]["status"], "success")


class TestRecommendAndCompare(ApiTestCase):

    def test_recommendations_include_local_images(self):
        response = self.client.post(
            "/recommend",
            json={
                "requirements": {"brand": "Suzuki", "usage": ["family"]},
                "top_n": 1,
            },
        )
        self.assertEqual(response.status_code, 200)
        car = response.json()["cars"][0]
        self.assertTrue(car["image_file"].startswith("/car-images/"))
        image = config.CAR_IMAGES_DIR / pathlib.Path(car["image_file"]).name
        self.assertTrue(image.is_file())

    def test_compare_two_cars(self):
        response = self.client.post("/compare", json={"car_ids": [1, 2]})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(len(response.json()["cars"]), 2)

    def test_compare_rejects_duplicate_ids(self):
        response = self.client.post("/compare", json={"car_ids": [1, 1]})
        self.assertEqual(response.status_code, 400)

    def test_compare_rejects_unknown_ids(self):
        response = self.client.post("/compare", json={"car_ids": [1, 99999]})
        self.assertEqual(response.status_code, 404)

    def test_compare_needs_at_least_two_cars(self):
        response = self.client.post("/compare", json={"car_ids": [1]})
        self.assertEqual(response.status_code, 422)


class TestAnalytics(unittest.TestCase):

    def test_summary_of_no_events(self):
        summary = event_log.summarize_events([])
        self.assertEqual(summary["total_requests"], 0)

    def test_summary_counts_requests_and_llm_calls(self):
        events = [
            {
                "endpoint": "/chat",
                "status": "success",
                "action": "search",
                "response_time_ms": 100,
                "llm_calls": 2,
            },
            {
                "endpoint": "/chat",
                "status": "error",
                "action": None,
                "response_time_ms": 300,
                "llm_calls": None,
            },
        ]
        summary = event_log.summarize_events(events)
        self.assertEqual(summary["total_requests"], 2)
        self.assertEqual(summary["successful_requests"], 1)
        self.assertEqual(summary["failed_requests"], 1)
        self.assertEqual(summary["total_llm_calls"], 2)
        self.assertEqual(summary["average_response_time_ms"], 200)
        self.assertEqual(summary["endpoints"]["/chat"]["requests"], 2)
        self.assertEqual(summary["actions"], {"search": 1})


if __name__ == "__main__":
    unittest.main()
