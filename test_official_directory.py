import json
import os
import subprocess
import sys
import time
import unittest
import urllib.request

import official_directory
import representative_module


BASE_DIR = os.path.dirname(os.path.abspath(__file__))


class OfficialDirectoryTests(unittest.TestCase):
    def test_centralized_json_exact_supplied_names_and_no_invented_contacts(self):
        data = official_directory.load_official_directory()
        officers = data['officers']
        self.assertEqual(set(officers.keys()), {'electricity', 'food', 'municipal'})

        self.assertEqual(officers['electricity']['name'], 'Shri Gottipati Ravi Kumar')
        self.assertEqual(officers['electricity']['department'], 'Electricity Department')
        self.assertEqual(officers['electricity']['designation'], 'Head of Electricity Department')

        self.assertEqual(officers['food']['name'], 'Sri Chiranjiv Choudhary, I.F.S. (Retd.)')
        self.assertEqual(officers['food']['department'], 'Food Commission')
        self.assertEqual(officers['food']['designation'], 'Food Commission Zone')

        self.assertEqual(officers['municipal']['name'], 'Shri M. Hari Narayanan')
        self.assertEqual(officers['municipal']['designation'], 'Municipal Commissioner of AP')

        # No invented phone numbers, emails, or signatures anywhere in officer records
        raw = json.dumps(officers).lower()
        for forbidden in ('@', 'phone', 'mobile', 'signature', 'signedby', 'approvedby', 'kakinada'):
            self.assertNotIn(forbidden, raw)

    def test_pdf_report_scopes_municipal_officer_only(self):
        rep_row = {
            'id': 'TEST-REP-001',
            'reportType': 'MAYOR_CITY',
            'reportDate': '2026-12-20',
            'periodStartIst': '2026-12-20 00:00:00 IST',
            'periodEndIst': '2026-12-20 23:59:59 IST',
            'generatedAt': int(time.time() * 1000),
            'summaryJson': json.dumps({'metrics': {'totalComplaints': 0}}),
        }
        pdf_bytes = representative_module.generate_daily_report_pdf_bytes(rep_row)
        self.assertTrue(pdf_bytes.startswith(b'%PDF-1.4'))
        text = pdf_bytes.decode('latin-1', errors='ignore')
        self.assertIn('Shri M. Hari Narayanan - Municipal Commissioner of AP', text)
        self.assertNotIn('Gottipati Ravi Kumar', text)
        self.assertNotIn('Chiranjiv Choudhary', text)

    def test_index_html_slots_and_api_endpoint_live(self):
        with open(os.path.join(BASE_DIR, 'index.html'), 'r', encoding='utf-8') as f:
            html = f.read()
        self.assertIn('data-official-dept="municipal"', html)
        self.assertIn('data-official-dept="electricity"', html)
        self.assertIn('data-official-dept="food"', html)
        self.assertIn('js/official-directory.js?v=58.4.0', html)
        self.assertIn('css/theme.css?v=58.1.0', html)

        # Ensure data/official_directory.json is NOT directly exposed as static file,
        # while /api/public/official-directory returns 200 with exact JSON.
        port = 8097
        env = dict(os.environ, PORT=str(port))
        proc = subprocess.Popen(
            [sys.executable, 'server.py'],
            cwd=BASE_DIR,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        try:
            url = f'http://127.0.0.1:{port}/api/public/official-directory'
            for _ in range(30):
                try:
                    with urllib.request.urlopen(url, timeout=2) as resp:
                        self.assertEqual(resp.status, 200)
                        body = json.loads(resp.read().decode('utf-8'))
                        self.assertTrue(body['success'])
                        self.assertEqual(body['officers']['municipal']['name'], 'Shri M. Hari Narayanan')
                        break
                except Exception:
                    time.sleep(0.5)
            else:
                self.fail('Server did not respond on /api/public/official-directory in time')

            # Confirm direct static access to data/official_directory.json is blocked
            static_url = f'http://127.0.0.1:{port}/data/official_directory.json'
            with self.assertRaises(urllib.error.HTTPError) as ctx:
                urllib.request.urlopen(static_url, timeout=2)
            self.assertIn(ctx.exception.code, (403, 404))
            ctx.exception.close()

            # Confirm JS file serves HTTP 200
            with urllib.request.urlopen(f'http://127.0.0.1:{port}/js/official-directory.js', timeout=2) as resp:
                self.assertEqual(resp.status, 200)
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()


if __name__ == '__main__':
    unittest.main()
