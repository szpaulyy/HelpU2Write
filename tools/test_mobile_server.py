"""Exercise the mobile static service on loopback with synthetic content."""
from http.client import HTTPConnection
from http.server import ThreadingHTTPServer
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Thread
import unittest
from unittest.mock import patch

import mobile_server


class MobileServerTests(unittest.TestCase):
    def setUp(self):
        workspace = TemporaryDirectory()
        self.addCleanup(workspace.cleanup)
        self.root = Path(workspace.name)
        (self.root / 'index.html').write_bytes(b'<p>InkIsle</p>')
        (self.root / 'style.css').write_bytes(b'body{}')
        (self.root / 'unlisted.txt').write_bytes(b'synthetic private note')
        root = patch.object(mobile_server, 'ROOT', self.root)
        root.start()
        self.addCleanup(root.stop)
        self.server = ThreadingHTTPServer(('127.0.0.1', 0), mobile_server.Mobile)
        self.addCleanup(self.server.server_close)
        thread = Thread(target=self.server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(self.server.shutdown)

    def request(self, path, method='GET'):
        connection = HTTPConnection(*self.server.server_address, timeout=3)
        try:
            connection.request(method, path)
            response = connection.getresponse()
            return response.status, dict(response.getheaders()), response.read()
        finally:
            connection.close()

    def test_serves_listed_app_files_with_expected_headers(self):
        status, headers, body = self.request('/')
        self.assertEqual((status, body), (200, b'<p>InkIsle</p>'))
        self.assertEqual(headers['Content-Type'], 'text/html; charset=utf-8')
        self.assertEqual(headers['X-Content-Type-Options'], 'nosniff')
        self.assertIn("connect-src 'self'", headers['Content-Security-Policy'])
        self.assertEqual(self.request('/style.css?v=1')[2], b'body{}')

    def test_excludes_unlisted_routes_and_uploads(self):
        for path in ('/unlisted.txt', '/../book.js', '/api/solve', '/outputs/review.dragon'):
            with self.subTest(path=path):
                self.assertEqual(self.request(path)[0], 404)
        self.assertGreaterEqual(self.request('/', 'POST')[0], 400)


if __name__ == '__main__':
    unittest.main()
