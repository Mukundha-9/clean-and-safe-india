"""
Smart Civic Connect — Independent Electricity Department Management Portal
Module: electricity_module.py

Implements:
1. Relational SQLite schema for City -> Division -> Section -> Ward -> Feeder/Transformer -> Pole -> Household hierarchy.
2. Independent 5-role Electricity Department RBAC hierarchy:
   - ELEC_ADMIN (City-wide Electricity Administrator)
   - ELEC_DIVISION_OFFICER (Division-scoped monitoring & oversight)
   - ELEC_SECTION_OFFICER (Section/Ward operations, lineman dispatch & verification)
   - ELEC_LINEMAN (Individual field technician — assigned poles & tasks only)
   - ELEC_CONTROL_OP (Outage monitoring & household notifications)
3. Unique pole identification registry (e.g. KKD-W01-P001), pole health conditions, preventive maintenance,
   transformer tracking, lineman workload & verification workflows.
4. Power Outage Management (Planned maintenance vs emergency failures) & multi-channel household notifications
   (In-App live delivery + Email when configured + clearly labeled DEMO preview for SMS/WhatsApp).
5. Outage Analytics computed directly from SQLite operational & demonstration records.
"""

import csv
import io
import json
import os
import secrets
import time
from datetime import datetime, timedelta, timezone as dt_timezone

import official_directory

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = dt_timezone(timedelta(hours=5, minutes=30), name="IST")

ELEC_ROLES = (
    'ELEC_ADMIN',
    'ELEC_DIVISION_OFFICER',
    'ELEC_SECTION_OFFICER',
    'ELEC_LINEMAN',
    'ELEC_CONTROL_OP',
)

POLE_CONDITIONS = (
    'Healthy',
    'Inspection Required',
    'Maintenance Required',
    'Critical',
    'Under Repair',
)

TASK_STATUSES = (
    'ASSIGNED',
    'ACCEPTED',
    'IN_PROGRESS',
    'SUPPORT_REQUESTED',
    'WORK_COMPLETED',
    'VERIFIED',
)

OUTAGE_CATEGORIES = (
    'Planned maintenance',
    'Emergency power failure',
    'Transformer fault',
    'Distribution line fault',
    'Damaged electricity pole',
    'Cable fault',
    'Localized supply interruption',
)

OUTAGE_STATUSES = (
    'SCHEDULED',
    'ACTIVE',
    'RESTORATION_IN_PROGRESS',
    'RESOLVED',
)


def now_ms() -> int:
    return int(time.time() * 1000)


def fmt_ist(epoch_ms) -> str:
    if not epoch_ms:
        return ''
    try:
        dt = datetime.fromtimestamp(int(epoch_ms) / 1000.0, tz=IST)
        return dt.strftime('%Y-%m-%d %I:%M %p IST')
    except Exception:
        return ''


