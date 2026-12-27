"""The background workers report what the GNS3 server answered, including problems."""

import unittest
from unittest.mock import patch

import requests

try:
    from netops_labs.desktop.workers import lifecycle_worker, projects_worker, server_answers
    from netops_labs.desktop.workers.lifecycle_worker import LifecycleWorker
    from netops_labs.desktop.workers.projects_worker import ProjectsWorker
except ImportError as exc:  # pragma: no cover - environment-dependent skip
    raise unittest.SkipTest(f"PySide6 unavailable: {exc}") from exc

SERVER = "http://gns3.example:3080"


def http_error(status, reason):
    response = requests.Response()
    response.status_code = status
    response.reason = reason
    return requests.HTTPError(response=response)


class FakeServer:
    """Answers requests from a dictionary. Exceptions in it are raised."""

    def __init__(self, answers):
        self.answers = answers
        self.requests = []

    def __call__(self, method, server_url, path):
        self.requests.append(f"{method} {path}")
        answer = self.answers.get(f"{method} {path}", {})
        if isinstance(answer, Exception):
            raise answer
        return answer


def run(worker, answers):
    server = FakeServer(answers)
    results = []
    worker.finished.connect(lambda ok, message, details: results.append((ok, message, details)))
    with (
        patch.object(lifecycle_worker, "request_json", server),
        patch.object(projects_worker, "request_json", server),
        patch.object(server_answers, "request_json", server),
        patch.object(lifecycle_worker.time, "sleep"),
    ):
        worker.run()
    return server.requests, results[0]


class LifecycleWorkerTests(unittest.TestCase):
    def test_reset_stops_every_node_before_starting_them(self):
        sent, (ok, message, _details) = run(LifecycleWorker("reset", SERVER, "p1", ["n1", "n2"]), {})

        self.assertTrue(ok)
        self.assertEqual(message, "Requested reset for 2 node(s).")
        self.assertEqual(
            [request.removeprefix("POST /v2/projects/p1/nodes/") for request in sent],
            ["n1/stop", "n2/stop", "n1/start", "n2/start"],
        )

    def test_one_failing_node_does_not_stop_the_others(self):
        answers = {
            "POST /v2/projects/p1/nodes/n1/start": http_error(409, "Conflict"),
            "POST /v2/projects/p1/nodes/n2/start": {"status": "started"},
        }
        _sent, (ok, _message, details) = run(LifecycleWorker("start", SERVER, "p1", ["n1", "n2"]), answers)

        self.assertTrue(ok)
        self.assertEqual(details["nodes"]["n1"], {"error": "GNS3 API returned HTTP 409: Conflict"})
        self.assertEqual(details["nodes"]["n2"], {"status": "started"})

    def test_a_missing_project_and_an_unreachable_server_are_explained(self):
        for problem, expected in (
            (http_error(404, "Not Found"), "GNS3 API returned HTTP 404: Not Found"),
            (requests.ConnectionError("refused"), "Could not reach GNS3 server: refused"),
        ):
            with self.subTest(expected):
                _sent, (ok, message, _details) = run(
                    LifecycleWorker("status", SERVER, "p1", []), {"GET /v2/projects/p1": problem}
                )
                self.assertFalse(ok)
                self.assertEqual(message, expected)


class ProjectsWorkerTests(unittest.TestCase):
    def test_list_counts_running_nodes(self):
        answers = {
            "GET /v2/projects": [{"project_id": "p1", "name": "LAB"}, {"project_id": "p2", "name": "BROKEN"}],
            "GET /v2/projects/p1/nodes": [{"status": "started"}, {"status": "stopped"}],
            "GET /v2/projects/p2/nodes": http_error(404, "Not Found"),
        }
        _sent, (ok, message, details) = run(ProjectsWorker("list", SERVER), answers)

        self.assertTrue(ok)
        self.assertEqual(message, "Loaded 2 project(s) from the GNS3 server.")
        first, second = details["projects"]
        self.assertEqual((first["node_count"], first["running_node_count"], first["node_error"]), (2, 1, ""))
        self.assertEqual(second["node_error"], "GNS3 API returned HTTP 404: Not Found")

    def test_delete_reports_each_project(self):
        answers = {"DELETE /v2/projects/p1": http_error(403, "Forbidden")}
        sent, (ok, _message, details) = run(ProjectsWorker("delete", SERVER, ["p1", "p2"]), answers)

        self.assertTrue(ok)
        self.assertEqual(sent, ["DELETE /v2/projects/p1", "DELETE /v2/projects/p2"])
        self.assertEqual(details["results"]["p1"], {"error": "GNS3 API returned HTTP 403: Forbidden"})
        self.assertEqual(details["results"]["p2"], {})


if __name__ == "__main__":
    unittest.main()
