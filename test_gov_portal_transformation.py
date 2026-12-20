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
        for dept in ("citizen", "municipal", "audit", "electricity", "food"):
            self.assertIn(f'data-dept="{dept}"', html)
        self.assertNotIn('data-dept="grid"', html)
        self.assertIn('id="auditMasterView"', html)
        self.assertIn('id="electricityMasterView"', html)
        self.assertNotIn('id="gridMasterView"', html)
        self.assertIn('id="citizenReopenModal"', html)
        self.assertIn('class="gov-pgrs-guide-strip"', html)
        self.assertNotIn('id="munTab_electricity"', html)

        with open(os.path.join(ROOT, "css", "theme.css"), "r", encoding="utf-8") as f:
            css = f.read()
        self.assertIn(".auth-dept-tabs-5", css)
        self.assertIn(".gov-pgrs-guide-strip", css)
        self.assertIn('[data-theme="light"] .dashboard-topbar', css)

        with open(os.path.join(ROOT, "js", "bundle.js"), "r", encoding="utf-8") as f:
            js = f.read()
        self.assertIn("refreshDedicatedAuditDashboard", js)
        self.assertIn("refreshElectricityDashboard", js)
        self.assertIn("handleSubmitCitizenReopen", js)
        self.assertIsNone(re.search(r'onclick="[^"]*\$\{(?:issue|task|notif)\.', js))

        with open(os.path.join(ROOT, "js", "electricity.js"), "r", encoding="utf-8") as f:
            ejs = f.read()
        self.assertIn("refreshElectricityDashboard", ejs)
        self.assertIn("loadCitizenPublicOutageStrip", ejs)
        self.assertIsNone(re.search(r'onclick="[^"]*\$\{', ejs))

    def test_02_separate_audit_and_electricity_logins_and_strict_rbac(self):
        # Cross-department rejections
        c_aud_as_mun, _ = self._login("auditor@kakinadamc.gov.in", "KmcDemo@2026", "municipal")
        self.assertEqual(c_aud_as_mun, 401)
        c_el_as_aud, _ = self._login("elec.admin@kakinadamc.gov.in", "KmcDemo@2026", "audit")
        self.assertEqual(c_el_as_aud, 401)
        c_mo_as_aud, _ = self._login("admin@municipality.gov.in", "KmcDemo@2026", "audit")
        self.assertEqual(c_mo_as_aud, 401)
        c_mo_as_el, _ = self._login("admin@municipality.gov.in", "KmcDemo@2026", "electricity")
        self.assertEqual(c_mo_as_el, 401)
        # Legacy grid login must no longer exist
        c_old_grid, _ = self._login("grid@kakinadamc.gov.in", "KmcDemo@2026", "grid")
        self.assertIn(c_old_grid, (401, 404))

        # Valid logins
        c_aud, r_aud = self._login("auditor@kakinadamc.gov.in", "KmcDemo@2026", "audit")
        self.assertEqual(c_aud, 200, r_aud)
        aud_tok = r_aud["token"]

        c_el, r_el = self._login("elec.admin@kakinadamc.gov.in", "KmcDemo@2026", "electricity")
        self.assertEqual(c_el, 200, r_el)
        el_tok = r_el["token"]

        c_mo, r_mo = self._login("admin@municipality.gov.in", "KmcDemo@2026", "municipal")
        self.assertEqual(c_mo, 200, r_mo)
        mo_tok = r_mo["token"]

        c_cit, r_cit = self._login("citizen@civictech.in", "KmcDemo@2026", "citizen")
        self.assertEqual(c_cit, 200, r_cit)
        cit_tok = r_cit["token"]

        # Unauth & cross-role checks on /api/audit/dashboard and /api/electricity/dashboard
        self.assertEqual(self._req("GET", "/api/audit/dashboard")[0], 401)
        self.assertEqual(self._req("GET", "/api/electricity/dashboard")[0], 401)
        self.assertEqual(self._req("GET", "/api/audit/dashboard", token=mo_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/audit/dashboard", token=el_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/audit/dashboard", token=cit_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/electricity/dashboard", token=aud_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/electricity/dashboard", token=mo_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/electricity/dashboard", token=cit_tok)[0], 403)

        # Audit dashboard + CSV export work for Auditor
        c_ad, r_ad = self._req("GET", "/api/audit/dashboard", token=aud_tok)
        self.assertEqual(c_ad, 200, r_ad)
        self.assertTrue(r_ad.get("readOnly"))
        self.assertIn("slaCompliancePct", r_ad["kpis"])
        self.assertGreater(r_ad["kpis"]["totalComplaints"], 0)
        self.assertGreater(len(r_ad["departmentSummary"]), 0)

        c_al, r_al = self._req("GET", "/api/audit-logs", token=aud_tok)
        self.assertEqual(c_al, 200, r_al)
        self.assertGreater(r_al["total"], 0)

        c_csv, r_csv = self._req("GET", "/api/audit/export?format=csv", token=aud_tok)
        self.assertEqual(c_csv, 200)
        self.assertIn("Audit Event ID", r_csv)

        # Auditor is strictly READ-ONLY (403 on mutations and other modules)
        mutation_attempts = [
            ("POST", "/api/issues/assign", {"issueId": "ISS-2026-00123", "workerId": "WRK-SAN-04"}),
            ("POST", "/api/issues/resolve", {"issueId": "ISS-2026-00123", "notes": "Blocked"}),
            ("POST", "/api/issues/reject-resolution", {"issueId": "ISS-2026-00123", "reason": "Blocked"}),
            ("POST", "/api/issues/transition", {"issueId": "ISS-2026-00123", "status": "En Route to Site"}),
            ("POST", "/api/reports/daily/generate", {}),
            ("POST", "/api/escalations/run-check", {}),
            ("POST", "/api/food-violations", {"vendorName": "Test"}),
            ("POST", "/api/preventive-actions/approve", {"actionId": "ACT-1"}),
        ]
        for m, ep, payload in mutation_attempts:
            code, _ = self._req(m, ep, payload, token=aud_tok)
            self.assertEqual(code, 403, f"Audit token should be read-only (403) on {ep}, got {code}")

        self.assertEqual(self._req("GET", "/api/mayor/dashboard", token=aud_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/corporator/dashboard", token=aud_tok)[0], 403)
        self.assertEqual(self._req("GET", "/api/citizen/notifications", token=aud_tok)[0], 403)

        # Electricity dashboard strictly scoped to electrical department & labeled demo infrastructure
        c_ed, r_ed = self._req("GET", "/api/electricity/dashboard", token=el_tok)
        self.assertEqual(c_ed, 200, r_ed)
        self.assertTrue(r_ed.get("isDemoInfrastructure"))
        self.assertGreater(len(r_ed["poles"]), 0)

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
        _, r_aud = self._login("auditor@kakinadamc.gov.in", "KmcDemo@2026", "audit")
        aud_tok = r_aud["token"]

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
            "city": "Kakinada",
            "wardNumber": 12,
            "ward": "Ward 12",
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

        # Non-citizen or auditor cannot reopen
        self.assertEqual(self._req("POST", f"/api/citizen/issues/{issue_id}/reopen", {"reason": "Reopen attempt"}, token=aud_tok)[0], 403)
        self.assertEqual(self._req("POST", f"/api/citizen/issues/{issue_id}/reopen", {"reason": "no"}, token=cit_tok)[0], 400)

        # Citizen reopens resolved complaint
        c_ro, r_ro = self._req("POST", f"/api/citizen/issues/{issue_id}/reopen", {
            "reason": "Water stagnation returned near gate."
        }, token=cit_tok)
        self.assertEqual(c_ro, 200, r_ro)
        self.assertEqual(r_ro["issue"]["status"], "in_progress")

        # Audit log captured CITIZEN_REOPENED cleanly
        _, r_ad = self._req("GET", "/api/audit/dashboard", token=aud_tok)
        reopen_events = [a for a in r_ad["auditLogs"] if a["issueId"] == issue_id and a["actionType"] == "CITIZEN_REOPENED"]
        self.assertEqual(len(reopen_events), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
