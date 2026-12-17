"""
Smart Civic Connect — Automated Verification Suite for Kakinada 66-Ward Corporators & GPS Identification
"""
import os
import sys
import json
import time
import sqlite3
import tempfile
import threading
import unittest
import urllib.request
import urllib.error

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import kakinada_gis
import server

EXPECTED_66_CORPORATORS = {
    1: "Bhuvaneswari Seru",
    2: "Raju Yalla",
    3: "Mallipudi Veerendra Kumar",
    4: "Lutukurthi Mohan Rao",
    5: "Ramanamma Sheekoti",
    6: "Mallipudi Radha Sri",
    7: "Jayalaxmi Devu",
    8: "Amaladasu Apparao",
    9: "Ambati Satyanarayana",
    10: "Palika Jyothsna",
    11: "Kondra Durga Prasad",
    12: "Mariyamma Vasupilli",
    13: "Muggu Chinni",
    14: "Padmavathi Makireddy",
    15: "Jyothi Kasimkota",
    16: "Karunakar Jeeri",
    17: "Jithendra Singh Dudani",
    18: "Angadi Durgarao",
    19: "Satyaveni Pinapothu",
    20: "Sangadi Satya Veni",
    21: "Perla Aparna",
    22: "Katadi Adinarayana",
    23: "Malladi Sridevi",
    24: "Oleti Suji",
    25: "K.S.A.Roshan",
    26: "Boddu Sivaji",
    27: "Akula Lakshmi Durgabhavani",
    28: "Malla Gana Krishna Kishore Kumar",
    29: "Pinisetty Pallavi",
    30: "Dokuburra Bhadram",
    31: "Chinnathalli Bathina",
    32: "Geddam Satya Naga Valli",
    33: "Chodipalli Venkata Satya Prasad",
    34: "Pantadi Raju",
    35: "Palepu Eswari",
    36: "Ragireddy Auruna Kumar",
    37: "Manyam Durga Venkata Prasad Babu",
    38: "Yerramsetti Suneetha",
    39: "Dudala Ramadevi",
    40: "Doddi Veerendra",
    41: "Yalla Surya Chakravarthy",
    42: "Vasanthada Shara John Navaratnam",
    43: "Laveti Lavanya",
    44: "Nayana Venkata Satyanarayana",
    45: "Ramadevi Rokalla",
    46: "Padmavathi Poliseti",
    47: "Pallavi Gupta",
    48: "Nalluri Srinivasa Rao",
    49: "Malladi Veeraveni",
    50: "Pitta Satya Swapna",
    51: "Padmaja Yarlagadda",
    52: "Mallipudi Naga Surya Deepika",
    53: "Salagrama Lakshmi Prasanna",
    54: "Adabala Sowjanya",
    55: "Godi Satyavathi",
    56: "Chodisetti Srimannarayana",
    57: "Kollabathula Rajyalakshmi",
    58: "Immidisetti Venkata Ramanamma",
    59: "Moyyela Pardha Saradhi",
    60: "Korumilli Balaprasad",
    61: "Dadi Sri Lekha Alaikya Devi",
    62: "Mallipudi Adikeswar",
    63: "Anusuri Raja Kumari",
    64: "Marnidi Subrahmanyam",
    65: "Gangaraju Guntamukkala",
    66: "Perabathula Lova Babu",
}


def build_synthetic_66_ward_test_geojson():
    """
    Creates an in-memory GeoJSON FeatureCollection ONLY for algorithm unit-testing
    of Point-in-Polygon, boundary proximity, and accuracy safeguards.
    Subdivides a box around (16.955..16.970, 82.230..82.250) inside APSAC KMC limits into 66 contiguous strips/cells.
    """
    features = []
    # 6 rows x 11 cols = 66 contiguous cells inside central Kakinada
    min_lat, max_lat = 16.952, 16.970  # ~2.0 km tall (~333m per row)
    min_lng, max_lng = 82.230, 82.252  # ~2.3 km wide (~210m per col)
    d_lat = (max_lat - min_lat) / 6.0
    d_lng = (max_lng - min_lng) / 11.0
    w_no = 1
    for r in range(6):
        for c in range(11):
            lat0 = min_lat + r * d_lat
            lat1 = lat0 + d_lat
            lng0 = min_lng + c * d_lng
            lng1 = lng0 + d_lng
            features.append({
                "type": "Feature",
                "properties": {"ward_number": w_no},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [[[lng0, lat0], [lng1, lat0], [lng1, lat1], [lng0, lat1], [lng0, lat0]]]
                }
            })
            w_no += 1
    return {"type": "FeatureCollection", "features": features}


