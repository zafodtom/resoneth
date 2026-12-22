import http.client
import threading
import unittest

from resoneth_touch.__main__ import make_server


class TouchServerTest(unittest.TestCase):
    def setUp(self):
        self.server = make_server(0)
        self.thread = threading.Thread(target=self.server.serve_forever, daemon=True)
        self.thread.start()

    def tearDown(self):
        self.server.shutdown()
        self.server.server_close()
        self.thread.join()

    def request(self, path, method="GET", headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.server.server_port, timeout=3)
        try:
            conn.request(method, path, headers=headers or {})
            response = conn.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            conn.close()

    def test_loopback_and_offline_page(self):
        self.assertEqual(self.server.server_address[0], "127.0.0.1")
        status, headers, body = self.request("/")
        self.assertEqual(status, 200)
        self.assertIn(b"Sokar Touch", body)
        self.assertEqual(headers["Cache-Control"], "no-store")
        self.assertIn("frame-ancestors 'none'", headers["Content-Security-Policy"])

    def test_health_and_head(self):
        self.assertEqual(self.request("/healthz")[2], b'{"status":"ok"}')
        status, headers, body = self.request("/", "HEAD")
        self.assertEqual(status, 200)
        self.assertGreater(int(headers["Content-Length"]), 0)
        self.assertEqual(body, b"")

    def test_no_arbitrary_files_or_writes(self):
        for path in ("/../config.json", "/%2e%2e/config.json", "/assets/", "/config.json"):
            self.assertEqual(self.request(path)[0], 404)
        self.assertEqual(self.request("/", "POST")[0], 404)
        self.assertEqual(self.request("/", headers={"Host": "external.example"})[0], 403)

    def test_live_assets(self):
        for path, mime in (("/touch.css", "text/css"), ("/touch.js", "text/javascript")):
            status, headers, body = self.request(path)
            self.assertEqual(status, 200)
            self.assertTrue(headers["Content-Type"].startswith(mime))
            self.assertTrue(body)
            self.assertIn("script-src 'self'", headers["Content-Security-Policy"])
        body = self.request("/")[2]
        for action in (b"play", b"stop", b"prev", b"next", b"shuffle", b"like", b"dislike", b"random"):
            self.assertIn(b'data-action="' + action + b'"', body)
        self.assertNotIn(b"DEMO", body)
        self.assertEqual(self.request("/assets/touch.js")[0], 404)
