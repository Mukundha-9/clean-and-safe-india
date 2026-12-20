import os
import socket
import subprocess
import sys
import time
import unittest
import urllib.request


class OfficialBrandingHeaderTests(unittest.TestCase):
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

    def _get(self, path):
        with urllib.request.urlopen(f'{self.base_url}{path}', timeout=5) as resp:
            return resp.status, resp.read()

    def test_logo_assets_and_shared_script_served_http_200(self):
        assets = [
            '/assets/branding/ap_govt_logo.jpg',
            '/assets/branding/swachh_bharat_logo.jpg',
            '/assets/branding/eastern_power_logo.jpg',
            '/assets/branding/southern_power_ap_logo.jpg',
            '/assets/branding/food_ministry_logo.jpg',
            '/assets/branding/aditya_university_logo.jpg',
            '/js/branding-header.js',
        ]
        for asset in assets:
            status, body = self._get(asset)
            self.assertEqual(status, 200, f'Expected 200 for {asset}')
            self.assertGreater(len(body), 500, f'Asset {asset} unexpectedly empty')

    def test_all_six_views_have_shared_banner_slot_without_duplicate_inline_logos(self):
        html_path = os.path.join(self.base_dir, 'index.html')
        with open(html_path, 'r', encoding='utf-8') as f:
            html = f.read()

        expected_keys = ['gateway', 'citizen', 'municipal', 'electricity', 'food', 'worker']
        for key in expected_keys:
            marker = f'<div class="scc-official-banner" data-portal-key="{key}"></div>'
            self.assertIn(marker, html, f'Missing shared branding slot for portal-key={key}')

        self.assertEqual(html.count('scc-official-banner'), 6)
        self.assertNotIn('ap_govt_logo.jpg', html)
        self.assertNotIn('aditya_university_logo.jpg', html)
        self.assertIn('js/branding-header.js?v=58.0.0', html)
        self.assertIn('css/theme.css?v=58.0.0', html)

    def test_no_visible_kakinada_word_in_ui_and_translations(self):
        for rel in (
            'index.html',
            'translations/en.json',
            'translations/te.json',
            'js/branding-header.js',
            'js/electricity.js',
            'js/representative.js',
            'js/i18n.js',
            'css/civic-chatbot.css',
        ):
            with open(os.path.join(self.base_dir, rel), 'r', encoding='utf-8') as f:
                txt = f.read()
            if rel == 'index.html':
                # Allow internal JS DOM/handler identifiers like modalKakinadaWardPanel / centerReportMapOnKakinada
                import re
                txt = re.sub(r'\b(modalKakinadaWardPanel|centerReportMapOnKakinada)\b', '', txt)
                txt = re.sub(r'<!--.*?-->', '', txt, flags=re.S)
            self.assertNotIn('kakinada', txt.lower(), f'Found Kakinada in {rel}')
            self.assertNotIn('కాకినాడ', txt, f'Found Telugu Kakinada in {rel}')

    def test_css_sw_and_js_hooks_include_branding_header(self):
        css_path = os.path.join(self.base_dir, 'css', 'theme.css')
        with open(css_path, 'r', encoding='utf-8') as f:
            css = f.read()
        self.assertIn('.scc-official-banner', css)
        self.assertIn('object-fit: contain;', css)
        self.assertIn('.scc-logo-frame', css)

        sw_path = os.path.join(self.base_dir, 'sw.js')
        with open(sw_path, 'r', encoding='utf-8') as f:
            sw = f.read()
        self.assertIn('./js/branding-header.js', sw)
        self.assertIn('./assets/branding/ap_govt_logo.jpg', sw)
        self.assertIn('./assets/branding/swachh_bharat_logo.jpg', sw)
        self.assertIn('./assets/branding/eastern_power_logo.jpg', sw)
        self.assertIn('./assets/branding/southern_power_ap_logo.jpg', sw)
        self.assertIn('./assets/branding/food_ministry_logo.jpg', sw)
        self.assertIn('./assets/branding/aditya_university_logo.jpg', sw)

        for js_rel, fn_name in [
            ('js/i18n.js', 'renderOfficialBrandingHeaders'),
            ('js/bundle.js', 'updateGatewayBrandingPortal'),
            ('js/representative.js', 'renderOfficialBrandingHeaders'),
        ]:
            with open(os.path.join(self.base_dir, js_rel), 'r', encoding='utf-8') as f:
                js_text = f.read()
            self.assertIn(fn_name, js_text, f'Expected {fn_name} hook in {js_rel}')


if __name__ == '__main__':
    unittest.main()