def init_electricity_schema(conn, hash_password_fn):
    """Creates additive relational tables and seeds honest labeled Municipal Electricity demonstration data."""
    cur = conn.cursor()

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_user_profiles (
            userEmail TEXT PRIMARY KEY COLLATE NOCASE,
            elecRole TEXT NOT NULL CHECK(elecRole IN ('ELEC_ADMIN', 'ELEC_DIVISION_OFFICER', 'ELEC_SECTION_OFFICER', 'ELEC_LINEMAN', 'ELEC_CONTROL_OP')),
            allowedRolesJson TEXT,
            divisionId TEXT,
            sectionId TEXT,
            wardNumbersJson TEXT,
            linemanCode TEXT,
            designationTitle TEXT,
            isActive INTEGER NOT NULL DEFAULT 1,
            createdAt INTEGER NOT NULL
        )
    ''')
    try:
        cur.execute('ALTER TABLE electricity_user_profiles ADD COLUMN allowedRolesJson TEXT')
    except Exception:
        pass

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_divisions (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            nameTe TEXT,
            city TEXT NOT NULL DEFAULT 'Municipal Corporation',
            headOfficer TEXT,
            wardRangeLabel TEXT,
            isDemo INTEGER NOT NULL DEFAULT 1,
            createdAt INTEGER NOT NULL
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_sections (
            id TEXT PRIMARY KEY,
            divisionId TEXT NOT NULL,
            name TEXT NOT NULL,
            nameTe TEXT,
            wardNumbersJson TEXT NOT NULL,
            sectionOfficerName TEXT,
            substationName TEXT,
            isDemo INTEGER NOT NULL DEFAULT 1,
            createdAt INTEGER NOT NULL,
            FOREIGN KEY(divisionId) REFERENCES electricity_divisions(id)
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_feeders (
            id TEXT PRIMARY KEY,
            feederCode TEXT UNIQUE NOT NULL,
            sectionId TEXT NOT NULL,
            divisionId TEXT NOT NULL,
            substationName TEXT NOT NULL,
            name TEXT NOT NULL,
            voltageKv TEXT NOT NULL DEFAULT '33/11 KV',
            operationalStatus TEXT NOT NULL DEFAULT 'ACTIVE',
            isDemo INTEGER NOT NULL DEFAULT 1,
            createdAt INTEGER NOT NULL,
            FOREIGN KEY(sectionId) REFERENCES electricity_sections(id),
            FOREIGN KEY(divisionId) REFERENCES electricity_divisions(id)
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_transformers (
            id TEXT PRIMARY KEY,
            transformerCode TEXT UNIQUE NOT NULL,
            feederId TEXT NOT NULL,
            sectionId TEXT NOT NULL,
            divisionId TEXT NOT NULL,
            wardNumber INTEGER NOT NULL,
            location TEXT NOT NULL,
            capacityKva INTEGER NOT NULL DEFAULT 250,
            reportedFaultsCount INTEGER NOT NULL DEFAULT 0,
            operationalStatus TEXT NOT NULL DEFAULT 'Operational',
            conditionNotes TEXT,
            lastMaintenanceAt INTEGER,
            isDemo INTEGER NOT NULL DEFAULT 1,
            createdAt INTEGER NOT NULL,
            FOREIGN KEY(feederId) REFERENCES electricity_feeders(id),
            FOREIGN KEY(sectionId) REFERENCES electricity_sections(id)
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_poles (
            id TEXT PRIMARY KEY,
            poleCode TEXT UNIQUE NOT NULL,
            wardNumber INTEGER NOT NULL,
            sectionId TEXT NOT NULL,
            divisionId TEXT NOT NULL,
            feederId TEXT NOT NULL,
            transformerId TEXT NOT NULL,
            locationLabel TEXT NOT NULL,
            lat REAL,
            lng REAL,
            conditionStatus TEXT NOT NULL DEFAULT 'Healthy' CHECK(conditionStatus IN ('Healthy', 'Inspection Required', 'Maintenance Required', 'Critical', 'Under Repair')),
            faultStatus TEXT NOT NULL DEFAULT 'No Active Fault',
            lastInspectionAt INTEGER,
            assignedLinemanEmail TEXT COLLATE NOCASE,
            assignedLinemanName TEXT,
            serviceAreaRef TEXT,
            isDemo INTEGER NOT NULL DEFAULT 1,
            createdAt INTEGER NOT NULL,
            FOREIGN KEY(sectionId) REFERENCES electricity_sections(id),
            FOREIGN KEY(transformerId) REFERENCES electricity_transformers(id)
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_elec_poles_ward ON electricity_poles(wardNumber, sectionId, divisionId)')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_lineman_tasks (
            id TEXT PRIMARY KEY,
            poleId TEXT NOT NULL,
            poleCode TEXT NOT NULL,
            transformerId TEXT,
            sectionId TEXT NOT NULL,
            divisionId TEXT NOT NULL,
            wardNumber INTEGER NOT NULL,
            locationLabel TEXT NOT NULL,
            title TEXT NOT NULL,
            description TEXT NOT NULL,
            faultType TEXT NOT NULL DEFAULT 'Maintenance Request',
            priority TEXT NOT NULL DEFAULT 'medium' CHECK(priority IN ('low', 'medium', 'high', 'critical')),
            status TEXT NOT NULL DEFAULT 'ASSIGNED' CHECK(status IN ('ASSIGNED', 'ACCEPTED', 'IN_PROGRESS', 'SUPPORT_REQUESTED', 'WORK_COMPLETED', 'VERIFIED')),
            assignedToEmail TEXT NOT NULL COLLATE NOCASE,
            assignedToName TEXT NOT NULL,
            assignedByEmail TEXT COLLATE NOCASE,
            assignedByName TEXT,
            citizenIssueId TEXT,
            beforePhoto TEXT,
            afterPhoto TEXT,
            completionNotes TEXT,
            supportRequestNotes TEXT,
            verificationNotes TEXT,
            assignedAt INTEGER NOT NULL,
            acceptedAt INTEGER,
            completedAt INTEGER,
            verifiedAt INTEGER,
            verifiedByEmail TEXT,
            slaDeadlineAt INTEGER,
            createdAt INTEGER NOT NULL,
            FOREIGN KEY(poleId) REFERENCES electricity_poles(id)
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_elec_tasks_lineman ON electricity_lineman_tasks(assignedToEmail, status, wardNumber)')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_maintenance_history (
            id TEXT PRIMARY KEY,
            poleId TEXT,
            poleCode TEXT,
            transformerId TEXT,
            taskId TEXT,
            wardNumber INTEGER,
            actionType TEXT NOT NULL,
            conditionBefore TEXT,
            conditionAfter TEXT,
            performedBy TEXT NOT NULL,
            notes TEXT,
            photoUrl TEXT,
            createdAt INTEGER NOT NULL
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_elec_maint_pole ON electricity_maintenance_history(poleId, createdAt)')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_outages (
            id TEXT PRIMARY KEY,
            outageRef TEXT UNIQUE NOT NULL,
            divisionId TEXT NOT NULL,
            sectionId TEXT NOT NULL,
            wardNumber INTEGER NOT NULL,
            affectedArea TEXT NOT NULL,
            feederId TEXT,
            transformerId TEXT,
            relatedPoleCodes TEXT,
            reason TEXT NOT NULL,
            category TEXT NOT NULL CHECK(category IN ('Planned maintenance', 'Emergency power failure', 'Transformer fault', 'Distribution line fault', 'Damaged electricity pole', 'Cable fault', 'Localized supply interruption')),
            isPlanned INTEGER NOT NULL DEFAULT 0,
            startTime INTEGER NOT NULL,
            estimatedRestoration INTEGER NOT NULL,
            actualRestoration INTEGER,
            responsibleOfficer TEXT NOT NULL,
            assignedTeam TEXT,
            status TEXT NOT NULL DEFAULT 'ACTIVE' CHECK(status IN ('SCHEDULED', 'ACTIVE', 'RESTORATION_IN_PROGRESS', 'RESOLVED')),
            createdByEmail TEXT,
            createdAt INTEGER NOT NULL,
            isDemo INTEGER NOT NULL DEFAULT 1
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_elec_outages_ward ON electricity_outages(wardNumber, status, isPlanned)')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_households (
            id TEXT PRIMARY KEY,
            serviceAreaRef TEXT NOT NULL,
            wardNumber INTEGER NOT NULL,
            sectionId TEXT NOT NULL,
            poleId TEXT,
            consumerCount INTEGER NOT NULL DEFAULT 25,
            channelsJson TEXT NOT NULL,
            isDemo INTEGER NOT NULL DEFAULT 1,
            createdAt INTEGER NOT NULL
        )
    ''')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_outage_notifications (
            id TEXT PRIMARY KEY,
            outageId TEXT NOT NULL,
            outageRef TEXT,
            wardNumber INTEGER NOT NULL,
            affectedArea TEXT NOT NULL,
            outageType TEXT NOT NULL,
            reason TEXT NOT NULL,
            startTime INTEGER NOT NULL,
            expectedRestoration INTEGER NOT NULL,
            latestUpdate TEXT NOT NULL,
            complaintRef TEXT,
            channelsJson TEXT NOT NULL,
            deliverySummaryJson TEXT NOT NULL,
            isSimulatedDemo INTEGER NOT NULL DEFAULT 1,
            createdByName TEXT NOT NULL,
            createdAt INTEGER NOT NULL,
            FOREIGN KEY(outageId) REFERENCES electricity_outages(id)
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_elec_notif_ward ON electricity_outage_notifications(wardNumber, createdAt)')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS electricity_audit_logs (
            id TEXT PRIMARY KEY,
            entityType TEXT NOT NULL,
            entityId TEXT NOT NULL,
            divisionId TEXT,
            sectionId TEXT,
            wardNumber INTEGER,
            actorEmail TEXT,
            actorRole TEXT,
            actionType TEXT NOT NULL,
            details TEXT,
            createdAt INTEGER NOT NULL
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_elec_audit_ts ON electricity_audit_logs(createdAt)')

    conn.commit()
    seed_electricity_data(conn, hash_password_fn)


def seed_electricity_data(conn, hash_password_fn):
    """Idempotently seeds Electricity 5-role accounts & labeled demonstration infrastructure."""
    cur = conn.cursor()
    ts = now_ms()
    demo_pw = hash_password_fn('KmcDemo@2026')

    # Clean removal of deprecated Grid test user if created previously
    cur.execute("DELETE FROM sessions WHERE LOWER(TRIM(email)) IN ('grid@kakinadamc.gov.in', 'grid@municipality.gov.in')")
    cur.execute("DELETE FROM users WHERE LOWER(TRIM(email)) IN ('grid@kakinadamc.gov.in', 'grid@municipality.gov.in') AND department = 'grid'")

    accounts = [
        ('elec.admin@municipality.gov.in', 'user-elec-admin', 'K. Narasimha Murthy (Electricity Admin)', 'ELEC_ADMIN', list(ELEC_ROLES), 'DIV-KKD-NORTH', 'SEC-KKD-MKT', list(range(1, 67)), 'ELC-ADM-01', 'Superintending Engineer — City Electricity Department', 'EA', 'ALL'),
        ('elec.div1@municipality.gov.in', 'user-elec-div1', 'M. Padmavathi (Division 1 Officer)', 'ELEC_DIVISION_OFFICER', ['ELEC_DIVISION_OFFICER'], 'DIV-KKD-NORTH', None, list(range(1, 34)), 'ELC-DIV-01', 'Divisional Engineer — North Division', 'D1', 'Wards 1-33'),
        ('elec.sec12@municipality.gov.in', 'user-elec-sec12', 'V. Satyanarayana (Section 12 Officer)', 'ELEC_SECTION_OFFICER', ['ELEC_SECTION_OFFICER'], 'DIV-KKD-NORTH', 'SEC-KKD-MKT', [11, 12, 13, 14, 15, 16, 17, 18, 19, 20], 'ELC-SEC-12', 'Assistant Engineer — Market & Gandhi Nagar Section', 'S2', 'Ward 12'),
        ('lineman.ramesh@municipality.gov.in', 'user-elec-lm1', 'R. Ramesh Kumar (Lineman L1)', 'ELEC_LINEMAN', ['ELEC_LINEMAN'], 'DIV-KKD-NORTH', 'SEC-KKD-MKT', [11, 12, 13, 14], 'ELC-LM-101', 'Field Lineman Technician — Market Section', 'LR', 'Ward 12'),
        ('lineman.suresh@municipality.gov.in', 'user-elec-lm2', 'P. Suresh Babu (Lineman L2)', 'ELEC_LINEMAN', ['ELEC_LINEMAN'], 'DIV-KKD-NORTH', 'SEC-KKD-SARP', [1, 2, 3, 14, 27], 'ELC-LM-102', 'Senior Lineman Technician — Sarpavaram & Campus', 'LS', 'Ward 1'),
        ('elec.control@municipality.gov.in', 'user-elec-ctrl', 'A. Swathi (24x7 Control Room Operator)', 'ELEC_CONTROL_OP', ['ELEC_CONTROL_OP'], None, None, list(range(1, 67)), 'ELC-CTL-01', 'Electricity Control Room & Outage Broadcast Desk', 'EC', 'ALL'),
    ]

    for email, uid, name, role, allowed_r, div_id, sec_id, wards_l, off_id, title, avatar, jur_ward in accounts:
        cur.execute('''
            INSERT OR IGNORE INTO users (
                email, id, name, password, department, roleTitle, officialId, avatar,
                civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard,
                profileCompleted, mustResetPassword, provisionedBy
            ) VALUES (?, ?, ?, ?, 'electricity', ?, ?, ?, 0, 0, ?, 'Andhra Pradesh', 'Municipal Corporation', ?, 1, 0, 'DEMO_QUICKFILL_ACTIVE')
        ''', (email, uid, name, demo_pw, title, off_id, avatar, ts, jur_ward))

        cur.execute('''
            INSERT OR IGNORE INTO electricity_user_profiles (
                userEmail, elecRole, allowedRolesJson, divisionId, sectionId, wardNumbersJson, linemanCode, designationTitle, isActive, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        ''', (email, role, json.dumps(allowed_r), div_id, sec_id, json.dumps(wards_l), off_id, title, ts))
        # Ensure single-login multi-role admin profile stays upgraded on existing DBs
        if email == 'elec.admin@municipality.gov.in':
            cur.execute('''
                UPDATE electricity_user_profiles
                SET allowedRolesJson = ?, divisionId = COALESCE(divisionId, 'DIV-KKD-NORTH'), sectionId = COALESCE(sectionId, 'SEC-KKD-MKT')
                WHERE LOWER(TRIM(userEmail)) = 'elec.admin@municipality.gov.in'
            ''', (json.dumps(allowed_r),))

    # Divisions
    for did, dname, dte, head, wrange in (
        ('DIV-KKD-NORTH', 'North & Coastal Division (Demo)', 'ఉత్తర & తీరప్రాంత డివిజన్ (డెమో)', 'M. Padmavathi (DE)', 'Wards 1–33'),
        ('DIV-KKD-SOUTH', 'Central & Port Division (Demo)', 'సెంట్రల్ & పోర్ట్ డివిజన్ (డెమో)', 'S. Raghavendra (DE)', 'Wards 34–66'),
    ):
        cur.execute('''
            INSERT OR IGNORE INTO electricity_divisions (id, name, nameTe, city, headOfficer, wardRangeLabel, isDemo, createdAt)
            VALUES (?, ?, ?, 'Municipal Corporation', ?, ?, 1, ?)
        ''', (did, dname, dte, head, wrange, ts))

    # Sections (Real-World 66-Ward Coverage)
    sections = [
        ('SEC-KKD-SARP', 'DIV-KKD-NORTH', 'Sarpavaram Junction Section (Demo)', 'సర్పవరం సెక్షన్', list(range(1, 11)), 'K. Subba Rao (AE)', '33/11 KV Sarpavaram SS (Demo)'),
        ('SEC-KKD-MKT', 'DIV-KKD-NORTH', 'Market & Gandhi Nagar Section (Demo)', 'మార్కెట్ & గాంధీ నగర్ సెక్షన్', list(range(11, 21)), 'V. Satyanarayana (AE)', '33/11 KV Main SS (Demo)'),
        ('SEC-KKD-BHN', 'DIV-KKD-NORTH', 'Bhanugudi & Cinema Road Section (Demo)', 'భానుగుడి సెక్షన్', list(range(21, 28)), 'R. Sireesha (AE)', '33/11 KV Bhanugudi SS (Demo)'),
        ('SEC-KKD-SUR', 'DIV-KKD-NORTH', 'Suryaraopeta & Boat Club Section (Demo)', 'సూర్యారావుపేట సెక్షన్', list(range(28, 34)), 'M. Venkateswarlu (AE)', '33/11 KV Suryaraopet SS (Demo)'),
        ('SEC-KKD-JAG', 'DIV-KKD-SOUTH', 'Jagannaickpur & Port Section (Demo)', 'జగన్నాథపురం & పోర్ట్ సెక్షన్', list(range(34, 51)), 'D. Prasad (AE)', '33/11 KV Port Feeder SS (Demo)'),
        ('SEC-KKD-TUR', 'DIV-KKD-SOUTH', 'Turangi & Indrapalem Coastal Section (Demo)', 'తురంగి & ఇంద్రపాలెం సెక్షన్', list(range(51, 67)), 'S. Lakshmi Narayana (AE)', '33/11 KV Turangi Ring Main SS (Demo)'),
    ]
    for sid, did, sname, ste, wnums, sofficer, ss in sections:
        cur.execute('''
            INSERT OR IGNORE INTO electricity_sections (id, divisionId, name, nameTe, wardNumbersJson, sectionOfficerName, substationName, isDemo, createdAt)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
        ''', (sid, did, sname, ste, json.dumps(wnums), sofficer, ss, ts))

    # Feeders (Real-World Substation Express & Ring Main Feeders)
    feeders = [
        ('FDR-KKD-01', 'KKD-F11-SARP', 'SEC-KKD-SARP', 'DIV-KKD-NORTH', '33/11 KV Sarpavaram SS (Demo)', 'Feeder 01 — Sarpavaram Residential (Demo)', '11 KV', 'ACTIVE'),
        ('FDR-KKD-02', 'KKD-F12-MKT', 'SEC-KKD-MKT', 'DIV-KKD-NORTH', '33/11 KV Main SS (Demo)', 'Feeder 02 — Main Road & Market Zone (Demo)', '11 KV', 'FAULT_REPORTED'),
        ('FDR-KKD-03', 'KKD-F14-BHN', 'SEC-KKD-BHN', 'DIV-KKD-NORTH', '33/11 KV Bhanugudi SS (Demo)', 'Feeder 03 — Bhanugudi & College Corridor (Demo)', '11 KV', 'ACTIVE'),
        ('FDR-KKD-04', 'KKD-F36-PORT', 'SEC-KKD-JAG', 'DIV-KKD-SOUTH', '33/11 KV Port Feeder SS (Demo)', 'Feeder 04 — Jagannaickpur & Industrial (Demo)', '11 KV', 'ACTIVE'),
        ('FDR-KKD-05', 'KKD-F05-RAMN', 'SEC-KKD-SARP', 'DIV-KKD-NORTH', '33/11 KV Sarpavaram SS (Demo)', 'Feeder 05 — Ramanayyapeta APSEB Colony (Demo)', '11 KV', 'ACTIVE'),
        ('FDR-KKD-06', 'KKD-F28-SURY', 'SEC-KKD-SUR', 'DIV-KKD-NORTH', '33/11 KV Suryaraopet SS (Demo)', 'Feeder 06 — Suryaraopeta & Collectorate Spur (Demo)', '11 KV', 'MAINTENANCE_SCHEDULED'),
        ('FDR-KKD-07', 'KKD-F42-JAG', 'SEC-KKD-JAG', 'DIV-KKD-SOUTH', '33/11 KV Port Feeder SS (Demo)', 'Feeder 07 — Salt Creek & Fisheries Jetty (Demo)', '11 KV', 'ACTIVE'),
        ('FDR-KKD-08', 'KKD-F58-TUR', 'SEC-KKD-TUR', 'DIV-KKD-SOUTH', '33/11 KV Turangi Ring Main SS (Demo)', 'Feeder 08 — Turangi & NH-216 Bypass (Demo)', '33/11 KV', 'FAULT_REPORTED'),
    ]
    for fid, fcode, sid, did, ss, fname, kv, st in feeders:
        cur.execute('''
            INSERT OR IGNORE INTO electricity_feeders (id, feederCode, sectionId, divisionId, substationName, name, voltageKv, operationalStatus, isDemo, createdAt)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        ''', (fid, fcode, sid, did, ss, fname, kv, st, ts))

    # Transformers (Real-World Municipal Distribution Inventory - NO fabricated SCADA readings)
    transformers = [
        ('TRF-KKD-W01-01', 'DTR-KKD-W01-01', 'FDR-KKD-01', 'SEC-KKD-SARP', 'DIV-KKD-NORTH', 1, 'Ward 1 Sarpavaram Main Line (Demo Record)', 250, 0, 'Operational', 'Scheduled preventive inspection due this month', ts - 35 * 86400 * 1000),
        ('TRF-KKD-W02-01', 'DTR-KKD-W02-01', 'FDR-KKD-05', 'SEC-KKD-SARP', 'DIV-KKD-NORTH', 2, 'Ward 2 Ramanayyapeta Cross (Demo Record)', 160, 0, 'Operational', 'Standard distribution unit', ts - 22 * 86400 * 1000),
        ('TRF-KKD-W05-01', 'DTR-KKD-W05-01', 'FDR-KKD-05', 'SEC-KKD-SARP', 'DIV-KKD-NORTH', 5, 'Ward 5 Madhava Nagar Park Transformer (Demo Record)', 250, 1, 'Operational', 'Silica gel breather refreshed', ts - 14 * 86400 * 1000),
        ('TRF-KKD-W12-01', 'DTR-KKD-W12-01', 'FDR-KKD-02', 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 12, 'Ward 12 Market Commercial Gate (Demo Record)', 315, 2, 'Inspection Required', 'Repeated spark & jumper wear logged', ts - 12 * 86400 * 1000),
        ('TRF-KKD-W12-02', 'DTR-KKD-W12-02', 'FDR-KKD-02', 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 12, 'Ward 12 Gandhi Nagar Junction (Demo Record)', 250, 1, 'Operational', 'Driver relay replaced cleanly', ts - 5 * 86400 * 1000),
        ('TRF-KKD-W14-01', 'DTR-KKD-W14-01', 'FDR-KKD-03', 'SEC-KKD-BHN', 'DIV-KKD-NORTH', 14, 'Ward 14 College Gate Road (Demo Record)', 250, 1, 'Maintenance Completed', 'Bushing oil topped up during shutdown', ts - 3 * 86400 * 1000),
        ('TRF-KKD-W22-01', 'DTR-KKD-W22-01', 'FDR-KKD-03', 'SEC-KKD-BHN', 'DIV-KKD-NORTH', 22, 'Ward 22 Bhanugudi Flyover South (Demo Record)', 500, 1, 'Operational', 'Commercial load bank balanced', ts - 9 * 86400 * 1000),
        ('TRF-KKD-W28-01', 'DTR-KKD-W28-01', 'FDR-KKD-06', 'SEC-KKD-SUR', 'DIV-KKD-NORTH', 28, 'Ward 28 Suryaraopeta Boat Club Gate (Demo Record)', 315, 1, 'Inspection Required', 'HT bushing insulator cleaning scheduled', ts - 28 * 86400 * 1000),
        ('TRF-KKD-W36-01', 'DTR-KKD-W36-01', 'FDR-KKD-04', 'SEC-KKD-JAG', 'DIV-KKD-SOUTH', 36, 'Ward 36 Jagannaickpur Bridge Approach (Demo Record)', 315, 0, 'Operational', 'Routine coastal corrosion check passed', ts - 18 * 86400 * 1000),
        ('TRF-KKD-W42-01', 'DTR-KKD-W42-01', 'FDR-KKD-07', 'SEC-KKD-JAG', 'DIV-KKD-SOUTH', 42, 'Ward 42 Fisheries Harbour Road (Demo Record)', 250, 2, 'Maintenance Required', 'Saline rust inhibitor coating needed on AB switch', ts - 41 * 86400 * 1000),
        ('TRF-KKD-W58-01', 'DTR-KKD-W58-01', 'FDR-KKD-08', 'SEC-KKD-TUR', 'DIV-KKD-SOUTH', 58, 'Ward 58 Turangi Bypass Commercial Yard (Demo Record)', 500, 2, 'Critical', 'LT underground cable riser sleeve overheating reported', ts - 6 * 86400 * 1000),
        ('TRF-KKD-W62-01', 'DTR-KKD-W62-01', 'FDR-KKD-08', 'SEC-KKD-TUR', 'DIV-KKD-SOUTH', 62, 'Ward 62 Indrapalem Lock Road (Demo Record)', 160, 0, 'Operational', 'Healthy pole-mounted DTR', ts - 20 * 86400 * 1000),
    ]
    for tid, tcode, fid, sid, did, wno, loc, kva, fcnt, opst, cnotes, lm_at in transformers:
        cur.execute('''
            INSERT OR IGNORE INTO electricity_transformers (
                id, transformerCode, feederId, sectionId, divisionId, wardNumber, location,
                capacityKva, reportedFaultsCount, operationalStatus, conditionNotes, lastMaintenanceAt, isDemo, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        ''', (tid, tcode, fid, sid, did, wno, loc, kva, fcnt, opst, cnotes, lm_at, ts))

    # Electricity Poles with unique IDs (KKD-WXX-PXXX) across Wards 1-66
    poles = [
        ('POLE-KKD-W01-P001', 'KKD-W01-P001', 1, 'SEC-KKD-SARP', 'DIV-KKD-NORTH', 'FDR-KKD-01', 'TRF-KKD-W01-01', 'Sarpavaram Junction Road (Demo Pole)', 16.9891, 82.2475, 'Inspection Required', 'Planned insulator preventive inspection', ts - 45 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W01-A'),
        ('POLE-KKD-W01-P002', 'KKD-W01-P002', 1, 'SEC-KKD-SARP', 'DIV-KKD-NORTH', 'FDR-KKD-01', 'TRF-KKD-W01-01', 'Sarpavaram Temple Lane (Demo Pole)', 16.9882, 82.2461, 'Healthy', 'No Active Fault', ts - 15 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W01-B'),
        ('POLE-KKD-W02-P001', 'KKD-W02-P001', 2, 'SEC-KKD-SARP', 'DIV-KKD-NORTH', 'FDR-KKD-05', 'TRF-KKD-W02-01', 'Ramanayyapeta Cross Street (Demo Pole)', 16.9810, 82.2389, 'Healthy', 'No Active Fault', ts - 20 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W02-A'),
        ('POLE-KKD-W05-P001', 'KKD-W05-P001', 5, 'SEC-KKD-SARP', 'DIV-KKD-NORTH', 'FDR-KKD-05', 'TRF-KKD-W05-01', 'Madhava Nagar Main Gate (Demo Pole)', 16.9762, 82.2405, 'Healthy', 'No Active Fault', ts - 14 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W05-A'),
        ('POLE-KKD-W11-P001', 'KKD-W11-P001', 11, 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 'FDR-KKD-02', 'TRF-KKD-W12-01', 'Lake View East Avenue (Demo Pole)', 16.9665, 82.2442, 'Healthy', 'No Active Fault', ts - 10 * 86400 * 1000, 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'SA-KKD-W11-A'),
        ('POLE-KKD-W12-P001', 'KKD-W12-P001', 12, 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 'FDR-KKD-02', 'TRF-KKD-W12-01', 'Ward 12 Market Gate Corner (Demo Pole)', 16.9608, 82.2428, 'Critical', 'Low-hanging conductor & jumper flashover', ts - 60 * 86400 * 1000, 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'SA-KKD-W12-MKT'),
        ('POLE-KKD-W12-P002', 'KKD-W12-P002', 12, 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 'FDR-KKD-02', 'TRF-KKD-W12-02', 'Gandhi Nagar Junction Lamp Post (Demo Pole)', 16.9642, 82.2385, 'Healthy', 'LED luminaire restored cleanly', ts - 1 * 86400 * 1000, 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'SA-KKD-W12-GND'),
        ('POLE-KKD-W12-P003', 'KKD-W12-P003', 12, 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 'FDR-KKD-02', 'TRF-KKD-W12-02', 'Market Road North Sub-span (Demo Pole)', 16.9621, 82.2412, 'Maintenance Required', 'Bracket loosening & stay-wire tension low', ts - 40 * 86400 * 1000, 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'SA-KKD-W12-MKT'),
        ('POLE-KKD-W14-P001', 'KKD-W14-P001', 14, 'SEC-KKD-BHN', 'DIV-KKD-NORTH', 'FDR-KKD-03', 'TRF-KKD-W14-01', 'Bhanugudi College Road Span (Demo Pole)', 16.9531, 82.2348, 'Under Repair', 'Replacing cracked porcelain pin insulator', ts - 8 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W14-A'),
        ('POLE-KKD-W18-P001', 'KKD-W18-P001', 18, 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 'FDR-KKD-02', 'TRF-KKD-W12-02', 'Main Road Municipal Complex Post (Demo Pole)', 16.9598, 82.2401, 'Healthy', 'No Active Fault', ts - 11 * 86400 * 1000, 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'SA-KKD-W18-A'),
        ('POLE-KKD-W22-P001', 'KKD-W22-P001', 22, 'SEC-KKD-BHN', 'DIV-KKD-NORTH', 'FDR-KKD-03', 'TRF-KKD-W22-01', 'Bhanugudi Junction North Tower (Demo Pole)', 16.9554, 82.2369, 'Healthy', 'No Active Fault', ts - 9 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W22-A'),
        ('POLE-KKD-W27-P001', 'KKD-W27-P001', 27, 'SEC-KKD-BHN', 'DIV-KKD-NORTH', 'FDR-KKD-03', 'TRF-KKD-W14-01', 'Cinema Road Ward 27 Feeder Pole (Demo Pole)', 16.9482, 82.2321, 'Healthy', 'No Active Fault', ts - 12 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W27-A'),
        ('POLE-KKD-W28-P001', 'KKD-W28-P001', 28, 'SEC-KKD-SUR', 'DIV-KKD-NORTH', 'FDR-KKD-06', 'TRF-KKD-W28-01', 'Suryaraopeta Park Corner Pole (Demo Pole)', 16.9502, 82.2451, 'Inspection Required', 'Insulator dust & earthing check pending', ts - 30 * 86400 * 1000, 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'SA-KKD-W28-A'),
        ('POLE-KKD-W33-P001', 'KKD-W33-P001', 33, 'SEC-KKD-SUR', 'DIV-KKD-NORTH', 'FDR-KKD-06', 'TRF-KKD-W28-01', 'Collectorate South Boundary Pole (Demo Pole)', 16.9465, 82.2419, 'Healthy', 'No Active Fault', ts - 17 * 86400 * 1000, 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'SA-KKD-W33-A'),
        ('POLE-KKD-W36-P001', 'KKD-W36-P001', 36, 'SEC-KKD-JAG', 'DIV-KKD-SOUTH', 'FDR-KKD-04', 'TRF-KKD-W36-01', 'Jagannaickpur Canal Bank Span (Demo Pole)', 16.9355, 82.2280, 'Healthy', 'No Active Fault', ts - 18 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W36-A'),
        ('POLE-KKD-W42-P001', 'KKD-W42-P001', 42, 'SEC-KKD-JAG', 'DIV-KKD-SOUTH', 'FDR-KKD-07', 'TRF-KKD-W42-01', 'Port Gate Coastal High-Mast Pole (Demo Pole)', 16.9312, 82.2535, 'Maintenance Required', 'Coastal cross-arm hardware oxidation detected', ts - 38 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W42-A'),
        ('POLE-KKD-W50-P001', 'KKD-W50-P001', 50, 'SEC-KKD-JAG', 'DIV-KKD-SOUTH', 'FDR-KKD-07', 'TRF-KKD-W42-01', 'Chinthaluru Bridge Road Span (Demo Pole)', 16.9295, 82.2388, 'Healthy', 'No Active Fault', ts - 16 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W50-A'),
        ('POLE-KKD-W58-P001', 'KKD-W58-P001', 58, 'SEC-KKD-TUR', 'DIV-KKD-SOUTH', 'FDR-KKD-08', 'TRF-KKD-W58-01', 'Turangi Bypass Commercial Sub-Pole (Demo Pole)', 16.9244, 82.2141, 'Critical', 'UG cable riser lug overheating & phase drop', ts - 6 * 86400 * 1000, 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'SA-KKD-W58-A'),
        ('POLE-KKD-W62-P001', 'KKD-W62-P001', 62, 'SEC-KKD-TUR', 'DIV-KKD-SOUTH', 'FDR-KKD-08', 'TRF-KKD-W62-01', 'Indrapalem Bridge Approach Pole (Demo Pole)', 16.9390, 82.2102, 'Healthy', 'No Active Fault', ts - 20 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W62-A'),
        ('POLE-KKD-W66-P001', 'KKD-W66-P001', 66, 'SEC-KKD-TUR', 'DIV-KKD-SOUTH', 'FDR-KKD-08', 'TRF-KKD-W62-01', 'Vakalapudi Industrial Corner Post (Demo Pole)', 16.9941, 82.2591, 'Healthy', 'No Active Fault', ts - 21 * 86400 * 1000, 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'SA-KKD-W66-A'),
    ]
    for p in poles:
        cur.execute('''
            INSERT OR IGNORE INTO electricity_poles (
                id, poleCode, wardNumber, sectionId, divisionId, feederId, transformerId,
                locationLabel, lat, lng, conditionStatus, faultStatus, lastInspectionAt,
                assignedLinemanEmail, assignedLinemanName, serviceAreaRef, isDemo, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?)
        ''', (*p, ts))

    # Lineman Assignments (Real-World Municipal Field Operations)
    tasks = [
        ('ETSK-2026-001', 'POLE-KKD-W12-P001', 'KKD-W12-P001', 'TRF-KKD-W12-01', 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 12, 'Ward 12 Market Gate Corner (Demo Pole)', 'Replace arcing jumper & elevate 11KV span on KKD-W12-P001', 'Isolate 11KV jumper arc hazard at Ward 12 Market Gate Corner pole and secure conductor.', 'Broken Wire / Arcing Span', 'critical', 'IN_PROGRESS', 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'elec.sec12@municipality.gov.in', 'V. Satyanarayana (Section 12 Officer)', ts - 5 * 3600 * 1000, ts - 4 * 3600 * 1000, None, None, 'assets/civic/electric_hazard.jpg', None, ts + 6 * 3600 * 1000),
        ('ETSK-2026-002', 'POLE-KKD-W12-P003', 'KKD-W12-P003', 'TRF-KKD-W12-02', 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 12, 'Market Road North Sub-span (Demo Pole)', 'Tighten stay-wire and inspect cross-arm clamp on KKD-W12-P003', 'Tighten loose pole stay-wire and inspect cross-arm clamp stability on KKD-W12-P003.', 'Damaged Pole / Bracket Hardware', 'high', 'ASSIGNED', 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'elec.sec12@municipality.gov.in', 'V. Satyanarayana (Section 12 Officer)', ts - 2 * 3600 * 1000, None, None, None, 'assets/civic/electric_hazard.jpg', None, ts + 18 * 3600 * 1000),
        ('ETSK-2026-003', 'POLE-KKD-W01-P001', 'KKD-W01-P001', 'TRF-KKD-W01-01', 'SEC-KKD-SARP', 'DIV-KKD-NORTH', 1, 'Sarpavaram Junction Road (Demo Pole)', 'Preventive insulator cleaning and earthing resistance test on KKD-W01-P001', 'Clean porcelain pin insulators and verify earthing rod continuity at Sarpavaram Junction pole.', 'Preventive Maintenance', 'medium', 'ACCEPTED', 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'elec.admin@municipality.gov.in', 'K. Narasimha Murthy (Electricity Admin)', ts - 12 * 3600 * 1000, ts - 10 * 3600 * 1000, None, None, 'assets/civic/electric_hazard.jpg', None, ts + 24 * 3600 * 1000),
        ('ETSK-2026-004', 'POLE-KKD-W12-P002', 'KKD-W12-P002', 'TRF-KKD-W12-02', 'SEC-KKD-MKT', 'DIV-KKD-NORTH', 12, 'Gandhi Nagar Junction Lamp Post (Demo Pole)', 'Replaced twin-arm LED driver and tested feeder circuit', 'Completed LED fixture driver swap and restored Ward 12 Gandhi Nagar streetlight illumination.', 'Streetlight / Fixture Fault', 'medium', 'VERIFIED', 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'elec.sec12@municipality.gov.in', 'V. Satyanarayana (Section 12 Officer)', ts - 32 * 3600 * 1000, ts - 31 * 3600 * 1000, ts - 10 * 3600 * 1000, ts - 8 * 3600 * 1000, 'assets/civic/electric_hazard.jpg', 'assets/civic/streetlight_fixed.jpg', ts + 16 * 3600 * 1000),
        ('ETSK-2026-005', 'POLE-KKD-W58-P001', 'KKD-W58-P001', 'TRF-KKD-W58-01', 'SEC-KKD-TUR', 'DIV-KKD-SOUTH', 58, 'Turangi Bypass Commercial Sub-Pole (Demo Pole)', 'Replace overheated UG riser lug & balance R-Y-B load on KKD-W58-P001', 'Thermal hotspots spotted on 11KV UG cable riser terminal lug; crimping new bi-metallic lug.', 'Transformer / Cable Fault', 'critical', 'SUPPORT_REQUESTED', 'lineman.ramesh@municipality.gov.in', 'R. Ramesh Kumar (Lineman L1)', 'elec.admin@municipality.gov.in', 'K. Narasimha Murthy (Electricity Admin)', ts - 9 * 3600 * 1000, ts - 8 * 3600 * 1000, None, None, 'assets/civic/electric_hazard.jpg', None, ts + 4 * 3600 * 1000),
        ('ETSK-2026-006', 'POLE-KKD-W14-P001', 'KKD-W14-P001', 'TRF-KKD-W14-01', 'SEC-KKD-BHN', 'DIV-KKD-NORTH', 14, 'Bhanugudi College Road Span (Demo Pole)', 'Replace cracked 11KV porcelain pin insulator on KKD-W14-P001', 'Replaced flashover-damaged pin insulator and verified 11KV feeder clearance.', 'Broken Wire / Arcing Span', 'high', 'WORK_COMPLETED', 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'elec.div1@municipality.gov.in', 'M. Padmavathi (Division 1 Officer)', ts - 18 * 3600 * 1000, ts - 17 * 3600 * 1000, ts - 3 * 3600 * 1000, None, 'assets/civic/electric_hazard.jpg', 'assets/civic/streetlight_fixed.jpg', ts + 6 * 3600 * 1000),
        ('ETSK-2026-007', 'POLE-KKD-W42-P001', 'KKD-W42-P001', 'TRF-KKD-W42-01', 'SEC-KKD-JAG', 'DIV-KKD-SOUTH', 42, 'Port Gate Coastal High-Mast Pole (Demo Pole)', 'Anti-corrosion clamp treatment & AB switch alignment on KKD-W42-P001', 'Apply zinc-rich primer to saline-oxidized cross-arm brackets and tighten AB horn gap.', 'Preventive Maintenance', 'medium', 'ASSIGNED', 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'elec.admin@municipality.gov.in', 'K. Narasimha Murthy (Electricity Admin)', ts - 4 * 3600 * 1000, None, None, None, 'assets/civic/electric_hazard.jpg', None, ts + 20 * 3600 * 1000),
        ('ETSK-2026-008', 'POLE-KKD-W27-P001', 'KKD-W27-P001', 'TRF-KKD-W14-01', 'SEC-KKD-BHN', 'DIV-KKD-NORTH', 27, 'Cinema Road Ward 27 Feeder Pole (Demo Pole)', 'Pre-monsoon tree trimming & spacer installation on KKD-W27-P001', 'Installed polycarbonate line spacers along Cinema Road LT ABC span and verified earth continuity.', 'Preventive Maintenance', 'low', 'VERIFIED', 'lineman.suresh@municipality.gov.in', 'P. Suresh Babu (Lineman L2)', 'elec.div1@municipality.gov.in', 'M. Padmavathi (Division 1 Officer)', ts - 64 * 3600 * 1000, ts - 63 * 3600 * 1000, ts - 58 * 3600 * 1000, ts - 52 * 3600 * 1000, 'assets/civic/electric_hazard.jpg', 'assets/civic/streetlight_fixed.jpg', ts - 16 * 3600 * 1000),
    ]
    for tk in tasks:
        cur.execute('''
            INSERT OR IGNORE INTO electricity_lineman_tasks (
                id, poleId, poleCode, transformerId, sectionId, divisionId, wardNumber, locationLabel,
                title, description, faultType, priority, status, assignedToEmail, assignedToName,
                assignedByEmail, assignedByName, assignedAt, acceptedAt, completedAt, verifiedAt,
                beforePhoto, afterPhoto, slaDeadlineAt, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (*tk, tk[17]))

    # Seed Maintenance History (Real-World Pole Lifecycle Trail)
    maint_rows = [
        ('EMH-2026-001', 'POLE-KKD-W12-P002', 'KKD-W12-P002', 'TRF-KKD-W12-02', 'ETSK-2026-004', 12, 'TASK_VERIFIED', 'Maintenance Required', 'Healthy', 'V. Satyanarayana (Section 12 Officer)', 'LED driver unit replaced and verified illuminated.', 'assets/civic/streetlight_fixed.jpg', ts - 8 * 3600 * 1000),
        ('EMH-2026-002', 'POLE-KKD-W12-P001', 'KKD-W12-P001', 'TRF-KKD-W12-01', 'ETSK-2026-001', 12, 'FAULT_DISPATCHED', 'Inspection Required', 'Critical', 'V. Satyanarayana (Section 12 Officer)', 'Assigned Lineman L1 to isolate jumper spark at Market Gate.', 'assets/civic/electric_hazard.jpg', ts - 5 * 3600 * 1000),
        ('EMH-2026-003', 'POLE-KKD-W27-P001', 'KKD-W27-P001', 'TRF-KKD-W14-01', 'ETSK-2026-008', 27, 'PREVENTIVE_VERIFIED', 'Inspection Required', 'Healthy', 'M. Padmavathi (Division 1 Officer)', 'Polycarbonate LT spacers mounted along Cinema Road commercial stretch.', 'assets/civic/streetlight_fixed.jpg', ts - 52 * 3600 * 1000),
        ('EMH-2026-004', 'POLE-KKD-W14-P001', 'KKD-W14-P001', 'TRF-KKD-W14-01', 'ETSK-2026-006', 14, 'WORK_COMPLETED', 'Critical', 'Under Repair', 'P. Suresh Babu (Lineman L2)', '11KV cracked pin insulator replaced; awaiting AE verification.', 'assets/civic/streetlight_fixed.jpg', ts - 3 * 3600 * 1000),
        ('EMH-2026-005', 'POLE-KKD-W58-P001', 'KKD-W58-P001', 'TRF-KKD-W58-01', 'ETSK-2026-005', 58, 'SUPPORT_REQUESTED', 'Critical', 'Critical', 'R. Ramesh Kumar (Lineman L1)', 'Requested 300A hydraulic crimping kit & replacement cable lug at Turangi Bypass.', 'assets/civic/electric_hazard.jpg', ts - 7 * 3600 * 1000),
        ('EMH-2026-006', 'POLE-KKD-W28-P001', 'KKD-W28-P001', 'TRF-KKD-W28-01', None, 28, 'ROUTINE_INSPECTION', 'Healthy', 'Inspection Required', 'M. Venkateswarlu (AE)', 'Scheduled bushing dust cleaning and earth pit watering ahead of maintenance shutdown.', None, ts - 24 * 3600 * 1000),
    ]
    for mr in maint_rows:
        cur.execute('''
            INSERT OR IGNORE INTO electricity_maintenance_history (
                id, poleId, poleCode, transformerId, taskId, wardNumber, actionType,
                conditionBefore, conditionAfter, performedBy, notes, photoUrl, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', mr)

    # Power Outages (Real-World Mix of Active, Restoration, Planned Maintenance, and Restored)
    outages = [
        ('OUT-KKD-2026-001', 'KKD-OUT-2026-001', 'DIV-KKD-NORTH', 'SEC-KKD-MKT', 12, 'Market Gate Road & Gandhi Road Lanes (Demo)', 'FDR-KKD-02', 'TRF-KKD-W12-01', 'KKD-W12-P001', 'Emergency line isolation to replace arcing jumper on pole KKD-W12-P001', 'Distribution line fault', 0, ts - 2 * 3600 * 1000, ts + 2 * 3600 * 1000, None, 'V. Satyanarayana (Section 12 Officer)', 'R. Ramesh Kumar (Lineman L1)', 'RESTORATION_IN_PROGRESS', 'elec.control@municipality.gov.in'),
        ('OUT-KKD-2026-002', 'KKD-OUT-2026-002', 'DIV-KKD-NORTH', 'SEC-KKD-SARP', 1, 'Sarpavaram Junction & Temple Lane (Demo)', 'FDR-KKD-01', 'TRF-KKD-W01-01', 'KKD-W01-P001, KKD-W01-P002', 'Scheduled preventive transformer bushing & insulator maintenance', 'Planned maintenance', 1, ts + 18 * 3600 * 1000, ts + 21 * 3600 * 1000, None, 'K. Subba Rao (AE)', 'P. Suresh Babu (Lineman L2)', 'SCHEDULED', 'elec.admin@municipality.gov.in'),
        ('OUT-KKD-2026-003', 'KKD-OUT-2026-003', 'DIV-KKD-NORTH', 'SEC-KKD-BHN', 14, 'College Gate Feeder Spur (Demo)', 'FDR-KKD-03', 'TRF-KKD-W14-01', 'KKD-W14-P001', 'Transformer fuse blown and restored after bushing oil top-up', 'Transformer fault', 0, ts - 72 * 3600 * 1000, ts - 68 * 3600 * 1000, ts - 69 * 3600 * 1000, 'R. Sireesha (AE)', 'P. Suresh Babu (Lineman L2)', 'RESOLVED', 'elec.control@municipality.gov.in'),
        ('OUT-KKD-2026-004', 'KKD-OUT-2026-004', 'DIV-KKD-SOUTH', 'SEC-KKD-TUR', 58, 'Turangi Bypass & Dairy Farm Commercial Stretch (Demo)', 'FDR-KKD-08', 'TRF-KKD-W58-01', 'KKD-W58-P001', 'UG cable riser lug overheating causing R-phase feeder trip; crew crimping bi-metallic lug', 'Cable fault', 0, ts - 3 * 3600 * 1000, ts + 90 * 60 * 1000, None, 'S. Lakshmi Narayana (AE)', 'R. Ramesh Kumar (Lineman L1)', 'ACTIVE', 'elec.control@municipality.gov.in'),
        ('OUT-KKD-2026-005', 'KKD-OUT-2026-005', 'DIV-KKD-NORTH', 'SEC-KKD-SUR', 28, 'Suryaraopeta Boat Club & Collectorate Lanes (Demo)', 'FDR-KKD-06', 'TRF-KKD-W28-01', 'KKD-W28-P001, KKD-W33-P001', 'Planned tree-branch clearance and HT AB switch servicing (10:00 AM - 01:00 PM)', 'Planned maintenance', 1, ts + 26 * 3600 * 1000, ts + 29 * 3600 * 1000, None, 'M. Venkateswarlu (AE)', 'Suryaraopeta Crew B', 'SCHEDULED', 'elec.div1@municipality.gov.in'),
        ('OUT-KKD-2026-006', 'KKD-OUT-2026-006', 'DIV-KKD-NORTH', 'SEC-KKD-BHN', 27, 'Cinema Road & Balaji Cheruvu Feeder Loop (Demo)', 'FDR-KKD-03', 'TRF-KKD-W14-01', 'KKD-W27-P001', 'LT ABC spacer installation and phase balancing completed ahead of window', 'Planned maintenance', 1, ts - 62 * 3600 * 1000, ts - 58 * 3600 * 1000, ts - 59 * 3600 * 1000, 'R. Sireesha (AE)', 'P. Suresh Babu (Lineman L2)', 'RESOLVED', 'elec.admin@municipality.gov.in'),
    ]
    for o in outages:
        cur.execute('''
            INSERT OR IGNORE INTO electricity_outages (
                id, outageRef, divisionId, sectionId, wardNumber, affectedArea, feederId, transformerId,
                relatedPoleCodes, reason, category, isPlanned, startTime, estimatedRestoration, actualRestoration,
                responsibleOfficer, assignedTeam, status, createdByEmail, createdAt, isDemo
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1)
        ''', (*o, ts))

    # Household Service Areas (Demo aggregates across municipal wards; zero PII exposed)
    households = [
        ('HH-KKD-W01-A', 'SA-KKD-W01-A', 1, 'SEC-KKD-SARP', 'POLE-KKD-W01-P001', 142),
        ('HH-KKD-W05-A', 'SA-KKD-W05-A', 5, 'SEC-KKD-SARP', 'POLE-KKD-W05-P001', 186),
        ('HH-KKD-W12-MKT', 'SA-KKD-W12-MKT', 12, 'SEC-KKD-MKT', 'POLE-KKD-W12-P001', 318),
        ('HH-KKD-W12-GND', 'SA-KKD-W12-GND', 12, 'SEC-KKD-MKT', 'POLE-KKD-W12-P002', 240),
        ('HH-KKD-W14-A', 'SA-KKD-W14-A', 14, 'SEC-KKD-BHN', 'POLE-KKD-W14-P001', 195),
        ('HH-KKD-W27-A', 'SA-KKD-W27-A', 27, 'SEC-KKD-BHN', 'POLE-KKD-W27-P001', 264),
        ('HH-KKD-W28-A', 'SA-KKD-W28-A', 28, 'SEC-KKD-SUR', 'POLE-KKD-W28-P001', 210),
        ('HH-KKD-W42-A', 'SA-KKD-W42-A', 42, 'SEC-KKD-JAG', 'POLE-KKD-W42-P001', 175),
        ('HH-KKD-W58-A', 'SA-KKD-W58-A', 58, 'SEC-KKD-TUR', 'POLE-KKD-W58-P001', 290),
    ]
    for hid, sa, wno, sid, pid, cnt in households:
        cur.execute('''
            INSERT OR IGNORE INTO electricity_households (id, serviceAreaRef, wardNumber, sectionId, poleId, consumerCount, channelsJson, isDemo, createdAt)
            VALUES (?, ?, ?, ?, ?, ?, ?, 1, ?)
        ''', (hid, sa, wno, sid, pid, cnt, json.dumps(['IN_APP', 'SMS_DEMO', 'EMAIL', 'WHATSAPP_DEMO']), ts))

    # Seed Household Outage Intimations + Corresponding Live Citizen Public Alerts
    seeded_notifs = [
        ('ENOTIF-2026-001', 'OUT-KKD-2026-001', 'KKD-OUT-2026-001', 12, 'Market Gate Road & Gandhi Road Lanes (Demo)', 'Emergency / Distribution line fault', 'Emergency line isolation to replace arcing jumper on pole KKD-W12-P001', ts - 2 * 3600 * 1000, ts + 2 * 3600 * 1000, 'Lineman L1 on site replacing jumper clamp; supply expected to resume cleanly within 2 hours.', 'లిన్‌మన్ క్షేత్రంలో 11KV జంపర్ క్లాంప్ మరమ్మతు చేస్తున్నారు; 2 గంటల్లో విద్యుత్ సరఫరా పునరుద్ధరించబడుతుంది.', 558, ts - 90 * 60 * 1000),
        ('ENOTIF-2026-002', 'OUT-KKD-2026-004', 'KKD-OUT-2026-004', 58, 'Turangi Bypass & Dairy Farm Commercial Stretch (Demo)', 'Emergency / Cable fault', 'UG cable riser lug overheating causing R-phase feeder trip; crew crimping bi-metallic lug', ts - 3 * 3600 * 1000, ts + 90 * 60 * 1000, 'UG cable riser replacement underway at Turangi Bypass Feeder 08. Please keep clear of feeder pillar.', 'తురంగి బైపాస్ ఫీడర్ 08 వద్ద కేబుల్ మరమ్మతు జరుగుతోంది. దయచేసి ట్రాన్స్‌ఫార్మర్/ఫీడర్ పిల్లర్‌కు దూరంగా ఉండండి.', 290, ts - 60 * 60 * 1000),
        ('ENOTIF-2026-003', 'OUT-KKD-2026-002', 'KKD-OUT-2026-002', 1, 'Sarpavaram Junction & Temple Lane (Demo)', 'Planned / Planned maintenance', 'Scheduled preventive transformer bushing & insulator maintenance', ts + 18 * 3600 * 1000, ts + 21 * 3600 * 1000, 'Advance Notice: Scheduled maintenance window tomorrow for DTR-KKD-W01-01 bushing cleaning (3 hrs).', 'ముందస్తు సమాచారం: రేపు సర్పవరం జంక్షన్ ట్రాన్స్‌ఫార్మర్ నిర్వహణ కారణంగా 3 గంటలు విద్యుత్ అంతరాయం ఉంటుంది.', 142, ts - 4 * 3600 * 1000),
        ('ENOTIF-2026-004', 'OUT-KKD-2026-005', 'KKD-OUT-2026-005', 28, 'Suryaraopeta Boat Club & Collectorate Lanes (Demo)', 'Planned / Planned maintenance', 'Planned tree-branch clearance and HT AB switch servicing (10:00 AM - 01:00 PM)', ts + 26 * 3600 * 1000, ts + 29 * 3600 * 1000, 'Planned tree-trimming shutdown announced for Suryaraopeta & Collectorate lanes. Store water/charge devices.', 'సూర్యారావుపేటలో ముందస్తు చెట్ల కొమ్మల తొలగింపు పనుల కారణంగా షెడ్యూల్డ్ విద్యుత్ అంతరాయం ప్రకటించబడింది.', 210, ts - 5 * 3600 * 1000),
        ('ENOTIF-2026-005', 'OUT-KKD-2026-003', 'KKD-OUT-2026-003', 14, 'College Gate Feeder Spur (Demo)', 'Emergency / Transformer fault', 'Transformer fuse blown and restored after bushing oil top-up', ts - 72 * 3600 * 1000, ts - 68 * 3600 * 1000, 'Supply fully restored cleanly after transformer oil top-up & DO fuse replacement.', 'కళాశాల గేటు ఫీడర్ మరమ్మతు పూర్తయింది; విద్యుత్ సరఫరా పూర్తిగా పునరుద్ధరించబడింది.', 195, ts - 69 * 3600 * 1000),
    ]
    # Check if citizen_notifications table already exists so initial demo alerts appear inside Citizen Bell too
    cur.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='citizen_notifications'")
    has_cit_notif_tbl = cur.fetchone() is not None

    for enid, oid, oref, wno, area, otype, rsn, st_t, est_t, upd_en, upd_te, hcnt, cat_t in seeded_notifs:
        ds_json = json.dumps({
            'affectedHouseholdsDemoCount': hcnt,
            'inApp': 'LIVE_DELIVERED',
            'sms': 'SIMULATED_DEMO_PREVIEW (No SMS gateway configured)',
            'whatsapp': 'SIMULATED_DEMO_PREVIEW (No WhatsApp Business API configured)',
            'email': 'REQUIRES_SMTP_CONFIG'
        })
        cur.execute('''
            INSERT OR IGNORE INTO electricity_outage_notifications (
                id, outageId, outageRef, wardNumber, affectedArea, outageType, reason,
                startTime, expectedRestoration, latestUpdate, complaintRef, channelsJson,
                deliverySummaryJson, isSimulatedDemo, createdByName, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 'A. Swathi (24x7 Control Room Operator)', ?)
        ''', (
            enid, oid, oref, wno, area, otype, rsn, st_t, est_t, upd_en, oref,
            json.dumps(['IN_APP', 'SMS_DEMO', 'EMAIL', 'WHATSAPP_DEMO']), ds_json, cat_t
        ))
        if has_cit_notif_tbl:
            c_id = f"CNOTIF-{enid}"
            c_dedup = f"ELEC_OUT_NOTIF:{enid}"
            meta_j = json.dumps({
                'outageRef': oref,
                'wardNumber': wno,
                'affectedArea': area,
                'outageType': otype,
                'reason': rsn,
                'startTime': st_t,
                'expectedRestoration': est_t,
                'latestUpdate': upd_en,
                'isSimulatedSmsWhatsappDemo': True
            })
            cur.execute('''
                INSERT OR IGNORE INTO citizen_notifications (
                    id, recipientUserId, recipientEmail, recipientName, category, notificationType,
                    relatedIssueId, relatedVendorId, wardNumber, stallOrTitle,
                    titleEn, titleTe, messageEn, messageTe, actionType, actionLabelEn, actionLabelTe,
                    metaJson, isPublicAlert, isRead, readAt, createdAt, dedupKey
                ) VALUES (?, NULL, NULL, NULL, 'civic', 'ELECTRICITY_OUTAGE_ALERT', ?, NULL, ?, ?, ?, ?, ?, ?, 'VIEW_OUTAGE_UPDATE', 'View Ward Outage Status', 'వార్డు విద్యుత్ స్థితి చూడండి', ?, 1, 0, NULL, ?, ?)
            ''', (
                c_id, oref, wno, f"Ward {wno} Power Outage Notice",
                f"Power Update — Ward {wno} ({'Planned' if 'Planned' in otype else 'Emergency'})",
                f"విద్యుత్ సమాచారం — వార్డు {wno} ({'ముందస్తు నిర్వహణ' if 'Planned' in otype else 'అత్యవసర అంతరాయం'})",
                f"{area}: {upd_en} Start: {fmt_ist(st_t)} • Est. Restoration: {fmt_ist(est_t)}. Ref: {oref}",
                f"{area}: {upd_te} ప్రారంభం: {fmt_ist(st_t)} • పునరుద్ధరణ అంచనా: {fmt_ist(est_t)}. రిఫరెన్స్: {oref}",
                meta_j, cat_t, c_dedup
            ))

    # Seed Electricity Department Audit Ledger (Verifiable Real-World Governance Trail)
    audit_seeds = [
        ('EAUD-2026-001', 'TASK', 'ETSK-2026-004', 'DIV-KKD-NORTH', 'SEC-KKD-MKT', 12, 'elec.sec12@municipality.gov.in', 'ELEC_SECTION_OFFICER', 'TASK_VERIFIED', 'Verified twin-arm LED driver repair on pole KKD-W12-P002 with photo evidence.', ts - 8 * 3600 * 1000),
        ('EAUD-2026-002', 'TASK', 'ETSK-2026-008', 'DIV-KKD-NORTH', 'SEC-KKD-BHN', 27, 'elec.div1@municipality.gov.in', 'ELEC_DIVISION_OFFICER', 'TASK_VERIFIED', 'Signed off pre-monsoon spacer installation on pole KKD-W27-P001 within 11h SLA.', ts - 52 * 3600 * 1000),
        ('EAUD-2026-003', 'OUTAGE', 'OUT-KKD-2026-003', 'DIV-KKD-NORTH', 'SEC-KKD-BHN', 14, 'elec.control@municipality.gov.in', 'ELEC_CONTROL_OP', 'OUTAGE_RESOLVED', 'KKD-OUT-2026-003 restored in 3.0 hrs (1 hr faster than estimated window).', ts - 69 * 3600 * 1000),
        ('EAUD-2026-004', 'OUTAGE_NOTIFICATION', 'ENOTIF-2026-005', 'DIV-KKD-NORTH', 'SEC-KKD-BHN', 14, 'elec.control@municipality.gov.in', 'ELEC_CONTROL_OP', 'HOUSEHOLD_NOTIF_PUBLISHED', 'Intimated ~195 demo households in Ward 14 of restoration completion.', ts - 68 * 3600 * 1000),
        ('EAUD-2026-005', 'POLE', 'POLE-KKD-W28-P001', 'DIV-KKD-NORTH', 'SEC-KKD-SUR', 28, 'elec.div1@municipality.gov.in', 'ELEC_DIVISION_OFFICER', 'POLE_INSPECTED', 'Flagged KKD-W28-P001 for preventive HT insulator cleaning & earthing test.', ts - 24 * 3600 * 1000),
        ('EAUD-2026-006', 'TASK', 'ETSK-2026-006', 'DIV-KKD-NORTH', 'SEC-KKD-BHN', 14, 'lineman.suresh@municipality.gov.in', 'ELEC_LINEMAN', 'WORK_COMPLETED', 'Lineman L2 uploaded completion photos for KKD-W14-P001 pin insulator replacement.', ts - 3 * 3600 * 1000),
        ('EAUD-2026-007', 'OUTAGE', 'OUT-KKD-2026-002', 'DIV-KKD-NORTH', 'SEC-KKD-SARP', 1, 'elec.admin@municipality.gov.in', 'ELEC_ADMIN', 'OUTAGE_REGISTERED', 'Scheduled planned maintenance window KKD-OUT-2026-002 for Sarpavaram DTR-KKD-W01-01.', ts - 4 * 3600 * 1000),
        ('EAUD-2026-008', 'OUTAGE_NOTIFICATION', 'ENOTIF-2026-003', 'DIV-KKD-NORTH', 'SEC-KKD-SARP', 1, 'elec.control@municipality.gov.in', 'ELEC_CONTROL_OP', 'HOUSEHOLD_NOTIF_PUBLISHED', 'Advance planned maintenance intimation published to ~142 households in Ward 1.', ts - 4 * 3600 * 1000 + 60000),
        ('EAUD-2026-009', 'TASK', 'ETSK-2026-005', 'DIV-KKD-SOUTH', 'SEC-KKD-TUR', 58, 'lineman.ramesh@municipality.gov.in', 'ELEC_LINEMAN', 'SUPPORT_REQUESTED', 'Lineman L1 requested 300A hydraulic crimping kit at Turangi Bypass KKD-W58-P001.', ts - 7 * 3600 * 1000),
        ('EAUD-2026-010', 'OUTAGE', 'OUT-KKD-2026-004', 'DIV-KKD-SOUTH', 'SEC-KKD-TUR', 58, 'elec.control@municipality.gov.in', 'ELEC_CONTROL_OP', 'OUTAGE_REGISTERED', 'Logged emergency UG cable fault KKD-OUT-2026-004 in Ward 58 Turangi Bypass.', ts - 3 * 3600 * 1000),
        ('EAUD-2026-011', 'OUTAGE', 'OUT-KKD-2026-001', 'DIV-KKD-NORTH', 'SEC-KKD-MKT', 12, 'elec.control@municipality.gov.in', 'ELEC_CONTROL_OP', 'OUTAGE_RESTORATION_IN_PROGRESS', 'Authorized emergency 11KV isolation on Market Gate KKD-OUT-2026-001 for jumper clamp repair.', ts - 2 * 3600 * 1000),
        ('EAUD-2026-012', 'OUTAGE_NOTIFICATION', 'ENOTIF-2026-001', 'DIV-KKD-NORTH', 'SEC-KKD-MKT', 12, 'elec.control@municipality.gov.in', 'ELEC_CONTROL_OP', 'HOUSEHOLD_NOTIF_PUBLISHED', 'Live In-App + DEMO SMS/WhatsApp outage alert broadcast to ~558 households in Ward 12.', ts - 90 * 60 * 1000),
    ]
    for aud in audit_seeds:
        cur.execute('''
            INSERT OR IGNORE INTO electricity_audit_logs (
                id, entityType, entityId, divisionId, sectionId, wardNumber,
                actorEmail, actorRole, actionType, details, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', aud)

    conn.commit()


def get_elec_profile(conn, auth_user):
    """Returns server-verified Electricity role (honoring authorized session activeRole) & division/section/lineman scope."""
    if not auth_user or str(auth_user.get('department') or '').lower() != 'electricity':
        return None
    email = str(auth_user.get('email') or '').strip().lower()
    cur = conn.cursor()
    cur.execute('SELECT * FROM electricity_user_profiles WHERE LOWER(TRIM(userEmail)) = ? AND isActive = 1', (email,))
    row = cur.fetchone()
    if not row:
        return None
    prof = dict(row)
    try:
        prof['wardNumbers'] = json.loads(prof.get('wardNumbersJson') or '[]')
    except Exception:
        prof['wardNumbers'] = []
    try:
        allowed = json.loads(prof.get('allowedRolesJson') or '[]')
        if not isinstance(allowed, list) or not allowed:
            allowed = [prof['elecRole']]
    except Exception:
        allowed = [prof['elecRole']]
    prof['authorizedRoles'] = [str(r).strip().upper() for r in allowed if str(r).strip()]
    sess_role = str(auth_user.get('activeRole') or '').strip().upper()
    if sess_role in prof['authorizedRoles']:
        prof['elecRole'] = sess_role
    prof['effectiveLinemanEmail'] = (
        'lineman.ramesh@municipality.gov.in'
        if (email == 'elec.admin@municipality.gov.in' and prof['elecRole'] == 'ELEC_LINEMAN')
        else email
    )
    return prof


def switch_electricity_role(conn, auth_user, requested_role):
    """Validates and updates sessions.activeRole server-side for multi-role Electricity accounts."""
    if not auth_user or str(auth_user.get('department') or '').lower() != 'electricity':
        return False, 'Only authenticated Electricity Department accounts can switch Electricity roles.', None
    req = str(requested_role or '').strip().upper()
    if req not in ELEC_ROLES:
        return False, f"Invalid Electricity role '{requested_role}'.", None
    prof = get_elec_profile(conn, auth_user)
    if not prof or req not in prof.get('authorizedRoles', []):
        return False, f"Forbidden: Account '{auth_user.get('email')}' is not authorized for role '{req}'.", None

    cur = conn.cursor()
    cur.execute('UPDATE sessions SET activeRole = ? WHERE token = ?', (req, auth_user.get('token')))
    _log_elec_audit(cur, 'SESSION', str(auth_user.get('token') or '')[:12], prof, auth_user.get('email'), 'ELEC_ROLE_SWITCHED', f"Switched active perspective to {req}")
    conn.commit()
    auth_user['activeRole'] = req
    updated_prof = get_elec_profile(conn, auth_user)
    auth_user['authorizedRoles'] = updated_prof.get('authorizedRoles', [req])
    auth_user['electricityProfile'] = updated_prof
    return True, f"Electricity role switched to {req}.", auth_user


def _log_elec_audit(cur, entity_type, entity_id, prof, actor_email, action_type, details, division_id=None, section_id=None, ward_num=None):
    ts = now_ms()
    aid = f"EAUD-{ts}-{secrets.randbelow(900) + 100}"
    cur.execute('''
        INSERT INTO electricity_audit_logs (
            id, entityType, entityId, divisionId, sectionId, wardNumber, actorEmail, actorRole, actionType, details, createdAt
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        aid, entity_type, entity_id,
        division_id or (prof or {}).get('divisionId'),
        section_id or (prof or {}).get('sectionId'),
        ward_num, actor_email, (prof or {}).get('elecRole'),
        action_type, details, ts
    ))


def _scope_sql_and_params(prof, alias=''):
    p = f"{alias}." if alias else ""
    role = prof['elecRole']
    if role in ('ELEC_ADMIN', 'ELEC_CONTROL_OP'):
        return '1=1', []
    if role == 'ELEC_DIVISION_OFFICER' and prof.get('divisionId'):
        return f"{p}divisionId = ?", [prof['divisionId']]
    if role == 'ELEC_SECTION_OFFICER' and prof.get('sectionId'):
        return f"{p}sectionId = ?", [prof['sectionId']]
    if role == 'ELEC_LINEMAN':
        if alias == 't' or alias == '':
            return f"LOWER(TRIM({p}assignedToEmail)) = ?", [str(prof.get('effectiveLinemanEmail') or prof.get('userEmail') or '').strip().lower()]
    return '1=0', []


def get_electricity_dashboard_data(conn, auth_user, query=None):
    """Comprehensive role-scoped dashboard payload for the authenticated Electricity user."""
    prof = get_elec_profile(conn, auth_user)
    if not prof:
        return 'FORBIDDEN', 'Unauthorized: Electricity Department account required.'
    q = query or {}
    role = prof['elecRole']
    cur = conn.cursor()

    # Optional hierarchical filters intersected with server-enforced scope
    req_div = (q.get('divisionId') or '').strip()
    req_sec = (q.get('sectionId') or '').strip()
    req_ward = (q.get('wardNumber') or '').strip()

    # Divisions & sections visible to this user
    if role in ('ELEC_ADMIN', 'ELEC_CONTROL_OP'):
        cur.execute('SELECT * FROM electricity_divisions ORDER BY id')
        divisions = [dict(r) for r in cur.fetchall()]
        cur.execute('SELECT * FROM electricity_sections ORDER BY id')
        sections = [dict(r) for r in cur.fetchall()]
    elif role == 'ELEC_DIVISION_OFFICER' and prof.get('divisionId'):
        cur.execute('SELECT * FROM electricity_divisions WHERE id = ?', (prof['divisionId'],))
        divisions = [dict(r) for r in cur.fetchall()]
        cur.execute('SELECT * FROM electricity_sections WHERE divisionId = ? ORDER BY id', (prof['divisionId'],))
        sections = [dict(r) for r in cur.fetchall()]
    else:
        cur.execute('SELECT * FROM electricity_sections WHERE id = ?', (prof.get('sectionId') or '',))
        sections = [dict(r) for r in cur.fetchall()]
        div_id = sections[0]['divisionId'] if sections else (prof.get('divisionId') or 'DIV-KKD-NORTH')
        cur.execute('SELECT * FROM electricity_divisions WHERE id = ?', (div_id,))
        divisions = [dict(r) for r in cur.fetchall()]

    for s in sections:
        try:
            s['wardNumbers'] = json.loads(s.get('wardNumbersJson') or '[]')
        except Exception:
            s['wardNumbers'] = []

    # Poles query
    pole_clauses, pole_params = [], []
    if role == 'ELEC_DIVISION_OFFICER' and prof.get('divisionId'):
        pole_clauses.append('p.divisionId = ?')
        pole_params.append(prof['divisionId'])
    elif role == 'ELEC_SECTION_OFFICER' and prof.get('sectionId'):
        pole_clauses.append('p.sectionId = ?')
        pole_params.append(prof['sectionId'])
    elif role == 'ELEC_LINEMAN':
        pole_clauses.append('LOWER(TRIM(p.assignedLinemanEmail)) = ?')
        pole_params.append(str(prof['userEmail']).strip().lower())

    if req_div:
        pole_clauses.append('p.divisionId = ?')
        pole_params.append(req_div)
    if req_sec:
        pole_clauses.append('p.sectionId = ?')
        pole_params.append(req_sec)
    if req_ward.isdigit():
        pole_clauses.append('p.wardNumber = ?')
        pole_params.append(int(req_ward))

    p_where = ('WHERE ' + ' AND '.join(pole_clauses)) if pole_clauses else ''
    cur.execute(f'''
        SELECT p.*, t.transformerCode, t.location as transformerLocation, f.feederCode, f.substationName, s.name as sectionName
        FROM electricity_poles p
        LEFT JOIN electricity_transformers t ON p.transformerId = t.id
        LEFT JOIN electricity_feeders f ON p.feederId = f.id
        LEFT JOIN electricity_sections s ON p.sectionId = s.id
        {p_where}
        ORDER BY p.wardNumber ASC, p.poleCode ASC
    ''', pole_params)
    poles = [dict(r) for r in cur.fetchall()]

    # Lineman Tasks
    task_clauses, task_params = [], []
    if role == 'ELEC_LINEMAN':
        task_clauses.append('LOWER(TRIM(t.assignedToEmail)) = ?')
        task_params.append(str(prof.get('effectiveLinemanEmail') or prof['userEmail']).strip().lower())
    elif role == 'ELEC_SECTION_OFFICER' and prof.get('sectionId'):
        task_clauses.append('t.sectionId = ?')
        task_params.append(prof['sectionId'])
    elif role == 'ELEC_DIVISION_OFFICER' and prof.get('divisionId'):
        task_clauses.append('t.divisionId = ?')
        task_params.append(prof['divisionId'])
    if req_ward.isdigit():
        task_clauses.append('t.wardNumber = ?')
        task_params.append(int(req_ward))

    t_where = ('WHERE ' + ' AND '.join(task_clauses)) if task_clauses else ''
    cur.execute(f'''
        SELECT t.*, p.conditionStatus as poleCondition, p.serviceAreaRef
        FROM electricity_lineman_tasks t
        LEFT JOIN electricity_poles p ON t.poleId = p.id
        {t_where}
        ORDER BY t.createdAt DESC
    ''', task_params)
    tasks = [dict(r) for r in cur.fetchall()]

    # Feeders & Transformers
    ft_clauses, ft_params = [], []
    if role == 'ELEC_DIVISION_OFFICER' and prof.get('divisionId'):
        ft_clauses.append('divisionId = ?')
        ft_params.append(prof['divisionId'])
    elif role == 'ELEC_SECTION_OFFICER' and prof.get('sectionId'):
        ft_clauses.append('sectionId = ?')
        ft_params.append(prof['sectionId'])
    if req_div:
        ft_clauses.append('divisionId = ?')
        ft_params.append(req_div)
    if req_sec:
        ft_clauses.append('sectionId = ?')
        ft_params.append(req_sec)

    ft_where = ('WHERE ' + ' AND '.join(ft_clauses)) if ft_clauses else ''
    cur.execute(f'SELECT * FROM electricity_feeders {ft_where} ORDER BY id', ft_params)
    feeders = [dict(r) for r in cur.fetchall()]

    trf_clauses = list(ft_clauses)
    trf_params = list(ft_params)
    if req_ward.isdigit():
        trf_clauses.append('wardNumber = ?')
        trf_params.append(int(req_ward))
    trf_where = ('WHERE ' + ' AND '.join(trf_clauses)) if trf_clauses else ''
    cur.execute(f'SELECT * FROM electricity_transformers {trf_where} ORDER BY wardNumber ASC', trf_params)
    transformers = [dict(r) for r in cur.fetchall()]

    # Outages
    out_clauses, out_params = [], []
    if role == 'ELEC_DIVISION_OFFICER' and prof.get('divisionId'):
        out_clauses.append('divisionId = ?')
        out_params.append(prof['divisionId'])
    elif role == 'ELEC_SECTION_OFFICER' and prof.get('sectionId'):
        out_clauses.append('sectionId = ?')
        out_params.append(prof['sectionId'])
    elif role == 'ELEC_LINEMAN':
        out_clauses.append('sectionId = ?')
        out_params.append(prof.get('sectionId') or '')
    if req_div:
        out_clauses.append('divisionId = ?')
        out_params.append(req_div)
    if req_sec:
        out_clauses.append('sectionId = ?')
        out_params.append(req_sec)
    if req_ward.isdigit():
        out_clauses.append('wardNumber = ?')
        out_params.append(int(req_ward))
    out_where = ('WHERE ' + ' AND '.join(out_clauses)) if out_clauses else ''
    cur.execute(f'SELECT * FROM electricity_outages {out_where} ORDER BY startTime DESC', out_params)
    outages = [dict(r) for r in cur.fetchall()]

    # Outage Notifications
    cur.execute('SELECT * FROM electricity_outage_notifications ORDER BY createdAt DESC LIMIT 50')
    outage_notifications = []
    for n in cur.fetchall():
        nd = dict(n)
        try:
            nd['channels'] = json.loads(nd.pop('channelsJson', '[]'))
        except Exception:
            nd['channels'] = []
        try:
            nd['deliverySummary'] = json.loads(nd.pop('deliverySummaryJson', '{}'))
        except Exception:
            nd['deliverySummary'] = {}
        outage_notifications.append(nd)

    # Lineman Directory & Workload (for Officers/Admin)
    cur.execute('''
        SELECT u.email, u.name, up.linemanCode, up.sectionId, up.divisionId
        FROM electricity_user_profiles up
        JOIN users u ON LOWER(TRIM(u.email)) = LOWER(TRIM(up.userEmail))
        WHERE up.elecRole = 'ELEC_LINEMAN' AND up.isActive = 1
    ''')
    linemen = [dict(r) for r in cur.fetchall()]
    if role == 'ELEC_SECTION_OFFICER' and prof.get('sectionId'):
        linemen = [lm for lm in linemen if lm['sectionId'] == prof['sectionId']]
    elif role == 'ELEC_DIVISION_OFFICER' and prof.get('divisionId'):
        linemen = [lm for lm in linemen if lm['divisionId'] == prof['divisionId']]

    now_t = now_ms()
    workload = []
    for lm in linemen:
        lm_email = lm['email'].strip().lower()
        cur.execute('SELECT status, slaDeadlineAt, assignedAt, completedAt, wardNumber FROM electricity_lineman_tasks WHERE LOWER(TRIM(assignedToEmail)) = ?', (lm_email,))
        trows = [dict(tr) for tr in cur.fetchall()]
        tot = len(trows)
        comp = sum(1 for tr in trows if tr['status'] in ('WORK_COMPLETED', 'VERIFIED'))
        pend = tot - comp
        ovd = sum(1 for tr in trows if tr['status'] not in ('WORK_COMPLETED', 'VERIFIED') and tr.get('slaDeadlineAt') and now_t > tr['slaDeadlineAt'])
        durs = [((tr['completedAt'] - tr['assignedAt']) / 3600000.0) for tr in trows if tr.get('completedAt') and tr.get('assignedAt')]
        workload.append({
            **lm,
            'totalAssigned': tot,
            'pendingTasks': pend,
            'completedTasks': comp,
            'overdueTasks': ovd,
            'avgCompletionHours': round(sum(durs) / len(durs), 1) if durs else None
        })

    # Preventive maintenance candidates (Inspection Required / Maintenance Required / Critical)
    preventive_candidates = [p for p in poles if p['conditionStatus'] in ('Inspection Required', 'Maintenance Required', 'Critical')]

    # Connected citizen electricity hazards from issues table (coordinate view, separate workflow)
    cur.execute("SELECT id, title, description, location, wardNumber, severity, status, timestamp, imageBefore, imageAfter FROM issues WHERE department = 'electricity' ORDER BY timestamp DESC LIMIT 40")
    elec_complaints = [dict(r) for r in cur.fetchall()]

    # Outage & Maintenance Analytics computed from real DB records
    ward_outage_freq = {}
    planned_cnt = 0
    unexpected_cnt = 0
    outage_durations = []
    for o in outages:
        w = f"Ward {o['wardNumber']}"
        ward_outage_freq[w] = ward_outage_freq.get(w, 0) + 1
        if int(o.get('isPlanned') or 0) == 1 or o.get('category') == 'Planned maintenance':
            planned_cnt += 1
        else:
            unexpected_cnt += 1
        if o.get('actualRestoration') and o.get('startTime'):
            outage_durations.append(round(max(0.1, (o['actualRestoration'] - o['startTime']) / 3600000.0), 1))

    pole_fault_counts = {}
    for t in tasks:
        pc = t['poleCode']
        pole_fault_counts[pc] = pole_fault_counts.get(pc, 0) + 1

    # Household summary counts (aggregates only)
    cur.execute('SELECT SUM(consumerCount) FROM electricity_households')
    hh_total_demo = int((cur.fetchone()[0]) or 0)

    # Integrated Electricity Audit & Compliance Ledger (within Electricity Portal)
    aud_clauses, aud_params = [], []
    if role == 'ELEC_DIVISION_OFFICER' and prof.get('divisionId'):
        aud_clauses.append('(divisionId = ? OR divisionId IS NULL)')
        aud_params.append(prof['divisionId'])
    elif role == 'ELEC_SECTION_OFFICER' and prof.get('sectionId'):
        aud_clauses.append('(sectionId = ? OR sectionId IS NULL)')
        aud_params.append(prof['sectionId'])
    elif role == 'ELEC_LINEMAN':
        aud_clauses.append('LOWER(TRIM(actorEmail)) = ?')
        aud_params.append(str(prof.get('effectiveLinemanEmail') or prof.get('userEmail') or '').strip().lower())
    if req_ward.isdigit():
        aud_clauses.append('wardNumber = ?')
        aud_params.append(int(req_ward))
    aud_where = ('WHERE ' + ' AND '.join(aud_clauses)) if aud_clauses else ''
    cur.execute(f'SELECT * FROM electricity_audit_logs {aud_where} ORDER BY createdAt DESC LIMIT 100', aud_params)
    audit_logs = [dict(r) for r in cur.fetchall()]

    # Merge any electricity-department operational_audit_logs (citizen electrical issues)
    if role != 'ELEC_LINEMAN':
        try:
            cur.execute('''
                SELECT oal.id, 'CITIZEN_ISSUE' as entityType, oal.issueId as entityId,
                       NULL as divisionId, NULL as sectionId, i.wardNumber as wardNumber,
                       oal.officer as actorEmail, 'FIELD_OPERATIONS' as actorRole,
                       oal.actionType, COALESCE(NULLIF(oal.supervisorNotes, ''), oal.actionType || ' • ' || i.title) as details,
                       oal.timestamp as createdAt
                FROM operational_audit_logs oal
                JOIN issues i ON oal.issueId = i.id
                WHERE i.department = 'electricity'
                ORDER BY oal.timestamp DESC LIMIT 30
            ''')
            audit_logs.extend(dict(r) for r in cur.fetchall())
        except Exception:
            pass
    audit_logs.sort(key=lambda x: int(x.get('createdAt') or 0), reverse=True)

    verified_cnt = sum(1 for t in tasks if t['status'] == 'VERIFIED')
    total_tasks_cnt = len(tasks)
    on_time_cnt = sum(1 for t in tasks if not t.get('slaDeadlineAt') or (t.get('verifiedAt') or t.get('completedAt') or now_t) <= t['slaDeadlineAt'])
    sla_pct = round((on_time_cnt / total_tasks_cnt) * 100, 1) if total_tasks_cnt else 100.0
    audit_summary = {
        'totalAuditEvents': len(audit_logs),
        'verifiedRepairs': verified_cnt,
        'outagesLogged': len(outages),
        'citizenIntimationsSent': len(outage_notifications),
        'taskSlaCompliancePct': sla_pct,
        'delayedTasks': total_tasks_cnt - on_time_cnt,
    }

    kpis = {
        'totalPoles': len(poles),
        'healthyPoles': sum(1 for p in poles if p['conditionStatus'] == 'Healthy'),
        'criticalOrFaultPoles': sum(1 for p in poles if p['conditionStatus'] in ('Critical', 'Under Repair', 'Maintenance Required')),
        'preventiveDuePoles': len(preventive_candidates),
        'activeOutages': sum(1 for o in outages if o['status'] in ('ACTIVE', 'RESTORATION_IN_PROGRESS')),
        'scheduledOutages': sum(1 for o in outages if o['status'] == 'SCHEDULED'),
        'resolvedOutages': sum(1 for o in outages if o['status'] == 'RESOLVED'),
        'openTasks': sum(1 for t in tasks if t['status'] not in ('VERIFIED',)),
        'awaitingVerification': sum(1 for t in tasks if t['status'] == 'WORK_COMPLETED'),
        'transformersCount': len(transformers),
        'householdsCoveredDemo': hh_total_demo,
        'auditEventsCount': len(audit_logs),
        'citizenIntimationsCount': len(outage_notifications),
    }

    return {
        'success': True,
        'isDemoInfrastructure': True,
        'demoDisclaimer': 'Demonstration infrastructure & household aggregates are labeled DEMO until connected to verified APEPDCL utility GIS feeds.',
        'profile': prof,
        'kpis': kpis,
        'divisions': divisions,
        'sections': sections,
        'feeders': feeders,
        'transformers': transformers,
        'poles': poles,
        'tasks': tasks,
        'outages': outages,
        'outageNotifications': outage_notifications,
        'auditLogs': audit_logs,
        'auditSummary': audit_summary,
        'linemen': linemen,
        'linemanWorkload': workload,
        'preventiveCandidates': preventive_candidates,
        'citizenElectricalComplaints': elec_complaints,
        'analytics': {
            'wardOutageFrequency': ward_outage_freq,
            'plannedOutagesCount': planned_cnt,
            'unexpectedOutagesCount': unexpected_cnt,
            'avgOutageDurationHours': round(sum(outage_durations) / len(outage_durations), 1) if outage_durations else None,
            'repeatedFaultPoles': [{'poleCode': k, 'faultCount': v} for k, v in sorted(pole_fault_counts.items(), key=lambda x: x[1], reverse=True) if v >= 1],
        },
    }, None


def get_pole_detail(conn, auth_user, pole_code_or_id):
    prof = get_elec_profile(conn, auth_user)
    if not prof:
        return 'FORBIDDEN', 'Unauthorized.'
    cur = conn.cursor()
    cur.execute('''
        SELECT p.*, t.transformerCode, t.location as transformerLocation, t.capacityKva,
               f.feederCode, f.name as feederName, f.substationName,
               s.name as sectionName, d.name as divisionName
        FROM electricity_poles p
        LEFT JOIN electricity_transformers t ON p.transformerId = t.id
        LEFT JOIN electricity_feeders f ON p.feederId = f.id
        LEFT JOIN electricity_sections s ON p.sectionId = s.id
        LEFT JOIN electricity_divisions d ON p.divisionId = d.id
        WHERE p.id = ? OR UPPER(p.poleCode) = UPPER(?)
        LIMIT 1
    ''', (pole_code_or_id, pole_code_or_id))
    row = cur.fetchone()
    if not row:
        return 'NOT_FOUND', f'Pole {pole_code_or_id} not found.'
    pole = dict(row)

    role = prof['elecRole']
    if role == 'ELEC_DIVISION_OFFICER' and pole['divisionId'] != prof.get('divisionId'):
        return 'FORBIDDEN', 'Pole is outside your Electricity Division.'
    if role == 'ELEC_SECTION_OFFICER' and pole['sectionId'] != prof.get('sectionId'):
        return 'FORBIDDEN', 'Pole is outside your Electricity Section.'
    if role == 'ELEC_LINEMAN' and str(pole.get('assignedLinemanEmail') or '').lower() != str(prof['userEmail']).lower():
        return 'FORBIDDEN', 'Lineman may inspect assigned poles only.'

    cur.execute('SELECT * FROM electricity_maintenance_history WHERE poleId = ? ORDER BY createdAt DESC LIMIT 30', (pole['id'],))
    history = [dict(h) for h in cur.fetchall()]
    cur.execute('SELECT * FROM electricity_lineman_tasks WHERE poleId = ? ORDER BY createdAt DESC LIMIT 20', (pole['id'],))
    tasks = [dict(t) for t in cur.fetchall()]
    cur.execute('SELECT serviceAreaRef, consumerCount FROM electricity_households WHERE poleId = ?', (pole['id'],))
    hh = [dict(x) for x in cur.fetchall()]

    return {'success': True, 'pole': pole, 'maintenanceHistory': history, 'tasks': tasks, 'serviceAreas': hh}, None


def create_pole(conn, auth_user, body):
    prof = get_elec_profile(conn, auth_user)
    if not prof or prof['elecRole'] not in ('ELEC_ADMIN', 'ELEC_DIVISION_OFFICER', 'ELEC_SECTION_OFFICER'):
        return 403, {'success': False, 'error': 'Forbidden: Only Electricity Officers or Administrator may register poles.'}

    pole_code = str(body.get('poleCode') or '').strip().upper()
    if not pole_code or len(pole_code) < 5:
        return 400, {'success': False, 'error': 'Valid Pole Identification Number is required (e.g. KKD-W12-P005).'}
    try:
        ward_num = int(body.get('wardNumber') or 0)
    except Exception:
        ward_num = 0
    if ward_num < 1 or ward_num > 66:
        return 400, {'success': False, 'error': 'Ward number must be between 1 and 66.'}

    section_id = (body.get('sectionId') or prof.get('sectionId') or 'SEC-KKD-MKT').strip()
    transformer_id = (body.get('transformerId') or 'TRF-KKD-W12-01').strip()
    location_label = str(body.get('locationLabel') or '').strip()
    condition = str(body.get('conditionStatus') or 'Healthy').strip()
    if condition not in POLE_CONDITIONS:
        condition = 'Healthy'
    if not location_label:
        return 400, {'success': False, 'error': 'Pole location description is required.'}

    cur = conn.cursor()
    cur.execute('SELECT divisionId FROM electricity_sections WHERE id = ?', (section_id,))
    srow = cur.fetchone()
    if not srow:
        return 400, {'success': False, 'error': f'Section {section_id} not found.'}
    div_id = srow['divisionId']

    if prof['elecRole'] == 'ELEC_DIVISION_OFFICER' and div_id != prof.get('divisionId'):
        return 403, {'success': False, 'error': 'Cannot register pole outside your Division.'}
    if prof['elecRole'] == 'ELEC_SECTION_OFFICER' and section_id != prof.get('sectionId'):
        return 403, {'success': False, 'error': 'Cannot register pole outside your Section.'}

    cur.execute('SELECT feederId FROM electricity_transformers WHERE id = ?', (transformer_id,))
    trow = cur.fetchone()
    feeder_id = trow['feederId'] if trow else (body.get('feederId') or 'FDR-KKD-02')

    cur.execute('SELECT id FROM electricity_poles WHERE UPPER(poleCode) = ?', (pole_code,))
    if cur.fetchone():
        return 409, {'success': False, 'error': f'Pole ID {pole_code} already exists.'}

    lm_email = (body.get('assignedLinemanEmail') or '').strip().lower() or None
    lm_name = None
    if lm_email:
        cur.execute('SELECT name FROM users WHERE LOWER(TRIM(email)) = ? AND department = "electricity"', (lm_email,))
        urow = cur.fetchone()
        if urow:
            lm_name = urow['name']

    ts = now_ms()
    pid = f"POLE-{pole_code}"
    cur.execute('''
        INSERT INTO electricity_poles (
            id, poleCode, wardNumber, sectionId, divisionId, feederId, transformerId,
            locationLabel, lat, lng, conditionStatus, faultStatus, lastInspectionAt,
            assignedLinemanEmail, assignedLinemanName, serviceAreaRef, isDemo, createdAt
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        pid, pole_code, ward_num, section_id, div_id, feeder_id, transformer_id,
        location_label, body.get('lat'), body.get('lng'), condition,
        str(body.get('faultStatus') or 'No Active Fault'), ts,
        lm_email, lm_name, str(body.get('serviceAreaRef') or f'SA-KKD-W{ward_num:02d}'),
        1 if body.get('isDemo', True) else 0, ts
    ))
    _log_elec_audit(cur, 'POLE', pid, prof, auth_user.get('email'), 'POLE_REGISTERED', f"Registered pole {pole_code} in Ward {ward_num}", div_id, section_id, ward_num)
    conn.commit()
    return 200, {'success': True, 'poleId': pid, 'poleCode': pole_code}


def assign_lineman_task(conn, auth_user, body):
    prof = get_elec_profile(conn, auth_user)
    if not prof or prof['elecRole'] not in ('ELEC_ADMIN', 'ELEC_DIVISION_OFFICER', 'ELEC_SECTION_OFFICER'):
        return 403, {'success': False, 'error': 'Forbidden: Only Electricity Officers or Administrator can assign linemen.'}

    pole_ref = str(body.get('poleId') or body.get('poleCode') or '').strip()
    lineman_email = str(body.get('linemanEmail') or body.get('assignedToEmail') or '').strip().lower()
    title = str(body.get('title') or '').strip()
    desc = str(body.get('description') or title).strip()
    fault_type = str(body.get('faultType') or 'Maintenance Request').strip()
    priority = str(body.get('priority') or 'high').strip().lower()
    if priority not in ('low', 'medium', 'high', 'critical'):
        priority = 'high'

    if not pole_ref or not lineman_email or not title:
        return 400, {'success': False, 'error': 'Pole, target lineman, and task title are required.'}

    cur = conn.cursor()
    cur.execute('SELECT * FROM electricity_poles WHERE id = ? OR UPPER(poleCode) = UPPER(?)', (pole_ref, pole_ref))
    prow = cur.fetchone()
    if not prow:
        return 404, {'success': False, 'error': f'Pole {pole_ref} not found.'}
    pole = dict(prow)

    if prof['elecRole'] == 'ELEC_DIVISION_OFFICER' and pole['divisionId'] != prof.get('divisionId'):
        return 403, {'success': False, 'error': 'Pole belongs to another Division.'}
    if prof['elecRole'] == 'ELEC_SECTION_OFFICER' and pole['sectionId'] != prof.get('sectionId'):
        return 403, {'success': False, 'error': 'Pole belongs to another Section.'}

    cur.execute('''
        SELECT u.name, up.elecRole
        FROM users u JOIN electricity_user_profiles up ON LOWER(TRIM(u.email)) = LOWER(TRIM(up.userEmail))
        WHERE LOWER(TRIM(u.email)) = ? AND u.department = 'electricity' AND up.elecRole = 'ELEC_LINEMAN'
    ''', (lineman_email,))
    lrow = cur.fetchone()
    if not lrow:
        return 400, {'success': False, 'error': 'Target account is not a valid Electricity Lineman.'}
    lm_name = lrow['name']

    ts = now_ms()
    tid = f"ETSK-{datetime.now(IST).strftime('%Y')}-{secrets.randbelow(9000) + 1000}"
    sla_ms = ts + (12 * 3600 * 1000 if priority == 'critical' else 24 * 3600 * 1000)
    cur.execute('''
        INSERT INTO electricity_lineman_tasks (
            id, poleId, poleCode, transformerId, sectionId, divisionId, wardNumber, locationLabel,
            title, description, faultType, priority, status, assignedToEmail, assignedToName,
            assignedByEmail, assignedByName, assignedAt, slaDeadlineAt, createdAt
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 'ASSIGNED', ?, ?, ?, ?, ?, ?, ?)
    ''', (
        tid, pole['id'], pole['poleCode'], pole['transformerId'], pole['sectionId'], pole['divisionId'],
        pole['wardNumber'], pole['locationLabel'], title, desc, fault_type, priority,
        lineman_email, lm_name, auth_user.get('email'), auth_user.get('name'), ts, sla_ms, ts
    ))

    new_cond = 'Under Repair' if priority in ('critical', 'high') else 'Maintenance Required'
    cur.execute('''
        UPDATE electricity_poles
        SET assignedLinemanEmail = ?, assignedLinemanName = ?, conditionStatus = ?, faultStatus = ?
        WHERE id = ?
    ''', (lineman_email, lm_name, new_cond, fault_type, pole['id']))

    cur.execute('''
        INSERT INTO electricity_maintenance_history (
            id, poleId, poleCode, transformerId, taskId, wardNumber, actionType,
            conditionBefore, conditionAfter, performedBy, notes, createdAt
        ) VALUES (?, ?, ?, ?, ?, ?, 'LINEMAN_ASSIGNED', ?, ?, ?, ?, ?)
    ''', (
        f"EMH-{ts}-{secrets.randbelow(900)+100}", pole['id'], pole['poleCode'], pole['transformerId'],
        tid, pole['wardNumber'], pole['conditionStatus'], new_cond, auth_user.get('name') or 'Officer',
        f"Assigned to {lm_name}: {title}", ts
    ))

    _log_elec_audit(cur, 'TASK', tid, prof, auth_user.get('email'), 'LINEMAN_ASSIGNED', f"Assigned {pole['poleCode']} to {lineman_email}", pole['divisionId'], pole['sectionId'], pole['wardNumber'])
    conn.commit()
    return 200, {'success': True, 'taskId': tid, 'assignedToName': lm_name, 'poleCode': pole['poleCode']}


def update_lineman_task_action(conn, auth_user, task_id, body):
    """Lineman progress/completion actions OR Officer verification."""
    prof = get_elec_profile(conn, auth_user)
    if not prof:
        return 403, {'success': False, 'error': 'Electricity credentials required.'}

    action = str(body.get('action') or '').strip().upper()
    cur = conn.cursor()
    cur.execute('SELECT * FROM electricity_lineman_tasks WHERE id = ?', (task_id,))
    trow = cur.fetchone()
    if not trow:
        return 404, {'success': False, 'error': f'Task {task_id} not found.'}
    task = dict(trow)

    role = prof['elecRole']
    u_email = str(auth_user.get('email') or '').strip().lower()
    ts = now_ms()

    if action == 'VERIFY':
        if role not in ('ELEC_ADMIN', 'ELEC_DIVISION_OFFICER', 'ELEC_SECTION_OFFICER'):
            return 403, {'success': False, 'error': 'Only Electricity Officers or Administrator may verify completed lineman work.'}
        if role == 'ELEC_DIVISION_OFFICER' and task['divisionId'] != prof.get('divisionId'):
            return 403, {'success': False, 'error': 'Task is outside your Division.'}
        if role == 'ELEC_SECTION_OFFICER' and task['sectionId'] != prof.get('sectionId'):
            return 403, {'success': False, 'error': 'Task is outside your Section.'}
        if task['status'] != 'WORK_COMPLETED':
            return 400, {'success': False, 'error': 'Task must be marked completed by the lineman before verification.'}

        vnotes = str(body.get('notes') or 'Field inspection verified clean & safe.').strip()
        cur.execute('''
            UPDATE electricity_lineman_tasks
            SET status = 'VERIFIED', verifiedAt = ?, verifiedByEmail = ?, verificationNotes = ?
            WHERE id = ?
        ''', (ts, u_email, vnotes, task_id))
        cur.execute('''
            UPDATE electricity_poles
            SET conditionStatus = 'Healthy', faultStatus = 'No Active Fault', lastInspectionAt = ?
            WHERE id = ?
        ''', (ts, task['poleId']))
        cur.execute('''
            INSERT INTO electricity_maintenance_history (
                id, poleId, poleCode, transformerId, taskId, wardNumber, actionType,
                conditionBefore, conditionAfter, performedBy, notes, photoUrl, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, 'WORK_VERIFIED', 'Under Repair', 'Healthy', ?, ?, ?, ?)
        ''', (
            f"EMH-{ts}-{secrets.randbelow(900)+100}", task['poleId'], task['poleCode'], task['transformerId'],
            task_id, task['wardNumber'], auth_user.get('name') or 'Officer', vnotes, task.get('afterPhoto'), ts
        ))
        _log_elec_audit(cur, 'TASK', task_id, prof, u_email, 'TASK_VERIFIED', vnotes, task['divisionId'], task['sectionId'], task['wardNumber'])
        conn.commit()
        return 200, {'success': True, 'taskId': task_id, 'status': 'VERIFIED'}

    # Lineman-specific operations
    if role != 'ELEC_LINEMAN':
        return 403, {'success': False, 'error': 'Forbidden: Only the assigned Lineman can update task field execution.'}
    eff_lm_email = str(prof.get('effectiveLinemanEmail') or u_email).strip().lower()
    if str(task.get('assignedToEmail') or '').strip().lower() != eff_lm_email:
        return 403, {'success': False, 'error': 'Forbidden: Cannot modify another lineman assignment.'}

    notes = str(body.get('notes') or '').strip()
    after_photo = body.get('afterPhoto')
    before_photo = body.get('beforePhoto')
    report_fault_type = str(body.get('faultType') or '').strip()

    if action == 'ACCEPT':
        cur.execute("UPDATE electricity_lineman_tasks SET status = 'ACCEPTED', acceptedAt = ? WHERE id = ?", (ts, task_id))
        new_st = 'ACCEPTED'
    elif action == 'PROGRESS':
        cur.execute("UPDATE electricity_lineman_tasks SET status = 'IN_PROGRESS', acceptedAt = COALESCE(acceptedAt, ?), completionNotes = COALESCE(NULLIF(?, ''), completionNotes) WHERE id = ?", (ts, notes, task_id))
        cur.execute("UPDATE electricity_poles SET conditionStatus = 'Under Repair' WHERE id = ?", (task['poleId'],))
        new_st = 'IN_PROGRESS'
    elif action == 'REPORT_FAULT':
        if not notes and not report_fault_type:
            return 400, {'success': False, 'error': 'Provide fault description (damaged pole / broken wire / transformer issue).'}
        f_txt = f"{report_fault_type + ': ' if report_fault_type else ''}{notes}"
        cur.execute("UPDATE electricity_poles SET conditionStatus = 'Critical', faultStatus = ? WHERE id = ?", (f_txt[:180], task['poleId']))
        cur.execute('''
            INSERT INTO electricity_maintenance_history (
                id, poleId, poleCode, transformerId, taskId, wardNumber, actionType,
                conditionBefore, conditionAfter, performedBy, notes, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, 'FIELD_FAULT_REPORTED', 'Under Repair', 'Critical', ?, ?, ?)
        ''', (
            f"EMH-{ts}-{secrets.randbelow(900)+100}", task['poleId'], task['poleCode'], task['transformerId'],
            task_id, task['wardNumber'], auth_user.get('name') or 'Lineman', f_txt, ts
        ))
        new_st = task['status']
    elif action == 'REQUEST_SUPPORT':
        if not notes:
            return 400, {'success': False, 'error': 'Specify support needed (e.g. bucket van / shutdown permit).'}
        cur.execute("UPDATE electricity_lineman_tasks SET status = 'SUPPORT_REQUESTED', supportRequestNotes = ? WHERE id = ?", (notes, task_id))
        new_st = 'SUPPORT_REQUESTED'
    elif action == 'COMPLETE':
        if not notes:
            return 400, {'success': False, 'error': 'Maintenance completion report is required.'}
        cur.execute('''
            UPDATE electricity_lineman_tasks
            SET status = 'WORK_COMPLETED', completedAt = ?, completionNotes = ?,
                beforePhoto = COALESCE(NULLIF(?, ''), beforePhoto),
                afterPhoto = COALESCE(NULLIF(?, ''), afterPhoto, 'assets/civic/streetlight_fixed.jpg')
            WHERE id = ?
        ''', (ts, notes, before_photo or '', after_photo or '', task_id))
        cur.execute('''
            INSERT INTO electricity_maintenance_history (
                id, poleId, poleCode, transformerId, taskId, wardNumber, actionType,
                conditionBefore, conditionAfter, performedBy, notes, photoUrl, createdAt
            ) VALUES (?, ?, ?, ?, ?, ?, 'MAINTENANCE_COMPLETED', 'Under Repair', 'Pending Verification', ?, ?, ?, ?)
        ''', (
            f"EMH-{ts}-{secrets.randbelow(900)+100}", task['poleId'], task['poleCode'], task['transformerId'],
            task_id, task['wardNumber'], auth_user.get('name') or 'Lineman', notes,
            after_photo or 'assets/civic/streetlight_fixed.jpg', ts
        ))
        new_st = 'WORK_COMPLETED'
    else:
        return 400, {'success': False, 'error': 'Invalid lineman action.'}

    _log_elec_audit(cur, 'TASK', task_id, prof, u_email, f"LINEMAN_{action}", notes or action, task['divisionId'], task['sectionId'], task['wardNumber'])
    conn.commit()
    return 200, {'success': True, 'taskId': task_id, 'status': new_st}


def create_or_update_outage(conn, auth_user, body):
    prof = get_elec_profile(conn, auth_user)
    if not prof or prof['elecRole'] not in ('ELEC_ADMIN', 'ELEC_DIVISION_OFFICER', 'ELEC_SECTION_OFFICER', 'ELEC_CONTROL_OP'):
        return 403, {'success': False, 'error': 'Forbidden: Outage management requires Electricity Officer or Control Room permissions.'}

    cur = conn.cursor()
    ts = now_ms()

    # Update status / mark restored workflow
    outage_id = (body.get('outageId') or '').strip()
    if outage_id:
        cur.execute('SELECT * FROM electricity_outages WHERE id = ? OR outageRef = ?', (outage_id, outage_id))
        orow = cur.fetchone()
        if not orow:
            return 404, {'success': False, 'error': 'Outage record not found.'}
        o = dict(orow)
        if prof['elecRole'] == 'ELEC_DIVISION_OFFICER' and o['divisionId'] != prof.get('divisionId'):
            return 403, {'success': False, 'error': 'Outage outside your Division.'}
        if prof['elecRole'] == 'ELEC_SECTION_OFFICER' and o['sectionId'] != prof.get('sectionId'):
            return 403, {'success': False, 'error': 'Outage outside your Section.'}

        next_status = str(body.get('status') or '').strip().upper()
        if next_status not in OUTAGE_STATUSES:
            return 400, {'success': False, 'error': 'Invalid outage status.'}
        act_rest = ts if next_status == 'RESOLVED' else o.get('actualRestoration')
        cur.execute('''
            UPDATE electricity_outages
            SET status = ?, actualRestoration = ?, assignedTeam = COALESCE(NULLIF(?, ''), assignedTeam)
            WHERE id = ?
        ''', (next_status, act_rest, str(body.get('assignedTeam') or '').strip(), o['id']))
        _log_elec_audit(cur, 'OUTAGE', o['id'], prof, auth_user.get('email'), f'OUTAGE_{next_status}', str(body.get('updateNote') or next_status), o['divisionId'], o['sectionId'], o['wardNumber'])
        conn.commit()
        return 200, {'success': True, 'outageId': o['id'], 'status': next_status}

    # New outage registration
    try:
        ward_num = int(body.get('wardNumber') or 0)
    except Exception:
        ward_num = 0
    if ward_num < 1 or ward_num > 66:
        return 400, {'success': False, 'error': 'Valid ward number (1–66) is required.'}

    category = str(body.get('category') or 'Emergency power failure').strip()
    if category not in OUTAGE_CATEGORIES:
        return 400, {'success': False, 'error': 'Unsupported outage category.'}

    affected_area = str(body.get('affectedArea') or '').strip()
    reason = str(body.get('reason') or '').strip()
    if not affected_area or not reason:
        return 400, {'success': False, 'error': 'Affected area and outage reason are required.'}

    section_id = (body.get('sectionId') or prof.get('sectionId') or 'SEC-KKD-MKT').strip()
    cur.execute('SELECT divisionId FROM electricity_sections WHERE id = ?', (section_id,))
    srow = cur.fetchone()
    div_id = srow['divisionId'] if srow else (prof.get('divisionId') or 'DIV-KKD-NORTH')

    if prof['elecRole'] == 'ELEC_DIVISION_OFFICER' and div_id != prof.get('divisionId'):
        return 403, {'success': False, 'error': 'Cannot register outage outside your Division.'}
    if prof['elecRole'] == 'ELEC_SECTION_OFFICER' and section_id != prof.get('sectionId'):
        return 403, {'success': False, 'error': 'Cannot register outage outside your Section.'}

    is_planned = 1 if (category == 'Planned maintenance' or bool(body.get('isPlanned'))) else 0
    start_ms = int(body.get('startTime') or ts)
    est_hours = float(body.get('estimatedHours') or 2.5)
    est_rest_ms = int(body.get('estimatedRestoration') or (start_ms + int(est_hours * 3600 * 1000)))
    init_status = 'SCHEDULED' if (is_planned and start_ms > ts) else 'ACTIVE'

    out_ref = f"KKD-OUT-{datetime.now(IST).strftime('%Y')}-{secrets.randbelow(900) + 100}"
    oid = f"OUT-{ts}-{secrets.randbelow(900) + 100}"

    cur.execute('''
        INSERT INTO electricity_outages (
            id, outageRef, divisionId, sectionId, wardNumber, affectedArea, feederId, transformerId,
            relatedPoleCodes, reason, category, isPlanned, startTime, estimatedRestoration, actualRestoration,
            responsibleOfficer, assignedTeam, status, createdByEmail, createdAt, isDemo
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, NULL, ?, ?, ?, ?, ?, 1)
    ''', (
        oid, out_ref, div_id, section_id, ward_num, affected_area,
        body.get('feederId') or 'FDR-KKD-02',
        body.get('transformerId') or 'TRF-KKD-W12-01',
        str(body.get('relatedPoleCodes') or ''),
        reason, category, is_planned, start_ms, est_rest_ms,
        auth_user.get('name') or 'Electricity Officer',
        str(body.get('assignedTeam') or 'Rapid Lineman Crew'),
        init_status, auth_user.get('email'), ts
    ))
    _log_elec_audit(cur, 'OUTAGE', oid, prof, auth_user.get('email'), 'OUTAGE_REGISTERED', f"{out_ref}: {category} in Ward {ward_num}", div_id, section_id, ward_num)
    conn.commit()
    return 200, {'success': True, 'outageId': oid, 'outageRef': out_ref, 'status': init_status, 'isPlanned': is_planned}


def publish_household_outage_notification(conn, auth_user, body, citizen_notif_inserter=None):
    """Publishes multi-channel household power notification (honest DEMO flags for SMS/WhatsApp; real In-App citizen delivery)."""
    prof = get_elec_profile(conn, auth_user)
    if not prof or prof['elecRole'] not in ('ELEC_ADMIN', 'ELEC_DIVISION_OFFICER', 'ELEC_SECTION_OFFICER', 'ELEC_CONTROL_OP'):
        return 403, {'success': False, 'error': 'Forbidden: Insufficient privileges to publish household outage notifications.'}, []

    outage_id = (body.get('outageId') or '').strip()
    latest_update = str(body.get('latestUpdate') or '').strip()
    latest_update_te = str(body.get('messageTe') or '').strip()
    channels = body.get('channels') or ['IN_APP', 'SMS_DEMO', 'EMAIL', 'WHATSAPP_DEMO']
    if not isinstance(channels, list) or not channels:
        channels = ['IN_APP']
    if not latest_update:
        return 400, {'success': False, 'error': 'Latest update message is required to intimate citizens.'}, []

    cur = conn.cursor()
    if not outage_id or outage_id == '__QUICK_BROADCAST__':
        # Fast direct Citizen Power Outage Intimation: create matching outage record seamlessly
        c_code, c_res = create_or_update_outage(conn, auth_user, {
            'wardNumber': body.get('wardNumber') or 12,
            'sectionId': body.get('sectionId') or prof.get('sectionId') or 'SEC-KKD-MKT',
            'category': body.get('category') or 'Emergency power failure',
            'isPlanned': bool(body.get('isPlanned')),
            'affectedArea': body.get('affectedArea') or f"Ward {body.get('wardNumber') or 12} Distribution Zone",
            'relatedPoleCodes': body.get('relatedPoleCodes') or '',
            'reason': latest_update,
            'estimatedHours': float(body.get('estimatedHours') or 2.0),
            'startTime': body.get('startTime') or now_ms(),
        })
        if c_code != 200:
            return c_code, c_res, []
        outage_id = c_res['outageId']

    cur.execute('SELECT * FROM electricity_outages WHERE id = ? OR outageRef = ?', (outage_id, outage_id))
    orow = cur.fetchone()
    if not orow:
        return 404, {'success': False, 'error': 'Outage record not found.'}, []
    o = dict(orow)

    if prof['elecRole'] == 'ELEC_DIVISION_OFFICER' and o['divisionId'] != prof.get('divisionId'):
        return 403, {'success': False, 'error': 'Cannot publish notification outside your Division.'}, []
    if prof['elecRole'] == 'ELEC_SECTION_OFFICER' and o['sectionId'] != prof.get('sectionId'):
        return 403, {'success': False, 'error': 'Cannot publish notification outside your Section.'}, []

    cur.execute('SELECT SUM(consumerCount) FROM electricity_households WHERE wardNumber = ?', (o['wardNumber'],))
    hh_cnt = int((cur.fetchone()[0]) or 45)

    ts = now_ms()
    nid = f"ENOTIF-{ts}-{secrets.randbelow(900) + 100}"
    o_type = f"{'Planned' if o['isPlanned'] else 'Emergency'} / {o['category']}"
    smtp_ok = bool(os.environ.get('SMTP_USER') and os.environ.get('SMTP_PASS')) if 'os' in globals() else False
    del_summary = {
        'affectedHouseholdsDemoCount': hh_cnt,
        'inApp': 'LIVE_DELIVERED' if 'IN_APP' in channels else 'NOT_SELECTED',
        'sms': 'SIMULATED_DEMO_PREVIEW (No SMS gateway configured)' if any('SMS' in str(c).upper() for c in channels) else 'NOT_SELECTED',
        'whatsapp': 'SIMULATED_DEMO_PREVIEW (No WhatsApp Business API configured)' if any('WHATSAPP' in str(c).upper() for c in channels) else 'NOT_SELECTED',
        'email': ('READY' if smtp_ok else 'REQUIRES_SMTP_CONFIG') if any('EMAIL' in str(c).upper() for c in channels) else 'NOT_SELECTED',
    }

    cur.execute('''
        INSERT INTO electricity_outage_notifications (
            id, outageId, outageRef, wardNumber, affectedArea, outageType, reason,
            startTime, expectedRestoration, latestUpdate, complaintRef, channelsJson,
            deliverySummaryJson, isSimulatedDemo, createdByName, createdAt
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 1, ?, ?)
    ''', (
        nid, o['id'], o['outageRef'], o['wardNumber'], o['affectedArea'], o_type,
        o['reason'], o['startTime'], o['estimatedRestoration'], latest_update,
        o['outageRef'], json.dumps(channels), json.dumps(del_summary),
        auth_user.get('name') or 'Electricity Control Operator', ts
    ))

    # Also bridge In-App notification cleanly to Citizen Portal users cleanly (scoped public ward alert)
    emitted_cit_notifs = []
    if callable(citizen_notif_inserter) and 'IN_APP' in channels:
        est_str = fmt_ist(o['estimatedRestoration'])
        start_str = fmt_ist(o['startTime'])
        msg_te_body = latest_update_te or latest_update
        citem = citizen_notif_inserter(
            cur,
            recipient_user_id=None,
            recipient_email=None,
            recipient_name=None,
            category='civic',
            notification_type='ELECTRICITY_OUTAGE_ALERT',
            related_issue_id=o['outageRef'],
            ward_number=o['wardNumber'],
            stall_or_title=f"Ward {o['wardNumber']} Power Outage Notice",
            title_en=f"Power Update — Ward {o['wardNumber']} ({'Planned' if o['isPlanned'] else 'Emergency'})",
            title_te=f"విద్యుత్ సరఫరా సమాచారం — వార్డు {o['wardNumber']} ({'ముందస్తు నిర్వహణ' if o['isPlanned'] else 'అత్యవసర అంతరాయం'})",
            message_en=f"{o['affectedArea']}: {latest_update} Start: {start_str} • Est. Restoration: {est_str}. Ref: {o['outageRef']}",
            message_te=f"{o['affectedArea']}: {msg_te_body} ప్రారంభం: {start_str} • పునరుద్ధరణ అంచనా: {est_str}. రిఫరెన్స్: {o['outageRef']}",
            action_type='VIEW_OUTAGE_UPDATE',
            action_label_en='View Ward Outage Status',
            action_label_te='వార్డు విద్యుత్ స్థితి చూడండి',
            meta={
                'outageRef': o['outageRef'],
                'wardNumber': o['wardNumber'],
                'affectedArea': o['affectedArea'],
                'outageType': o_type,
                'reason': o['reason'],
                'startTime': o['startTime'],
                'expectedRestoration': o['estimatedRestoration'],
                'latestUpdate': latest_update,
                'latestUpdateTe': msg_te_body,
                'isSimulatedSmsWhatsappDemo': True,
                'deliverySummary': del_summary
            },
            is_public_alert=1,
            dedup_key=f"ELEC_OUT_NOTIF:{nid}",
            created_at=ts
        )
        if citem:
            emitted_cit_notifs.append(citem)

    _log_elec_audit(cur, 'OUTAGE_NOTIFICATION', nid, prof, auth_user.get('email'), 'HOUSEHOLD_NOTIF_PUBLISHED', f"Intimated ~{hh_cnt} demo households in Ward {o['wardNumber']} ({o['affectedArea']})", o['divisionId'], o['sectionId'], o['wardNumber'])
    conn.commit()
    return 200, {'success': True, 'notificationId': nid, 'outageRef': o['outageRef'], 'deliverySummary': del_summary, 'isSimulatedDemo': True}, emitted_cit_notifs


def export_electricity_audit_csv(conn, auth_user):
    """Exports role-scoped Electricity Department Audit Trail as CSV."""
    payload, err = get_electricity_dashboard_data(conn, auth_user, {})
    if payload == 'FORBIDDEN':
        return 'FORBIDDEN', err
    buf = io.StringIO()
    writer = csv.writer(buf)
    elec_ref = official_directory.format_officer_reference_line('electricity', prefix='Department Reference')
    if elec_ref:
        writer.writerow(['Report', 'Electricity Department Audit & Compliance Ledger'])
        writer.writerow(['Reference', f"{elec_ref} (Reference listing only)"])
        writer.writerow([])
    writer.writerow(['Audit Event ID', 'Timestamp (IST)', 'Entity Type', 'Entity ID', 'Ward', 'Action Type', 'Actor', 'Role', 'Details'])
    for row in payload.get('auditLogs', []):
        writer.writerow([
            row.get('id', ''),
            fmt_ist(row.get('createdAt')),
            row.get('entityType', ''),
            row.get('entityId', ''),
            row.get('wardNumber') or '',
            row.get('actionType', ''),
            row.get('actorEmail', ''),
            row.get('actorRole', ''),
            row.get('details', ''),
        ])
    return buf.getvalue(), None


def get_public_outage_summary(conn, ward_number=None):
    """Citizen/Household public power outage & scheduled maintenance view (zero household PII exposed)."""
    cur = conn.cursor()
    params = []
    w_sql = ''
    if ward_number is not None:
        w_sql = 'WHERE wardNumber = ?'
        params.append(int(ward_number))
    cur.execute(f'''
        SELECT id, outageRef, wardNumber, affectedArea, feederId, relatedPoleCodes,
               reason, category, isPlanned, startTime, estimatedRestoration, actualRestoration,
               responsibleOfficer, assignedTeam, status, isDemo
        FROM electricity_outages
        {w_sql}
        ORDER BY CASE status WHEN 'ACTIVE' THEN 1 WHEN 'RESTORATION_IN_PROGRESS' THEN 2 WHEN 'SCHEDULED' THEN 3 ELSE 4 END, startTime DESC
        LIMIT 60
    ''', params)
    outages = [dict(r) for r in cur.fetchall()]

    n_sql = 'WHERE wardNumber = ?' if ward_number is not None else ''
    cur.execute(f'''
        SELECT id, outageRef, wardNumber, affectedArea, outageType, reason, startTime,
               expectedRestoration, latestUpdate, isSimulatedDemo, createdAt
        FROM electricity_outage_notifications
        {n_sql}
        ORDER BY createdAt DESC LIMIT 30
    ''', params)
    notifications = [dict(r) for r in cur.fetchall()]

    return {
        'success': True,
        'isDemoInfrastructure': True,
        'safetyNoticeEn': 'SAFETY WARNING: Stay away from fallen electrical wires, leaning poles, or sparking transformers. Never touch or inspect damaged electrical equipment.',
        'safetyNoticeTe': 'భద్రతా హెచ్చరిక: తెగిపడిన విద్యుత్ తీగలు, దెబ్బతిన్న స్తంభాలు లేదా నిప్పురవ్వలు వచ్చే ట్రాన్స్‌ఫార్మర్లకు దూరంగా ఉండండి. వాటిని తాకవద్దు.',
        'activeOutages': [o for o in outages if o['status'] in ('ACTIVE', 'RESTORATION_IN_PROGRESS')],
        'plannedMaintenance': [o for o in outages if int(o.get('isPlanned') or 0) == 1 and o['status'] != 'RESOLVED'],
        'resolvedOutages': [o for o in outages if o['status'] == 'RESOLVED'],
        'notifications': notifications,
    }
