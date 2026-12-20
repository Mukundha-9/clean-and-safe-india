"""
End-to-End Test Suite: Real-Time In-App Citizen Notification System
Tests Municipal Officer -> Citizen Proof/Rating and Food Safety -> Citizen Inspection Report triggers,
DB persistence, RBAC/IDOR isolation, read/unread & category filtering, 1-5 star rating, and UI contracts.
"""
import json
import os
import re
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))


class TestCitizenNotificationsEndToEnd(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.mkdtemp(prefix="scc_cit_notif_")
        cls.test_db = os.path.join(cls.tmp_dir, "test_cit_notif.db")

        sock = socket.socket()
        sock.bind(("127.0.0.1", 0))
        cls.port = sock.getsockname()[1]
        sock.close()

        env = os.environ.copy()
        env["PORT"] = str(cls.port)
        env["CIVIC_DB_PATH"] = cls.test_db
        env["PYTHONIOENCODING"] = "utf-8"

        cls.proc = subprocess.Popen(
            [sys.executable, os.path.join(ROOT, "server.py")],
            cwd=ROOT,
            env=env,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
        cls.base = f"http://127.0.0.1:{cls.port}"

        ready = False
        for _ in range(40):
            try:
                with urllib.request.urlopen(f"{cls.base}/index.html", timeout=2) as r:
                    if r.status == 200:
                        ready = True
                        break
            except Exception:
                time.sleep(0.25)
        if not ready:
            raise RuntimeError("Isolated test server failed to start.")

    @classmethod
    def tearDownClass(cls):
        if cls.proc:
            cls.proc.terminate()
            try:
                cls.proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                cls.proc.kill()

    def _req(self, method, path, body=None, token=None):
        headers = {"Content-Type": "application/json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        data = json.dumps(body).encode("utf-8") if body is not None else None
        req = urllib.request.Request(f"{self.base}{path}", data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=8) as r:
                return r.status, json.loads(r.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8")
            try:
                return e.code, json.loads(raw)
            except Exception:
                return e.code, {"raw": raw}

    def _login(self, email, password, department):
        code, res = self._req("POST", "/api/auth/login", {"email": email, "password": password, "department": department})
        self.assertEqual(code, 200, f"Login failed for {email}: {res}")
        return res["token"], res["user"]

    def test_01_ui_markup_and_i18n_contracts(self):
        with open(os.path.join(ROOT, "index.html"), "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn('id="citizenNotifBellBtn"', html)
        self.assertIn('id="citizenNotifUnreadBadge"', html)
        self.assertIn('id="citizenNotifDrawer"', html)
        self.assertIn('id="citizenNotifMarkAllBtn"', html)
        self.assertIn('id="citizenNotifMuteBtn"', html)
        self.assertIn('data-cit-tab="all"', html)
        self.assertIn('data-cit-tab="civic"', html)
        self.assertIn('data-cit-tab="food_safety"', html)
        self.assertIn('id="citizenProofRatingModal"', html)
        self.assertIn('id="citizenFoodReportModal"', html)

        with open(os.path.join(ROOT, "js", "bundle.js"), "r", encoding="utf-8") as f:
            js = f.read()
        self.assertIn("fetchCitizenNotifications", js)
        self.assertIn("handleIncomingCitizenNotification", js)
        self.assertIn("submitCitizenResolutionRating", js)
        self.assertIn("scc_notif_muted", js)
        self.assertIsNone(re.search(r'onclick="[^"]*\$\{(?:issue|task|notif)\.', js))

    def test_02_rbac_and_end_to_end_notification_flows(self):
        # 1. Unauth access rejected
        c_unauth, _ = self._req("GET", "/api/citizen/notifications")
        self.assertEqual(c_unauth, 401)

        cit_tok, cit_user = self._login("citizen@civictech.in", "KmcDemo@2026", "citizen")
        mo_tok, _ = self._login("admin@municipality.gov.in", "KmcDemo@2026", "municipal")
        fso_tok, _ = self._login("fso.officer@foodsafety.gov.in", "KmcDemo@2026", "food")

        # 2. Municipal officer blocked from citizen notification endpoint
        c_mo_cit, _ = self._req("GET", "/api/citizen/notifications", token=mo_tok)
        self.assertEqual(c_mo_cit, 403)

        # 3. Citizen submits a civic issue AND a food_safety issue
        c_sub1, r_sub1 = self._req("POST", "/api/issues", {
            "title": "Blocked Main Drain near Sarpavaram",
            "description": "Drainage overflow blocking pedestrian path.",
            "department": "water_supply",
            "deptName": "Water Supply & Drainage",
            "category": "water",
            "categoryName": "Water / Drainage",
            "severity": "high",
            "state": "Andhra Pradesh",
            "city": "Municipal Corporation",
            "wardNumber": 12,
            "ward": "Ward 12",
            "street": "Main Road",
            "lat": 16.9605,
            "lng": 82.2405
        }, token=cit_tok)
        self.assertEqual(c_sub1, 200, r_sub1)
        civic_issue_id = r_sub1["issue"]["id"]

        c_sub2, r_sub2 = self._req("POST", "/api/issues", {
            "title": "Stale food storage at Bhanugudi Tiffin Point",
            "description": "Unhygienic oil reuse and open waste near cooking area.",
            "department": "food_safety",
            "deptName": "Food Safety Department",
            "category": "food_hygiene",
            "categoryName": "Food Safety / Hygiene",
            "severity": "medium",
            "state": "Andhra Pradesh",
            "city": "Municipal Corporation",
            "wardNumber": 12,
            "ward": "Ward 12",
            "street": "Bhanugudi Junction",
            "vendorName": "Bhanugudi Tiffin Point",
            "lat": 16.9612,
            "lng": 82.2412
        }, token=cit_tok)
        self.assertEqual(c_sub2, 200, r_sub2)
        food_issue_id = r_sub2["issue"]["id"]

        # 4. Municipal Officer resolves the civic issue with After photo -> triggers citizen notification
        c_res, r_res = self._req("POST", f"/api/issues/{civic_issue_id}/resolve", {
            "notes": "Drain desilted and cleaned cleanly.",
            "photoAfter": "assets/civic/clean_street.jpg"
        }, token=mo_tok)
        self.assertEqual(c_res, 200, r_res)
        self.assertIsNotNone(r_res.get("citizenNotification"))
        self.assertEqual(r_res["citizenNotification"]["titleEn"], "Issue Resolved!")
        self.assertEqual(r_res["citizenNotification"]["titleTe"], "సమస్య పరిష్కరించబడింది!")
        self.assertEqual(r_res["citizenNotification"]["actionType"], "VIEW_BEFORE_AFTER_PROOF")

        # 5. Food Safety Officer rectifies the food complaint AND logs a public violation notice
        c_frect, r_frect = self._req("POST", "/api/food-rectify", {
            "issueId": food_issue_id,
            "notes": "Kitchen sanitized and fresh oil verified.",
            "gasPpm": 165,
            "score": 94,
            "outcome": "passed"
        }, token=fso_tok)
        self.assertEqual(c_frect, 200, r_frect)
        self.assertIsNotNone(r_frect.get("citizenNotification"))
        self.assertEqual(r_frect["citizenNotification"]["titleEn"], "Food Safety Update!")
        self.assertEqual(r_frect["citizenNotification"]["titleTe"], "ఆహార భద్రత అప్‌డేట్!")
        self.assertEqual(r_frect["citizenNotification"]["actionType"], "VIEW_INSPECTION_REPORT")

        c_fv, r_fv = self._req("POST", "/api/food-violations", {
            "vendorName": "Harbor Street Chaat",
            "ownerName": "S. Rao",
            "state": "Andhra Pradesh",
            "city": "Municipal Corporation",
            "ward": "Ward 14",
            "street": "Main Road",
            "violationClause": "Sec 56 FSS Act",
            "fineAmount": 1500,
            "notes": "Uncovered cooked food"
        }, token=fso_tok)
        self.assertEqual(c_fv, 200, r_fv)

        # 6. Citizen fetches notifications (all, civic, food_safety)
        c_all, r_all = self._req("GET", "/api/citizen/notifications", token=cit_tok)
        self.assertEqual(c_all, 200, r_all)
        self.assertGreaterEqual(r_all["unreadCount"], 3)
        civic_items = [n for n in r_all["notifications"] if n["relatedIssueId"] == civic_issue_id]
        food_items = [n for n in r_all["notifications"] if n["relatedIssueId"] == food_issue_id]
        pub_items = [n for n in r_all["notifications"] if n.get("isPublicAlert") == 1]
        self.assertEqual(len(civic_items), 1)
        self.assertIn(civic_issue_id, civic_items[0]["messageEn"])
        self.assertIn("Ward 12", civic_items[0]["messageEn"])
        self.assertEqual(civic_items[0]["meta"]["afterPhoto"], "assets/civic/clean_street.jpg")
        self.assertEqual(len(food_items), 1)
        self.assertGreaterEqual(len(pub_items), 1)

        c_civ_tab, r_civ_tab = self._req("GET", "/api/citizen/notifications?category=civic", token=cit_tok)
        self.assertEqual(c_civ_tab, 200)
        self.assertTrue(all(n["category"] == "civic" for n in r_civ_tab["notifications"]))

        c_food_tab, r_food_tab = self._req("GET", "/api/citizen/notifications?category=food_safety", token=cit_tok)
        self.assertEqual(c_food_tab, 200)
        self.assertTrue(all(n["category"] == "food_safety" for n in r_food_tab["notifications"]))

        # 7. Citizen confirms & rates resolution (1-5 stars), invalid rating rejected, municipal rejected
        c_rate_bad, _ = self._req("POST", f"/api/citizen/issues/{civic_issue_id}/rate", {"rating": 6}, token=cit_tok)
        self.assertEqual(c_rate_bad, 400)
        c_rate_mo, _ = self._req("POST", f"/api/citizen/issues/{civic_issue_id}/rate", {"rating": 5}, token=mo_tok)
        self.assertEqual(c_rate_mo, 403)
        c_rate_ok, r_rate_ok = self._req("POST", f"/api/citizen/issues/{civic_issue_id}/rate", {
            "rating": 5,
            "comment": "Cleaned within hours!"
        }, token=cit_tok)
        self.assertEqual(c_rate_ok, 200, r_rate_ok)
        self.assertEqual(r_rate_ok["rating"], 5)

        # Verify rating persisted cleanly inside notification metadata
        _, r_after_rate = self._req("GET", "/api/citizen/notifications?category=civic", token=cit_tok)
        rated_n = next(n for n in r_after_rate["notifications"] if n["relatedIssueId"] == civic_issue_id)
        self.assertEqual(rated_n["meta"]["existingRating"], 5)

        # 8. Mark single & mark all as read
        c_mr1, _ = self._req("POST", "/api/citizen/notifications/read", {"notificationId": civic_items[0]["id"]}, token=cit_tok)
        self.assertEqual(c_mr1, 200)
        c_mra, _ = self._req("POST", "/api/citizen/notifications/read", {"markAll": True}, token=cit_tok)
        self.assertEqual(c_mra, 200)
        _, r_cleared = self._req("GET", "/api/citizen/notifications", token=cit_tok)
        self.assertEqual(r_cleared["unreadCount"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