class TestKakinadaWardsAndGIS(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp_db = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        cls.tmp_db.close()
        server.DB_FILE = cls.tmp_db.name
        server.PORT = 8019
        server.init_database()

        # Reset daily citizen quota & ensure baseline Squad 4 worker in temp DB for end-to-end test
        conn = server.get_db_connection()
        conn.execute("DELETE FROM citizen_quotas")
        conn.execute('''
            INSERT OR REPLACE INTO workers (id, name, phone, department, specialization, currentStatus, lat, lng, tasksCompleted, currentTaskId, operationalState, operationalCity, operationalWards)
            VALUES ('WRK-SAN-04', 'Squad 4 (Lead: Ramesh)', '+91 98661 77211', 'sanitation', 'Commercial Market Solid Waste Collection', 'available', 16.9630, 82.2380, 31, NULL, 'Andhra Pradesh', 'Kakinada', '["Ward 12 (Market Zone)", "Ward 12", "Ward 11 (Sarpavaram Junction)"]')
        ''')
        conn.commit()

        # Mint ephemeral cryptographically random sessions in isolated temp DB (zero static DEMO_TOKEN_* usage)
        def _mint(email):
            u = dict(conn.execute("SELECT * FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))", (email,)).fetchone())
            return server.create_session(u, conn)

        cls.tok_citizen = _mint('citizen@civictech.in')
        cls.tok_officer = _mint('admin@municipality.gov.in')
        cls.tok_worker4 = _mint('worker4@municipality.gov.in')
        conn.close()

        cls.httpd = server.ThreadingHTTPServer(('127.0.0.1', server.PORT), server.CivicAppRequestHandler)
        cls.thread = threading.Thread(target=cls.httpd.serve_forever, daemon=True)
        cls.thread.start()
        cls.base_url = f"http://127.0.0.1:{server.PORT}"
        time.sleep(0.3)

    @classmethod
    def tearDownClass(cls):
        if cls.httpd:
            cls.httpd.shutdown()
            cls.httpd.server_close()
        try:
            os.remove(cls.tmp_db.name)
        except Exception:
            pass

    def _get(self, path):
        req = urllib.request.Request(self.base_url + path)
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode('utf-8'))

    def _post(self, path, payload, headers=None):
        h = {'Content-Type': 'application/json'}
        if headers:
            h.update(headers)
        req = urllib.request.Request(
            self.base_url + path,
            data=json.dumps(payload).encode('utf-8'),
            headers=h,
            method='POST'
        )
        try:
            with urllib.request.urlopen(req, timeout=10) as r:
                return r.status, json.loads(r.read().decode('utf-8'))
        except urllib.error.HTTPError as e:
            return e.code, json.loads(e.read().decode('utf-8'))

    def test_01_all_66_corporators_and_mayor_in_database(self):
        conn = sqlite3.connect(server.DB_FILE)
        conn.row_factory = sqlite3.Row
        mayor_row = conn.execute("SELECT name FROM municipal_representatives WHERE city='Kakinada' AND role='Mayor'").fetchone()
        self.assertIsNotNone(mayor_row)
        self.assertEqual(mayor_row['name'], "Akula Bhavani")

        rows = conn.execute("SELECT ward_number, name FROM municipal_representatives WHERE city='Kakinada' AND role='Corporator' ORDER BY ward_number ASC").fetchall()
        conn.close()

        self.assertEqual(len(rows), 66)
        db_map = {r['ward_number']: r['name'] for r in rows}
        self.assertEqual(db_map, EXPECTED_66_CORPORATORS)

    def test_02_representatives_api_and_ward_validation(self):
        code, res = self._get('/api/kakinada/representatives')
        self.assertEqual(code, 200)
        self.assertEqual(res['mayor'], 'Akula Bhavani')
        self.assertEqual(res['totalWards'], 66)
        self.assertEqual(len(res['corporators']), 66)

        # Verify exact single ward lookup (Ward 25 -> K.S.A.Roshan, Ward 66 -> Perabathula Lova Babu)
        code25, res25 = self._get('/api/kakinada/representatives?ward=25')
        self.assertEqual(code25, 200)
        self.assertEqual(res25['corporators'][0]['name'], 'K.S.A.Roshan')

        # Reject invalid wards
        code0, _ = self._get('/api/kakinada/representatives?ward=0')
        self.assertEqual(code0, 400)
        code67, _ = self._get('/api/kakinada/representatives?ward=67')
        self.assertEqual(code67, 400)

    def test_03_apsac_outer_boundary_and_outside_limits(self):
        # Official APSAC Kakinada Municipal Boundary must be loaded
        status = kakinada_gis.get_boundary_dataset_status()
        self.assertTrue(status['municipalOuterBoundaryLoaded'])
        # Must NOT claim 66-ward polygon dataset is loaded when data/kakinada_66_wards.geojson does not exist
        self.assertFalse(status['ward66BoundaryLoaded'])

        # Inside Kakinada limits without 66-ward dataset -> must flag BOUNDARY_DATASET_MISSING_MANUAL_WARD_REQUIRED
        res_in = kakinada_gis.identify_kakinada_ward(16.9600, 82.2400, accuracy_meters=10.0)
        self.assertTrue(res_in['inKakinadaLimits'])
        self.assertIsNone(res_in['wardNumber'])
        self.assertEqual(res_in['mayorName'], 'Akula Bhavani')
        self.assertEqual(res_in['wardIdentificationStatus'], 'BOUNDARY_DATASET_MISSING_MANUAL_WARD_REQUIRED')
        self.assertTrue(res_in['requiresVerification'])

        # Outside Kakinada limits (Surampalem & Hyderabad) -> NO Kakinada ward assigned
        res_out = kakinada_gis.identify_kakinada_ward(17.0010, 81.8045, accuracy_meters=5.0)
        self.assertFalse(res_out['inKakinadaLimits'])
        self.assertIsNone(res_out['wardNumber'])
        self.assertIsNone(res_out['corporatorName'])
        self.assertEqual(res_out['wardIdentificationStatus'], 'OUTSIDE_KAKINADA_LIMITS')

    def test_04_reject_outdated_or_incomplete_ward_dataset(self):
        # Simulate an outdated 36-revenue-ward GeoJSON like APSAC legacy layer
        legacy_36 = {
            "type": "FeatureCollection",
            "features": [
                {"type": "Feature", "properties": {"rw_id": f"RW{i:02d}"}, "geometry": {"type": "Polygon", "coordinates": [[[82.23, 16.95], [82.24, 16.95], [82.24, 16.96], [82.23, 16.95]]]}}
                for i in range(1, 37)
            ]
        }
        val = kakinada_gis.validate_66_ward_geojson(legacy_36)
        self.assertFalse(val['valid'])
        self.assertIn('66', val['reason'])

    def test_05_point_in_polygon_confirmed_boundary_proximity_and_poor_gps(self):
        synth_gj = build_synthetic_66_ward_test_geojson()
        val = kakinada_gis.validate_66_ward_geojson(synth_gj)
        self.assertTrue(val['valid'])
        self.assertEqual(val['ward_count'], 66)

        # Ward 12 is row 1 (index 1: c=0, r=1 -> ward_number = 12). Let's get Ward 12's exact center & border!
        w12_feat = [f for f in val['features'] if f['ward_number'] == 12][0]
        ring = w12_feat['geometry']['coordinates'][0]
        c_lng = (ring[0][0] + ring[2][0]) / 2.0
        c_lat = (ring[0][1] + ring[2][1]) / 2.0

        # 5a. Confirmed interior GPS (accuracy 8m, center > 100m from all edges)
        res_conf = kakinada_gis.identify_kakinada_ward(c_lat, c_lng, accuracy_meters=8.0, ward_geojson_data=synth_gj)
        self.assertEqual(res_conf['wardIdentificationStatus'], 'CONFIRMED')
        self.assertFalse(res_conf['requiresVerification'])
        self.assertEqual(res_conf['wardNumber'], 12)
        self.assertEqual(res_conf['corporatorName'], 'Mariyamma Vasupilli')
        self.assertEqual(res_conf['mayorName'], 'Akula Bhavani')

        # 5b. Location close to ward boundary within GPS uncertainty -> must flag NEAR_BOUNDARY_REQUIRES_VERIFICATION
        edge_lat = ring[0][1] + 0.00004  # ~4.4m inside bottom edge of Ward 12 (adjacent to Ward 1)
        res_near = kakinada_gis.identify_kakinada_ward(edge_lat, c_lng, accuracy_meters=15.0, ward_geojson_data=synth_gj)
        self.assertEqual(res_near['wardIdentificationStatus'], 'NEAR_BOUNDARY_REQUIRES_VERIFICATION')
        self.assertTrue(res_near['requiresVerification'])
        self.assertIsNone(res_near['wardNumber'])  # Must NOT silently assign an uncertain ward
        cand_nums = {c['wardNumber'] for c in res_near['candidateWards']}
        self.assertIn(12, cand_nums)
        self.assertIn(1, cand_nums)

        # 5c. Poor GPS accuracy (> 100m) -> must flag POOR_GPS_ACCURACY_REQUIRES_VERIFICATION
        res_poor = kakinada_gis.identify_kakinada_ward(c_lat, c_lng, accuracy_meters=175.0, ward_geojson_data=synth_gj)
        self.assertEqual(res_poor['wardIdentificationStatus'], 'POOR_GPS_ACCURACY_REQUIRES_VERIFICATION')
        self.assertTrue(res_poor['requiresVerification'])
        self.assertIsNone(res_poor['wardNumber'])

    def test_06_gps_denied_api_and_manual_ward_selection(self):
        # GPS denied without manual ward
        c1, r1 = self._post('/api/kakinada/identify-ward', {'gpsDenied': True})
        self.assertEqual(c1, 200)
        self.assertEqual(r1['wardIdentificationStatus'], 'GPS_UNAVAILABLE_MANUAL_REQUIRED')
        self.assertTrue(r1['requiresVerification'])

        # GPS denied with valid manual ward 37
        c2, r2 = self._post('/api/kakinada/identify-ward', {'gpsDenied': True, 'manualWardNumber': 37})
        self.assertEqual(c2, 200)
        self.assertEqual(r2['wardNumber'], 37)
        self.assertEqual(r2['corporatorName'], 'Manyam Durga Venkata Prasad Babu')
        self.assertEqual(r2['mayorName'], 'Akula Bhavani')
        self.assertEqual(r2['wardIdentificationStatus'], 'REQUIRES_VERIFICATION:GPS_DENIED_MANUAL')

    def test_07_issue_submission_outside_limits_vs_inside_and_existing_workflow(self):
        # 7a. Submitting with coordinates outside KMC limits must NEVER assign a Kakinada ward
        c_out, r_out = self._post('/api/issues', {
            'title': 'Out-of-bounds test',
            'description': 'Reported from Surampalem',
            'state': 'Andhra Pradesh',
            'city': 'Kakinada',
            'ward': 'Ward 12',
            'wardNumber': 12,
            'street': 'Test Road',
            'department': 'sanitation',
            'lat': 17.0010,
            'lng': 81.8045,
            'gpsAccuracy': 8
        }, headers={'Authorization': f'Bearer {self.tok_citizen}'})
        self.assertEqual(c_out, 200)
        iss_out = r_out['issue']
        self.assertEqual(iss_out['inKakinadaLimits'], 0)
        self.assertIsNone(iss_out['wardNumber'])
        self.assertIsNone(iss_out['corporatorName'])
        self.assertEqual(iss_out['wardIdentificationStatus'], 'OUTSIDE_KAKINADA_LIMITS')

        # 7b. Reject invalid ward numbers (0 or 67)
        c_bad, _ = self._post('/api/issues', {
            'title': 'Bad ward',
            'description': 'Invalid ward',
            'city': 'Kakinada',
            'wardNumber': 67,
            'gpsDenied': True
        }, headers={'Authorization': f'Bearer {self.tok_citizen}'})
        self.assertEqual(c_bad, 400)

        # 7b-2. Submitting inside KMC limits (16.9600, 82.2400) without 66-ward GeoJSON dataset
        # Without manual ward selection -> must report BOUNDARY_DATASET_MISSING_MANUAL_WARD_REQUIRED
        c_kkd_no_w, r_kkd_no_w = self._post('/api/issues', {
            'title': 'Drain blockage in Kakinada (pending ward)',
            'description': 'Overflowing stormwater drain',
            'state': 'Andhra Pradesh',
            'city': 'Kakinada',
            'ward': 'Kakinada Municipal Limits',
            'street': 'Main Road',
            'department': 'sanitation',
            'lat': 16.9600,
            'lng': 82.2400,
            'gpsAccuracy': 9
        }, headers={'Authorization': f'Bearer {self.tok_citizen}'})
        self.assertEqual(c_kkd_no_w, 200)
        iss_no_w = r_kkd_no_w['issue']
        self.assertEqual(iss_no_w['inKakinadaLimits'], 1)
        self.assertIsNone(iss_no_w['wardNumber'])
        self.assertIsNone(iss_no_w['corporatorName'])
        self.assertEqual(iss_no_w['mayorName'], 'Akula Bhavani')
        self.assertEqual(iss_no_w['wardIdentificationStatus'], 'BOUNDARY_DATASET_MISSING_MANUAL_WARD_REQUIRED')

        # 7b-3. Demo Mode – Manual Ward Selection inside KMC limits (Ward 12 -> Mariyamma Vasupilli)
        c_kkd, r_kkd = self._post('/api/issues', {
            'title': 'Drain blockage in Kakinada',
            'description': 'Overflowing stormwater drain',
            'state': 'Andhra Pradesh',
            'city': 'Kakinada',
            'ward': 'Ward 12',
            'wardNumber': 12,
            'street': 'Main Road',
            'department': 'sanitation',
            'lat': 16.9600,
            'lng': 82.2400,
            'gpsAccuracy': 9
        }, headers={'Authorization': f'Bearer {self.tok_citizen}'})
        self.assertEqual(c_kkd, 200)
        iss_kkd = r_kkd['issue']
        self.assertEqual(iss_kkd['inKakinadaLimits'], 1)
        self.assertEqual(iss_kkd['wardNumber'], 12)
        self.assertEqual(iss_kkd['corporatorName'], 'Mariyamma Vasupilli')
        self.assertEqual(iss_kkd['mayorName'], 'Akula Bhavani')
        self.assertEqual(iss_kkd['wardIdentificationStatus'], 'DEMO_MANUAL_WARD_SELECTION')

        # Reset isolated test DB citizen daily quota before testing Surampalem lifecycle workflow
        qconn = sqlite3.connect(server.DB_FILE)
        qconn.execute("DELETE FROM citizen_quotas")
        qconn.commit()
        qconn.close()

        # 7c. Existing Kakinada complaint lifecycle workflow preserved end-to-end (Submit -> Assign -> Resolve -> Verify)
        c_sur, r_sur = self._post('/api/issues', {
            'title': 'Garbage pile at Ward 12 Market',
            'description': 'Overflowing bins near Market Gate',
            'state': 'Andhra Pradesh',
            'city': 'Kakinada',
            'ward': 'Ward 12 (Market Zone)',
            'wardNumber': 12,
            'street': 'Main Road Junction',
            'department': 'sanitation',
            'lat': 16.9600,
            'lng': 82.2400
        }, headers={'Authorization': f'Bearer {self.tok_citizen}'})
        self.assertEqual(c_sur, 200)
        sur_id = r_sur['issue']['id']
        self.assertEqual(r_sur['issue']['slaHoursLeft'], 48.0)

        # Municipal officer assigns worker (WRK-SAN-04 is Squad 4 in Surampalem Ward 12)
        c_asg, r_asg = self._post('/api/issues/assign', {
            'issueId': sur_id,
            'workerId': 'WRK-SAN-04',
            'supervisorNotes': 'Dispatched to Ward 12 Market site'
        }, headers={'Authorization': f'Bearer {self.tok_officer}'})
        self.assertEqual(c_asg, 200, f"Assign failed: {r_asg}")
        self.assertTrue(r_asg['success'])

        # Worker completes work via transition -> Officer resolves & closes
        c_tr, r_tr = self._post('/api/issues/transition', {
            'issueId': sur_id,
            'workerStatus': 'Work Completed - Awaiting Verification',
            'imageAfter': 'data:image/jpeg;base64,/9j/4AAQSkZJRg==',
            'resolutionNotes': 'Cleared waste and sanitized.'
        }, headers={'Authorization': f'Bearer {self.tok_worker4}'})
        self.assertEqual(c_tr, 200, f"Transition failed: {r_tr}")

        c_res, r_res = self._post(f'/api/issues/{sur_id}/resolve', {
            'notes': 'Verified clean.'
        }, headers={'Authorization': f'Bearer {self.tok_officer}'})
        self.assertEqual(c_res, 200, f"Resolve failed: {r_res}")
        self.assertTrue(r_res['success'])

    def test_08_upload_ward_geojson_authorization_and_validation(self):
        # Citizen must be forbidden (HTTP 403)
        c_cit, _ = self._post('/api/kakinada/upload-ward-geojson', {'geojson': {'type': 'FeatureCollection', 'features': []}}, headers={'Authorization': f'Bearer {self.tok_citizen}'})
        self.assertEqual(c_cit, 403)

        # Municipal officer uploading incomplete/legacy dataset must be rejected (HTTP 400)
        c_bad, r_bad = self._post('/api/kakinada/upload-ward-geojson', {'geojson': {'type': 'FeatureCollection', 'features': []}}, headers={'Authorization': f'Bearer {self.tok_officer}'})
        self.assertEqual(c_bad, 400)
        self.assertIn('66', r_bad['error'])

    def test_09_automatic_gps_and_map_pin_workflow_with_fixture(self):
        # Clear daily citizen quota in isolated temp DB after test_07's 3 submissions
        conn = sqlite3.connect(server.DB_FILE)
        conn.execute("DELETE FROM citizen_quotas")
        conn.commit()
        conn.close()

        # Verify missing 66-ward endpoint reports unavailable cleanly when real dataset is absent
        c_unavail, r_unavail = self._get('/api/kakinada/wards-geojson')
        self.assertEqual(c_unavail, 200)
        self.assertFalse(r_unavail['available'])

        # Use an isolated temp fixture without touching data/kakinada_66_wards.geojson
        synth_gj = build_synthetic_66_ward_test_geojson()
        val = kakinada_gis.validate_66_ward_geojson(synth_gj)
        w27_ring = [f for f in val['features'] if f['ward_number'] == 27][0]['geometry']['coordinates'][0]
        w27_lng = (w27_ring[0][0] + w27_ring[2][0]) / 2.0
        w27_lat = (w27_ring[0][1] + w27_ring[2][1]) / 2.0

        w12_ring = [f for f in val['features'] if f['ward_number'] == 12][0]['geometry']['coordinates'][0]
        w12_lng = (w12_ring[0][0] + w12_ring[2][0]) / 2.0
        w12_lat = (w12_ring[0][1] + w12_ring[2][1]) / 2.0
        w12_edge_lat = w12_ring[0][1] + 0.00004

        tmp_gj = tempfile.NamedTemporaryFile(delete=False, suffix='.geojson', mode='w', encoding='utf-8')
        json.dump(synth_gj, tmp_gj)
        tmp_gj.close()

        orig_ward_path = kakinada_gis.WARD_66_BOUNDARY_PATH
        try:
            kakinada_gis.WARD_66_BOUNDARY_PATH = tmp_gj.name
            kakinada_gis.reset_gis_caches()

            # 9a. Endpoint serves validated 66 wards with corporator properties
            c_avail, r_avail = self._get('/api/kakinada/wards-geojson')
            self.assertEqual(c_avail, 200)
            self.assertTrue(r_avail['available'])
            self.assertEqual(r_avail['wardCount'], 66)

            # 9b. Automatic GPS identification for Ward 27 -> Akula Lakshmi Durgabhavani
            c_27, r_27 = self._post('/api/kakinada/identify-ward', {'lat': w27_lat, 'lng': w27_lng, 'accuracy': 6.0})
            self.assertEqual(c_27, 200)
            self.assertEqual(r_27['wardNumber'], 27)
            self.assertEqual(r_27['corporatorName'], 'Akula Lakshmi Durgabhavani')
            self.assertEqual(r_27['wardIdentificationStatus'], 'CONFIRMED')

            # 9c. Moving marker on map (locationSource='MAP_PIN', accuracy=None) recalculates automatically to Ward 12
            c_12, r_12 = self._post('/api/kakinada/identify-ward', {'lat': w12_lat, 'lng': w12_lng, 'accuracy': None, 'locationSource': 'MAP_PIN'})
            self.assertEqual(c_12, 200)
            self.assertEqual(r_12['wardNumber'], 12)
            self.assertEqual(r_12['corporatorName'], 'Mariyamma Vasupilli')
            self.assertEqual(r_12['wardIdentificationStatus'], 'CONFIRMED')

            # 9d. Submit complaint with ONLY GPS coordinates (no manual ward/corporator) -> server auto-assigns Ward 27
            c_sub, r_sub = self._post('/api/issues', {
                'title': 'Streetlight outage in Ward 27',
                'description': 'Main road LED pole offline',
                'state': 'Andhra Pradesh',
                'city': 'Kakinada',
                'street': 'Bhanugudi Junction',
                'department': 'electricity',
                'lat': w27_lat,
                'lng': w27_lng,
                'gpsAccuracy': 7.0
            }, headers={'Authorization': f'Bearer {self.tok_citizen}'})
            self.assertEqual(c_sub, 200)
            iss = r_sub['issue']
            self.assertEqual(iss['wardNumber'], 27)
            self.assertEqual(iss['ward'], 'Ward 27')
            self.assertEqual(iss['corporatorName'], 'Akula Lakshmi Durgabhavani')
            self.assertEqual(iss['mayorName'], 'Akula Bhavani')
            self.assertEqual(iss['wardIdentificationStatus'], 'CONFIRMED')
            self.assertEqual(iss['slaHoursLeft'], 48.0)

            # 9e. Submit complaint near boundary -> must flag NEAR_BOUNDARY_REQUIRES_VERIFICATION without guessing ward
            c_near, r_near = self._post('/api/issues', {
                'title': 'Border pothole',
                'description': 'Near ward dividing street',
                'city': 'Kakinada',
                'street': 'Border Road',
                'department': 'roads',
                'lat': w12_edge_lat,
                'lng': w12_lng,
                'gpsAccuracy': 15.0
            }, headers={'Authorization': f'Bearer {self.tok_citizen}'})
            self.assertEqual(c_near, 200)
            self.assertIsNone(r_near['issue']['wardNumber'])
            self.assertIsNone(r_near['issue']['corporatorName'])
            self.assertEqual(r_near['issue']['wardIdentificationStatus'], 'NEAR_BOUNDARY_REQUIRES_VERIFICATION')
        finally:
            kakinada_gis.WARD_66_BOUNDARY_PATH = orig_ward_path
            kakinada_gis.reset_gis_caches()
            try:
                os.remove(tmp_gj.name)
            except Exception:
                pass

    def test_10_gazette_reference_and_spatial_crs_validation(self):
        # Verify official Oct 21, 2026 AP Gazette reference covers all 66 wards
        gref = kakinada_gis.load_gazette_reference()
        self.assertEqual(len(gref), 66)
        for w in range(1, 67):
            self.assertIn(w, gref)
            for d in ('north', 'east', 'south', 'west'):
                self.assertTrue(len(gref[w].get(d, '').strip()) > 10, f"Ward {w} missing {d} Gazette text")

        c, res = self._get('/api/kakinada/representatives')
        self.assertEqual(c, 200)
        self.assertTrue(res['boundaryStatus']['gazetteReferenceLoaded'])
        w27 = [x for x in res['corporators'] if x['ward_number'] == 27][0]
        self.assertIn('46P', w27['blocks'])
        self.assertIn('Jagannadhapuram Main Road', w27['gazetteBoundaries']['north'])

        # Reject 66-ward GeoJSON whose polygons lie outside Kakinada / wrong city (e.g., Delhi)
        wrong_city_66 = {
            "type": "FeatureCollection",
            "features": [
                {
                    "type": "Feature",
                    "properties": {"ward_number": i},
                    "geometry": {"type": "Polygon", "coordinates": [[[77.10, 28.60], [77.12, 28.60], [77.12, 28.62], [77.10, 28.62], [77.10, 28.60]]]}
                }
                for i in range(1, 67)
            ]
        }
        val_wrong = kakinada_gis.validate_66_ward_geojson(wrong_city_66)
        self.assertFalse(val_wrong['valid'])
        self.assertIn('outside Kakinada', val_wrong['reason'])


if __name__ == '__main__':
    unittest.main(verbosity=2)
