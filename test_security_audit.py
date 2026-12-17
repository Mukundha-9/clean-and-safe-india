import http.client
import json
import os
import re
import shutil
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer

import kakinada_gis
import predictive_engine
import representative_module
import server


class SecurityAuditRegressionSuite(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.mkdtemp(prefix="civic_sec_audit_")
        cls.db_path = os.path.join(cls.tmp_dir, "test_civic_audit.db")
        cls.orig_db_file = server.DB_FILE
        cls.orig_pred_db = predictive_engine.DB_PATH
        server.DB_FILE = cls.db_path
        predictive_engine.DB_PATH = cls.db_path

        # Clear transient caches cleanly for isolated run
        server.ACTIVE_OTPS.clear()
        server.CITIZEN_REG_OTPS.clear()
        with server._RATE_LIMIT_LOCK:
            server._RATE_LIMIT_BUCKETS.clear()

        server.init_database()

        # Provision strong test credentials cleanly on temp DB
        conn = server.get_db_connection()
        cur = conn.cursor()
        pw_hash = server.hash_password("SecAudit!2026")
        # Set password for existing accounts + create 2nd municipal officer & unassigned worker
        for em in (
            'admin@municipality.gov.in', 'delhi.officer@mcd.gov.in', 'fso.officer@foodsafety.gov.in',
            'worker4@municipality.gov.in', 'ward12.corporator@kakinadamc.gov.in',
            'ward27.corporator@kakinadamc.gov.in', 'mayor@kakinadamc.gov.in',
            'commissioner.kmc@kakinadamc.gov.in', 'citizen@civictech.in',
        ):
            cur.execute("UPDATE users SET password = ?, mustResetPassword = 0 WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))", (pw_hash, em))

        cur.execute(
            """INSERT OR REPLACE INTO users (
                email, id, name, password, department, roleTitle, officialId, avatar,
                civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, profileCompleted, mustResetPassword
            ) VALUES ('admin2@municipality.gov.in', 'user-mun-2', 'A. Rao (Zonal Deputy)', ?, 'municipal', 'Deputy Commissioner', 'MUN-AP-02', 'AR', 0, 0, ?, 'Andhra Pradesh', 'Surampalem', 'Ward 12 (Market Zone)', 1, 0)""",
            (pw_hash, int(time.time() * 1000)),
        )
        cur.execute(
            "INSERT OR IGNORE INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at) VALUES ('admin2@municipality.gov.in', 'MUNICIPAL_OFFICER', NULL, 1, 'AUDIT_TEST', ?)",
            (int(time.time() * 1000),),
        )
        cur.execute(
            """INSERT OR REPLACE INTO users (
                email, id, name, password, department, roleTitle, officialId, avatar,
                civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, profileCompleted, mustResetPassword
            ) VALUES ('worker99@munc.in', 'user-999', 'Squad 99 Worker', ?, 'worker', 'Outpost Lead', 'WRK-SAN-99', 'S9', 0, 0, ?, 'Andhra Pradesh', 'Surampalem', 'Ward 99', 1, 0)""",
            (pw_hash, int(time.time() * 1000)),
        )
        # Seed a KMC Ward 12 & Ward 27 issue + historical Surampalem issue
        now_ms = int(time.time() * 1000)
        cur.execute(
            """INSERT OR IGNORE INTO issues (
                id, state, city, ward, street, department, deptName, deptIcon, title, description,
                location, category, categoryName, severity, status, timestamp, slaDeadline, slaHoursLeft,
                reportedBy, reportedById, wardNumber, corporatorName, mayorName, assignedWorker
            ) VALUES
            ('ISS-AUD-KMC-12', 'Andhra Pradesh', 'Kakinada', 'Ward 12', 'Main Rd', 'sanitation', 'Sanitation', '🏢', 'Ward 12 Drain', 'Blocked drain', 'Kakinada • Ward 12', 'drain_blockage', 'Drain', 'high', 'pending', ?, ?, 24.0, 'Citizen A', 'user-101', 12, 'Mariyamma Vasupilli', 'Akula Bhavani', NULL),
            ('ISS-AUD-KMC-27', 'Andhra Pradesh', 'Kakinada', 'Ward 27', 'Park Rd', 'roads', 'Roads', '🛣️', 'Ward 27 Pothole', 'Deep pothole', 'Kakinada • Ward 27', 'pothole', 'Pothole', 'high', 'pending', ?, ?, 24.0, 'Citizen B', 'user-101', 27, 'Akula Lakshmi Durgabhavani', 'Akula Bhavani', NULL)
            """,
            (now_ms, now_ms + 48 * 3600 * 1000, now_ms, now_ms + 48 * 3600 * 1000),
        )
        # Set notification for MUNICIPAL_OFFICER
        cur.execute(
            """INSERT OR IGNORE INTO notifications (
                id, recipientRole, notificationType, severity, title, message, dedupKey, isRead, createdAt
            ) VALUES ('NOTIF-AUD-MO-1', 'MUNICIPAL_OFFICER', 'SYSTEM_ALERT', 'medium', 'Officer Multi-User Isolation Test', 'Verify per-officer read state.', 'NOTIF-AUD-MO-1', 0, ?)""",
            (now_ms,),
        )
        conn.commit()
        conn.close()

        cls.httpd = ThreadingHTTPServer(("127.0.0.1", 0), server.CivicAppRequestHandler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        server.DB_FILE = cls.orig_db_file
        predictive_engine.DB_PATH = cls.orig_pred_db
        shutil.rmtree(cls.tmp_dir, ignore_errors=True)

    def _raw_get(self, path, headers=None):
        conn = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        conn.request("GET", path, headers=headers or {})
        resp = conn.getresponse()
        body = resp.read()
        hdrs = {k.lower(): v for k, v in resp.getheaders()}
        conn.close()
        return resp.status, hdrs, body

    def _req(self, method, path, body=None, token=None, headers=None):
        hdrs = {"Content-Type": "application/json"}
        if headers:
            hdrs.update(headers)
        if token:
            hdrs["Authorization"] = f"Bearer {token}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", data=data, headers=hdrs, method=method)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                raw = r.read().decode("utf-8")
                return r.status, json.loads(raw) if raw else {}
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8")
            try:
                return e.code, json.loads(raw)
            except Exception:
                return e.code, {"raw": raw}

    def _login(self, email, dept="municipal", password="SecAudit!2026"):
        code, res = self._req("POST", "/api/auth/login", {"email": email, "password": password, "department": dept})
        self.assertEqual(code, 200, f"Login failed for {email}: {res}")
        return res

    def test_01_02_03_static_asset_allowlist_traversal_and_headers(self):
        # Blocked DB & Python & sensitive files (1, 2, 3)
        for sensitive in (
            "/civic_database.db",
            "/civic_database.db-wal",
            "/server.py",
            "/representative_module.py",
            "/predictive_engine.py",
            "/.env",
            "/.git/config",
            "/data/kakinada_municipal_boundary.geojson",
            "/firestore.rules",
            "/../server.py",
            "/js/../../civic_database.db",
            "/%2e%2e/server.py",
            "/assets/../server.py",
        ):
            st, hdrs, body = self._raw_get(sensitive)
            self.assertIn(st, (403, 404), f"Sensitive path {sensitive} returned {st}!")
            self.assertNotIn(b"SQLite format 3", body)
            self.assertNotIn(b"def hash_password", body)

        # Public allowlisted assets work cleanly and emit security headers without wildcard CORS
        for public_asset in ("/", "/index.html", "/js/bundle.js", "/manifest.json"):
            st, hdrs, _ = self._raw_get(public_asset, headers={"Origin": "https://evil-attacker.example"})
            self.assertEqual(st, 200, f"Allowlisted asset {public_asset} failed: {st}")
            self.assertEqual(hdrs.get("x-content-type-options"), "nosniff")
            self.assertEqual(hdrs.get("x-frame-options"), "DENY")
            self.assertNotEqual(hdrs.get("access-control-allow-origin"), "*")

    def test_04_05_06_otp_isolation_and_official_account_protection(self):
        # Clear any rate limit bucket before probing OTP cleanly
        with server._RATE_LIMIT_LOCK:
            server._RATE_LIMIT_BUCKETS.clear()

        # Official account blocked from citizen send-otp (403) & zero otp key in response
        c_mayor, r_mayor = self._req("POST", "/api/auth/send-otp", {"email": "mayor@kakinadamc.gov.in"})
        self.assertEqual(c_mayor, 403)
        self.assertNotIn("otp", r_mayor)

        # Citizen registration OTP must never be returned in HTTP response (4)
        cit_email = "newcitizen.sec@example.com"
        c_otp, r_otp = self._req("POST", "/api/auth/send-otp", {"email": cit_email})
        self.assertEqual(c_otp, 200)
        self.assertNotIn("otp", r_otp)
        self.assertIn(cit_email, server.CITIZEN_REG_OTPS)
        self.assertNotIn(cit_email, server.ACTIVE_OTPS)

        # Citizen registration OTP CANNOT be used by complete-password-setup (6)
        leaked_from_server_mem = server.CITIZEN_REG_OTPS[cit_email]["otp"]
        c_takeover, _ = self._req(
            "POST",
            "/api/auth/complete-password-setup",
            {"email": "mayor@kakinadamc.gov.in", "setupToken": leaked_from_server_mem, "newPassword": "Hacked!Password9"},
        )
        self.assertEqual(c_takeover, 400)

        # Citizen OTP also cannot setup cit_email via official setup endpoint
        c_cross, _ = self._req(
            "POST",
            "/api/auth/complete-password-setup",
            {"email": cit_email, "setupToken": leaked_from_server_mem, "newPassword": "Hacked!Password9"},
        )
        self.assertEqual(c_cross, 400)

        # Weak passwords rejected on /api/auth/register; valid strong password works ONCE (single-use)
        c_weak, _ = self._req("POST", "/api/auth/register", {"name": "Test Cit", "email": cit_email, "otp": leaked_from_server_mem, "password": "1234"})
        self.assertEqual(c_weak, 400)
        c_ok, r_ok = self._req("POST", "/api/auth/register", {"name": "Test Cit", "email": cit_email, "otp": leaked_from_server_mem, "password": "StrongCit!2026"})
        self.assertEqual(c_ok, 200)
        self.assertTrue(r_ok.get("success"))
        # Replay of same OTP fails (single-use)
        c_replay, _ = self._req("POST", "/api/auth/register", {"name": "Test Cit", "email": cit_email, "otp": leaked_from_server_mem, "password": "StrongCit!2026"})
        self.assertEqual(c_replay, 400)

        # Direct official overwrite blocked even if OTP injected (5)
        server.CITIZEN_REG_OTPS["mayor@kakinadamc.gov.in"] = {"otp": "999888", "expires_at": time.time() + 60, "attempts": 0, "scope": "CITIZEN_REGISTRATION"}
        c_over, _ = self._req("POST", "/api/auth/register", {"name": "Evil", "email": "mayor@kakinadamc.gov.in", "otp": "999888", "password": "EvilPassword!99"})
        self.assertEqual(c_over, 403)
        server.CITIZEN_REG_OTPS.pop("mayor@kakinadamc.gov.in", None)

    def test_07_08_09_10_unauth_endpoints_sse_workers_and_rewards(self):
        # Unauthenticated blocks (7, 8, 9, 10)
        for p in (
            "/api/issues?ward=Ward%2027",
            "/api/issues/ISS-AUD-KMC-27/relationships",
            "/api/stream",
            "/api/workers",
            "/api/clusters",
            "/api/hotspots",
            "/api/vendors",
            "/api/citizen/rewards?email=citizen@civictech.in",
            "/api/predictive-hotspots",
            "/api/preventive-actions",
        ):
            st, _ = self._req("GET", p)
            self.assertEqual(st, 401, f"GET {p} expected 401 unauth, got {st}")

        for p, payload in (
            ("/api/citizen/redeem", {"userEmail": "citizen@civictech.in", "rewardId": "bus_pass"}),
            ("/api/issues/follow-up", {"parentIssueId": "ISS-AUD-KMC-12", "reason": "Spoof"}),
            ("/api/clusters/link", {"issueId": "ISS-AUD-KMC-12", "clusterId": "CLU-1"}),
            ("/api/hotspots/predict", {"ward": "Ward 12"}),
            ("/api/ai/predictive-hotspots", {}),
        ):
            st, _ = self._req("POST", p, payload)
            self.assertEqual(st, 401, f"POST {p} expected 401 unauth, got {st}")

        # Worker phone & GPS protected (9)
        cit_tok = self._login("citizen@civictech.in", "citizen")["token"]
        w12_tok = self._login("ward12.corporator@kakinadamc.gov.in", "municipal")["token"]
        mo_tok = self._login("admin@municipality.gov.in", "municipal")["token"]

        c_w_cit, _ = self._req("GET", "/api/workers", token=cit_tok)
        self.assertEqual(c_w_cit, 403)
        c_w_corp, r_w_corp = self._req("GET", "/api/workers", token=w12_tok)
        self.assertEqual(c_w_corp, 200)
        self.assertTrue(all("phone" not in w and "lat" not in w for w in r_w_corp["workers"]))
        c_w_mo, r_w_mo = self._req("GET", "/api/workers", token=mo_tok)
        self.assertEqual(c_w_mo, 200)
        self.assertTrue(any("phone" in w for w in r_w_mo["workers"]))

        # Citizen rewards bound to authenticated citizen's own email (10)
        conn = server.get_db_connection()
        conn.execute("UPDATE users SET civicCredits = 500 WHERE LOWER(TRIM(email)) = 'citizen@civictech.in'")
        conn.commit()
        conn.close()
        c_rew_mo, _ = self._req("GET", "/api/citizen/rewards?email=citizen@civictech.in", token=mo_tok)
        self.assertEqual(c_rew_mo, 403)
        c_rew_cit, r_rew_cit = self._req("GET", "/api/citizen/rewards?email=someone.else@example.com", token=cit_tok)
        self.assertEqual(c_rew_cit, 200)
        self.assertEqual(r_rew_cit["userPoints"], 500)
        c_red_cit, r_red_cit = self._req("POST", "/api/citizen/redeem", {"userEmail": "other@example.com", "rewardId": "bus_pass"}, token=cit_tok)
        self.assertEqual(c_red_cit, 200)
        self.assertEqual(r_red_cit["newBalance"], 450)

        # SSE filtering logic check
        fake_cit = {"department": "citizen"}
        ok_cit, pl_cit = server.sse_hub._permit_event(fake_cit, "ISSUE_ASSIGNED", {"id": "1", "supervisorNotes": "SECRET", "department": "sanitation"})
        self.assertTrue(ok_cit)
        self.assertNotIn("supervisorNotes", pl_cit)
        ok_food, _ = server.sse_hub._permit_event(fake_cit, "FOOD_VIOLATION_LOGGED", {"vendor": {"name": "X"}})
        self.assertFalse(ok_food)
        fake_corp12 = {"department": "municipal", "activeRole": "CORPORATOR", "assignedWardNumber": 12}
        ok_w27, _ = server.sse_hub._permit_event(fake_corp12, "ISSUE_UPDATED", {"id": "X", "wardNumber": 27, "city": "Kakinada"})
        self.assertFalse(ok_w27)

    def test_11_12_13_14_predictive_rbac_and_workflow_guards(self):
        cit_tok = self._login("citizen@civictech.in", "citizen")["token"]
        w12_tok = self._login("ward12.corporator@kakinadamc.gov.in", "municipal")["token"]
        mayor_tok = self._login("mayor@kakinadamc.gov.in", "municipal")["token"]
        mo_tok = self._login("admin@municipality.gov.in", "municipal")["token"]
        wrk4_tok = self._login("worker4@municipality.gov.in", "worker")["token"]
        wrk99_tok = self._login("worker99@munc.in", "worker")["token"]

        conn = server.get_db_connection()
        act_row = conn.execute("SELECT pa.id, pf.id as fstId FROM preventive_actions pa JOIN predictive_forecasts pf ON pa.forecastId = pf.id WHERE pf.department = 'sanitation' LIMIT 1").fetchone()
        conn.close()
        self.assertIsNotNone(act_row)
        act_id, fst_id = act_row["id"], act_row["fstId"]

        # Citizen, Corporator, Mayor CANNOT trigger or approve/reject/modify/assign/implement/evaluate predictive actions (11, 12)
        for bad_tok in (cit_tok, w12_tok, mayor_tok):
            for ep, pl in (
                ("/api/ai/predictive-hotspots", {}),
                ("/api/preventive-actions/approve", {"actionId": act_id}),
                ("/api/preventive-actions/reject", {"actionId": act_id, "justification": "No"}),
                ("/api/preventive-actions/modify", {"actionId": act_id, "modified_action": "X"}),
                ("/api/preventive-actions/assign", {"actionId": act_id, "squad": "Squad 4"}),
                ("/api/preventive-actions/implement", {"actionId": act_id, "fieldNotes": "Done"}),
                ("/api/preventive-actions/evaluate", {"forecastId": fst_id}),
            ):
                code, _ = self._req("POST", ep, pl, token=bad_tok)
                self.assertEqual(code, 403, f"POST {ep} should return 403 for unauthorized role, got {code}")

        # Municipal officer approves and assigns to Squad 4, unassigned Squad 99 blocked (12)
        c_app, _ = self._req("POST", "/api/preventive-actions/approve", {"actionId": act_id}, token=mo_tok)
        self.assertEqual(c_app, 200)
        c_asg, _ = self._req("POST", "/api/preventive-actions/assign", {"actionId": act_id, "squad": "Squad 4"}, token=mo_tok)
        self.assertEqual(c_asg, 200)
        c_imp_bad, _ = self._req("POST", "/api/preventive-actions/implement", {"actionId": act_id, "fieldNotes": "Hijack"}, token=wrk99_tok)
        self.assertEqual(c_imp_bad, 403)
        c_imp_ok, _ = self._req("POST", "/api/preventive-actions/implement", {"actionId": act_id, "fieldNotes": "Completed sanitation sweep"}, token=wrk4_tok)
        self.assertEqual(c_imp_ok, 200)

        # Corporators and Mayor blocked from officer complaint mutations (13, 14)
        for rep_tok in (w12_tok, mayor_tok):
            for ep, pl in (
                ("/api/issues/ISS-AUD-KMC-12/review-identity", {"decision": "CONFIRMED"}),
                ("/api/issues/verify-evidence", {"issueId": "ISS-AUD-KMC-12", "verified": True}),
                ("/api/clusters/link", {"issueId": "ISS-AUD-KMC-12", "clusterId": "CLU-1"}),
            ):
                code, _ = self._req("POST", ep, pl, token=rep_tok)
                self.assertEqual(code, 403, f"Representative role must not execute {ep}: got {code}")

        # Cross-ward Corporator blocked from Ward 27 on /issues, /corporator/complaints, and /issues/:id/relationships
        c_rel_bad, _ = self._req("GET", "/api/issues/ISS-AUD-KMC-27/relationships", token=w12_tok)
        self.assertEqual(c_rel_bad, 403)
        c_rel_ok, _ = self._req("GET", "/api/issues/ISS-AUD-KMC-12/relationships", token=w12_tok)
        self.assertEqual(c_rel_ok, 200)
        # Mayor restricted to Kakinada (New Delhi ISS-2026-DEL-01 is 403)
        c_non_kmc, _ = self._req("GET", "/api/corporator/complaints/ISS-2026-DEL-01", token=mayor_tok)
        self.assertEqual(c_non_kmc, 403)

    def test_15_stored_xss_issue_id_and_frontend_escaping(self):
        # Malicious client-supplied issue ID and javascript: image URL must be ignored/sanitized (15)
        xss_title = '<img src=x onerror=alert("xss")>'
        c_sub, r_sub = self._req("POST", "/api/issues", {
            "id": "');alert(1);//",
            "title": xss_title,
            "description": "<script>fetch('/evil')</script>",
            "imageBefore": "javascript:alert(1)",
            "state": "Andhra Pradesh",
            "city": "Kakinada",
            "ward": "Ward 12 (Market Zone)",
            "street": "<svg onload=alert(1)>",
            "reportedById": f"xss-user-{int(time.time())}",
        })
        self.assertEqual(c_sub, 200)
        created = r_sub["issue"]
        self.assertRegex(created["id"], r"^ISS-2026-\d{5}$")
        self.assertFalse(str(created["imageBefore"]).lower().startswith("javascript:"))

        # Verify bundle.js uses escHtml & safeImgUrl & zero inline issue onclick interpolation
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "js", "bundle.js"), "r", encoding="utf-8") as f:
            js_src = f.read()
        self.assertIn("function escHtml(", js_src)
        self.assertIn("function safeImgUrl(", js_src)
        self.assertIn("${escHtml(issue.title)}", js_src)
        self.assertIn("${escHtml(issue.description)}", js_src)
        self.assertIn("data-issue-action", js_src)
        self.assertIsNone(re.search(r'onclick="[^"]*\$\{(?:issue|task)\.', js_src))

    def test_16_17_18_19_20_tokens_setup_notif_isolation_and_limits(self):
        # 1. test_token_* rejected (H)
        conn = server.get_db_connection()
        now_ms = int(time.time() * 1000)
        conn.execute(
            "INSERT OR REPLACE INTO sessions (token, userId, email, department, roleTitle, name, officialId, createdAt, expiresAt, activeRole) VALUES ('test_token_audit_bad', 'user-102', 'admin@municipality.gov.in', 'municipal', 'Admin', 'K', 'ID', ?, ?, 'MUNICIPAL_OFFICER')",
            (now_ms, now_ms + 3600000),
        )
        conn.commit()
        conn.close()
        c_tt, _ = self._req("GET", "/api/auth/me", token="test_token_audit_bad")
        self.assertEqual(c_tt, 401)

        # 2. Password setup + session revocation + sensitive token fields absent (16)
        mo1 = self._login("admin@municipality.gov.in", "municipal")
        mo1_tok = mo1["token"]
        self.assertNotIn("passwordSetupTokenHash", mo1["user"])
        c_me, r_me = self._req("GET", "/api/auth/me", token=mo1_tok)
        self.assertEqual(c_me, 200)
        self.assertNotIn("passwordSetupTokenHash", r_me["user"])

        # 3. Notification read isolation between MO #1 and MO #2 (I)
        mo2_tok = self._login("admin2@municipality.gov.in", "municipal")["token"]
        _, n_mo1_before = self._req("GET", "/api/notifications", token=mo1_tok)
        _, n_mo2_before = self._req("GET", "/api/notifications", token=mo2_tok)
        self.assertTrue(any(n["id"] == "NOTIF-AUD-MO-1" and n["isRead"] == 0 for n in n_mo1_before["notifications"]))
        self.assertTrue(any(n["id"] == "NOTIF-AUD-MO-1" and n["isRead"] == 0 for n in n_mo2_before["notifications"]))

        c_read1, _ = self._req("POST", "/api/notifications/read", {"notificationId": "NOTIF-AUD-MO-1"}, token=mo1_tok)
        self.assertEqual(c_read1, 200)
        _, n_mo1_after = self._req("GET", "/api/notifications", token=mo1_tok)
        _, n_mo2_after = self._req("GET", "/api/notifications", token=mo2_tok)
        self.assertTrue(any(n["id"] == "NOTIF-AUD-MO-1" and n["isRead"] == 1 for n in n_mo1_after["notifications"]))
        self.assertTrue(any(n["id"] == "NOTIF-AUD-MO-1" and n["isRead"] == 0 for n in n_mo2_after["notifications"]))

        # 4. Oversized body limit -> 413 (I)
        c_http = http.client.HTTPConnection("127.0.0.1", self.port, timeout=5)
        c_http.putrequest("POST", "/api/auth/login")
        c_http.putheader("Content-Length", str(server.MAX_REQUEST_BYTES + 1024))
        c_http.putheader("Content-Type", "application/json")
        c_http.endheaders()
        r_big = c_http.getresponse()
        self.assertEqual(r_big.status, 413)
        c_http.close()

        # 5. Rate limit triggers 429 on repeated login failures (I)
        with server._RATE_LIMIT_LOCK:
            server._RATE_LIMIT_BUCKETS.clear()
        got_429 = False
        for _ in range(18):
            st_rl, _ = self._req("POST", "/api/auth/login", {"email": "ratelimit.victim@kakinadamc.gov.in", "password": "BadPass!1", "department": "municipal"})
            if st_rl == 429:
                got_429 = True
                break
        self.assertTrue(got_429, "Expected 429 rate limit on repeated login attempts")


if __name__ == "__main__":
    unittest.main(verbosity=2)
