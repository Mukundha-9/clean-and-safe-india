import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request

import server


class TestCivicChatbotWidget(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.mkdtemp(prefix="scc_chatbot_test_")
        cls.tmp_db = os.path.join(cls.tmp_dir, "test_chatbot.db")
        cls.orig_db = server.DB_FILE
        server.DB_FILE = cls.tmp_db
        server.init_database()

        # Enable ward12 corporator login for verification check
        conn = server.get_db_connection()
        conn.execute(
            "UPDATE users SET password = ?, mustResetPassword = 0 WHERE LOWER(TRIM(email)) = 'ward12.corporator@kakinadamc.gov.in'",
            (server.hash_password("KmcDemo@2026"),),
        )
        conn.commit()
        conn.close()

        cls.port = 8026
        cls.httpd = server.ThreadingHTTPServer(("127.0.0.1", cls.port), server.CivicAppRequestHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base = f"http://127.0.0.1:{cls.port}"
        time.sleep(0.25)

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        server.DB_FILE = cls.orig_db

    def _req(self, method, path, body=None, token=None):
        data = json.dumps(body).encode("utf-8") if body is not None else None
        headers = {"Content-Type": "application/json"} if data is not None else {}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        req = urllib.request.Request(f"{self.base}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as resp:
                raw = resp.read().decode("utf-8")
                try:
                    return resp.status, json.loads(raw)
                except Exception:
                    return resp.status, raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8")
            try:
                return e.code, json.loads(raw)
            except Exception:
                return e.code, raw

    def test_01_static_assets_and_welcome_markup(self):
        st_css, css_txt = self._req("GET", "/css/civic-chatbot.css")
        st_js, js_txt = self._req("GET", "/js/civic-chatbot.js")
        st_idx, idx_txt = self._req("GET", "/index.html")
        self.assertEqual(st_css, 200)
        self.assertEqual(st_js, 200)
        self.assertEqual(st_idx, 200)
        self.assertIn("sccCivicChatbotRoot", js_txt)
        self.assertIn("~ నమస్కారం! ~", js_txt)
        self.assertIn("civic-chatbot.css", idx_txt)
        self.assertIn("civic-chatbot.js", idx_txt)
        # Protected server files must still be blocked
        st_db, _ = self._req("GET", "/civic_database.db")
        self.assertEqual(st_db, 403)

    def test_02_login_free_grievance_status_and_dashboard_sync(self):
        # Submit without Authorization header
        code, res = self._req(
            "POST",
            "/api/chatbot/grievance",
            {
                "category": "Potholes",
                "wardNumber": 12,
                "landmark": "Main Road Signal Kakinada",
                "citizenName": "Srinivas Rao",
                "mobile": "9848011223",
                "description": "Deep pothole near bus stop causing traffic hazard",
                "attachmentName": "road_issue.jpg",
                "language": "te",
            },
        )
        self.assertEqual(code, 200, f"Submit failed: {res}")
        self.assertTrue(res["success"])
        ticket_id = res["ticketId"]
        self.assertRegex(ticket_id, r"^SCC-KKD-2026-\d{4}$")
        self.assertEqual(res["wardNumber"], 12)
        self.assertEqual(res["corporatorName"], "Mariyamma Vasupilli")
        self.assertEqual(res["mayorName"], "Akula Bhavani")

        # Lookup by Ticket ID (no auth)
        c_st1, r_st1 = self._req("GET", f"/api/chatbot/status?query={ticket_id}")
        self.assertEqual(c_st1, 200)
        self.assertEqual(r_st1["ticket"]["ticketId"], ticket_id)
        self.assertEqual(r_st1["ticket"]["statusStage"], "Submitted")
        self.assertNotIn("supervisorNotes", r_st1["ticket"])
        self.assertNotIn("mobile", r_st1["ticket"])

        # Lookup by 10-digit mobile number (no auth)
        c_st2, r_st2 = self._req("GET", "/api/chatbot/status?query=9848011223")
        self.assertEqual(c_st2, 200)
        self.assertTrue(any(tk["ticketId"] == ticket_id for tk in r_st2["tickets"]))

        # Unknown ticket returns 404
        c_nf, _ = self._req("GET", "/api/chatbot/status?query=SCC-KKD-2026-0000")
        self.assertEqual(c_nf, 404)

        # Verify complaint appears on Ward 12 Corporator Dashboard
        c_log, r_log = self._req(
            "POST",
            "/api/auth/login",
            {"email": "ward12.corporator@kakinadamc.gov.in", "password": "KmcDemo@2026", "department": "municipal"},
        )
        self.assertEqual(c_log, 200)
        c_dash, r_dash = self._req("GET", "/api/corporator/dashboard", token=r_log["token"])
        self.assertEqual(c_dash, 200)
        self.assertTrue(any(c["id"] == ticket_id for c in r_dash["complaints"]))

    def test_03_feedback_submission_validation_and_persistence(self):
        c_bad, _ = self._req("POST", "/api/chatbot/feedback", {"rating": 6, "comment": "Invalid"})
        self.assertEqual(c_bad, 400)

        c_ok, r_ok = self._req(
            "POST",
            "/api/chatbot/feedback",
            {"rating": 5, "comment": "చాలా బాగుంది — quick response", "language": "te"},
        )
        self.assertEqual(c_ok, 200)
        self.assertTrue(r_ok["success"])
        self.assertEqual(r_ok["rating"], 5)

    def test_04_voice_upgrade_contracts_and_drainage_support(self):
        st_js, js_txt = self._req("GET", "/js/civic-chatbot.js")
        st_css, css_txt = self._req("GET", "/css/civic-chatbot.css")
        self.assertEqual(st_js, 200)
        self.assertEqual(st_css, 200)

        # Verify bilingual continuous + interim speech config & noise-suppression audio constraints
        for token in (
            "rec.continuous = true",
            "rec.interimResults = true",
            "echoCancellation: true",
            "noiseSuppression: true",
            "autoGainControl: true",
            "scc-bot-vlang-btn",
            "scc-bot-rec-bar",
            "Stop / Done",
            "autoDetectCivicFromText",
            "డ్రైనేజీ",
            "వీధి దీప",
            "చెత్త",
            "వార్డు",
        ):
            self.assertIn(token, js_txt, f"Missing {token} in civic-chatbot.js")

        self.assertIn(".scc-bot-rec-bar", css_txt)
        self.assertIn(".scc-bot-vlang-btn", css_txt)

        # Verify Drainage category persists cleanly via login-free endpoint
        c_dr, r_dr = self._req(
            "POST",
            "/api/chatbot/grievance",
            {
                "category": "Drainage",
                "wardNumber": 15,
                "landmark": "15వ వార్డు కాలువ",
                "description": "డ్రైనేజీ కాలువ మూసుకుపోయింది",
                "language": "te",
            },
        )
        self.assertEqual(c_dr, 200)
        self.assertTrue(r_dr["success"])
        self.assertEqual(r_dr["wardNumber"], 15)
        self.assertIn("Drainage", r_dr["categoryName"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
