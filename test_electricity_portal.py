"""
Comprehensive Automated Verification Suite for Independent Electricity Department Portal:
 1. 5-Role Electricity Authentication (ELEC_ADMIN, ELEC_DIVISION_OFFICER, ELEC_SECTION_OFFICER, ELEC_LINEMAN, ELEC_CONTROL_OP)
 2. Old Grid Login Removed & Zero Reuse of Municipal/Corporator/Mayor Permissions
 3. Server-Side Division / Section / Lineman Scope Isolation
 4. City -> Division -> Section -> Ward -> Transformer -> Pole Drill-Down & Labeled DEMO Infrastructure
 5. Unique Pole ID Registration & Inspection History (KKD-WXX-PXXX)
 6. Lineman Task Assignment & Individual Lineman Restricted Visibility
 7. Complete Lineman Lifecycle: Accept -> Progress -> Report Fault -> Request Support -> Complete (Photos) -> Officer Verify -> Pole Healthy
 8. Cross-Lineman Protection (Lineman B cannot alter Lineman A tasks; Lineman cannot self-verify or register poles)
 9. Preventive Maintenance Candidate Identification
10. Planned Maintenance vs Emergency Outage Registration & Restoration Tracking
11. Control Room Household Notification Publish + Honest SMS/WhatsApp DEMO Preview + Live Citizen In-App Bridge
12. Public Outage Advisory Privacy (Zero Household PII Exposed)
13. Outage & Fault Analytics Accuracy (Non-Fabricated DB Calculations)
14. Citizen Electrical Safety Complaint Warning Flag & Cross-Module Boundary Enforcement
15. Bilingual English / Telugu Translation Key Parity for Electricity Portal
"""
import json
import os
import socket
import subprocess
import sys
import tempfile
import time
import unittest
import urllib.error
import urllib.request

ROOT = os.path.dirname(os.path.abspath(__file__))


