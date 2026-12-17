"""
Automated End-to-End Verification Suite for the Corporator & Mayor Management Module.
Covers:
1. Single Municipal Login & Authorized Role Switching (CORPORATOR / MAYOR / MUNICIPAL_OFFICER)
2. Server-side RBAC (Corporator strict Ward 1-66 isolation, 403 on cross-ward / Mayor / dept mutation)
3. Backend 48-Hour SLA Escalation Engine, Notification Delivery, Non-Destructive Routing & Dedup
4. IST Scheduled Daily Reports (08:00 AM IST cutoff), Exact Math, Zero Duplicates, SMTP Ledger & Valid PDF
"""

import json
import os
import sqlite3
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from datetime import datetime, timedelta
from http.server import ThreadingHTTPServer

import kakinada_gis
import representative_module
import server


class TestCorporatorAndMayorModule(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_db = tempfile.NamedTemporaryFile(delete=False, suffix='.db')
        cls.tmp_db.close()
        cls.orig_db = server.DB_FILE
        server.DB_FILE = cls.tmp_db.name
        server.init_database()

        # Seed deterministic Kakinada complaints across Ward 27 & Ward 12 for testing
        conn = server.get_db_connection()
        cur = conn.cursor()
        now_ms = int(time.time() * 1000)
        today_dt = datetime.now(representative_module.IST).date()
        today_mid_ms, _, _, _ = representative_module.ist_day_bounds_ms(today_dt.isoformat())
        yest_dt = (today_dt - timedelta(days=1))
        yest_mid_ms, _, _, _ = representative_module.ist_day_bounds_ms(yest_dt.isoformat())
        yest_noon_ms = yest_mid_ms + (12 * 3600 * 1000)
        overdue_ts = now_ms - (52 * 3600 * 1000)  # 52h ago -> breached 48h SLA
        active_ts = max(today_mid_ms + 1, (today_mid_ms + now_ms) // 2)  # Strictly today IST & <24h old

        seed_kmc = [
            (
                'ISS-KMC-W27-OVERDUE', 'Andhra Pradesh', 'Kakinada', 'Ward 27', 'Bhanugudi Junction',
                'sanitation', 'Sanitation & Waste Management', '🏢',
                'Ward 27 Unresolved Overflowing Dump', 'Overflowing waste pile for 52 hours.',
                'Kakinada • Ward 27, Bhanugudi Junction', 'garbage_overflow', 'Garbage Overflow', '🗑️',
                'high', 'STANDARD COMPLAINT', 'in_progress', overdue_ts, overdue_ts + (48 * 3600 * 1000), 0.0, None,
                0, 'assets/civic/garbage_overflow.jpg', None, 'Kakinada Citizen A', 'user-101',
                'K. Mukundha (Zonal Administrator)', overdue_ts + 3600000, 'Squad 4 (Lead: Ramesh)', overdue_ts + 7200000,
                'Assigned', 'Tipper', 5, '[]', '[]', 0, 0, 16.9600, 82.2400,
                27, kakinada_gis.KAKINADA_CORPORATORS[27], kakinada_gis.KAKINADA_MAYOR, 'CONFIRMED'
            ),
            (
                'ISS-KMC-W27-ACTIVE', 'Andhra Pradesh', 'Kakinada', 'Ward 27', 'Jagannaickpur Road',
                'roads', 'Infrastructure / Roads', '🛣️',
                'Ward 27 Active Pothole Repair', 'Asphalt depression reported 6h ago.',
                'Kakinada • Ward 27, Jagannaickpur Road', 'pothole', 'Pothole / Road Damage', '🕳️',
                'medium', 'STANDARD COMPLAINT', 'pending', active_ts, active_ts + (48 * 3600 * 1000), 42.0, None,
                0, 'assets/civic/pothole_damage.jpg', None, 'Kakinada Citizen B', 'user-101',
                None, None, None, None,
                'Pending Allocation', 'Patch Van', 2, '[]', '[]', 0, 0, 16.9610, 82.2410,
                27, kakinada_gis.KAKINADA_CORPORATORS[27], kakinada_gis.KAKINADA_MAYOR, 'CONFIRMED'
            ),
            (
                'ISS-KMC-W27-RESOLVED', 'Andhra Pradesh', 'Kakinada', 'Ward 27', 'Cinema Road',
                'electricity', 'Smart Electricity Department', '⚡',
                'Ward 27 Resolved Streetlight', 'Repaired within SLA before threshold.',
                'Kakinada • Ward 27, Cinema Road', 'electricity', 'Streetlight Fault', '💡',
                'medium', 'RESOLVED IN 10 HOURS', 'resolved', yest_noon_ms, yest_noon_ms + (48 * 3600 * 1000), 0.0, yest_noon_ms + (10 * 3600 * 1000),
                0, 'assets/civic/electric_hazard.jpg', 'assets/civic/streetlight_fixed.jpg', 'Kakinada Citizen C', 'user-101',
                'K. Mukundha (Zonal Administrator)', yest_noon_ms + 3600000, 'Lineman Squad B', yest_noon_ms + 5400000,
                'Completed & Verified On-Site', 'Bucket Van', 3, '[]', '[]', 1, 0, 16.9620, 82.2420,
                27, kakinada_gis.KAKINADA_CORPORATORS[27], kakinada_gis.KAKINADA_MAYOR, 'CONFIRMED'
            ),
            (
                'ISS-KMC-W12-OVERDUE', 'Andhra Pradesh', 'Kakinada', 'Ward 12', 'Port Approach Road',
                'water_supply', 'Water Supply', '💧',
                'Ward 12 Pipe Leakage Overdue', 'Water leakage exceeding 48h SLA.',
                'Kakinada • Ward 12, Port Approach Road', 'water_leakage', 'Pipeline Leak', '🚰',
                'high', 'STANDARD COMPLAINT', 'pending', overdue_ts, overdue_ts + (48 * 3600 * 1000), 0.0, None,
                0, 'assets/civic/water_leak.jpg', None, 'Kakinada Citizen D', 'user-101',
                None, None, None, None,
                'Pending Allocation', 'Utility Van', 4, '[]', '[]', 0, 0, 16.9550, 82.2350,
                12, kakinada_gis.KAKINADA_CORPORATORS[12], kakinada_gis.KAKINADA_MAYOR, 'CONFIRMED'
            ),
        ]
        cur.executemany('''
            INSERT INTO issues (
                id, state, city, ward, street, department, deptName, deptIcon, title,
                description, location, category, categoryName, categoryIcon, severity,
                severityLabel, status, timestamp, slaDeadline, slaHoursLeft, resolvedTimestamp,
                isSlaBreached, imageBefore, imageAfter, reportedBy, reportedById, verifiedByOfficer,
                verifiedTimestamp, assignedWorker, assignedTimestamp, workerStatus,
                recommendedResource, upvotes, upvotedBy, comments, rewardIssued, fineLevied, lat, lng,
                wardNumber, corporatorName, mayorName, wardIdentificationStatus
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', seed_kmc)

        # Provision unique strong passwords for test accounts (never hardcoded 'password123')
        import secrets as _sec
        cls.test_passwords = {}
        test_acct_emails = [
            'ward27.corporator@kakinadamc.gov.in',
            'ward12.corporator@kakinadamc.gov.in',
            'mayor@kakinadamc.gov.in',
            'mayor.ward27@kakinadamc.gov.in',
            'commissioner.kmc@kakinadamc.gov.in',
            'admin@municipality.gov.in',
            'citizen@civictech.in',
        ]
        for em in test_acct_emails:
            pw = f"KmcSec#{_sec.token_hex(6)}9"
            cls.test_passwords[em] = pw
            cur.execute(
                "UPDATE users SET password = ?, mustResetPassword = 0 WHERE LOWER(TRIM(email)) = ?",
                (server.hash_password(pw), em),
            )
        conn.commit()
        conn.close()

        cls.httpd = ThreadingHTTPServer(('127.0.0.1', 0), server.CivicAppRequestHandler)
        cls.port = cls.httpd.server_address[1]
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.yest_str = yest_dt.isoformat()

    @classmethod
    def tearDownClass(cls):
        cls.httpd.shutdown()
        cls.httpd.server_close()
        server.DB_FILE = cls.orig_db
        try:
            os.unlink(cls.tmp_db.name)
        except Exception:
            pass

    def _req(self, method, path, body=None, token=None, raw_bytes=False):
        url = f"http://127.0.0.1:{self.port}{path}"
        headers = {'Content-Type': 'application/json'}
        if token:
            headers['Authorization'] = f"Bearer {token}"
        data = json.dumps(body).encode('utf-8') if body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as r:
                raw = r.read()
                if raw_bytes:
                    return r.status, dict(r.headers), raw
                return r.status, json.loads(raw.decode('utf-8'))
        except urllib.error.HTTPError as e:
            raw = e.read()
            if raw_bytes:
                return e.code, dict(e.headers), raw
            return e.code, json.loads(raw.decode('utf-8'))

    def _login(self, email, password=None, department='municipal'):
        pw = password if password is not None else self.test_passwords[email]
        code, res = self._req('POST', '/api/auth/login', {'email': email, 'password': pw, 'department': department})
        self.assertEqual(code, 200, res)
        self.assertTrue(res['success'])
        return res

    def test_01_single_login_and_strict_role_switching_rbac(self):
        # 1. Single-role Corporator (Ward 27)
        corp = self._login('ward27.corporator@kakinadamc.gov.in')
        self.assertEqual(corp['activeRole'], 'CORPORATOR')
        self.assertEqual(corp['assignedWardNumber'], 27)
        self.assertEqual([r['role'] for r in corp['authorizedRoles']], ['CORPORATOR'])
        tok_w27 = corp['token']

        # Unauthorized role switches must fail 403
        code, _ = self._req('POST', '/api/auth/switch-role', {'role': 'MAYOR'}, token=tok_w27)
        self.assertEqual(code, 403)
        code, _ = self._req('POST', '/api/auth/switch-role', {'role': 'MUNICIPAL_OFFICER'}, token=tok_w27)
        self.assertEqual(code, 403)

        # Ward 27 sees only Ward 27 complaints
        code, dash = self._req('GET', '/api/corporator/dashboard', token=tok_w27)
        self.assertEqual(code, 200)
        self.assertEqual(dash['wardNumber'], 27)
        self.assertEqual(dash['corporatorName'], kakinada_gis.KAKINADA_CORPORATORS[27])
        ids_seen = {c['id'] for c in dash['complaints']}
        self.assertIn('ISS-KMC-W27-OVERDUE', ids_seen)
        self.assertNotIn('ISS-KMC-W12-OVERDUE', ids_seen)

        # Probing Ward 12 or Mayor dashboard fails 403
        code, _ = self._req('GET', '/api/corporator/dashboard?ward=12', token=tok_w27)
        self.assertEqual(code, 403)
        code, _ = self._req('GET', '/api/corporator/complaints/ISS-KMC-W12-OVERDUE', token=tok_w27)
        self.assertEqual(code, 403)
        code, _ = self._req('GET', '/api/mayor/dashboard', token=tok_w27)
        self.assertEqual(code, 403)

        # Corporator cannot mutate department assignment or resolve
        code, _ = self._req('POST', '/api/issues/assign', {'issueId': 'ISS-KMC-W27-ACTIVE', 'workerId': 'WRK-SAN-04'}, token=tok_w27)
        self.assertEqual(code, 403)
        code, _ = self._req('POST', '/api/issues/ISS-KMC-W27-ACTIVE/resolve', {'notes': 'Override'}, token=tok_w27)
        self.assertEqual(code, 403)

        # 2. Single-role Mayor (All 66 wards)
        mayor = self._login('mayor@kakinadamc.gov.in')
        self.assertEqual(mayor['activeRole'], 'MAYOR')
        tok_mayor = mayor['token']
        code, mdash = self._req('GET', '/api/mayor/dashboard', token=tok_mayor)
        self.assertEqual(code, 200)
        self.assertEqual(len(mdash['wardComparison']), 66)
        m_ids = {c['id'] for c in mdash['complaints']}
        self.assertIn('ISS-KMC-W27-OVERDUE', m_ids)
        self.assertIn('ISS-KMC-W12-OVERDUE', m_ids)

        # Single-role Mayor cannot self-elevate to CORPORATOR
        code, _ = self._req('POST', '/api/auth/switch-role', {'role': 'CORPORATOR'}, token=tok_mayor)
        self.assertEqual(code, 403)

        # 3. Dual-role account switches seamlessly without re-login
        dual = self._login('mayor.ward27@kakinadamc.gov.in')
        tok_dual = dual['token']
        self.assertEqual({r['role'] for r in dual['authorizedRoles']}, {'CORPORATOR', 'MAYOR'})
        code, sw1 = self._req('POST', '/api/auth/switch-role', {'role': 'MAYOR'}, token=tok_dual)
        self.assertEqual(code, 200)
        self.assertEqual(sw1['activeRole'], 'MAYOR')
        code, sw_dash = self._req('GET', '/api/mayor/dashboard', token=tok_dual)
        self.assertEqual(code, 200)
        code, sw2 = self._req('POST', '/api/auth/switch-role', {'role': 'CORPORATOR'}, token=tok_dual)
        self.assertEqual(code, 200)
        self.assertEqual(sw2['activeRole'], 'CORPORATOR')

        # 4. Only MUNICIPAL_OFFICER may manage role assignments
        code, _ = self._req('POST', '/api/admin/roles/assign', {'email': 'ward27.corporator@kakinadamc.gov.in', 'role': 'MAYOR'}, token=tok_w27)
        self.assertEqual(code, 403)

    def test_02_automatic_48h_sla_escalation_and_deduplication(self):
        conn = server.get_db_connection()
        res1 = representative_module.process_48h_sla_escalations(conn)
        self.assertGreaterEqual(res1['newEscalations'], 2)
        self.assertTrue({'ISS-KMC-W27-OVERDUE', 'ISS-KMC-W12-OVERDUE'}.issubset(set(res1['escalatedIssueIds'])))
        self.assertNotIn('ISS-KMC-W27-RESOLVED', res1['escalatedIssueIds'])
        self.assertNotIn('ISS-KMC-W27-ACTIVE', res1['escalatedIssueIds'])

        # Resolved (>48h) and Active (<48h) MUST NOT escalate
        cur = conn.cursor()
        cur.execute("SELECT issueId, responsibleDepartment, assignedOfficer FROM sla_escalations WHERE issueId IN ('ISS-KMC-W27-OVERDUE', 'ISS-KMC-W12-OVERDUE', 'ISS-KMC-W27-RESOLVED', 'ISS-KMC-W27-ACTIVE') ORDER BY issueId")
        esc_rows = [dict(r) for r in cur.fetchall()]
        self.assertEqual(len(esc_rows), 2)

        # Department & officer accountability remain intact (no rerouting override)
        cur.execute("SELECT department, assignedWorker FROM issues WHERE id = 'ISS-KMC-W27-OVERDUE'")
        row = cur.fetchone()
        self.assertEqual(row[0], 'sanitation')
        self.assertEqual(row[1], 'Squad 4 (Lead: Ramesh)')

        # Repeated runs MUST produce 0 duplicate escalations & 0 duplicate notifications
        res2 = representative_module.process_48h_sla_escalations(conn)
        self.assertEqual(res2['newEscalations'], 0)
        cur.execute("SELECT COUNT(*) FROM notifications WHERE notificationType = 'SLA_48H_ESCALATION'")
        notif_cnt_before = cur.fetchone()[0]
        representative_module.process_48h_sla_escalations(conn)
        cur.execute("SELECT COUNT(*) FROM notifications WHERE notificationType = 'SLA_48H_ESCALATION'")
        notif_cnt_after = cur.fetchone()[0]
        self.assertEqual(notif_cnt_before, notif_cnt_after)
        conn.close()

        # Verify API visibility & isolation for escalations and notifications
        tok_w27 = self._login('ward27.corporator@kakinadamc.gov.in')['token']
        tok_mayor = self._login('mayor@kakinadamc.gov.in')['token']

        code, w27_esc = self._req('GET', '/api/escalations', token=tok_w27)
        self.assertEqual(code, 200)
        self.assertEqual([e['issueId'] for e in w27_esc['escalations']], ['ISS-KMC-W27-OVERDUE'])

        code, m_esc = self._req('GET', '/api/escalations', token=tok_mayor)
        self.assertEqual(code, 200)
        self.assertGreaterEqual(len(m_esc['escalations']), 2)
        m_esc_ids = {e['issueId'] for e in m_esc['escalations']}
        self.assertTrue({'ISS-KMC-W27-OVERDUE', 'ISS-KMC-W12-OVERDUE'}.issubset(m_esc_ids))

        code, w27_notif = self._req('GET', '/api/notifications', token=tok_w27)
        self.assertEqual(code, 200)
        self.assertGreaterEqual(w27_notif['unreadCount'], 1)
        self.assertTrue(all(n['wardNumber'] == 27 for n in w27_notif['notifications']))

        # Mark notifications read works
        code, _ = self._req('POST', '/api/notifications/read', {'markAll': True}, token=tok_w27)
        self.assertEqual(code, 200)
        code, w27_notif2 = self._req('GET', '/api/notifications', token=tok_w27)
        self.assertEqual(w27_notif2['unreadCount'], 0)

    def test_03_daily_reports_ist_schedule_math_pdf_and_dedup(self):
        conn = server.get_db_connection()
        # Before 08:00 AM IST -> should NOT trigger scheduled report
        today_ist = datetime.now(representative_module.IST).date()
        early_dt = datetime(today_ist.year, today_ist.month, today_ist.day, 7, 30, 0, tzinfo=representative_module.IST)
        early_res = representative_module.check_and_run_scheduled_daily_reports(conn, reference_dt_ist=early_dt)
        self.assertFalse(early_res['triggered'])

        # At 08:05 AM IST -> triggers ONCE for yesterday (66 Ward reports + 1 Mayor City report = 67)
        due_dt = datetime(today_ist.year, today_ist.month, today_ist.day, 8, 5, 0, tzinfo=representative_module.IST)
        run1 = representative_module.check_and_run_scheduled_daily_reports(conn, reference_dt_ist=due_dt)
        self.assertTrue(run1['triggered'])
        self.assertEqual(run1['reportDate'], self.yest_str)
        self.assertEqual(run1['createdCount'], 67)

        # Second check at 10:00 AM IST -> skips duplicate cleanly
        late_dt = datetime(today_ist.year, today_ist.month, today_ist.day, 10, 0, 0, tzinfo=representative_module.IST)
        run2 = representative_module.check_and_run_scheduled_daily_reports(conn, reference_dt_ist=late_dt)
        self.assertFalse(run2['triggered'])

        # Verify manual trigger also skips duplicate
        dup_manual = representative_module.generate_daily_reports_for_date(conn, report_date_str=self.yest_str, trigger='MANUAL')
        self.assertEqual(dup_manual['createdCount'], 0)
        self.assertEqual(dup_manual['skippedDuplicateCount'], 67)
        conn.close()

        # Verify Ward 27 math & PDF download via HTTP + cross-ward blocking
        tok_w27 = self._login('ward27.corporator@kakinadamc.gov.in')['token']
        tok_mayor = self._login('mayor@kakinadamc.gov.in')['token']

        code, w27_reps = self._req('GET', '/api/reports/daily', token=tok_w27)
        self.assertEqual(code, 200)
        self.assertEqual(len(w27_reps['reports']), 1)
        rep27 = w27_reps['reports'][0]
        m27 = rep27['summary']['metrics']
        # Ward 27 had 1 resolved yesterday (receivedToday=1, resolvedOnReportDay=1) + 2 open (pending=1, inProgress=1, overdue=1, escalated=1)
        self.assertEqual(m27['totalComplaints'], 3)
        self.assertEqual(m27['receivedToday'], 1)
        self.assertEqual(m27['resolvedOnReportDay'], 1)
        self.assertEqual(m27['pendingComplaints'], 1)
        self.assertEqual(m27['inProgressComplaints'], 1)
        self.assertEqual(m27['overdueComplaints'], 1)
        self.assertEqual(m27['escalatedComplaints'], 1)

        # Honest SMTP status logged when SMTP credentials unconfigured
        mail_logs = [d for d in rep27['deliveries'] if d['channel'] == 'EMAIL']
        self.assertEqual(len(mail_logs), 1)
        self.assertEqual(mail_logs[0]['deliveryStatus'], 'SKIPPED_NOT_CONFIGURED')

        # Valid binary PDF for Ward 27
        code, hdrs, pdf27 = self._req('GET', f"/api/reports/daily/{rep27['id']}/pdf", token=tok_w27, raw_bytes=True)
        self.assertEqual(code, 200)
        self.assertIn('application/pdf', hdrs.get('Content-Type', ''))
        self.assertTrue(pdf27.startswith(b'%PDF-1.4'))
        self.assertIn(b'%%EOF', pdf27)
        self.assertIn(b'WARD 27 DAILY REPORT', pdf27)

        # Corporator CANNOT fetch Ward 12 report or Mayor report PDF
        code, _, _ = self._req('GET', f"/api/reports/daily/REP-WARD-12-{self.yest_str}/pdf", token=tok_w27, raw_bytes=True)
        self.assertEqual(code, 403)
        code, _, _ = self._req('GET', f"/api/reports/daily/REP-MAYOR-CITY-{self.yest_str}/pdf", token=tok_w27, raw_bytes=True)
        self.assertEqual(code, 403)

        # Mayor downloads consolidated 66-ward PDF cleanly
        code, m_reps = self._req('GET', '/api/reports/daily', token=tok_mayor)
        self.assertEqual(code, 200)
        self.assertEqual(m_reps['reports'][0]['reportType'], 'MAYOR_CITY')
        code, _, pdf_m = self._req('GET', f"/api/reports/daily/{m_reps['reports'][0]['id']}/pdf", token=tok_mayor, raw_bytes=True)
        self.assertEqual(code, 200)
        self.assertTrue(pdf_m.startswith(b'%PDF-1.4'))
        self.assertIn(b'CONSOLIDATED DAILY REPORT', pdf_m)

    def test_04_security_hardening_auth_legacy_rbac(self):
        # 1. Static predictable DEMO_TOKEN_* must NEVER authenticate
        for dt in ('DEMO_TOKEN_MUNICIPAL_OFFICER', 'DEMO_TOKEN_CITIZEN', 'DEMO_TOKEN_FOOD_OFFICER'):
            code, _ = self._req('GET', '/api/auth/me', token=dt)
            self.assertEqual(code, 401)
            code_a, _ = self._req('GET', '/api/audit-logs', token=dt)
            self.assertEqual(code_a, 401)

        # 2. Unprovisioned account with mustResetPassword=1 / default 'password123' fails login, until setup token completes
        code_def, _ = self._req('POST', '/api/auth/login', {'email': 'ward15.corporator@kakinadamc.gov.in', 'password': 'password123', 'department': 'municipal'})
        self.assertIn(code_def, (401, 403))

        # Admin provisions ward15 via one-time setup token -> setup completes with strong password -> login succeeds
        tok_off = self._login('admin@municipality.gov.in')['token']
        code_p, prov_res = self._req('POST', '/api/admin/users/provision', {'email': 'ward15.corporator@kakinadamc.gov.in', 'issueSetupToken': True}, token=tok_off)
        self.assertEqual(code_p, 200, prov_res)
        setup_tok = prov_res['setupToken']
        new_pw = 'Ward15Strong#2026'
        # Weak password rejected
        code_w, _ = self._req('POST', '/api/auth/complete-password-setup', {'email': 'ward15.corporator@kakinadamc.gov.in', 'setupToken': setup_tok, 'newPassword': 'password123'})
        self.assertEqual(code_w, 400)
        # Strong password accepted
        code_ok, _ = self._req('POST', '/api/auth/complete-password-setup', {'email': 'ward15.corporator@kakinadamc.gov.in', 'setupToken': setup_tok, 'newPassword': new_pw})
        self.assertEqual(code_ok, 200)
        w15_login = self._login('ward15.corporator@kakinadamc.gov.in', password=new_pw)
        tok_w15 = w15_login['token']

        # 3. Session revocation (/api/auth/logout) rejects subsequent requests immediately
        code_lo, _ = self._req('POST', '/api/auth/logout', {}, token=tok_w15)
        self.assertEqual(code_lo, 200)
        code_after_lo, _ = self._req('GET', '/api/auth/me', token=tok_w15)
        self.assertEqual(code_after_lo, 401)

        # 4. Login department mismatch rejected (municipal user on citizen portal -> 401; citizen on municipal -> 401)
        code_mm1, _ = self._req('POST', '/api/auth/login', {'email': 'mayor@kakinadamc.gov.in', 'password': self.test_passwords['mayor@kakinadamc.gov.in'], 'department': 'citizen'})
        self.assertEqual(code_mm1, 401)
        code_mm2, _ = self._req('POST', '/api/auth/login', {'email': 'citizen@civictech.in', 'password': self.test_passwords['citizen@civictech.in'], 'department': 'municipal'})
        self.assertEqual(code_mm2, 401)

        # 5. Audit logs strictly gated & ward-scoped
        code_unauth, _ = self._req('GET', '/api/audit-logs')
        self.assertEqual(code_unauth, 401)
        tok_cit = self._login('citizen@civictech.in', department='citizen')['token']
        code_cit_aud, _ = self._req('GET', '/api/audit-logs', token=tok_cit)
        self.assertEqual(code_cit_aud, 403)

        tok_w12 = self._login('ward12.corporator@kakinadamc.gov.in')['token']
        code_aud_w12, res_aud_w12 = self._req('GET', '/api/audit-logs', token=tok_w12)
        self.assertEqual(code_aud_w12, 200)
        self.assertTrue(all(a.get('issueWardNumber') == 12 for a in res_aud_w12['auditLogs']))

        # 6. Triple-role executive switching to CORPORATOR W12 is strictly ward-scoped on legacy GET /api/issues
        tok_comm = self._login('commissioner.kmc@kakinadamc.gov.in')['token']
        code_sw_c, _ = self._req('POST', '/api/auth/switch-role', {'role': 'CORPORATOR'}, token=tok_comm)
        self.assertEqual(code_sw_c, 200)
        code_iss_w12, res_iss_w12 = self._req('GET', '/api/issues', token=tok_comm)
        self.assertEqual(code_iss_w12, 200)
        self.assertTrue(len(res_iss_w12['issues']) >= 1)
        self.assertTrue(all(i.get('wardNumber') == 12 for i in res_iss_w12['issues']))
        code_iss_probe, _ = self._req('GET', '/api/issues?ward=27', token=tok_comm)
        self.assertEqual(code_iss_probe, 403)

        # Corporator CANNOT trigger city-wide report generation or SLA sweep (403)
        code_gen_c, _ = self._req('POST', '/api/reports/daily/generate', {'date': '2026-12-10'}, token=tok_w12)
        self.assertEqual(code_gen_c, 403)
        code_sla_c, _ = self._req('POST', '/api/escalations/run-check', {}, token=tok_w12)
        self.assertEqual(code_sla_c, 403)

        # Switch executive to MAYOR -> GET /api/issues returns KMC-only across wards; New Delhi detail returns 403
        code_sw_m, _ = self._req('POST', '/api/auth/switch-role', {'role': 'MAYOR'}, token=tok_comm)
        self.assertEqual(code_sw_m, 200)
        code_iss_m, res_iss_m = self._req('GET', '/api/issues', token=tok_comm)
        self.assertEqual(code_iss_m, 200)
        self.assertTrue(all(str(i.get('city', '')).lower() == 'kakinada' or (i.get('wardNumber') and 1 <= int(i['wardNumber']) <= 66) for i in res_iss_m['issues']))
        code_non_kmc, _ = self._req('GET', '/api/corporator/complaints/ISS-2026-DEL-01', token=tok_comm)
        self.assertEqual(code_non_kmc, 403)
        code_w27_det, _ = self._req('GET', '/api/corporator/complaints/ISS-KMC-W27-ACTIVE', token=tok_comm)
        self.assertEqual(code_w27_det, 200)

    def test_05_smtp_fair_queue_pdf_attachments_and_retries(self):
        # Verify non-blocking queue, Ward & Mayor PDF attachments, fair 67-recipient processing, max 3 retries & no duplicate SENT
        sent_capture = []
        orig_smtp = representative_module.smtplib.SMTP

        class _FlakySmtp:
            fail_mode = True
            def __init__(self, host, port, timeout=10):
                self.host = host
            def starttls(self): pass
            def login(self, u, p): pass
            def sendmail(self, frm, to_list, raw_msg):
                if _FlakySmtp.fail_mode:
                    raise RuntimeError("Simulated SMTP temporary 421 failure")
                sent_capture.append((to_list[0], raw_msg))
            def quit(self): pass

        representative_module.smtplib.SMTP = _FlakySmtp
        os.environ['SMTP_HOST'] = '127.0.0.1'
        os.environ['SMTP_PORT'] = '2525'
        os.environ['SMTP_USER'] = 'mailer@kakinadamc.gov.in'
        os.environ['SMTP_PASS'] = 'mock-smtp-secret'
        try:
            conn = server.get_db_connection()
            target_date = (datetime.now(representative_module.IST).date() - timedelta(days=2)).isoformat()
            # Generate reports -> non-blocking HTTP/function returns immediately with QUEUED_BACKGROUND (0 SMTP calls yet)
            t0 = time.time()
            gen_res = representative_module.generate_daily_reports_for_date(conn, report_date_str=target_date, trigger='MANUAL')
            self.assertLess(time.time() - t0, 5.0)
            self.assertEqual(gen_res['createdCount'], 67)
            self.assertEqual(gen_res['emailQueueState'], 'QUEUED_BACKGROUND')
            self.assertEqual(len(sent_capture), 0)

            cur = conn.cursor()
            # Attempt 1 fails for ALL 67 recipients fairly -> all transition to RETRY_PENDING with attemptCount=1
            p1 = representative_module.process_email_delivery_queue(conn, ref_now_ms=int(time.time() * 1000) + 1000)
            self.assertEqual(p1, 67)
            cur.execute("SELECT COUNT(*), MIN(attemptCount), MAX(attemptCount) FROM report_delivery_logs WHERE reportId LIKE ? AND channel='EMAIL' AND deliveryStatus='RETRY_PENDING'", (f"%-{target_date}",))
            c1, min1, max1 = cur.fetchone()
            self.assertEqual((c1, min1, max1), (67, 1, 1))

            # Attempt 2 fails cleanly after backoff
            p2 = representative_module.process_email_delivery_queue(conn, ref_now_ms=int(time.time() * 1000) + 120000)
            self.assertEqual(p2, 67)

            # Now test Mayor & Ward 27 succeed on Attempt 3 while rest reach terminal FAILED at 3?
            # First test partial recovery (succeeds on Attempt 3 -> SENT with PDF attachments for ALL 67)
            _FlakySmtp.fail_mode = False
            p3 = representative_module.process_email_delivery_queue(conn, ref_now_ms=int(time.time() * 1000) + 600000)
            self.assertEqual(p3, 67)
            self.assertEqual(len(sent_capture), 67)

            # Verify Ward 27 email AND Mayor email BOTH contain application/pdf attachments
            w27_mails = [m for to, m in sent_capture if to == 'ward27.corporator@kakinadamc.gov.in']
            mayor_mails = [m for to, m in sent_capture if to == 'mayor@kakinadamc.gov.in']
            self.assertEqual(len(w27_mails), 1)
            self.assertEqual(len(mayor_mails), 1)
            self.assertIn('application/pdf', w27_mails[0])
            self.assertIn(f'KMC-Ward-27-Daily-Report-{target_date}.pdf', w27_mails[0])
            self.assertIn('application/pdf', mayor_mails[0])
            self.assertIn(f'KMC-Mayor-Daily-Report-{target_date}.pdf', mayor_mails[0])

            # Repeated queue run MUST send 0 duplicate emails for SENT rows
            p4 = representative_module.process_email_delivery_queue(conn, ref_now_ms=int(time.time() * 1000) + 900000)
            self.assertEqual(p4, 0)
            self.assertEqual(len(sent_capture), 67)

            # Test max-3-retry terminal FAILED state on permanent failure
            _FlakySmtp.fail_mode = True
            target_date_fail = (datetime.now(representative_module.IST).date() - timedelta(days=3)).isoformat()
            representative_module.generate_daily_reports_for_date(conn, report_date_str=target_date_fail, trigger='MANUAL')
            base_t = int(time.time() * 1000) + 1000
            self.assertEqual(representative_module.process_email_delivery_queue(conn, ref_now_ms=base_t), 67)
            self.assertEqual(representative_module.process_email_delivery_queue(conn, ref_now_ms=base_t + 120000), 67)
            self.assertEqual(representative_module.process_email_delivery_queue(conn, ref_now_ms=base_t + 400000), 67)
            self.assertEqual(representative_module.process_email_delivery_queue(conn, ref_now_ms=base_t + 9999999), 0)
            cur.execute("SELECT COUNT(*), MIN(attemptCount), MAX(attemptCount) FROM report_delivery_logs WHERE reportId LIKE ? AND channel='EMAIL' AND deliveryStatus='FAILED'", (f"%-{target_date_fail}",))
            fc, fmin, fmax = cur.fetchone()
            self.assertEqual((fc, fmin, fmax), (67, 3, 3))
            conn.close()
        finally:
            representative_module.smtplib.SMTP = orig_smtp
            for k in ('SMTP_HOST', 'SMTP_PORT', 'SMTP_USER', 'SMTP_PASS'):
                os.environ.pop(k, None)

    def test_06_honest_telemetry_and_frontend_cleanliness(self):
        # 1. /api/grid/status is explicitly flagged as simulated
        code_g, grid = self._req('GET', '/api/grid/status')
        self.assertEqual(code_g, 200)
        self.assertTrue(grid.get('isSimulated'))
        self.assertEqual(grid.get('dataType'), 'SIMULATED_SCADA_DEMO')

        # 2. /api/stats reports real SQLite aggregates only (never hardcoded 2500 / 150 Pts)
        code_s, st = self._req('GET', '/api/stats')
        self.assertEqual(code_s, 200)
        self.assertFalse(st.get('isSimulated'))
        self.assertEqual(st.get('dataType'), 'REAL_DATABASE_METRICS')

        # 3. Verify frontend assets contain zero hardcoded weak 'password123'
        base_dir = os.path.dirname(os.path.abspath(__file__))
        for rel in ('index.html', os.path.join('js', 'representative.js'), os.path.join('js', 'bundle.js'), os.path.join('js', 'auth.js'), os.path.join('js', 'app.js')):
            with open(os.path.join(base_dir, rel), 'r', encoding='utf-8') as f:
                txt = f.read()
            self.assertNotIn('password123', txt, f"Found password123 in {rel}")


if __name__ == '__main__':
    unittest.main(verbosity=2)
