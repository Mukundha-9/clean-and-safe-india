"""
Verification Suite for Complete Bilingual Language Switching (English <-> Telugu).
Covers:
  1. JSON schema & exact key parity between translations/en.json and translations/te.json
  2. Every data-i18n / data-i18n-placeholder key in index.html exists in both dictionaries
  3. All 5 portal headers expose the AP PGRS English / తెలుగు language switcher
  4. localStorage ('scc_lang') persistence & 'en' default in js/i18n.js
  5. Original citizen text protection ([data-no-translate="true"]) in bundle.js & representative.js
  6. HTTP 200 static allowlist serving for translations/*.json and js/i18n.js while keeping DB/GeoJSON 403
  7. Daily report PDF endpoint (?lang=en and ?lang=te)
"""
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

ROOT = os.path.dirname(os.path.abspath(__file__))


def flatten_keys(d, prefix=""):
    out = {}
    for k, v in d.items():
        full = f"{prefix}.{k}" if prefix else k
        if isinstance(v, dict):
            out.update(flatten_keys(v, full))
        else:
            out[full] = v
    return out


class TestBilingualI18nSystem(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with open(os.path.join(ROOT, "translations", "en.json"), "r", encoding="utf-8") as f:
            cls.en_dict = json.load(f)
        with open(os.path.join(ROOT, "translations", "te.json"), "r", encoding="utf-8") as f:
            cls.te_dict = json.load(f)
        cls.en_flat = flatten_keys(cls.en_dict)
        cls.te_flat = flatten_keys(cls.te_dict)

        with open(os.path.join(ROOT, "index.html"), "r", encoding="utf-8") as f:
            cls.index_html = f.read()
        with open(os.path.join(ROOT, "js", "i18n.js"), "r", encoding="utf-8") as f:
            cls.i18n_js = f.read()
        with open(os.path.join(ROOT, "js", "bundle.js"), "r", encoding="utf-8") as f:
            cls.bundle_js = f.read()
        with open(os.path.join(ROOT, "js", "representative.js"), "r", encoding="utf-8") as f:
            cls.rep_js = f.read()
        with open(os.path.join(ROOT, "js", "civic-chatbot.js"), "r", encoding="utf-8") as f:
            cls.chatbot_js = f.read()

    def test_01_translation_key_parity_and_non_empty(self):
        missing_in_te = set(self.en_flat.keys()) - set(self.te_flat.keys())
        extra_in_te = set(self.te_flat.keys()) - set(self.en_flat.keys())
        self.assertEqual(missing_in_te, set(), f"Missing keys in te.json: {missing_in_te}")
        self.assertEqual(extra_in_te, set(), f"Extra keys in te.json: {extra_in_te}")
        self.assertGreater(len(self.en_flat), 150)

        for k, v in self.te_flat.items():
            self.assertIsInstance(v, str)
            self.assertTrue(len(v.strip()) > 0, f"Empty Telugu value for key: {k}")
        # Key AP PGRS terminology checks
        self.assertEqual(self.te_flat["common.home"], "హోమ్")
        self.assertEqual(self.te_flat["auth.tabCitizen"], "పౌర సేవల పోర్టల్")
        self.assertEqual(self.te_flat["common.submit"], "సమర్పించండి")
        self.assertEqual(self.te_flat["common.corporator"], "కార్పొరేటర్")
        self.assertEqual(self.te_flat["common.mayor"], "మేయర్")
        self.assertEqual(self.te_flat["common.logout"], "లాగ్ అవుట్")

    def test_02_all_html_data_i18n_keys_exist(self):
        keys = set(re.findall(r'data-i18n(?:|-placeholder|-title|-html)="([^"]+)"', self.index_html))
        self.assertGreater(len(keys), 60)
        missing_en = keys - set(self.en_flat.keys())
        missing_te = keys - set(self.te_flat.keys())
        self.assertEqual(missing_en, set(), f"HTML data-i18n keys missing in en.json: {missing_en}")
        self.assertEqual(missing_te, set(), f"HTML data-i18n keys missing in te.json: {missing_te}")

    def test_03_all_five_portals_have_language_switcher(self):
        switchers = re.findall(r'class="pgrs-lang-switcher"[^>]*data-lang-switcher="1"', self.index_html)
        self.assertEqual(len(switchers), 7, f"Expected 7 portal language switchers, found {len(switchers)}")
        self.assertIn("switchAppLanguage('en')", self.index_html)
        self.assertIn("switchAppLanguage('te')", self.index_html)
        self.assertIn(">తెలుగు<", self.index_html)

    def test_04_i18n_engine_persistence_and_user_data_protection(self):
        self.assertIn("const STORAGE_KEY = 'scc_lang';", self.i18n_js)
        self.assertIn("return 'en';", self.i18n_js)
        self.assertIn("data-no-translate", self.i18n_js)
        self.assertIn("#sccCivicChatbotRoot", self.i18n_js)
        self.assertIn("window.CivicI18n =", self.i18n_js)
        # Ensure original citizen fields are preserved as data-no-translate
        self.assertIn('class="issue-title" data-no-translate="true"', self.bundle_js)
        self.assertIn('class="issue-desc" data-no-translate="true"', self.bundle_js)
        self.assertIn('<p data-no-translate="true">', self.rep_js)
        self.assertIn("syncAppLanguage", self.chatbot_js)

    def test_05_http_allowlist_and_pdf_lang_endpoint(self):
        # Find a free port and start server.py in subprocess
        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        port = sock.getsockname()[1]
        sock.close()

        env = os.environ.copy()
        env["PORT"] = str(port)
        env["PYTHONIOENCODING"] = "utf-8"
        proc = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "server.py")],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            # Wait for HTTP readiness
            base = f"http://127.0.0.1:{port}"
            ready = False
            for _ in range(30):
                try:
                    with urllib.request.urlopen(f"{base}/index.html", timeout=2) as r:
                        if r.status == 200:
                            ready = True
                            break
                except Exception:
                    time.sleep(0.25)
            self.assertTrue(ready, "Test server did not become ready in time")

            # 1. translations JSON & js/i18n.js must return 200
            for path in ("/translations/en.json", "/translations/te.json", "/js/i18n.js"):
                with urllib.request.urlopen(f"{base}{path}", timeout=5) as r:
                    self.assertEqual(r.status, 200, f"Expected 200 for {path}")
                    body = r.read().decode("utf-8")
                    if path.endswith(".json"):
                        parsed = json.loads(body)
                        self.assertIn("common", parsed)

            # 2. DB & internal GeoJSON must stay 403/404 blocked
            for blocked in ("/civic_database.db", "/server.py", "/data/kakinada_municipal_boundary.geojson"):
                with self.assertRaises(urllib.error.HTTPError) as ctx:
                    urllib.request.urlopen(f"{base}{blocked}", timeout=5)
                self.assertIn(ctx.exception.code, (403, 404))

            # 3. Direct unit check of Telugu & English PDF generation helper
            sys.path.insert(0, ROOT)
            import representative_module as rm
            sample_rep = {
                "id": 999,
                "reportType": "MAYOR_CITY",
                "wardNumber": None,
                "recipientName": "Akula Bhavani",
                "reportDate": "2026-12-20",
                "periodStartIst": "2026-12-19 00:00:00 IST",
                "periodEndIst": "2026-12-19 23:59:59 IST",
                "generatedAtIst": "2026-12-20 08:00:00 IST",
                "summary": {"metrics": {"receivedOnDay": 4, "resolvedOnDay": 2, "pendingNow": 5, "inProgressNow": 2, "overdueNow": 1, "escalations48hTotal": 1, "resolutionRate": 60}},
            }
            pdf_en = rm.generate_daily_report_pdf_bytes(sample_rep, lang="en")
            pdf_te = rm.generate_daily_report_pdf_bytes(sample_rep, lang="te")
            self.assertTrue(pdf_en.startswith(b"%PDF-1.4"))
            self.assertTrue(pdf_te.startswith(b"%PDF-1.4"))
            self.assertIn(b"TELUGU PORTAL EXPORT", pdf_te)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()


if __name__ == "__main__":
    unittest.main(verbosity=2)
