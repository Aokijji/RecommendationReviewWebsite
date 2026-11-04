"""Exercise the real Requests/urllib3 retry path with a mocked HTTP transport."""

import importlib
import io
import json
import os
import unittest
from unittest.mock import patch

from urllib3.exceptions import NewConnectionError, ReadTimeoutError
from urllib3.response import HTTPResponse


with patch.dict(os.environ, {"TMDB_BEARER_TOKEN": "test-token"}):
    client = importlib.import_module("backend.data_ingestion.clients.tmdb_client")


def response(status, payload=None, headers=None):
    return HTTPResponse(
        status=status,
        body=io.BytesIO(json.dumps(payload or {"id": 123}).encode()),
        headers=headers or {"Content-Type": "application/json"},
        preload_content=False,
    )


class TMDBRetryTests(unittest.TestCase):
    def setUp(self):
        # The mocked transport below performs no DNS, socket or API requests.
        self.no_proxy = patch.dict(os.environ, {"NO_PROXY": "*", "no_proxy": "*"})
        self.no_proxy.start()
        self.sleep = patch("urllib3.util.retry.time.sleep").start()
        self.transport = patch("urllib3.connectionpool.HTTPSConnectionPool._make_request").start()

    def tearDown(self):
        patch.stopall()

    def test_catalog_details_and_credits_use_configured_session(self):
        for call in (
            lambda: client.get_movie_catalog_page(2),
            lambda: client.get_specific_movie(123, 0),
            lambda: client.get_specific_movie(123, 1),
        ):
            with self.subTest(helper=call):
                self.transport.reset_mock()
                self.transport.side_effect = [response(503), response(200)]
                self.assertEqual(call(), {"id": 123})
                self.assertEqual(self.transport.call_count, 2)
                timeout = self.transport.call_args.kwargs["timeout"]
                self.assertEqual(timeout.connect_timeout, 5)
                self.assertEqual(timeout.read_timeout, 20)

    def test_exhausted_server_error_returns_none_after_three_attempts(self):
        self.transport.side_effect = [response(503), response(503), response(503)]
        self.assertIsNone(client.get_specific_movie(123, 0))
        self.assertEqual(self.transport.call_count, 3)
        self.sleep.assert_called_with(2.0)

    def test_unauthorized_and_not_found_are_not_retried(self):
        for status in (401, 404):
            with self.subTest(status=status):
                self.transport.reset_mock()
                self.transport.side_effect = [response(status)]
                self.assertIsNone(client.get_specific_movie(123, 0))
                self.assertEqual(self.transport.call_count, 1)

    def test_rate_limit_respects_retry_after(self):
        self.transport.side_effect = [
            response(429, headers={"Retry-After": "3"}), response(200),
        ]
        self.assertEqual(client.get_movie_catalog_page(1), {"id": 123})
        self.sleep.assert_called_with(3)

    def test_connection_error_can_recover(self):
        self.transport.side_effect = [NewConnectionError(None, "Temporary failure"), response(200)]
        self.assertEqual(client.get_specific_movie(123, 1), {"id": 123})
        self.assertEqual(self.transport.call_count, 2)

    def test_read_timeout_before_response_can_recover(self):
        self.transport.side_effect = [ReadTimeoutError(None, "/movie/123", "Timed out"), response(200)]
        self.assertEqual(client.get_specific_movie(123, 0), {"id": 123})
        self.assertEqual(self.transport.call_count, 2)

    def test_session_is_closed_on_success_and_failure(self):
        factory = client.create_api_session
        for status in (200, 401):
            with self.subTest(status=status):
                session = factory()
                self.transport.side_effect = [response(status)]
                with patch.object(client, "create_api_session", return_value=session), \
                     patch.object(session, "close", wraps=session.close) as close:
                    client.get_specific_movie(123, 0)
                    close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