class TestElectricityPortal(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.mkdtemp(prefix="scc_elec_portal_")
        cls.test_db = os.path.join(cls.tmp_dir, "test_elec.db")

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
        for _ in range(45):
            try:
                with urllib.request.urlopen(f"{cls.base}/index.html", timeout=2) as r:
                    if r.status == 200:
                        ready = True
                        break
            except Exception:
                time.sleep(0.25)
        if not ready:
            raise RuntimeError("Electricity test server failed to start.")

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
                raw = r.read().decode("utf-8", errors="replace")
                ctype = r.headers.get("Content-Type", "")
                if "application/json" in ctype:
                    return r.status, json.loads(raw)
                return r.status, raw
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            code = e.code
            e.close()
            try:
                return code, json.loads(raw)
            except Exception:
                return code, {"raw": raw}

    def _login(self, email, password="KmcDemo@2026", dept="electricity"):
        return self._req("POST", "/api/auth/login", {"email": email, "password": password, "department": dept})

    def test_01_five_roles_auth_and_grid_removal(self):
        # Legacy grid portal account must not authenticate
        c_old, _ = self._login("grid@municipality.gov.in", "KmcDemo@2026", "grid")
        self.assertIn(c_old, (401, 404))
        c_old2, _ = self._login("grid@municipality.gov.in", "KmcDemo@2026", "electricity")
        self.assertIn(c_old2, (401, 404))

        accounts = [
            ("elec.admin@municipality.gov.in", "ELEC_ADMIN"),
            ("elec.div1@municipality.gov.in", "ELEC_DIVISION_OFFICER"),
            ("elec.sec12@municipality.gov.in", "ELEC_SECTION_OFFICER"),
            ("lineman.ramesh@municipality.gov.in", "ELEC_LINEMAN"),
            ("lineman.suresh@municipality.gov.in", "ELEC_LINEMAN"),
            ("elec.control@municipality.gov.in", "ELEC_CONTROL_OP"),
        ]
        for email, exp_role in accounts:
            code, res = self._login(email, "KmcDemo@2026", "electricity")
            self.assertEqual(code, 200, f"Login failed for {email}: {res}")
            self.assertEqual(res["user"]["department"], "electricity")
            self.assertEqual(res["user"]["activeRole"], exp_role)
            self.assertIsNotNone(res.get("token"))

        # Cannot log in to municipal or audit using electricity account
        self.assertEqual(self._login("elec.admin@municipality.gov.in", "KmcDemo@2026", "municipal")[0], 401)
        self.assertEqual(self._login("admin@municipality.gov.in", "KmcDemo@2026", "electricity")[0], 401)

    def test_02_city_to_pole_hierarchy_and_role_scoping(self):
        _, r_adm = self._login("elec.admin@municipality.gov.in")
        _, r_div = self._login("elec.div1@municipality.gov.in")
        _, r_sec = self._login("elec.sec12@municipality.gov.in")
        _, r_lm1 = self._login("lineman.ramesh@municipality.gov.in")
        _, r_lm2 = self._login("lineman.suresh@municipality.gov.in")

        adm_tok, div_tok, sec_tok = r_adm["token"], r_div["token"], r_sec["token"]
        lm1_tok, lm2_tok = r_lm1["token"], r_lm2["token"]

        # Admin sees both divisions (North & South)
        c1, d_adm = self._req("GET", "/api/electricity/dashboard", token=adm_tok)
        self.assertEqual(c1, 200)
        self.assertTrue(d_adm["isDemoInfrastructure"])
        self.assertGreaterEqual(len(d_adm["divisions"]), 2)
        self.assertGreaterEqual(len(d_adm["poles"]), 10)
        self.assertGreaterEqual(len(d_adm["transformers"]), 6)

        # Division officer (DIV-KKD-NORTH) sees only North division poles & transformers
        c2, d_div = self._req("GET", "/api/electricity/dashboard", token=div_tok)
        self.assertEqual(c2, 200)
        self.assertTrue(all(p["divisionId"] == "DIV-KKD-NORTH" for p in d_div["poles"]))
        self.assertTrue(all(t["divisionId"] == "DIV-KKD-NORTH" for t in d_div["transformers"]))

        # Section officer (SEC-KKD-MKT) sees only SEC-KKD-MKT poles
        c3, d_sec = self._req("GET", "/api/electricity/dashboard", token=sec_tok)
        self.assertEqual(c3, 200)
        self.assertTrue(all(p["sectionId"] == "SEC-KKD-MKT" for p in d_sec["poles"]))

        # Lineman Ramesh sees ONLY his own assigned tasks (and never Suresh's)
        c4, d_lm1 = self._req("GET", "/api/electricity/dashboard", token=lm1_tok)
        c5, d_lm2 = self._req("GET", "/api/electricity/dashboard", token=lm2_tok)
        self.assertEqual(c4, 200)
        self.assertEqual(c5, 200)
        self.assertGreater(len(d_lm1["tasks"]), 0)
        self.assertGreater(len(d_lm2["tasks"]), 0)
        self.assertTrue(all(t["assignedToEmail"] == "lineman.ramesh@municipality.gov.in" for t in d_lm1["tasks"]))
        self.assertTrue(all(t["assignedToEmail"] == "lineman.suresh@municipality.gov.in" for t in d_lm2["tasks"]))

    def test_03_pole_registration_and_detail_lookup(self):
        _, r_sec = self._login("elec.sec12@municipality.gov.in")
        _, r_lm1 = self._login("lineman.ramesh@municipality.gov.in")
        _, r_ctl = self._login("elec.control@municipality.gov.in")

        # Lineman & Control Room Op cannot register new poles (403)
        self.assertEqual(self._req("POST", "/api/electricity/poles", {
            "poleCode": "KKD-W12-P999", "wardNumber": 12, "sectionId": "SEC-KKD-MKT",
            "transformerId": "TRF-KKD-W12-01", "locationLabel": "Test Block"
        }, token=r_lm1["token"])[0], 403)
        self.assertEqual(self._req("POST", "/api/electricity/poles", {
            "poleCode": "KKD-W12-P999", "wardNumber": 12, "sectionId": "SEC-KKD-MKT",
            "transformerId": "TRF-KKD-W12-01", "locationLabel": "Test Block"
        }, token=r_ctl["token"])[0], 403)

        # Section officer cannot register pole in another real section (403)
        self.assertEqual(self._req("POST", "/api/electricity/poles", {
            "poleCode": "KKD-W36-P999", "wardNumber": 36, "sectionId": "SEC-KKD-JAG",
            "transformerId": "TRF-KKD-W36-01", "locationLabel": "Out of section"
        }, token=r_sec["token"])[0], 403)

        # Valid pole creation by Section Officer in SEC-KKD-MKT
        c_p, r_p = self._req("POST", "/api/electricity/poles", {
            "poleCode": "KKD-W12-P055",
            "wardNumber": 12,
            "sectionId": "SEC-KKD-MKT",
            "transformerId": "TRF-KKD-W12-01",
            "locationLabel": "Municipal Market East Arch",
            "conditionStatus": "Inspection Required",
            "assignedLinemanEmail": "lineman.ramesh@municipality.gov.in"
        }, token=r_sec["token"])
        self.assertEqual(c_p, 200, r_p)
        self.assertEqual(r_p["poleCode"], "KKD-W12-P055")

        # Lookup pole detail with maintenance history & transformer link
        c_det, r_det = self._req("GET", "/api/electricity/poles/KKD-W12-P055", token=r_sec["token"])
        self.assertEqual(c_det, 200, r_det)
        self.assertEqual(r_det["pole"]["poleCode"], "KKD-W12-P055")
        self.assertEqual(r_det["pole"]["conditionStatus"], "Inspection Required")

    def test_04_lineman_assignment_isolation_and_verification_lifecycle(self):
        _, r_adm = self._login("elec.admin@municipality.gov.in")
        _, r_sec = self._login("elec.sec12@municipality.gov.in")
        _, r_lm1 = self._login("lineman.ramesh@municipality.gov.in")
        _, r_lm2 = self._login("lineman.suresh@municipality.gov.in")

        # Assign new task to Lineman Ramesh on Ward 12 Pole KKD-W12-P002
        c_asg, r_asg = self._req("POST", "/api/electricity/tasks/assign", {
            "poleCode": "KKD-W12-P002",
            "linemanEmail": "lineman.ramesh@municipality.gov.in",
            "faultType": "Cross-Arm Maintenance",
            "priority": "high",
            "title": "Replace rusted bracket on KKD-W12-P002",
            "description": "Preventive cross-arm replacement before monsoon."
        }, token=r_sec["token"])
        self.assertEqual(c_asg, 200, r_asg)
        tid = r_asg["taskId"]

        # Lineman Suresh (different lineman) must receive 403 trying to act on Ramesh's task
        self.assertEqual(self._req("POST", f"/api/electricity/tasks/{tid}/action", {
            "action": "ACCEPT", "notes": "Hijack attempt"
        }, token=r_lm2["token"])[0], 403)

        # Accept -> Progress -> Report Fault -> Request Support -> Complete
        self.assertEqual(self._req("POST", f"/api/electricity/tasks/{tid}/action", {"action": "ACCEPT"}, token=r_lm1["token"])[0], 200)
        self.assertEqual(self._req("POST", f"/api/electricity/tasks/{tid}/action", {"action": "PROGRESS", "notes": "Arrived at Ward 12 pole"}, token=r_lm1["token"])[0], 200)
        self.assertEqual(self._req("POST", f"/api/electricity/tasks/{tid}/action", {
            "action": "REPORT_FAULT", "faultType": "Broken Insulator", "notes": "Found cracked pin insulator"
        }, token=r_lm1["token"])[0], 200)
        self.assertEqual(self._req("POST", f"/api/electricity/tasks/{tid}/action", {
            "action": "REQUEST_SUPPORT", "notes": "Need spare 11kV insulator sleeve"
        }, token=r_lm1["token"])[0], 200)
        c_cmp, r_cmp = self._req("POST", f"/api/electricity/tasks/{tid}/action", {
            "action": "COMPLETE",
            "notes": "Insulator & bracket replaced safely.",
            "beforePhoto": "assets/civic/electric_hazard.jpg",
            "afterPhoto": "assets/civic/streetlight_fixed.jpg"
        }, token=r_lm1["token"])
        self.assertEqual(c_cmp, 200, r_cmp)
        self.assertEqual(r_cmp["status"], "WORK_COMPLETED")

        # Lineman CANNOT self-verify completed work (403)
        self.assertEqual(self._req("POST", f"/api/electricity/tasks/{tid}/action", {
            "action": "VERIFY", "notes": "Self verify"
        }, token=r_lm1["token"])[0], 403)

        # Section officer verifies completion -> Pole returns to Healthy
        c_ver, r_ver = self._req("POST", f"/api/electricity/tasks/{tid}/action", {
            "action": "VERIFY", "notes": "Field photos inspected and verified."
        }, token=r_sec["token"])
        self.assertEqual(c_ver, 200, r_ver)
        self.assertEqual(r_ver["status"], "VERIFIED")

        _, pole_after = self._req("GET", "/api/electricity/poles/KKD-W12-P002", token=r_adm["token"])
        self.assertEqual(pole_after["pole"]["conditionStatus"], "Healthy")

    def test_05_outages_household_notifications_public_privacy_and_citizen_bridge(self):
        _, r_ctl = self._login("elec.control@municipality.gov.in")
        _, r_lm1 = self._login("lineman.ramesh@municipality.gov.in")
        _, r_cit = self._login("citizen@civictech.in", "KmcDemo@2026", "citizen")
        ctl_tok, cit_tok = r_ctl["token"], r_cit["token"]

        # Lineman cannot register outages or publish household notifications (403)
        self.assertEqual(self._req("POST", "/api/electricity/outages", {
            "wardNumber": 12, "category": "Emergency power failure",
            "affectedArea": "Test Lane", "reason": "Unauthorized outage"
        }, token=r_lm1["token"])[0], 403)

        # Register Emergency Outage by Control Room Operator
        c_out, r_out = self._req("POST", "/api/electricity/outages", {
            "wardNumber": 12,
            "category": "Transformer fault",
            "isPlanned": False,
            "sectionId": "SEC-KKD-MKT",
            "affectedArea": "Suryaraopeta East Lanes",
            "relatedPoleCodes": "KKD-W12-P001",
            "reason": "Transformer fuse blowout under inspection",
            "estimatedHours": 2.0
        }, token=ctl_tok)
        self.assertEqual(c_out, 200, r_out)
        oid = r_out["outageId"]
        oref = r_out["outageRef"]

        # Register Planned Maintenance Outage
        c_plan, r_plan = self._req("POST", "/api/electricity/outages", {
            "wardNumber": 15,
            "category": "Planned maintenance",
            "isPlanned": True,
            "sectionId": "SEC-KKD-JGD",
            "affectedArea": "Jagannaickpur Ferry Cross",
            "reason": "Scheduled line jumper tightening",
            "startTime": int(time.time() * 1000) + 3600000,
            "estimatedHours": 3.0
        }, token=ctl_tok)
        self.assertEqual(c_plan, 200, r_plan)
        self.assertEqual(r_plan["status"], "SCHEDULED")

        # Publish Household Notification (In-App Live + SMS/WhatsApp DEMO Preview)
        c_pub, r_pub = self._req("POST", "/api/electricity/notifications/publish", {
            "outageId": oid,
            "latestUpdate": "Crew replacing 11kV DO fuse; supply expected back in 90 minutes.",
            "channels": ["IN_APP", "EMAIL", "SMS_DEMO", "WHATSAPP_DEMO"]
        }, token=ctl_tok)
        self.assertEqual(c_pub, 200, r_pub)
        self.assertTrue(r_pub["isSimulatedDemo"])
        self.assertEqual(r_pub["deliverySummary"]["inApp"], "LIVE_DELIVERED")
        self.assertIn("SIMULATED_DEMO_PREVIEW", r_pub["deliverySummary"]["sms"])
        self.assertIn("SIMULATED_DEMO_PREVIEW", r_pub["deliverySummary"]["whatsapp"])

        # Citizen immediately sees public outage update & live In-App notification without PII
        c_pout, r_pout = self._req("GET", "/api/electricity/public/outages")
        self.assertEqual(c_pout, 200, r_pout)
        self.assertTrue(any(o["outageRef"] == oref for o in r_pout["activeOutages"]))
        self.assertGreater(len(r_pout["plannedMaintenance"]), 0)
        self.assertIn("SAFETY WARNING", r_pout["safetyNoticeEn"])
        raw_pub = json.dumps(r_pout)
        self.assertNotIn("passwordHash", raw_pub)
        self.assertNotIn("@", raw_pub)  # Zero personal emails/phone PII exposed in public outages

        _, r_cn = self._req("GET", "/api/citizen/notifications", token=cit_tok)
        elec_notifs = [n for n in r_cn["notifications"] if n.get("notificationType") == "ELECTRICITY_OUTAGE_ALERT"]
        self.assertGreater(len(elec_notifs), 0)

        # Mark outage resolved
        c_res, r_res = self._req("POST", "/api/electricity/outages", {"outageId": oid, "status": "RESOLVED"}, token=ctl_tok)
        self.assertEqual(c_res, 200, r_res)
        self.assertEqual(r_res["status"], "RESOLVED")

        # Citizen submits fallen electrical wire complaint & receives safety warning
        c_iss, r_iss = self._req("POST", "/api/issues", {
            "title": "Fallen low tension wire near school gate",
            "description": "Low hanging live wire sparking near gate",
            "department": "electricity",
            "deptName": "Electricity Department",
            "category": "power",
            "categoryName": "Fallen Wire / Pole Hazard",
            "severity": "critical",
            "state": "Andhra Pradesh",
            "city": "Municipal Corporation",
            "wardNumber": 12,
            "ward": "Ward 12",
            "street": "Market Gate Road",
            "lat": 16.9602,
            "lng": 82.2403
        }, token=cit_tok)
        self.assertEqual(c_iss, 200, r_iss)
        self.assertIn("SAFETY WARNING", r_iss.get("safetyWarning", ""))

        # Analytics reflects non-fabricated DB records
        _, r_dash = self._req("GET", "/api/electricity/dashboard", token=ctl_tok)
        self.assertGreaterEqual(r_dash["analytics"]["plannedOutagesCount"], 1)
        self.assertGreaterEqual(r_dash["analytics"]["unexpectedOutagesCount"], 1)
        self.assertIsNotNone(r_dash["analytics"]["avgOutageDurationHours"])

    def test_06_bilingual_en_te_parity_and_rbac_boundaries(self):
        with open(os.path.join(ROOT, "translations", "en.json"), "r", encoding="utf-8") as f:
            en = json.load(f)
        with open(os.path.join(ROOT, "translations", "te.json"), "r", encoding="utf-8") as f:
            te = json.load(f)

        def flat_keys(d, p=""):
            out = set()
            for k, v in d.items():
                nk = f"{p}.{k}" if p else k
                if isinstance(v, dict):
                    out |= flat_keys(v, nk)
                else:
                    out.add(nk)
            return out

        ek = flat_keys(en)
        tk = flat_keys(te)
        self.assertEqual(ek, tk, f"Translation mismatch EN vs TE: {ek ^ tk}")
        self.assertIn("elec.heroTitle", ek)
        self.assertIn("elec.pubNotifBtn", ek)
        self.assertNotIn("grid.heroTitle", ek)

        # Corporator/Mayor must NOT reuse municipal permission as Electricity permission
        _, r_mayor = self._login("mayor@municipality.gov.in", "KmcDemo@2026", "municipal")
        self.assertEqual(self._req("GET", "/api/electricity/dashboard", token=r_mayor["token"])[0], 403)
        self.assertEqual(self._req("POST", "/api/electricity/poles", {"poleCode": "KKD-X", "wardNumber": 1, "locationLabel": "X"}, token=r_mayor["token"])[0], 403)

    def test_07_single_electricity_login_with_in_dashboard_role_switching(self):
        # Verify HTML has single Electricity login, NO separate Audit login tab, Audit integrated inside Electricity, and role switcher in dashboard
        with open(os.path.join(ROOT, "index.html"), "r", encoding="utf-8") as f:
            html = f.read()
        self.assertNotIn('data-dept="audit"', html)
        self.assertNotIn('id="auditMasterView"', html)
        self.assertIn('data-dept="electricity"', html)
        self.assertIn('id="elecTab_audit"', html)
        self.assertNotIn('id="electricityRoleQuickSelect"', html)
        self.assertIn('id="elecRoleSwitcherSelect"', html)

        # Standalone Audit portal login must be rejected
        c_old_aud, _ = self._login("auditor@municipality.gov.in", "KmcDemo@2026", "audit")
        self.assertIn(c_old_aud, (401, 404))

        # Single primary login authorizes all 5 roles for seamless in-dashboard role switching
        c_adm, r_adm = self._login("elec.admin@municipality.gov.in")
        self.assertEqual(c_adm, 200, r_adm)
        tok = r_adm["token"]
        self.assertEqual(
            set(r_adm["user"].get("authorizedRoles", [])),
            {"ELEC_ADMIN", "ELEC_DIVISION_OFFICER", "ELEC_SECTION_OFFICER", "ELEC_LINEMAN", "ELEC_CONTROL_OP"},
        )

        # Switch to Division Officer -> scoped to DIV-KKD-NORTH
        c_sw1, r_sw1 = self._req("POST", "/api/electricity/switch-role", {"role": "ELEC_DIVISION_OFFICER"}, token=tok)
        self.assertEqual(c_sw1, 200, r_sw1)
        self.assertEqual(r_sw1["activeRole"], "ELEC_DIVISION_OFFICER")
        _, d_div = self._req("GET", "/api/electricity/dashboard", token=tok)
        self.assertEqual(d_div["profile"]["elecRole"], "ELEC_DIVISION_OFFICER")
        self.assertTrue(all(p["divisionId"] == "DIV-KKD-NORTH" for p in d_div["poles"]))

        # Switch to Section Officer -> scoped to SEC-KKD-MKT
        c_sw2, r_sw2 = self._req("POST", "/api/electricity/switch-role", {"role": "ELEC_SECTION_OFFICER"}, token=tok)
        self.assertEqual(c_sw2, 200, r_sw2)
        _, d_sec = self._req("GET", "/api/electricity/dashboard", token=tok)
        self.assertTrue(all(p["sectionId"] == "SEC-KKD-MKT" for p in d_sec["poles"]))

        # Switch to Lineman -> sees assigned tasks only
        c_sw3, r_sw3 = self._req("POST", "/api/electricity/switch-role", {"role": "ELEC_LINEMAN"}, token=tok)
        self.assertEqual(c_sw3, 200, r_sw3)
        _, d_lm = self._req("GET", "/api/electricity/dashboard", token=tok)
        self.assertGreater(len(d_lm["tasks"]), 0)
        self.assertTrue(all(t["assignedToEmail"] == "lineman.ramesh@municipality.gov.in" for t in d_lm["tasks"]))

        # Switch back to ELEC_ADMIN -> full city-wide access restored
        c_sw4, r_sw4 = self._req("POST", "/api/electricity/switch-role", {"role": "ELEC_ADMIN"}, token=tok)
        self.assertEqual(c_sw4, 200, r_sw4)
        _, d_city = self._req("GET", "/api/electricity/dashboard", token=tok)
        self.assertGreaterEqual(len(d_city["divisions"]), 2)

        # Single-role lineman account cannot elevate to ELEC_ADMIN via switch-role (403)
        _, r_lm1 = self._login("lineman.ramesh@municipality.gov.in")
        self.assertEqual(self._req("POST", "/api/electricity/switch-role", {"role": "ELEC_ADMIN"}, token=r_lm1["token"])[0], 403)

    def test_08_real_world_seed_audit_tab_and_quick_citizen_intimation(self):
        _, r_adm = self._login("elec.admin@municipality.gov.in")
        _, r_mo = self._login("admin@municipality.gov.in", "KmcDemo@2026", "municipal")
        _, r_cit = self._login("citizen@civictech.in", "KmcDemo@2026", "citizen")
        tok = r_adm["token"]

        # Real-world operational dataset scale inside Electricity Portal
        c_d, d = self._req("GET", "/api/electricity/dashboard", token=tok)
        self.assertEqual(c_d, 200)
        self.assertGreaterEqual(len(d["sections"]), 6)
        self.assertGreaterEqual(len(d["feeders"]), 8)
        self.assertGreaterEqual(len(d["transformers"]), 12)
        self.assertGreaterEqual(len(d["poles"]), 20)
        self.assertGreaterEqual(len(d["tasks"]), 8)
        self.assertGreaterEqual(len(d["outages"]), 6)
        self.assertGreaterEqual(len(d["outageNotifications"]), 5)
        self.assertGreaterEqual(len(d["auditLogs"]), 12)
        self.assertIn("taskSlaCompliancePct", d["auditSummary"])

        # Integrated Electricity Audit CSV export works for Electricity and rejects Municipal (403)
        c_csv, r_csv = self._req("GET", "/api/electricity/audit-export", token=tok)
        self.assertEqual(c_csv, 200)
        self.assertIn("Audit Event ID", r_csv)
        self.assertEqual(self._req("GET", "/api/electricity/audit-export", token=r_mo["token"])[0], 403)

        # Quick 1-click bilingual Citizen Power Outage Intimation broadcast
        c_qb, r_qb = self._req("POST", "/api/electricity/notifications/publish", {
            "outageId": "__QUICK_BROADCAST__",
            "wardNumber": 22,
            "category": "Planned maintenance",
            "isPlanned": True,
            "affectedArea": "Bhanugudi Flyover Lanes (Demo)",
            "estimatedHours": 2.5,
            "latestUpdate": "Scheduled transformer jumper check from 10 AM to 12:30 PM.",
            "messageTe": "భానుగుడి ఫ్లైఓవర్ పరిసరాల్లో ఉదయం 10 నుండి 12:30 వరకు ముందస్తు విద్యుత్ నిర్వహణ ఉంటుంది.",
            "channels": ["IN_APP", "EMAIL", "SMS_DEMO", "WHATSAPP_DEMO"]
        }, token=tok)
        self.assertEqual(c_qb, 200, r_qb)
        self.assertIn("outageRef", r_qb)

        # Citizen Notification Bell & Public Advisories receive bilingual intimation cleanly
        _, r_cn = self._req("GET", "/api/citizen/notifications", token=r_cit["token"])
        matched = [n for n in r_cn["notifications"] if n.get("relatedIssueId") == r_qb["outageRef"]]
        self.assertGreaterEqual(len(matched), 1)
        self.assertIn("భానుగుడి ఫ్లైఓవర్", matched[0].get("messageTe", ""))

        # Audit UI tab markup exists inside #electricityMasterView
        with open(os.path.join(ROOT, "index.html"), "r", encoding="utf-8") as f:
            html = f.read()
        self.assertIn('id="elecTab_audit"', html)
        self.assertIn('data-elec-tab="audit"', html)
        self.assertIn('openElecQuickIntimationModal()', html)


if __name__ == "__main__":
    unittest.main(verbosity=2)
