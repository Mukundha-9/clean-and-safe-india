"""
Verification Suite for Complete Government-Portal Transformation:
  - Phase 2: Separated Municipal, Audit (Read-Only), and Independent Electricity Department Logins & RBAC Isolation
  - Phase 3: AP PGRS Light Government UI Structure (Audit Portal, Electricity Portal, Municipal Cleanup, PGRS Guide)
  - Phase 5: Citizen Complaint Reopen Workflow & Audit Trail Logging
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


class TestGovPortalTransformation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_dir = tempfile.mkdtemp(prefix="scc_gov_xform_")
        cls.test_db = os.path.join(cls.tmp_dir, "test_gov_xform.db")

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
                raw = r.read()
                ctype = r.headers.get("Content-Type", "")
                if "application/json" in ctype:
                    return r.status, json.loads(raw.decode("utf-8"))
                return r.status, raw.decode("utf-8", errors="replace")
        except urllib.error.HTTPError as e:
            raw = e.read().decode("utf-8", errors="replace")
            try:
                return e.code, json.loads(raw)
            except Exception:
                return e.code, {"raw": raw}

    def _login(self, email, password, department):
        return self._req("POST", "/api/auth/login", {"email": email, "password": password, "department": department})

    def test_01_ui_structure_separated_portals_and_pgrs_styling(self):
        with open(os.path.join(ROOT, "index.html"), "r", encoding="utf-8") as f:
            html = f.read()
        for dept in ("citizen", "municipal", "electricity", "food"):
            self.assertIn(f'data-dept="{dept}"', html)
        self.assertNotIn('data-dept="grid"', html)
        self.assertNotIn('data-dept="audit"', html)
        self.assertNotIn('id="auditMasterView"', html)
        self.assertIn('id="electricityMasterView"', html)
        self.assertIn('id="elecTab_audit"', html)
        self.assertNotIn('id="gridMasterView"', html)
        self.assertIn('id="citizenReopenModal"', html)
        self.assertIn('class="gov-pgrs-guide-strip"', html)
        self.assertNotIn('id="munTab_electricity"', html)

        with open(os.path.join(ROOT, "css", "theme.css"), "r", encoding="utf-8") as f:
            css = f.read()
        self.assertIn(".auth-dept-tabs-4", css)
        self.assertIn(".gov-pgrs-guide-strip", css)
        self.assertIn('[data-theme="light"] .dashboard-topbar', css)

        with open(os.path.join(ROOT, "js", "bundle.js"), "r", encoding="utf-8") as f:
            js = f.read()
        self.assertNotIn("refreshDedicatedAuditDashboard", js)
        self.assertIn("refreshElectricityDashboard", js)
        self.assertIn("handleSubmitCitizenReopen", js)
        self.assertIsNone(re.search(r'onclick="[^"]*\$\{(?:issue|task|notif)\.', js))

        with open(os.path.join(ROOT, "js", "electricity.js"), "r", encoding="utf-8") as f:
            ejs = f.read()
        self.assertIn("refreshElectricityDashboard", ejs)
        self.assertIn("loadCitizenPublicOutageStrip", ejs)
        self.assertIn("exportElectricityAuditCsv", ejs)
        self.assertIsNone(re.search(r'onclick="[^"]*\$\{', ejs))

    def test_02_separate_electricity_portal_and_integrated_audit_rbac(self):
        # Deprecated standalone audit & grid logins must not authenticate
        c_old_aud, _ = self._login("auditor@municipality.gov.in", "KmcDemo@2026", "audit")
        self.assertIn(c_old_aud, (401, 404))
        c_el_as_aud, _ = self._login("elec.admin@municipality.gov.in", "KmcDemo@2026", "audit")
        self.assertIn(c_el_as_aud, (401, 404))
        c_mo_as_el, _ = self._login("admin@municipality.gov.in", "KmcDemo@2026", "electricity")
        self.assertEqual(c_mo_as_el, 401)
        c_old_grid, _ = self._login("grid@municipality.gov.in", "KmcDemo@2026", "grid")
        self.assertIn(c_old_grid, (401, 404))

        # Valid logins (Electricity, Municipal Officer, Citizen)
        c_el, r_el = self._login("elec.admin@municipality.gov.in", "KmcDemo@2026", "electricity")
        self.assertEqual(c_el, 200, r_el)
        el_tok = r_el["token"]

        c_mo, r_mo = self._login("admin@municipality.gov.in", "KmcDemo@2026", "municipal")
        self.assertEqual(c_mo, 200, r_mo)
        mo_tok = r_mo["token"]

        c_cit, r_cit = self._login("citizen@civictech.in", "KmcDemo@2026", "citizen")
        self.assertEqual(c_cit, 200, r_cit)
        cit_tok = r_cit["token"]

        # Strict RBAC isolation on /api/electricity/dashboard and /api/electricity/audit-export
        self.assertEqual(self._req("GET", "/api/electricity/dashboard")[0], 401)
        self.assertEqual(self._req("GET", "/api/electricity/audit-export")[0], 401)
        self.assertEqual(self._req("GET", "/api/electricity/dashboard", token=mo_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/electricity/dashboard", token=cit_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/electricity/audit-export", token=mo_tok)[0], 403)

        # Electricity portal + integrated Electricity Audit + CSV export work for Electricity login
        c_ed, r_ed = self._req("GET", "/api/electricity/dashboard", token=el_tok)
        self.assertEqual(c_ed, 200, r_ed)
        self.assertTrue(r_ed.get("isDemoInfrastructure"))
        self.assertGreater(len(r_ed["poles"]), 0)
        self.assertGreater(len(r_ed["auditLogs"]), 0)
        self.assertIn("taskSlaCompliancePct", r_ed["auditSummary"])

        c_csv, r_csv = self._req("GET", "/api/electricity/audit-export", token=el_tok)
        self.assertEqual(c_csv, 200)
        self.assertIn("Audit Event ID", r_csv)

        # Municipal operational audit remains working for Municipal Officer only
        c_al, r_al = self._req("GET", "/api/audit-logs", token=mo_tok)
        self.assertEqual(c_al, 200, r_al)
        self.assertGreater(r_al["total"], 0)

        c_ei, r_ei = self._req("GET", "/api/issues", token=el_tok)
        self.assertEqual(c_ei, 200)
        self.assertTrue(all(i["department"] == "electricity" for i in r_ei["issues"]))
        self.assertEqual(self._req("GET", "/api/audit-logs", token=el_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/workers", token=el_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/mayor/dashboard", token=el_tok)[0], 403)

    def test_03_citizen_reopen_complaint_workflow(self):
        _, r_cit = self._login("citizen@civictech.in", "KmcDemo@2026", "citizen")
        cit_tok = r_cit["token"]
        _, r_mo = self._login("admin@municipality.gov.in", "KmcDemo@2026", "municipal")
        mo_tok = r_mo["token"]
        _, r_el = self._login("elec.admin@municipality.gov.in", "KmcDemo@2026", "electricity")
        el_tok = r_el["token"]

        # Create & resolve a citizen issue
        c_sub, r_sub = self._req("POST", "/api/issues", {
            "title": "Street drainage overflow test reopen",
            "description": "Drain overflowing again after quick clean.",
            "department": "water_supply",
            "deptName": "Water Supply & Drainage",
            "category": "water",
            "categoryName": "Water / Drainage",
            "severity": "medium",
            "state": "Andhra Pradesh",
            "city": "Municipal Corporation",
            "wardNumber": 12,
            "ward": "Ward 12 (Market Zone)",
            "street": "Main Road",
            "lat": 16.9601,
            "lng": 82.2401
        }, token=cit_tok)
        self.assertEqual(c_sub, 200, r_sub)
        issue_id = r_sub["issue"]["id"]

        # Cannot reopen while still pending
        self.assertEqual(self._req("POST", f"/api/citizen/issues/{issue_id}/reopen", {"reason": "Still dirty"}, token=cit_tok)[0], 400)

        # Officer resolves
        c_res, _ = self._req("POST", f"/api/issues/{issue_id}/resolve", {"notes": "Cleared."}, token=mo_tok)
        self.assertEqual(c_res, 200)

        # Non-citizen cannot reopen
        self.assertEqual(self._req("POST", f"/api/citizen/issues/{issue_id}/reopen", {"reason": "Reopen attempt"}, token=el_tok)[0], 403)
        self.assertEqual(self._req("POST", f"/api/citizen/issues/{issue_id}/reopen", {"reason": "no"}, token=cit_tok)[0], 400)

        # Citizen reopens resolved complaint
        c_ro, r_ro = self._req("POST", f"/api/citizen/issues/{issue_id}/reopen", {
            "reason": "Water stagnation returned near gate."
        }, token=cit_tok)
        self.assertEqual(c_ro, 200, r_ro)
        self.assertEqual(r_ro["issue"]["status"], "in_progress")

        # Audit log captured CITIZEN_REOPENED cleanly in Municipal Mayor city-wide audit logs
        _, r_my = self._login("mayor@municipality.gov.in", "KmcDemo@2026", "municipal")
        _, r_al = self._req("GET", "/api/audit-logs", token=r_my["token"])
        reopen_events = [a for a in r_al.get("auditLogs", []) if a.get("issueId") == issue_id and a.get("actionType") == "CITIZEN_REOPENED"]
        self.assertEqual(len(reopen_events), 1, r_al)


if __name__ == "__main__":
    unittest.main(verbosity=2)
