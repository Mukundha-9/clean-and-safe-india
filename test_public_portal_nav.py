import json
import os
import re
import socket
import subprocess
import sys
import time
import unittest
import urllib.error
import urllib.request


class PublicPortalNavTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base_dir = os.path.dirname(os.path.abspath(__file__))
        sock = socket.socket()
        sock.bind(('127.0.0.1', 0))
        cls.port = sock.getsockname()[1]
        sock.close()

        env = os.environ.copy()
        env['PORT'] = str(cls.port)
        env['PYTHONIOENCODING'] = 'utf-8'
        cls.proc = subprocess.Popen(
            [sys.executable, os.path.join(cls.base_dir, 'server.py')],
            cwd=cls.base_dir,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        cls.base_url = f'http://127.0.0.1:{cls.port}'
        ready = False
        for _ in range(40):
            try:
                with urllib.request.urlopen(f'{cls.base_url}/index.html', timeout=2) as resp:
                    if resp.status == 200:
                        ready = True
                        break
            except Exception:
                time.sleep(0.25)
        if not ready:
            cls.tearDownClass()
            raise RuntimeError('Test server failed to become ready')

    @classmethod
    def tearDownClass(cls):
        if getattr(cls, 'proc', None) is not None:
            cls.proc.terminate()
            try:
                cls.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.proc.kill()

    def _post_json(self, path, payload):
        data = json.dumps(payload).encode('utf-8')
        req = urllib.request.Request(
            f'{self.base_url}{path}',
            data=data,
            headers={'Content-Type': 'application/json'},
            method='POST',
        )
        try:
            with urllib.request.urlopen(req, timeout=5) as resp:
                return resp.status, json.loads(resp.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode('utf-8'))

    def test_navbar_contact_email_and_no_kakinada_in_public_portal_js(self):
        with open(os.path.join(self.base_dir, 'index.html'), 'r', encoding='utf-8') as f:
            html = f.read()
        self.assertIn('id="sccPublicNavbar"', html)
        for nav_key in ('home', 'gallery', 'feedback', 'contact'):
            self.assertIn(f'data-public-nav="{nav_key}"', html)
        self.assertIn('mailto:helpdesk.smartcivicconnect@gmail.com', html)
        self.assertIn('id="publicFeedbackForm"', html)
        self.assertIn('id="sccPublicGalleryGrid"', html)
        self.assertIn('id="sccGalleryLightbox"', html)
        self.assertEqual(len(re.findall(r'class="scc-public-nav-link[^"]*"', html)), 4)

        with open(os.path.join(self.base_dir, 'js', 'public-portal.js'), 'r', encoding='utf-8') as f:
            js = f.read()
        self.assertNotIn('kakinada', js.lower())
        self.assertNotIn('కాకినాడ', js)

    def test_gallery_assets_and_script_served_http_200(self):
        paths = ['/js/public-portal.js'] + [f'/assets/gallery/gallery_{i:02d}.jpg' for i in range(1, 15)]
        for path in paths:
            with urllib.request.urlopen(f'{self.base_url}{path}', timeout=5) as resp:
                body = resp.read()
                self.assertEqual(resp.status, 200, f'Expected 200 for {path}')
                self.assertGreater(len(body), 1000, f'Unexpectedly small asset {path}')

    def test_public_feedback_validation_and_persistence(self):
        code, res = self._post_json('/api/public/feedback', {
            'name': '', 'email': '', 'category': 'General', 'message': 'Good site', 'rating': 5
        })
        self.assertEqual(code, 400, res)

        code, res = self._post_json('/api/public/feedback', {
            'name': 'Test Visitor', 'email': 'not-an-email', 'category': 'General', 'message': 'Testing email', 'rating': 4
        })
        self.assertEqual(code, 400, res)

        code, res = self._post_json('/api/public/feedback', {
            'name': 'Test Visitor', 'email': 'visitor@example.com', 'category': 'General', 'message': 'Clean government portal layout!', 'rating': 5, 'language': 'en'
        })
        self.assertEqual(code, 200, res)
        self.assertTrue(res.get('success'))
        self.assertTrue(res.get('feedbackId', '').startswith('PFB-'))


if __name__ == '__main__':
    unittest.main()
