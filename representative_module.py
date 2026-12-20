"""
Smart Civic Connect — Kakinada Municipal Corporation (KMC)
Module: representative_module.py

Implements the complete Corporator & Mayor Management Module:
1. Safe SQLite schema & idempotent migrations (user_roles, sla_escalations, daily_reports, notifications, report_delivery_logs, sessions.activeRole).
2. Server-side multi-role authorization & switching (Municipal Officer / Corporator / Mayor) without self-elevation.
3. Ward-level Corporator analytics & strict ward isolation (Ward 1-66).
4. City-wide Mayor analytics across all 66 Kakinada wards (from real SQLite records only).
5. Automatic 48-hour SLA escalation engine & persistent scheduler (Asia/Kolkata IST) with DB deduplication & non-destructive accountability tracking.
6. Scheduled daily IST report generation (8:00 AM IST covering 00:00:00-23:59:59 IST previous day + live outstanding snapshot).
7. Notification Centre (unread/read/severity/links) + configurable SMTP email dispatch & retry ledger.
8. Zero-dependency pure-Python PDF report generator (%PDF-1.4).
"""

import hashlib
import json
import os
import re
import secrets
import smtplib
import threading
import time
from datetime import datetime, timedelta
from email.mime.application import MIMEApplication
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from datetime import timedelta, timezone as dt_timezone

import kakinada_gis
import official_directory

try:
    from zoneinfo import ZoneInfo
    IST = ZoneInfo("Asia/Kolkata")
except Exception:
    IST = dt_timezone(timedelta(hours=5, minutes=30), name="IST")
HOUR_MS = 3600 * 1000
SLA_48H_MS = 48 * HOUR_MS
APPROACHING_WINDOW_MS = 12 * HOUR_MS  # <= 12h left to 48h SLA

ALLOWED_ADMIN_ROLES = ('MUNICIPAL_OFFICER', 'CORPORATOR', 'MAYOR')

# Configurable daily schedule (IST) & SMTP settings from environment variables
DAILY_REPORT_HOUR_IST = int(os.environ.get('DAILY_REPORT_HOUR_IST', 8))
DAILY_REPORT_MINUTE_IST = int(os.environ.get('DAILY_REPORT_MINUTE_IST', 0))
SMTP_MAX_RETRY_ATTEMPTS = int(os.environ.get('SMTP_MAX_RETRY_ATTEMPTS', 3))
WEAK_PASSWORDS = {
    'password', 'password123', '123456', '12345678', '123456789',
    'admin', 'admin123', 'qwerty', 'letmein', 'scada123', 'kakinada', 'welcome'
}
_SCHEDULER_WAKE_EVENT = threading.Event()


# ------------------------------------------------------------------------------
# 1. TIMEZONE & WARD HELPERS
# ------------------------------------------------------------------------------
def now_ms() -> int:
    return int(time.time() * 1000)


def fmt_ist(ts_ms: int, fmt: str = '%d %b %Y, %I:%M %p IST') -> str:
    if not ts_ms:
        return 'N/A'
    dt = datetime.fromtimestamp(float(ts_ms) / 1000.0, tz=IST)
    return dt.strftime(fmt)


def ist_day_bounds_ms(date_str: str):
    """Returns (start_ms, end_ms, start_iso, end_iso) in Asia/Kolkata for YYYY-MM-DD."""
    dt = datetime.strptime(date_str, '%Y-%m-%d').replace(tzinfo=IST)
    start_dt = dt.replace(hour=0, minute=0, second=0, microsecond=0)
    end_dt = dt.replace(hour=23, minute=59, second=59, microsecond=999000)
    return (
        int(start_dt.timestamp() * 1000),
        int(end_dt.timestamp() * 1000),
        start_dt.strftime('%Y-%m-%d 00:00:00 IST'),
        end_dt.strftime('%Y-%m-%d 23:59:59 IST'),
    )


def issue_kmc_ward_number(issue: dict):
    """
    Returns integer ward number (1..66) if the complaint belongs to Kakinada Municipal Corporation.
    Does not conflate non-Kakinada cities (e.g., Surampalem Ward 12) unless wardNumber is explicitly 1..66.
    """
    if not issue:
        return None
    wn = issue.get('wardNumber')
    if wn is not None and str(wn).strip() != '':
        try:
            num = int(wn)
            if 1 <= num <= 66:
                return num
        except (ValueError, TypeError):
            pass

    city = str(issue.get('city') or '').strip().lower()
    if city in ('municipal corporation', 'urban local body', 'municipal area', 'municipal', 'kakinada'):
        for field in (issue.get('ward'), issue.get('location')):
            if field:
                m = re.search(r'\bward\s*(\d{1,2})\b', str(field), re.IGNORECASE)
                if m:
                    num = int(m.group(1))
                    if 1 <= num <= 66:
                        return num
    return None


def is_kmc_issue(issue: dict) -> bool:
    """True if complaint is part of Municipal Corporation scope."""
    if not issue:
        return False
    if issue_kmc_ward_number(issue) is not None:
        return True
    city = str(issue.get('city') or '').strip().lower()
    return city in ('municipal corporation', 'urban local body', 'municipal area', 'municipal', 'kakinada')


# ------------------------------------------------------------------------------
# 2. DATABASE SCHEMA & SAFE MIGRATIONS
# ------------------------------------------------------------------------------
def _init_rep_tables_impl(conn, hash_password_fn, verify_password_fn=None):
    """Creates Corporator & Mayor tables/columns safely without modifying existing complaints."""
    cur = conn.cursor()

    # Safe alteration: sessions.activeRole & sessions.activeWardNumber
    cur.execute("PRAGMA table_info(sessions)")
    sess_cols = [r[1] if not isinstance(r, dict) else r['name'] for r in cur.fetchall()]
    if 'activeRole' not in sess_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN activeRole TEXT")
    if 'activeWardNumber' not in sess_cols:
        cur.execute("ALTER TABLE sessions ADD COLUMN activeWardNumber INTEGER")

    # Safe alteration: municipal_representatives.user_email
    cur.execute("PRAGMA table_info(municipal_representatives)")
    rep_cols = [r[1] if not isinstance(r, dict) else r['name'] for r in cur.fetchall()]
    if 'user_email' not in rep_cols:
        cur.execute("ALTER TABLE municipal_representatives ADD COLUMN user_email TEXT")

    # Table: user_roles (Strict Admin-Controlled Role Assignments)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS user_roles (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_email TEXT NOT NULL COLLATE NOCASE,
            role TEXT NOT NULL CHECK(role IN ('MUNICIPAL_OFFICER', 'CORPORATOR', 'MAYOR')),
            ward_number INTEGER CHECK(ward_number IS NULL OR (ward_number >= 1 AND ward_number <= 66)),
            is_active INTEGER NOT NULL DEFAULT 1,
            assigned_by TEXT DEFAULT 'SYSTEM_INIT',
            assigned_at INTEGER,
            UNIQUE(user_email, role, ward_number)
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_user_roles_email ON user_roles(user_email, is_active)')
    # Remove any historical duplicates caused by SQLite NULL != NULL in UNIQUE(user_email, role, ward_number)
    cur.execute('''
        DELETE FROM user_roles
        WHERE id NOT IN (
            SELECT MIN(id)
            FROM user_roles
            GROUP BY LOWER(TRIM(user_email)), role, COALESCE(ward_number, 0)
        )
    ''')
    cur.execute('''
        CREATE UNIQUE INDEX IF NOT EXISTS idx_user_roles_unique_scope
        ON user_roles(LOWER(TRIM(user_email)), role, COALESCE(ward_number, 0))
    ''')

    # Table: sla_escalations (Deduplicated 48-Hour SLA Accountability Escalations)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS sla_escalations (
            id TEXT PRIMARY KEY,
            issueId TEXT NOT NULL,
            escalationLevel TEXT NOT NULL DEFAULT 'SLA_48H_BREACH',
            wardNumber INTEGER,
            corporatorName TEXT,
            mayorName TEXT,
            responsibleDepartment TEXT,
            assignedOfficer TEXT,
            complaintDescription TEXT,
            complaintCategory TEXT,
            registrationTimestamp INTEGER,
            slaThresholdTimestamp INTEGER,
            escalationTimestamp INTEGER NOT NULL,
            complaintStatusAtEscalation TEXT,
            hoursElapsed REAL,
            responsibleAuthority TEXT,
            createdAt INTEGER NOT NULL,
            UNIQUE(issueId, escalationLevel)
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_sla_esc_ward ON sla_escalations(wardNumber, escalationTimestamp)')

    # Table: daily_reports (Generated Corporator Ward & Mayor Consolidated Reports)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS daily_reports (
            id TEXT PRIMARY KEY,
            reportType TEXT NOT NULL CHECK(reportType IN ('CORPORATOR_WARD', 'MAYOR_CITY')),
            reportDate TEXT NOT NULL,
            periodStartIst TEXT NOT NULL,
            periodEndIst TEXT NOT NULL,
            wardNumber INTEGER NOT NULL DEFAULT 0,
            recipientName TEXT,
            recipientEmail TEXT,
            summaryJson TEXT NOT NULL,
            generatedAt INTEGER NOT NULL,
            generatedTrigger TEXT DEFAULT 'SCHEDULER',
            UNIQUE(reportType, reportDate, wardNumber)
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_daily_rep_date ON daily_reports(reportDate, reportType, wardNumber)')

    # Table: notifications (Unified Role & Ward Scoped Notification Centre)
    cur.execute('''
        CREATE TABLE IF NOT EXISTS notifications (
            id TEXT PRIMARY KEY,
            recipientEmail TEXT COLLATE NOCASE,
            recipientRole TEXT NOT NULL CHECK(recipientRole IN ('CORPORATOR', 'MAYOR', 'MUNICIPAL_OFFICER')),
            wardNumber INTEGER,
            notificationType TEXT NOT NULL,
            severity TEXT NOT NULL DEFAULT 'medium',
            title TEXT NOT NULL,
            message TEXT NOT NULL,
            relatedIssueId TEXT,
            relatedReportId TEXT,
            dedupKey TEXT UNIQUE,
            isRead INTEGER NOT NULL DEFAULT 0,
            readAt INTEGER,
            createdAt INTEGER NOT NULL
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_notif_role_ward ON notifications(recipientRole, wardNumber, isRead, createdAt)')

    # Table: report_delivery_logs (Audit Ledger & Retry State for In-App / Email Deliveries)
    cur.execute("SELECT sql FROM sqlite_master WHERE type='table' AND name='report_delivery_logs'")
    existing_del_schema = cur.fetchone()
    if existing_del_schema and 'RETRY_PENDING' not in str(existing_del_schema[0] or ''):
        # Safe non-destructive migration to allow RETRY_PENDING alongside existing rows
        cur.execute('''
            CREATE TABLE IF NOT EXISTS report_delivery_logs_new (
                id TEXT PRIMARY KEY,
                reportId TEXT NOT NULL,
                notificationId TEXT,
                recipientEmail TEXT,
                channel TEXT NOT NULL CHECK(channel IN ('IN_APP', 'EMAIL')),
                deliveryStatus TEXT NOT NULL CHECK(deliveryStatus IN ('SENT', 'SKIPPED_NOT_CONFIGURED', 'FAILED', 'RETRY_PENDING', 'RETRYING')),
                attemptCount INTEGER NOT NULL DEFAULT 1,
                failureReason TEXT,
                deliveredAt INTEGER,
                nextRetryAt INTEGER,
                createdAt INTEGER NOT NULL
            )
        ''')
        cur.execute('''
            INSERT OR IGNORE INTO report_delivery_logs_new
            SELECT id, reportId, notificationId, recipientEmail, channel,
                   CASE WHEN deliveryStatus = 'RETRYING' THEN 'RETRY_PENDING' ELSE deliveryStatus END,
                   attemptCount, failureReason, deliveredAt, nextRetryAt, createdAt
            FROM report_delivery_logs
        ''')
        cur.execute('DROP TABLE report_delivery_logs')
        cur.execute('ALTER TABLE report_delivery_logs_new RENAME TO report_delivery_logs')
    else:
        cur.execute('''
            CREATE TABLE IF NOT EXISTS report_delivery_logs (
                id TEXT PRIMARY KEY,
                reportId TEXT NOT NULL,
                notificationId TEXT,
                recipientEmail TEXT,
                channel TEXT NOT NULL CHECK(channel IN ('IN_APP', 'EMAIL')),
                deliveryStatus TEXT NOT NULL CHECK(deliveryStatus IN ('SENT', 'SKIPPED_NOT_CONFIGURED', 'FAILED', 'RETRY_PENDING', 'RETRYING')),
                attemptCount INTEGER NOT NULL DEFAULT 1,
                failureReason TEXT,
                deliveredAt INTEGER,
                nextRetryAt INTEGER,
                createdAt INTEGER NOT NULL
            )
        ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_rep_del_status ON report_delivery_logs(deliveryStatus, nextRetryAt)')

    cur.execute('''
        CREATE TABLE IF NOT EXISTS notification_reads (
            userEmail TEXT NOT NULL COLLATE NOCASE,
            notificationId TEXT NOT NULL,
            readAt INTEGER NOT NULL,
            PRIMARY KEY (userEmail, notificationId)
        )
    ''')
    cur.execute('CREATE INDEX IF NOT EXISTS idx_notif_reads_user ON notification_reads(userEmail)')

    # Safe security columns on users & sessions tables
    cur.execute("PRAGMA table_info(users)")
    user_cols = [r[1] if not isinstance(r, dict) else r['name'] for r in cur.fetchall()]
    for col_name, col_def in (
        ('mustResetPassword', 'INTEGER NOT NULL DEFAULT 0'),
        ('passwordSetupTokenHash', 'TEXT'),
        ('passwordSetupExpires', 'INTEGER'),
        ('provisionedBy', 'TEXT'),
    ):
        if col_name not in user_cols:
            cur.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_def}")

    cur.execute("PRAGMA table_info(sessions)")
    sess_cols_sec = [r[1] if not isinstance(r, dict) else r['name'] for r in cur.fetchall()]
    if 'revokedAt' not in sess_cols_sec:
        cur.execute("ALTER TABLE sessions ADD COLUMN revokedAt INTEGER")
    # Invalidate any legacy static predictable DEMO_TOKEN_* and test_token_* sessions
    cur.execute("DELETE FROM sessions WHERE token LIKE 'DEMO_TOKEN_%' OR token LIKE 'test_token_%'")

    conn.commit()
    seed_representative_accounts(conn, hash_password_fn, verify_password_fn)


def init_representative_tables(conn, hash_password_fn, verify_password_fn=None):
    """Compatibility wrapper ensuring existing password migration runs safely when verifier is supplied."""
    return _init_rep_tables_impl(conn, hash_password_fn, verify_password_fn)


def validate_strong_password(password: str):
    """Enforces unique strong passwords and blocks known default/weak strings."""
    pw = str(password or '').strip()
    if len(pw) < 8:
        return False, 'Password must be at least 8 characters long.'
    if pw.lower() in WEAK_PASSWORDS or 'password123' in pw.lower():
        return False, 'Password is too weak or matches a banned default password.'
    if not any(ch.isalpha() for ch in pw) or not any(ch.isdigit() for ch in pw):
        return False, 'Password must contain both letters and numbers.'
    return True, None


def _new_unusable_provision_hash(hash_password_fn) -> str:
    return hash_password_fn(secrets.token_urlsafe(24))


def seed_representative_accounts(conn, hash_password_fn, verify_password_fn=None):
    """
    Seeds authorized Municipal Officer, Mayor, Dual-Role, and 66 Ward Corporator accounts idempotently
    WITHOUT default static passwords. Accounts require admin provisioning or first-login setup.
    """
    cur = conn.cursor()
    ts = now_ms()

    # Ensure existing municipal officer accounts hold MUNICIPAL_OFFICER strictly
    for off_email in ('admin@municipality.gov.in', 'zonal.officer@andhra.gov.in', 'delhi.officer@mcd.gov.in'):
        cur.execute('''
            INSERT OR IGNORE INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at)
            VALUES (?, 'MUNICIPAL_OFFICER', NULL, 1, 'SYSTEM_SEED', ?)
        ''', (off_email, ts))

    # 1. Dedicated Single-Role Mayor Account (Akula Bhavani)
    mayor_email = 'mayor@municipality.gov.in'
    cur.execute('''
        INSERT OR IGNORE INTO users (
            email, id, name, password, department, roleTitle, officialId, avatar,
            civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, profileCompleted,
            mustResetPassword, provisionedBy
        ) VALUES (?, 'user-kmc-mayor', ?, ?, 'municipal', ?, 'KMC-MAYOR-01', 'AB', 0, 0, ?, 'Andhra Pradesh', 'Municipal Corporation', 'ALL', 1, 1, 'SYSTEM_PROVISION_PENDING')
    ''', (mayor_email, kakinada_gis.KAKINADA_MAYOR, _new_unusable_provision_hash(hash_password_fn), "Hon'ble Mayor — Municipal Corporation", ts))
    cur.execute('''
        INSERT OR IGNORE INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at)
        VALUES (?, 'MAYOR', NULL, 1, 'SYSTEM_SEED', ?)
    ''', (mayor_email, ts))
    cur.execute("UPDATE municipal_representatives SET user_email = ?, city = 'Municipal Corporation' WHERE role = 'Mayor'", (mayor_email,))

    # 2. Dedicated Dual-Role Representative Account (Ward 27 Corporator + Mayor) for single-login switching
    dual_email = 'mayor.ward27@municipality.gov.in'
    cur.execute('''
        INSERT OR IGNORE INTO users (
            email, id, name, password, department, roleTitle, officialId, avatar,
            civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, profileCompleted,
            mustResetPassword, provisionedBy
        ) VALUES (?, 'user-kmc-dual', ?, ?, 'municipal', 'Mayor & Ward 27 Representative (Dual Role)', 'KMC-REP-DUAL', 'AK', 0, 0, ?, 'Andhra Pradesh', 'Municipal Corporation', 'Ward 27', 1, 1, 'SYSTEM_PROVISION_PENDING')
    ''', (dual_email, f"{kakinada_gis.KAKINADA_MAYOR} / Ward 27 Desk", _new_unusable_provision_hash(hash_password_fn), ts))
    cur.execute('''
        INSERT OR IGNORE INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at)
        VALUES (?, 'CORPORATOR', 27, 1, 'SYSTEM_SEED', ?)
    ''', (dual_email, ts))
    cur.execute('''
        INSERT OR IGNORE INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at)
        VALUES (?, 'MAYOR', NULL, 1, 'SYSTEM_SEED', ?)
    ''', (dual_email, ts))

    # 3. Executive Municipal Directorate Triple-Role Account (Municipal Officer + Corporator W12 + Mayor)
    exec_email = 'commissioner.kmc@municipality.gov.in'
    cur.execute('''
        INSERT OR IGNORE INTO users (
            email, id, name, password, department, roleTitle, officialId, avatar,
            civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, profileCompleted,
            mustResetPassword, provisionedBy
        ) VALUES (?, 'user-kmc-exec', 'Municipal Executive Directorate', ?, 'municipal', 'Commissioner & City Directorate (All Municipal Roles)', 'KMC-EXEC-01', 'KD', 0, 0, ?, 'Andhra Pradesh', 'Municipal Corporation', 'ALL', 1, 1, 'SYSTEM_PROVISION_PENDING')
    ''', (exec_email, _new_unusable_provision_hash(hash_password_fn), ts))
    cur.execute('''
        INSERT OR IGNORE INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at)
        VALUES (?, 'MUNICIPAL_OFFICER', NULL, 1, 'SYSTEM_SEED', ?)
    ''', (exec_email, ts))
    cur.execute('''
        INSERT OR IGNORE INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at)
        VALUES (?, 'CORPORATOR', 12, 1, 'SYSTEM_SEED', ?)
    ''', (exec_email, ts))
    cur.execute('''
        INSERT OR IGNORE INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at)
        VALUES (?, 'MAYOR', NULL, 1, 'SYSTEM_SEED', ?)
    ''', (exec_email, ts))

    # 4. All 66 Ward Corporator Accounts (strictly single-role CORPORATOR scoped to their ward)
    for w_no, corp_name in sorted(kakinada_gis.KAKINADA_CORPORATORS.items()):
        c_email = f"ward{w_no}.corporator@municipality.gov.in"
        initials = ''.join([p[0].upper() for p in corp_name.split()[:2] if p]) or f"W{w_no}"
        cur.execute('''
            INSERT OR IGNORE INTO users (
                email, id, name, password, department, roleTitle, officialId, avatar,
                civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, profileCompleted,
                mustResetPassword, provisionedBy
            ) VALUES (?, ?, ?, ?, 'municipal', ?, ?, ?, 0, 0, ?, 'Andhra Pradesh', 'Municipal Corporation', ?, 1, 1, 'SYSTEM_PROVISION_PENDING')
        ''', (
            c_email,
            f"user-kmc-w{w_no}",
            corp_name,
            _new_unusable_provision_hash(hash_password_fn),
            f"Ward {w_no} Corporator — Municipal Corporation",
            f"KMC-WARD-{w_no:02d}",
            initials[:2],
            ts,
            f"Ward {w_no}",
        ))
        cur.execute('''
            INSERT OR IGNORE INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at)
            VALUES (?, 'CORPORATOR', ?, 1, 'SYSTEM_SEED', ?)
        ''', (c_email, w_no, ts))
        cur.execute('''
            UPDATE municipal_representatives SET user_email = ?, city = 'Municipal Corporation'
            WHERE role = 'Corporator' AND ward_number = ?
        ''', (c_email, w_no))

    # Safe migration: replace any remaining legacy default 'password123' passwords with unique unguessable hashes + flag mustResetPassword = 1
    if callable(verify_password_fn):
        cur.execute('SELECT email, password FROM users')
        for u_row in cur.fetchall():
            u_email = u_row[0]
            u_pw = str(u_row[1] or '').strip()
            is_default_pw = False
            try:
                is_default_pw = bool(u_pw) and bool(verify_password_fn('password123', u_pw) or verify_password_fn('scada123', u_pw))
            except Exception:
                is_default_pw = False
            if is_default_pw:
                cur.execute('''
                    UPDATE users
                    SET password = ?, mustResetPassword = 1, provisionedBy = COALESCE(provisionedBy, 'DEFAULT_PW_MIGRATED')
                    WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))
                ''', (_new_unusable_provision_hash(hash_password_fn), u_email))
                cur.execute('DELETE FROM sessions WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (u_email,))

    conn.commit()


def provision_user_account_admin(
    conn,
    actor_user: dict,
    target_email: str,
    hash_password_fn,
    temp_password: str = None,
    issue_setup_token: bool = True,
    role: str = None,
    ward_number=None,
):
    """Allows only MUNICIPAL_OFFICER to provision credentials / one-time password setup tokens."""
    if not actor_user or actor_user.get('department') != 'municipal' or actor_user.get('activeRole') != 'MUNICIPAL_OFFICER':
        return False, 'Forbidden: Only authorized Municipal Officers may provision official accounts.', {}

    clean_email = (target_email or '').strip().lower()
    if not clean_email or '@' not in clean_email:
        return False, 'Valid target email is required.', {}

    cur = conn.cursor()
    cur.execute('SELECT * FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (clean_email,))
    u_row = cur.fetchone()
    if not u_row:
        return False, f"Account '{clean_email}' does not exist.", {}

    ts = now_ms()
    result = {'email': clean_email}
    actor_email = actor_user.get('email') or 'municipal-admin'

    if temp_password:
        ok_pw, pw_err = validate_strong_password(temp_password)
        if not ok_pw:
            return False, pw_err, {}
        cur.execute('''
            UPDATE users
            SET password = ?, mustResetPassword = 0, passwordSetupTokenHash = NULL, passwordSetupExpires = NULL, provisionedBy = ?
            WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))
        ''', (hash_password_fn(temp_password), actor_email, clean_email))
        cur.execute('DELETE FROM sessions WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (clean_email,))
        result['passwordSet'] = True

    if issue_setup_token and not temp_password:
        raw_token = secrets.token_urlsafe(18)
        tok_hash = hashlib.sha256(raw_token.encode('utf-8')).hexdigest()
        expires = ts + (24 * HOUR_MS)
        cur.execute('''
            UPDATE users
            SET mustResetPassword = 1, passwordSetupTokenHash = ?, passwordSetupExpires = ?, provisionedBy = ?
            WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))
        ''', (tok_hash, expires, actor_email, clean_email))
        cur.execute('DELETE FROM sessions WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (clean_email,))
        result['setupToken'] = raw_token
        result['setupExpiresAt'] = expires

    if role:
        ok_r, msg_r = assign_role_admin(conn, actor_user, clean_email, role, ward_number, 1)
        if not ok_r:
            return False, msg_r, {}
        result['assignedRole'] = role.upper()

    conn.commit()
    return True, f"Account '{clean_email}' provisioned securely.", result


def complete_password_setup(conn, email: str, setup_token_or_otp: str, new_password: str, active_otps: dict, hash_password_fn):
    """Validates one-time setup token or active email OTP and activates a unique strong password."""
    clean_email = (email or '').strip().lower()
    token_val = (setup_token_or_otp or '').strip()
    if not clean_email or not token_val:
        return False, 'Email and one-time verification/setup token are required.'

    ok_pw, pw_err = validate_strong_password(new_password)
    if not ok_pw:
        return False, pw_err

    cur = conn.cursor()
    cur.execute('SELECT passwordSetupTokenHash, passwordSetupExpires FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (clean_email,))
    row = cur.fetchone()
    if not row:
        return False, 'Account not found.'

    stored_hash = row[0]
    expires = int(row[1] or 0)
    now_t = now_ms()
    tok_digest = hashlib.sha256(token_val.encode('utf-8')).hexdigest()

    token_valid = bool(stored_hash and hmac_equals(stored_hash, tok_digest) and expires > now_t)
    otp_entry = (active_otps or {}).get(clean_email)
    otp_valid = bool(otp_entry and str(otp_entry.get('otp')) == token_val and float(otp_entry.get('expires_at', 0)) >= time.time())

    if not token_valid and not otp_valid:
        return False, 'Invalid or expired password setup token / OTP.'

    cur.execute('''
        UPDATE users
        SET password = ?, mustResetPassword = 0, passwordSetupTokenHash = NULL, passwordSetupExpires = NULL
        WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))
    ''', (hash_password_fn(new_password), clean_email))
    cur.execute('DELETE FROM sessions WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (clean_email,))
    conn.commit()
    if otp_valid and clean_email in active_otps:
        active_otps.pop(clean_email, None)
    return True, 'Password configured securely. You may now sign in with your new password.'


def hmac_equals(a: str, b: str) -> bool:
    import hmac as _hmac
    return _hmac.compare_digest(str(a or ''), str(b or ''))


# ------------------------------------------------------------------------------
# 3. SERVER-SIDE ROLE RESOLUTION & SWITCHING
# ------------------------------------------------------------------------------
def get_user_authorized_roles(conn, email: str):
    """Returns authorized role dicts for email from user_roles table."""
    if not email:
        return []
    cur = conn.cursor()
    cur.execute('''
        SELECT DISTINCT role, ward_number FROM user_roles
        WHERE LOWER(TRIM(user_email)) = LOWER(TRIM(?)) AND is_active = 1
        ORDER BY CASE role
            WHEN 'MUNICIPAL_OFFICER' THEN 1
            WHEN 'CORPORATOR' THEN 2
            WHEN 'MAYOR' THEN 3
            ELSE 9
        END, ward_number ASC
    ''', (email,))
    return [{'role': r[0], 'wardNumber': r[1]} for r in cur.fetchall()]


def enrich_auth_context(conn, auth_user: dict) -> dict:
    """Attaches authorizedRoles, activeRole, assignedWardNumber from DB truth."""
    if not auth_user:
        return None
    email = (auth_user.get('email') or '').strip().lower()
    dept = auth_user.get('department')
    roles = get_user_authorized_roles(conn, email)

    # Non-municipal users do not get municipal representative roles
    if dept != 'municipal':
        auth_user['authorizedRoles'] = []
        auth_user['assignedWardNumber'] = None
        if dept == 'electricity':
            cur = conn.cursor()
            cur.execute('''
                SELECT elecRole, allowedRolesJson, divisionId, sectionId, wardNumbersJson, linemanCode, designationTitle
                FROM electricity_user_profiles
                WHERE LOWER(TRIM(userEmail)) = ? AND isActive = 1
            ''', (email,))
            e_row = cur.fetchone()
            if e_row:
                ep = dict(e_row)
                try:
                    ep['wardNumbers'] = json.loads(ep.pop('wardNumbersJson', '[]') or '[]')
                except Exception:
                    ep['wardNumbers'] = []
                try:
                    allowed_e = json.loads(ep.pop('allowedRolesJson', '[]') or '[]')
                    if not isinstance(allowed_e, list) or not allowed_e:
                        allowed_e = [ep['elecRole']]
                except Exception:
                    allowed_e = [ep['elecRole']]
                allowed_e = [str(r).strip().upper() for r in allowed_e if str(r).strip()]
                sess_r = (auth_user.get('activeRole') or '').strip().upper()
                eff_r = sess_r if sess_r in allowed_e else ep['elecRole']
                ep['elecRole'] = eff_r
                auth_user['activeRole'] = eff_r
                auth_user['authorizedRoles'] = allowed_e
                auth_user['electricityProfile'] = ep
            else:
                auth_user['activeRole'] = 'ELEC_LINEMAN'
                auth_user['authorizedRoles'] = ['ELEC_LINEMAN']
        else:
            auth_user['activeRole'] = dept.upper() if dept else 'CITIZEN'
        return auth_user

    if not roles:
        roles = [{'role': 'MUNICIPAL_OFFICER', 'wardNumber': None}]

    role_names = [r['role'] for r in roles]
    session_active_role = (auth_user.get('activeRole') or '').strip().upper()
    if session_active_role not in role_names:
        session_active_role = role_names[0]

    corp_entry = next((r for r in roles if r['role'] == 'CORPORATOR' and r.get('wardNumber')), None)
    assigned_ward = None
    if session_active_role == 'CORPORATOR':
        assigned_ward = auth_user.get('activeWardNumber') or (corp_entry['wardNumber'] if corp_entry else None)
    elif corp_entry:
        assigned_ward = corp_entry['wardNumber']

    auth_user['authorizedRoles'] = roles
    auth_user['activeRole'] = session_active_role
    auth_user['assignedWardNumber'] = assigned_ward
    if assigned_ward:
        auth_user['corporatorName'] = kakinada_gis.get_corporator_for_ward(assigned_ward, conn)
    auth_user['mayorName'] = kakinada_gis.KAKINADA_MAYOR
    return auth_user


def switch_user_role(conn, auth_user: dict, requested_role: str):
    """Validates and updates sessions.activeRole server-side. Rejects unauthorized elevation with False."""
    if not auth_user or auth_user.get('department') != 'municipal':
        return False, 'Only authenticated municipal department accounts can switch municipal roles.', None

    req = (requested_role or '').strip().upper()
    if req not in ALLOWED_ADMIN_ROLES:
        return False, f"Invalid role '{requested_role}'.", None

    roles = get_user_authorized_roles(conn, auth_user.get('email'))
    match = next((r for r in roles if r['role'] == req), None)
    if not match:
        return False, f"Forbidden: Account '{auth_user.get('email')}' is not authorized for role '{req}'.", None

    cur = conn.cursor()
    cur.execute(
        'UPDATE sessions SET activeRole = ?, activeWardNumber = ? WHERE token = ?',
        (req, match.get('wardNumber'), auth_user.get('token')),
    )
    conn.commit()
    auth_user['activeRole'] = req
    auth_user['activeWardNumber'] = match.get('wardNumber')
    enrich_auth_context(conn, auth_user)
    return True, f"Active perspective switched to {req}.", auth_user


def assign_role_admin(conn, actor_user: dict, target_email: str, role: str, ward_number=None, is_active: int = 1):
    """Administrator-only role assignment control."""
    if not actor_user or actor_user.get('activeRole') != 'MUNICIPAL_OFFICER':
        return False, 'Forbidden: Only authorized MUNICIPAL_OFFICER administrators can manage role assignments.'
    r_up = (role or '').strip().upper()
    if r_up not in ALLOWED_ADMIN_ROLES:
        return False, f"Unsupported role '{role}'."
    if r_up == 'CORPORATOR':
        try:
            wn = int(ward_number)
            if not (1 <= wn <= 66):
                raise ValueError()
        except Exception:
            return False, 'CORPORATOR role requires valid ward_number (1-66).'
        ward_number = wn
    else:
        ward_number = None

    clean_email = (target_email or '').strip().lower()
    if not clean_email:
        return False, 'Target user email is required.'

    cur = conn.cursor()
    cur.execute('SELECT email FROM users WHERE LOWER(TRIM(email)) = ?', (clean_email,))
    if not cur.fetchone():
        return False, f"User '{clean_email}' does not exist."

    cur.execute('''
        SELECT id FROM user_roles
        WHERE LOWER(TRIM(user_email)) = ? AND role = ? AND COALESCE(ward_number, 0) = COALESCE(?, 0)
    ''', (clean_email, r_up, ward_number))
    existing_role = cur.fetchone()
    if existing_role:
        cur.execute('''
            UPDATE user_roles
            SET is_active = ?, assigned_by = ?, assigned_at = ?
            WHERE id = ?
        ''', (1 if is_active else 0, actor_user.get('email'), now_ms(), existing_role[0]))
    else:
        cur.execute('''
            INSERT INTO user_roles (user_email, role, ward_number, is_active, assigned_by, assigned_at)
            VALUES (?, ?, ?, ?, ?, ?)
        ''', (clean_email, r_up, ward_number, 1 if is_active else 0, actor_user.get('email'), now_ms()))
    conn.commit()
    return True, f"Role {r_up} updated for {clean_email}."


# ------------------------------------------------------------------------------
# 4. METRICS & DASHBOARD AGGREGATION (REAL SQLITE DATA ONLY)
# ------------------------------------------------------------------------------
def compute_metrics_for_issues(issues: list, escalations_count: int = 0, day_start_ms: int = None, day_end_ms: int = None, ref_now_ms: int = None) -> dict:
    """Computes genuine ward or city metrics without inventing stats."""
    cur_ms = ref_now_ms or now_ms()
    if day_start_ms is None or day_end_ms is None:
        today_str = datetime.fromtimestamp(cur_ms / 1000.0, tz=IST).strftime('%Y-%m-%d')
        day_start_ms, day_end_ms, _, _ = ist_day_bounds_ms(today_str)

    total = len(issues)
    received_in_day = 0
    resolved_in_day = 0
    pending = 0
    in_progress = 0
    resolved = 0
    overdue = 0
    approaching_sla = 0
    res_durations_h = []

    category_breakdown = {}
    department_breakdown = {}

    for iss in issues:
        ts = int(iss.get('timestamp') or 0)
        res_ts = iss.get('resolvedTimestamp')
        status = str(iss.get('status') or 'pending').lower()
        deadline = int(iss.get('slaDeadline') or (ts + SLA_48H_MS))

        if day_start_ms <= ts <= day_end_ms:
            received_in_day += 1

        if status == 'resolved' or res_ts is not None:
            resolved += 1
            if res_ts and day_start_ms <= int(res_ts) <= day_end_ms:
                resolved_in_day += 1
            if res_ts and ts and int(res_ts) >= ts:
                res_durations_h.append((int(res_ts) - ts) / float(HOUR_MS))
        else:
            if status in ('in_progress', 'assigned', 'work_completed'):
                in_progress += 1
            else:
                pending += 1

            is_overdue = bool(iss.get('isSlaBreached')) or status == 'escalated' or cur_ms >= deadline
            if is_overdue:
                overdue += 1
            elif 0 < (deadline - cur_ms) <= APPROACHING_WINDOW_MS:
                approaching_sla += 1

        cat_label = iss.get('categoryName') or iss.get('category') or 'General'
        category_breakdown[cat_label] = category_breakdown.get(cat_label, 0) + 1
        dept_label = iss.get('deptName') or iss.get('department') or 'Sanitation'
        department_breakdown[dept_label] = department_breakdown.get(dept_label, 0) + 1

    avg_res_h = round(sum(res_durations_h) / len(res_durations_h), 1) if res_durations_h else 0.0
    res_rate = round((resolved / total) * 100.0, 1) if total > 0 else 0.0
    daily_res_perf = round((resolved_in_day / received_in_day) * 100.0, 1) if received_in_day > 0 else (100.0 if resolved_in_day > 0 else 0.0)

    return {
        'totalComplaints': total,
        'receivedToday': received_in_day,
        'pendingComplaints': pending,
        'inProgressComplaints': in_progress,
        'resolvedComplaints': resolved,
        'resolvedOnReportDay': resolved_in_day,
        'overdueComplaints': overdue,
        'approachingSlaComplaints': approaching_sla,
        'escalatedComplaints': escalations_count,
        'resolutionRatePercent': res_rate,
        'averageResolutionHours': avg_res_h,
        'dailyResolutionPerformancePercent': daily_res_perf,
        'categoryBreakdown': [{'category': k, 'count': v} for k, v in sorted(category_breakdown.items(), key=lambda x: -x[1])],
        'departmentBreakdown': [{'department': k, 'count': v} for k, v in sorted(department_breakdown.items(), key=lambda x: -x[1])],
    }


def _filter_issues(issues: list, params: dict) -> list:
    search = str(params.get('search') or '').strip().lower()
    dept = str(params.get('department') or '').strip().lower()
    cat = str(params.get('category') or '').strip().lower()
    sev = str(params.get('severity') or '').strip().lower()
    status = str(params.get('status') or '').strip().lower()
    sla_status = str(params.get('slaStatus') or '').strip().lower()
    ward_param = str(params.get('ward') or '').strip()
    date_from = str(params.get('dateFrom') or '').strip()
    date_to = str(params.get('dateTo') or '').strip()

    from_ms = None
    to_ms = None
    if date_from:
        try:
            from_ms, _, _, _ = ist_day_bounds_ms(date_from)
        except Exception:
            pass
    if date_to:
        try:
            _, to_ms, _, _ = ist_day_bounds_ms(date_to)
        except Exception:
            pass

    cur_ms = now_ms()
    out = []
    for iss in issues:
        if ward_param and ward_param.lower() != 'all':
            try:
                if issue_kmc_ward_number(iss) != int(ward_param):
                    continue
            except Exception:
                pass
        if dept and dept != 'all':
            if str(iss.get('department') or '').lower() != dept and dept not in str(iss.get('deptName') or '').lower():
                continue
        if cat and cat != 'all':
            if str(iss.get('category') or '').lower() != cat and cat not in str(iss.get('categoryName') or '').lower():
                continue
        if sev and sev != 'all' and str(iss.get('severity') or '').lower() != sev:
            continue
        st = str(iss.get('status') or 'pending').lower()
        if status and status != 'all':
            if status == 'overdue':
                deadline = int(iss.get('slaDeadline') or (int(iss.get('timestamp') or 0) + SLA_48H_MS))
                if st == 'resolved' or (not iss.get('isSlaBreached') and st != 'escalated' and cur_ms < deadline):
                    continue
            elif st != status:
                continue
        if sla_status and sla_status != 'all':
            deadline = int(iss.get('slaDeadline') or (int(iss.get('timestamp') or 0) + SLA_48H_MS))
            is_ov = st != 'resolved' and (bool(iss.get('isSlaBreached')) or st == 'escalated' or cur_ms >= deadline)
            is_app = st != 'resolved' and not is_ov and 0 < (deadline - cur_ms) <= APPROACHING_WINDOW_MS
            if sla_status == 'breached' and not is_ov:
                continue
            if sla_status == 'approaching' and not is_app:
                continue
            if sla_status == 'within_sla' and (is_ov or is_app or st == 'resolved'):
                continue
            if sla_status == 'resolved' and st != 'resolved':
                continue
        ts = int(iss.get('timestamp') or 0)
        if from_ms and ts < from_ms:
            continue
        if to_ms and ts > to_ms:
            continue
        if search:
            hay = f"{iss.get('id', '')} {iss.get('title', '')} {iss.get('description', '')} {iss.get('location', '')} {iss.get('corporatorName', '')}".lower()
            if search not in hay:
                continue
        out.append(iss)
    return out


def _annotate_issue_sla(iss: dict, cur_ms: int) -> dict:
    item = dict(iss)
    ts = int(item.get('timestamp') or cur_ms)
    deadline = int(item.get('slaDeadline') or (ts + SLA_48H_MS))
    status = str(item.get('status') or 'pending').lower()
    if status == 'resolved' or item.get('resolvedTimestamp'):
        item['slaState'] = 'RESOLVED'
    elif bool(item.get('isSlaBreached')) or status == 'escalated' or cur_ms >= deadline:
        item['slaState'] = 'BREACHED'
    elif (deadline - cur_ms) <= APPROACHING_WINDOW_MS:
        item['slaState'] = 'APPROACHING_48H'
    else:
        item['slaState'] = 'WITHIN_SLA'
    item['kmcWardNumber'] = issue_kmc_ward_number(item)
    item['registeredAtIst'] = fmt_ist(ts)
    item['slaDeadlineIst'] = fmt_ist(deadline)
    if item.get('resolvedTimestamp'):
        item['resolvedAtIst'] = fmt_ist(item['resolvedTimestamp'])
    return item


def get_corporator_dashboard_data(conn, auth_user: dict, query_params: dict):
    """Returns strict ward-scoped dashboard data for an authenticated CORPORATOR."""
    assigned_ward = auth_user.get('assignedWardNumber')
    if not assigned_ward:
        return None, 'No assigned ward found for this corporator account.'

    # Reject explicit cross-ward probing via query param
    req_ward = query_params.get('ward')
    if req_ward and str(req_ward).strip() not in ('', 'all', str(assigned_ward)):
        return 'FORBIDDEN', f"Forbidden: Ward {assigned_ward} corporator cannot access Ward {req_ward} data."

    cur = conn.cursor()
    cur.execute("SELECT * FROM issues WHERE LOWER(COALESCE(department, '')) != 'food_safety' ORDER BY timestamp DESC")
    all_rows = [dict(r) for r in cur.fetchall()]
    ward_issues = [r for r in all_rows if issue_kmc_ward_number(r) == int(assigned_ward)]

    cur.execute('SELECT * FROM sla_escalations WHERE wardNumber = ? ORDER BY escalationTimestamp DESC', (int(assigned_ward),))
    ward_escalations = [dict(r) for r in cur.fetchall()]

    cur_ms = now_ms()
    metrics = compute_metrics_for_issues(ward_issues, escalations_count=len(ward_escalations), ref_now_ms=cur_ms)

    filtered = [_annotate_issue_sla(i, cur_ms) for i in _filter_issues(ward_issues, query_params)]
    for item in filtered:
        # Corporator view preserves monitoring transparency without citizen private contact leakage
        item['upvotedBy'] = []

    corp_name = kakinada_gis.get_corporator_for_ward(int(assigned_ward), conn)
    return {
        'success': True,
        'perspective': 'CORPORATOR',
        'wardNumber': int(assigned_ward),
        'wardLabel': f"Ward {assigned_ward}",
        'corporatorName': corp_name,
        'mayorName': kakinada_gis.KAKINADA_MAYOR,
        'metrics': metrics,
        'complaints': filtered,
        'escalations': ward_escalations,
        'generatedAtIst': fmt_ist(cur_ms),
    }, None


def get_corporator_complaint_detail(conn, auth_user: dict, issue_id: str):
    """Returns full monitoring history of one complaint only if it belongs to the corporator's ward (or Mayor)."""
    cur = conn.cursor()
    cur.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
    row = cur.fetchone()
    if not row:
        return None, 404, f"Complaint #{issue_id} not found."

    iss = dict(row)
    wn = issue_kmc_ward_number(iss)
    active_role = auth_user.get('activeRole')
    if active_role == 'CORPORATOR':
        if str(iss.get('department') or '').lower() == 'food_safety':
            return None, 403, "Forbidden: Food safety enforcement records cannot be accessed in the municipal ward view."
        assigned_ward = auth_user.get('assignedWardNumber')
        if wn != assigned_ward:
            return None, 403, f"Forbidden: Complaint #{issue_id} is outside your assigned Ward {assigned_ward}."
    elif active_role == 'MAYOR':
        if str(iss.get('department') or '').lower() == 'food_safety':
            return None, 403, "Forbidden: Food safety enforcement records cannot be accessed by Municipal representatives."
        if not is_kmc_issue(iss):
            return None, 403, f"Forbidden: Complaint #{issue_id} is outside Municipal Corporation jurisdiction."
    elif active_role == 'MUNICIPAL_OFFICER':
        if str(iss.get('department') or '').lower() == 'food_safety':
            return None, 403, "Forbidden: Food safety records cannot be accessed by Municipal Officers."
        u_state = auth_user.get('jurisdictionState')
        u_city = auth_user.get('jurisdictionCity')
        u_ward = auth_user.get('jurisdictionWard')
        if u_state and iss.get('state') != u_state:
            return None, 403, f"Forbidden: Complaint #{issue_id} is outside officer jurisdiction state."
        if u_city and iss.get('city') != u_city:
            return None, 403, f"Forbidden: Complaint #{issue_id} is outside officer jurisdiction city."
        if u_ward and u_ward != 'ALL' and iss.get('ward') != u_ward:
            return None, 403, f"Forbidden: Complaint #{issue_id} is outside officer jurisdiction ward."

    cur.execute('SELECT * FROM operational_audit_logs WHERE issueId = ? ORDER BY timestamp ASC', (issue_id,))
    audits = [dict(r) for r in cur.fetchall()]
    cur.execute('SELECT * FROM sla_escalations WHERE issueId = ? ORDER BY escalationTimestamp DESC', (issue_id,))
    escs = [dict(r) for r in cur.fetchall()]
    cur.execute('SELECT * FROM incident_relationships WHERE targetIssueId = ? OR sourceIssueId = ? ORDER BY createdAt DESC', (issue_id, issue_id))
    rels = [dict(r) for r in cur.fetchall()]

    detail = _annotate_issue_sla(iss, now_ms())
    try:
        detail['comments'] = json.loads(iss.get('comments') or '[]')
    except Exception:
        detail['comments'] = []
    detail['auditTrail'] = audits
    detail['escalations'] = escs
    detail['relationships'] = rels
    return {'success': True, 'complaint': detail}, 200, None


def get_mayor_dashboard_data(conn, auth_user: dict, query_params: dict):
    """Returns city-wide metrics across all 66 Kakinada wards for an authenticated MAYOR."""
    cur = conn.cursor()
    cur.execute("SELECT * FROM issues WHERE LOWER(COALESCE(department, '')) != 'food_safety' ORDER BY timestamp DESC")
    all_rows = [dict(r) for r in cur.fetchall()]
    kmc_issues = [r for r in all_rows if is_kmc_issue(r)]

    cur.execute('SELECT * FROM sla_escalations ORDER BY escalationTimestamp DESC')
    all_escalations = [dict(r) for r in cur.fetchall()]

    cur_ms = now_ms()
    city_metrics = compute_metrics_for_issues(kmc_issues, escalations_count=len(all_escalations), ref_now_ms=cur_ms)

    # All 66-Ward comparison grid (using real data; 0 where no complaints recorded)
    esc_by_ward = {}
    for e in all_escalations:
        ew = e.get('wardNumber')
        if ew:
            esc_by_ward[int(ew)] = esc_by_ward.get(int(ew), 0) + 1

    issues_by_ward = {w: [] for w in range(1, 67)}
    for iss in kmc_issues:
        wn = issue_kmc_ward_number(iss)
        if wn and 1 <= wn <= 66:
            issues_by_ward[wn].append(iss)

    ward_comparison = []
    for w in range(1, 67):
        w_list = issues_by_ward[w]
        w_metrics = compute_metrics_for_issues(w_list, escalations_count=esc_by_ward.get(w, 0), ref_now_ms=cur_ms)
        ward_comparison.append({
            'wardNumber': w,
            'wardLabel': f"Ward {w}",
            'corporatorName': kakinada_gis.get_corporator_for_ward(w, conn),
            'totalComplaints': w_metrics['totalComplaints'],
            'pendingComplaints': w_metrics['pendingComplaints'],
            'inProgressComplaints': w_metrics['inProgressComplaints'],
            'resolvedComplaints': w_metrics['resolvedComplaints'],
            'overdueComplaints': w_metrics['overdueComplaints'],
            'escalatedComplaints': w_metrics['escalatedComplaints'],
            'resolutionRatePercent': w_metrics['resolutionRatePercent'],
            'averageResolutionHours': w_metrics['averageResolutionHours'],
        })

    high_pending_wards = sorted(
        [w for w in ward_comparison if (w['pendingComplaints'] + w['inProgressComplaints'] + w['overdueComplaints']) > 0],
        key=lambda x: (-(x['pendingComplaints'] + x['overdueComplaints']), -x['totalComplaints']),
    )[:10]

    # Department performance comparison from actual KMC complaints
    dept_groups = {}
    for iss in kmc_issues:
        d = iss.get('deptName') or iss.get('department') or 'Sanitation'
        dept_groups.setdefault(d, []).append(iss)
    dept_comparison = []
    for d_name, d_list in sorted(dept_groups.items()):
        dm = compute_metrics_for_issues(d_list, ref_now_ms=cur_ms)
        dept_comparison.append({
            'department': d_name,
            'totalComplaints': dm['totalComplaints'],
            'pendingComplaints': dm['pendingComplaints'],
            'inProgressComplaints': dm['inProgressComplaints'],
            'resolvedComplaints': dm['resolvedComplaints'],
            'overdueComplaints': dm['overdueComplaints'],
            'resolutionRatePercent': dm['resolutionRatePercent'],
            'averageResolutionHours': dm['averageResolutionHours'],
        })

    # Daily complaint trends (last 7 IST calendar days from actual timestamps)
    today_ist = datetime.fromtimestamp(cur_ms / 1000.0, tz=IST).date()
    daily_trends = []
    for delta in range(6, -1, -1):
        d_str = (today_ist - timedelta(days=delta)).isoformat()
        d_start, d_end, _, _ = ist_day_bounds_ms(d_str)
        rec = sum(1 for i in kmc_issues if d_start <= int(i.get('timestamp') or 0) <= d_end)
        res = sum(1 for i in kmc_issues if i.get('resolvedTimestamp') and d_start <= int(i.get('resolvedTimestamp')) <= d_end)
        daily_trends.append({'date': d_str, 'received': rec, 'resolved': res})

    # Recurring civic issues (follow-ups >= 1 or cluster matches)
    recurring = [
        _annotate_issue_sla(i, cur_ms)
        for i in kmc_issues
        if int(i.get('followUpCount') or 0) > 0 or str(i.get('identityType') or '') in ('FOLLOW_UP', 'POSSIBLE_DUPLICATE', 'RELATED_INCIDENT')
    ][:20]

    filtered = [_annotate_issue_sla(i, cur_ms) for i in _filter_issues(kmc_issues, query_params)]

    return {
        'success': True,
        'perspective': 'MAYOR',
        'city': 'Municipal Corporation',
        'mayorName': kakinada_gis.KAKINADA_MAYOR,
        'totalWards': 66,
        'metrics': city_metrics,
        'wardComparison': ward_comparison,
        'highPendingWards': high_pending_wards,
        'departmentComparison': dept_comparison,
        'dailyTrends': daily_trends,
        'recurringIssues': recurring,
        'complaints': filtered,
        'escalations': all_escalations,
        'generatedAtIst': fmt_ist(cur_ms),
    }, None


# ------------------------------------------------------------------------------
# 5. AUTOMATIC 48-HOUR SLA ESCALATION ENGINE & NOTIFICATION CENTRE
# ------------------------------------------------------------------------------
def create_notification_idempotent(
    conn,
    recipient_role: str,
    notification_type: str,
    title: str,
    message: str,
    severity: str = 'medium',
    ward_number=None,
    recipient_email=None,
    related_issue_id=None,
    related_report_id=None,
    dedup_key=None,
):
    """Inserts a role/ward scoped notification cleanly without creating duplicates."""
    cur = conn.cursor()
    nid = f"NOTIF-{int(time.time() * 1000)}-{hashlib.md5((dedup_key or title + str(time.time())).encode()).hexdigest()[:6]}"
    ts = now_ms()
    cur.execute('''
        INSERT OR IGNORE INTO notifications (
            id, recipientEmail, recipientRole, wardNumber, notificationType,
            severity, title, message, relatedIssueId, relatedReportId,
            dedupKey, isRead, readAt, createdAt
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, NULL, ?)
    ''', (
        nid,
        recipient_email,
        recipient_role,
        int(ward_number) if ward_number else None,
        notification_type,
        severity,
        title,
        message,
        related_issue_id,
        related_report_id,
        dedup_key,
        ts,
    ))
    return cur.rowcount > 0


def process_48h_sla_escalations(conn, reference_now_ms: int = None) -> dict:
    """
    Authoritative backend check for unresolved complaints reaching the 48-hour SLA threshold.
    Creates unique SLA_48H_BREACH records, notifies assigned Ward Corporator + Mayor,
    preserves department & officer routing without modification.
    """
    cur_ms = reference_now_ms or now_ms()
    cur = conn.cursor()
    cur.execute('''
        SELECT * FROM issues
        WHERE LOWER(COALESCE(status, 'pending')) != 'resolved'
          AND resolvedTimestamp IS NULL
    ''')
    candidates = [dict(r) for r in cur.fetchall()]
    escalated_ids = []

    for iss in candidates:
        if not is_kmc_issue(iss):
            continue
        ts = int(iss.get('timestamp') or cur_ms)
        deadline = int(iss.get('slaDeadline') or (ts + SLA_48H_MS))
        if cur_ms < deadline and (cur_ms - ts) < SLA_48H_MS:
            continue

        # Check DB constraint before doing any work
        cur.execute(
            "SELECT id FROM sla_escalations WHERE issueId = ? AND escalationLevel = 'SLA_48H_BREACH'",
            (iss['id'],),
        )
        if cur.fetchone():
            continue

        wn = issue_kmc_ward_number(iss)
        corp_name = iss.get('corporatorName') or (kakinada_gis.get_corporator_for_ward(wn, conn) if wn else None)
        mayor_name = iss.get('mayorName') or kakinada_gis.KAKINADA_MAYOR
        elapsed_h = round(max(48.0, (cur_ms - ts) / float(HOUR_MS)), 2)
        resp_dept = iss.get('deptName') or iss.get('department') or 'Sanitation & Waste Management'
        assigned_off = iss.get('verifiedByOfficer') or iss.get('assignedWorker') or 'Department Zonal Officer'
        authority_label = f"{resp_dept} ({assigned_off})"
        esc_id = f"ESC-48H-{iss['id']}"

        cur.execute('''
            INSERT OR IGNORE INTO sla_escalations (
                id, issueId, escalationLevel, wardNumber, corporatorName, mayorName,
                responsibleDepartment, assignedOfficer, complaintDescription, complaintCategory,
                registrationTimestamp, slaThresholdTimestamp, escalationTimestamp,
                complaintStatusAtEscalation, hoursElapsed, responsibleAuthority, createdAt
            ) VALUES (?, ?, 'SLA_48H_BREACH', ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            esc_id,
            iss['id'],
            wn,
            corp_name,
            mayor_name,
            resp_dept,
            assigned_off,
            iss.get('description') or iss.get('title') or '',
            iss.get('categoryName') or iss.get('category') or 'Civic Issue',
            ts,
            deadline,
            cur_ms,
            iss.get('status') or 'pending',
            elapsed_h,
            authority_label,
            cur_ms,
        ))
        if cur.rowcount == 0:
            continue

        # Mark issue SLA breached WITHOUT overriding department/worker routing
        cur.execute('''
            UPDATE issues
            SET isSlaBreached = 1,
                slaHoursLeft = 0.0,
                severityLabel = 'SLA BREACHED (>48H)'
            WHERE id = ? AND LOWER(COALESCE(status, 'pending')) != 'resolved'
        ''', (iss['id'],))

        # Audit log entry
        cur.execute('''
            INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
            VALUES (?, ?, ?, 'SLA_48H_AUTO_ESCALATED', ?, ?, ?)
        ''', (
            f"AUDIT-ESC-{iss['id']}-{cur_ms}",
            iss['id'],
            'System 48H SLA Accountability Scheduler',
            iss.get('assignedWorker'),
            f"48-hour SLA reached ({elapsed_h}h elapsed). Accountability escalated to Ward {wn or 'City'} Corporator ({corp_name or 'N/A'}) and Mayor ({mayor_name}). Accountable dept preserved: {resp_dept}.",
            cur_ms,
        ))

        ward_str = f"Ward {wn}" if wn else (iss.get('ward') or iss.get('city') or 'Municipal Limit')
        # Notify Ward Corporator (if ward mapped)
        if wn:
            corp_email = f"ward{wn}.corporator@municipality.gov.in"
            create_notification_idempotent(
                conn,
                recipient_role='CORPORATOR',
                ward_number=wn,
                recipient_email=corp_email,
                notification_type='SLA_48H_ESCALATION',
                severity='critical',
                title=f"48H SLA Breach — {ward_str} (#{iss['id']})",
                message=f"Complaint #{iss['id']} ({iss.get('title')}) reached 48h SLA ({elapsed_h}h elapsed). Accountable Dept: {resp_dept}.",
                related_issue_id=iss['id'],
                dedup_key=f"NOTIF-ESC48-CORP-{iss['id']}",
            )

        # Notify Mayor (city-wide oversight)
        create_notification_idempotent(
            conn,
            recipient_role='MAYOR',
            ward_number=wn,
            recipient_email='mayor@municipality.gov.in',
            notification_type='SLA_48H_ESCALATION',
            severity='critical',
            title=f"City 48H Escalation — {ward_str} (#{iss['id']})",
            message=f"{ward_str} ({corp_name or 'KMC'}): #{iss['id']} exceeded 48h SLA ({elapsed_h}h). Responsible Authority: {authority_label}.",
            related_issue_id=iss['id'],
            dedup_key=f"NOTIF-ESC48-MAYOR-{iss['id']}",
        )
        escalated_ids.append(iss['id'])

    conn.commit()
    return {'checked': len(candidates), 'newEscalations': len(escalated_ids), 'escalatedIssueIds': escalated_ids}


# ------------------------------------------------------------------------------
# 6. PURE-PYTHON DAILY PDF REPORT GENERATOR (%PDF-1.4)
# ------------------------------------------------------------------------------
def _pdf_safe_text(val) -> str:
    s = str(val or '')
    s = s.replace('₹', 'Rs. ').replace('—', '-').replace('–', '-').replace('•', '|').replace('→', '->')
    s = s.encode('ascii', 'ignore').decode('ascii')
    return s.replace('\\', '\\\\').replace('(', '\\(').replace(')', '\\)')


def generate_daily_report_pdf_bytes(report_row: dict, lang: str = 'en') -> bytes:
    """Builds a valid multi-line %PDF-1.4 report from an actual daily_reports record."""
    is_te = str(lang or '').strip().lower() == 'te'
    summary = json.loads(report_row.get('summaryJson') or '{}')
    rep_type = report_row.get('reportType', 'CORPORATOR_WARD')
    rep_date = report_row.get('reportDate', '')
    p_start = report_row.get('periodStartIst', '')
    p_end = report_row.get('periodEndIst', '')
    gen_at = fmt_ist(report_row.get('generatedAt'))

    metrics = summary.get('metrics') or {}
    lines = []
    if rep_type == 'MAYOR_CITY':
        lines.append(('H1', "MUNICIPAL CORPORATION - CONSOLIDATED DAILY REPORT" + (" [TELUGU PORTAL EXPORT]" if is_te else "")))
        lines.append(('SUB', f"Mayor: {summary.get('mayorName', kakinada_gis.KAKINADA_MAYOR)} | Scope: All 66 Wards"))
    else:
        wn = report_row.get('wardNumber') or summary.get('wardNumber')
        corp = summary.get('corporatorName') or kakinada_gis.KAKINADA_CORPORATORS.get(int(wn or 1), '')
        lines.append(('H1', f"MUNICIPAL CORPORATION - WARD {wn} DAILY REPORT" + (" [TELUGU PORTAL EXPORT]" if is_te else "")))
        lines.append(('SUB', f"Corporator: {corp} | Mayor: {kakinada_gis.KAKINADA_MAYOR}"))

    lines.append(('META', f"Reporting Day: {rep_date} ({p_start} to {p_end})"))
    lines.append(('META', f"Report ID: {report_row.get('id')} | Generated: {gen_at}"))
    mun_ref = official_directory.format_officer_reference_line('municipal', prefix='Municipal Reference')
    if mun_ref:
        lines.append(('META', f"{mun_ref} (Reference listing only)"))
    lines.append(('HR', ""))

    lines.append(('H2', "1. REPORTING DAY & LIVE ACCOUNTABILITY SUMMARY"))
    lines.append(('ROW', f"Received on Reporting Day ({rep_date}): {metrics.get('receivedToday', 0)}  |  Resolved on Reporting Day: {metrics.get('resolvedOnReportDay', 0)}"))
    lines.append(('ROW', f"Currently Pending: {metrics.get('pendingComplaints', 0)}  |  In Progress: {metrics.get('inProgressComplaints', 0)}  |  Total All-Time: {metrics.get('totalComplaints', 0)}"))
    lines.append(('ROW', f"Overdue (>48H): {metrics.get('overdueComplaints', 0)}  |  Approaching 48H SLA: {metrics.get('approachingSlaComplaints', 0)}  |  Total 48H Escalations: {metrics.get('escalatedComplaints', 0)}"))
    lines.append(('ROW', f"Resolution Rate: {metrics.get('resolutionRatePercent', 0)}%  |  Avg Resolution Time: {metrics.get('averageResolutionHours', 0)} hrs"))
    lines.append(('HR', ""))

    cats = summary.get('categoryBreakdown') or metrics.get('categoryBreakdown') or []
    depts = summary.get('departmentBreakdown') or metrics.get('departmentBreakdown') or []

    lines.append(('H2', "2. DEPARTMENT & CATEGORY BREAKDOWN"))
    for d in depts[:8]:
        lines.append(('ROW', f"  Dept: {d.get('department')} -> {d.get('count')} complaint(s)"))
    if not depts:
        lines.append(('ROW', "  No department complaints recorded in this scope."))
    for c in cats[:8]:
        lines.append(('ROW', f"  Category: {c.get('category')} -> {c.get('count')}"))
    lines.append(('HR', ""))

    if rep_type == 'MAYOR_CITY':
        high_wards = summary.get('highestPendingWards') or []
        lines.append(('H2', "3. HIGHEST-PENDING WARDS & RECURRING ISSUES"))
        if high_wards:
            for hw in high_wards[:10]:
                lines.append(('ROW', f"  Ward {hw.get('wardNumber')} ({hw.get('corporatorName')}): Total {hw.get('totalComplaints')} | Pending {hw.get('pendingComplaints')} | Overdue {hw.get('overdueComplaints')} | Res {hw.get('resolutionRatePercent')}%"))
        else:
            lines.append(('ROW', "  No pending ward backlog recorded across municipal wards."))
        lines.append(('HR', ""))

    unres = summary.get('unresolvedDetails') or []
    lines.append(('H2', f"{'4' if rep_type == 'MAYOR_CITY' else '3'}. UNRESOLVED & ESCALATED COMPLAINTS ({len(unres)} shown)"))
    for u in unres[:12]:
        lines.append(('ROW', f"  #{u.get('id')} [W{u.get('wardNumber') or '-'}] {str(u.get('title') or '')[:46]} | {u.get('status')} | {u.get('department')}"))
    if not unres:
        lines.append(('ROW', "  All tracked complaints in this scope are currently resolved."))

    obs = summary.get('observations') or []
    if obs:
        lines.append(('HR', ""))
        lines.append(('H2', "OBSERVATIONS & ADMINISTRATIVE ATTENTION"))
        for o in obs[:6]:
            lines.append(('ROW', f"  - {o}"))

    # Render lines onto 1+ A4 PDF pages (595 x 842 pt)
    pages_cmds = []
    cur_cmds = [
        "0.06 0.16 0.29 rg 36 772 523 44 re f",
        "1 1 1 rg BT /F2 12 Tf 48 796 Td (SMART CIVIC CONNECT - MUNICIPAL CORPORATION) Tj ET",
        "0.85 0.91 0.98 rg BT /F1 8.5 Tf 48 781 Td (Official Municipal Accountability & Daily Grievance Report) Tj ET",
    ]
    y = 750

    for kind, txt in lines:
        if y < 60:
            cur_cmds.append(f"0.4 0.45 0.5 rg BT /F1 8 Tf 36 32 Td (Generated by Smart Civic Connect Scheduler | Page {len(pages_cmds) + 1}) Tj ET")
            pages_cmds.append("\n".join(cur_cmds))
            cur_cmds = []
            y = 795

        safe = _pdf_safe_text(txt[:105])
        if kind == 'H1':
            cur_cmds.append(f"0.06 0.16 0.29 rg BT /F2 11.5 Tf 36 {y} Td ({safe}) Tj ET")
            y -= 16
        elif kind == 'SUB':
            cur_cmds.append(f"0.06 0.46 0.43 rg BT /F2 9.5 Tf 36 {y} Td ({safe}) Tj ET")
            y -= 14
        elif kind == 'META':
            cur_cmds.append(f"0.32 0.38 0.46 rg BT /F1 8.5 Tf 36 {y} Td ({safe}) Tj ET")
            y -= 13
        elif kind == 'H2':
            y -= 4
            cur_cmds.append(f"0.11 0.30 0.85 rg BT /F2 10 Tf 36 {y} Td ({safe}) Tj ET")
            y -= 14
        elif kind == 'HR':
            cur_cmds.append(f"0.82 0.86 0.91 RG 0.6 w 36 {y + 4} m 559 {y + 4} l S")
            y -= 10
        else:
            cur_cmds.append(f"0.10 0.14 0.20 rg BT /F1 8.5 Tf 36 {y} Td ({safe}) Tj ET")
            y -= 12

    cur_cmds.append(f"0.4 0.45 0.5 rg BT /F1 8 Tf 36 32 Td (Generated by Smart Civic Connect Scheduler | Page {len(pages_cmds) + 1}) Tj ET")
    pages_cmds.append("\n".join(cur_cmds))

    # Assemble clean PDF 1.4 objects
    objects = []
    # 1: Catalog, 2: Pages, 3: F1 Helvetica, 4: F2 Helvetica-Bold, then page/content pairs
    page_obj_nums = []
    next_obj = 5
    for _ in pages_cmds:
        page_obj_nums.append(next_obj)
        next_obj += 2

    kids_str = " ".join(f"{p} 0 R" for p in page_obj_nums)
    objects.append("1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n")
    objects.append(f"2 0 obj\n<< /Type /Pages /Kids [{kids_str}] /Count {len(page_obj_nums)} >>\nendobj\n")
    objects.append("3 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>\nendobj\n")
    objects.append("4 0 obj\n<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica-Bold >>\nendobj\n")

    for i, stream_str in enumerate(pages_cmds):
        p_num = 5 + i * 2
        c_num = p_num + 1
        stream_bytes = stream_str.encode('latin-1', 'ignore')
        objects.append(
            f"{p_num} 0 obj\n<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
            f"/Resources << /Font << /F1 3 0 R /F2 4 0 R >> >> /Contents {c_num} 0 R >>\nendobj\n"
        )
        objects.append(
            f"{c_num} 0 obj\n<< /Length {len(stream_bytes)} >>\nstream\n{stream_str}\nendstream\nendobj\n"
        )

    out = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for obj in objects:
        offsets.append(len(out))
        out.extend(obj.encode('latin-1', 'ignore'))

    xref_pos = len(out)
    out.extend(f"xref\n0 {len(offsets)}\n0000000000 65535 f \n".encode('ascii'))
    for off in offsets[1:]:
        out.extend(f"{off:010d} 00000 n \n".encode('ascii'))
    out.extend(f"trailer\n<< /Size {len(offsets)} /Root 1 0 R >>\nstartxref\n{xref_pos}\n%%EOF\n".encode('ascii'))
    return bytes(out)


# ------------------------------------------------------------------------------
# 7. DAILY REPORT GENERATOR, DELIVERY LEDGER & EMAIL ENGINE
# ------------------------------------------------------------------------------
def is_smtp_configured() -> bool:
    return bool(
        os.environ.get('SMTP_HOST', '').strip()
        and os.environ.get('SMTP_USER', '').strip()
        and os.environ.get('SMTP_PASS', '').strip()
    )


def wake_email_queue():
    _SCHEDULER_WAKE_EVENT.set()


def dispatch_report_email(recipient_email: str, subject: str, body_text: str, pdf_bytes: bytes = None, pdf_filename: str = 'report.pdf'):
    """Dispatches report via configured SMTP env vars. Never claims success if unconfigured or failed."""
    smtp_host = os.environ.get('SMTP_HOST', '').strip()
    smtp_port = int(os.environ.get('SMTP_PORT', 587))
    smtp_user = os.environ.get('SMTP_USER', '').strip()
    smtp_pass = os.environ.get('SMTP_PASS', '').strip()
    smtp_from = os.environ.get('SMTP_FROM', smtp_user).strip()

    if not smtp_host or not smtp_user or not smtp_pass:
        return 'SKIPPED_NOT_CONFIGURED', 'Email delivery requires SMTP_HOST, SMTP_USER, and SMTP_PASS configuration.'

    try:
        msg = MIMEMultipart()
        msg['Subject'] = subject
        msg['From'] = smtp_from
        msg['To'] = recipient_email
        msg.attach(MIMEText(body_text, 'plain', 'utf-8'))
        if pdf_bytes:
            part = MIMEApplication(pdf_bytes, _subtype='pdf')
            part.add_header('Content-Disposition', 'attachment', filename=pdf_filename)
            msg.attach(part)

        server = smtplib.SMTP(smtp_host, smtp_port, timeout=10)
        server.starttls()
        server.login(smtp_user, smtp_pass)
        server.sendmail(smtp_from, [recipient_email], msg.as_string())
        server.quit()
        return 'SENT', None
    except Exception as ex:
        return 'FAILED', str(ex)


def generate_daily_reports_for_date(conn, report_date_str: str = None, trigger: str = 'MANUAL', ref_now_ms: int = None) -> dict:
    """
    Generates and stores deduplicated Corporator (Ward 1-66) and Mayor consolidated daily reports
    covering report_date_str 00:00:00 to 23:59:59 IST + live outstanding/escalation summary.
    Enqueues SMTP deliveries asynchronously so HTTP requests never block on 67 SMTP connections.
    """
    cur_ms = ref_now_ms or now_ms()
    if not report_date_str:
        yest = datetime.fromtimestamp(cur_ms / 1000.0, tz=IST).date() - timedelta(days=1)
        report_date_str = yest.isoformat()

    day_start_ms, day_end_ms, period_start_ist, period_end_ist = ist_day_bounds_ms(report_date_str)
    smtp_ready = is_smtp_configured()

    cur = conn.cursor()
    cur.execute("SELECT * FROM issues WHERE LOWER(COALESCE(department, '')) != 'food_safety' ORDER BY timestamp DESC")
    all_rows = [dict(r) for r in cur.fetchall()]
    kmc_issues = [r for r in all_rows if is_kmc_issue(r)]

    cur.execute('SELECT * FROM sla_escalations ORDER BY escalationTimestamp DESC')
    all_escs = [dict(r) for r in cur.fetchall()]

    created_count = 0
    skipped_count = 0
    generated_ids = []

    # Group KMC complaints & escalations by ward
    by_ward = {w: [] for w in range(1, 67)}
    for iss in kmc_issues:
        wn = issue_kmc_ward_number(iss)
        if wn and 1 <= wn <= 66:
            by_ward[wn].append(iss)
    escs_by_ward = {w: [] for w in range(1, 67)}
    for e in all_escs:
        ew = e.get('wardNumber')
        if ew and 1 <= int(ew) <= 66:
            escs_by_ward[int(ew)].append(e)

    # A. Generate 66 Ward Corporator Daily Reports
    for w_no in range(1, 67):
        rep_id = f"REP-WARD-{w_no:02d}-{report_date_str}"
        corp_name = kakinada_gis.get_corporator_for_ward(w_no, conn)
        corp_email = f"ward{w_no}.corporator@municipality.gov.in"
        w_issues = by_ward[w_no]
        w_escs = escs_by_ward[w_no]
        m = compute_metrics_for_issues(w_issues, escalations_count=len(w_escs), day_start_ms=day_start_ms, day_end_ms=day_end_ms, ref_now_ms=cur_ms)

        unres = [
            {'id': i['id'], 'wardNumber': w_no, 'title': i.get('title'), 'status': i.get('status'), 'department': i.get('deptName'), 'severity': i.get('severity')}
            for i in w_issues if str(i.get('status') or '').lower() != 'resolved'
        ]
        obs = []
        if m['overdueComplaints'] > 0:
            obs.append(f"{m['overdueComplaints']} overdue complaint(s) require expedited department resolution.")
        if m['approachingSlaComplaints'] > 0:
            obs.append(f"{m['approachingSlaComplaints']} complaint(s) are within 12 hours of 48h SLA breach.")
        if not obs:
            obs.append(f"Ward {w_no} currently has zero overdue SLA breaches.")

        summary_obj = {
            'wardNumber': w_no,
            'corporatorName': corp_name,
            'mayorName': kakinada_gis.KAKINADA_MAYOR,
            'metrics': m,
            'categoryBreakdown': m['categoryBreakdown'],
            'departmentBreakdown': m['departmentBreakdown'],
            'unresolvedDetails': unres[:25],
            'escalatedDetails': w_escs[:25],
            'observations': obs,
        }

        cur.execute('''
            INSERT OR IGNORE INTO daily_reports (
                id, reportType, reportDate, periodStartIst, periodEndIst, wardNumber,
                recipientName, recipientEmail, summaryJson, generatedAt, generatedTrigger
            ) VALUES (?, 'CORPORATOR_WARD', ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', (
            rep_id, report_date_str, period_start_ist, period_end_ist, w_no,
            corp_name, corp_email, json.dumps(summary_obj), cur_ms, trigger,
        ))
        if cur.rowcount > 0:
            created_count += 1
            generated_ids.append(rep_id)
            create_notification_idempotent(
                conn,
                recipient_role='CORPORATOR',
                ward_number=w_no,
                recipient_email=corp_email,
                notification_type='DAILY_REPORT_READY',
                severity='medium' if m['overdueComplaints'] == 0 else 'high',
                title=f"Daily Ward {w_no} Report Available ({report_date_str})",
                message=f"Received on day: {m['receivedToday']} | Pending: {m['pendingComplaints']} | Resolved on day: {m['resolvedOnReportDay']} | Overdue: {m['overdueComplaints']}.",
                related_report_id=rep_id,
                dedup_key=f"NOTIF-REP-{rep_id}",
            )
            cur.execute('''
                INSERT OR IGNORE INTO report_delivery_logs (id, reportId, recipientEmail, channel, deliveryStatus, attemptCount, deliveredAt, createdAt)
                VALUES (?, ?, ?, 'IN_APP', 'SENT', 1, ?, ?)
            ''', (f"DEL-APP-{rep_id}", rep_id, corp_email, cur_ms, cur_ms))

            if smtp_ready:
                cur.execute('''
                    INSERT OR IGNORE INTO report_delivery_logs (id, reportId, recipientEmail, channel, deliveryStatus, attemptCount, failureReason, deliveredAt, nextRetryAt, createdAt)
                    VALUES (?, ?, ?, 'EMAIL', 'RETRY_PENDING', 0, NULL, NULL, ?, ?)
                ''', (f"DEL-MAIL-{rep_id}", rep_id, corp_email, cur_ms, cur_ms))
            else:
                cur.execute('''
                    INSERT OR IGNORE INTO report_delivery_logs (id, reportId, recipientEmail, channel, deliveryStatus, attemptCount, failureReason, deliveredAt, nextRetryAt, createdAt)
                    VALUES (?, ?, ?, 'EMAIL', 'SKIPPED_NOT_CONFIGURED', 0, 'Email delivery requires SMTP_HOST, SMTP_USER, and SMTP_PASS configuration.', NULL, NULL, ?)
                ''', (f"DEL-MAIL-{rep_id}", rep_id, corp_email, cur_ms))
        else:
            skipped_count += 1

    # B. Generate Consolidated Mayor City-Wide Report (wardNumber = 0 enforces UNIQUE)
    mayor_rep_id = f"REP-MAYOR-CITY-{report_date_str}"
    mayor_email = 'mayor@municipality.gov.in'
    city_m = compute_metrics_for_issues(kmc_issues, escalations_count=len(all_escs), day_start_ms=day_start_ms, day_end_ms=day_end_ms, ref_now_ms=cur_ms)

    ward_dist = []
    for w_no in range(1, 67):
        wm = compute_metrics_for_issues(by_ward[w_no], escalations_count=len(escs_by_ward[w_no]), day_start_ms=day_start_ms, day_end_ms=day_end_ms, ref_now_ms=cur_ms)
        if wm['totalComplaints'] > 0 or wm['escalatedComplaints'] > 0:
            ward_dist.append({
                'wardNumber': w_no,
                'corporatorName': kakinada_gis.get_corporator_for_ward(w_no, conn),
                'totalComplaints': wm['totalComplaints'],
                'receivedOnDay': wm['receivedToday'],
                'pendingComplaints': wm['pendingComplaints'],
                'inProgressComplaints': wm['inProgressComplaints'],
                'resolvedComplaints': wm['resolvedComplaints'],
                'overdueComplaints': wm['overdueComplaints'],
                'escalatedComplaints': wm['escalatedComplaints'],
                'resolutionRatePercent': wm['resolutionRatePercent'],
            })
    highest_pending = sorted(ward_dist, key=lambda x: (-(x['pendingComplaints'] + x['overdueComplaints']), -x['totalComplaints']))[:10]
    unres_city = [
        {'id': i['id'], 'wardNumber': issue_kmc_ward_number(i), 'title': i.get('title'), 'status': i.get('status'), 'department': i.get('deptName'), 'severity': i.get('severity')}
        for i in kmc_issues if str(i.get('status') or '').lower() != 'resolved'
    ]
    mayor_obs = []
    if city_m['overdueComplaints'] > 0:
        mayor_obs.append(f"{city_m['overdueComplaints']} unresolved complaints across KMC have breached 48-hour SLA.")
    if highest_pending:
        top_w = highest_pending[0]
        mayor_obs.append(f"Highest pending backlog: Ward {top_w['wardNumber']} ({top_w['corporatorName']}) with {top_w['pendingComplaints'] + top_w['overdueComplaints']} urgent/pending items.")
    if not mayor_obs:
        mayor_obs.append("All active municipal complaints are currently within SLA bounds.")

    mayor_summary = {
        'city': 'Municipal Corporation',
        'mayorName': kakinada_gis.KAKINADA_MAYOR,
        'metrics': city_m,
        'categoryBreakdown': city_m['categoryBreakdown'],
        'departmentBreakdown': city_m['departmentBreakdown'],
        'wardDistribution': ward_dist,
        'highestPendingWards': highest_pending,
        'unresolvedDetails': unres_city[:30],
        'observations': mayor_obs,
    }
    cur.execute('''
        INSERT OR IGNORE INTO daily_reports (
            id, reportType, reportDate, periodStartIst, periodEndIst, wardNumber,
            recipientName, recipientEmail, summaryJson, generatedAt, generatedTrigger
        ) VALUES (?, 'MAYOR_CITY', ?, ?, ?, 0, ?, ?, ?, ?, ?)
    ''', (
        mayor_rep_id, report_date_str, period_start_ist, period_end_ist,
        kakinada_gis.KAKINADA_MAYOR, mayor_email, json.dumps(mayor_summary), cur_ms, trigger,
    ))
    if cur.rowcount > 0:
        created_count += 1
        generated_ids.append(mayor_rep_id)
        create_notification_idempotent(
            conn,
            recipient_role='MAYOR',
            ward_number=None,
            recipient_email=mayor_email,
            notification_type='DAILY_REPORT_READY',
            severity='high' if city_m['overdueComplaints'] > 0 else 'medium',
            title=f"Consolidated 66-Ward Daily Report Ready ({report_date_str})",
            message=f"KMC Day Summary ({report_date_str}): Received {city_m['receivedToday']} | Resolved {city_m['resolvedOnReportDay']} | Pending {city_m['pendingComplaints']} | 48h Escalations {city_m['escalatedComplaints']}.",
            related_report_id=mayor_rep_id,
            dedup_key=f"NOTIF-REP-{mayor_rep_id}",
        )
        cur.execute('''
            INSERT OR IGNORE INTO report_delivery_logs (id, reportId, recipientEmail, channel, deliveryStatus, attemptCount, deliveredAt, createdAt)
            VALUES (?, ?, ?, 'IN_APP', 'SENT', 1, ?, ?)
        ''', (f"DEL-APP-{mayor_rep_id}", mayor_rep_id, mayor_email, cur_ms, cur_ms))

        if smtp_ready:
            cur.execute('''
                INSERT OR IGNORE INTO report_delivery_logs (id, reportId, recipientEmail, channel, deliveryStatus, attemptCount, failureReason, deliveredAt, nextRetryAt, createdAt)
                VALUES (?, ?, ?, 'EMAIL', 'RETRY_PENDING', 0, NULL, NULL, ?, ?)
            ''', (f"DEL-MAIL-{mayor_rep_id}", mayor_rep_id, mayor_email, cur_ms, cur_ms))
        else:
            cur.execute('''
                INSERT OR IGNORE INTO report_delivery_logs (id, reportId, recipientEmail, channel, deliveryStatus, attemptCount, failureReason, deliveredAt, nextRetryAt, createdAt)
                VALUES (?, ?, ?, 'EMAIL', 'SKIPPED_NOT_CONFIGURED', 0, 'Email delivery requires SMTP_HOST, SMTP_USER, and SMTP_PASS configuration.', NULL, NULL, ?)
            ''', (f"DEL-MAIL-{mayor_rep_id}", mayor_rep_id, mayor_email, cur_ms))
    else:
        skipped_count += 1

    conn.commit()
    if smtp_ready and created_count > 0:
        wake_email_queue()
    return {
        'reportDate': report_date_str,
        'periodStartIst': period_start_ist,
        'periodEndIst': period_end_ist,
        'createdCount': created_count,
        'skippedDuplicateCount': skipped_count,
        'generatedReportIds': generated_ids,
        'emailQueueState': 'QUEUED_BACKGROUND' if smtp_ready else 'SKIPPED_NOT_CONFIGURED',
    }


def check_and_run_scheduled_daily_reports(conn, reference_dt_ist: datetime = None):
    """Checks 8:00 AM IST reporting gate safely (idempotent across restarts) & generates previous day report."""
    now_ist = reference_dt_ist or datetime.now(IST)
    scheduled_cutoff = now_ist.replace(hour=DAILY_REPORT_HOUR_IST, minute=DAILY_REPORT_MINUTE_IST, second=0, microsecond=0)
    if now_ist < scheduled_cutoff:
        return {'triggered': False, 'reason': 'Before scheduled IST reporting time'}

    target_date = (now_ist.date() - timedelta(days=1)).isoformat()
    cur = conn.cursor()
    cur.execute("SELECT COUNT(*) FROM daily_reports WHERE reportType = 'MAYOR_CITY' AND reportDate = ?", (target_date,))
    if cur.fetchone()[0] > 0:
        return {'triggered': False, 'reason': f'Already generated for {target_date}'}

    res = generate_daily_reports_for_date(conn, report_date_str=target_date, trigger='SCHEDULER', ref_now_ms=int(now_ist.timestamp() * 1000))
    return {'triggered': True, **res}


def _build_report_email_content(row: dict) -> tuple:
    rep_type = row.get('reportType', 'CORPORATOR_WARD')
    rep_date = row.get('reportDate', '')
    wn = row.get('wardNumber') or 0
    try:
        summary = json.loads(row.get('summaryJson') or '{}')
    except Exception:
        summary = {}
    metrics = summary.get('metrics') or {}
    if rep_type == 'MAYOR_CITY':
        subj = f"Smart Civic Connect - Municipal Corporation Consolidated Daily Report ({rep_date})"
        body = (
            f"Consolidated 66-Ward Daily Report for {rep_date}.\n"
            f"Total KMC: {metrics.get('totalComplaints', 0)}, Received on day: {metrics.get('receivedToday', 0)}, "
            f"Resolved on day: {metrics.get('resolvedOnReportDay', 0)}, Pending: {metrics.get('pendingComplaints', 0)}, "
            f"Overdue: {metrics.get('overdueComplaints', 0)}."
        )
        filename = f"KMC-Mayor-Daily-Report-{rep_date}.pdf"
    else:
        corp_name = summary.get('corporatorName') or row.get('recipientName') or f"Ward {wn} Corporator"
        subj = f"Smart Civic Connect - Ward {wn} Daily Report ({rep_date})"
        body = (
            f"Ward {wn} ({corp_name}) Daily Report for {rep_date}.\n"
            f"Received on day: {metrics.get('receivedToday', 0)}, Resolved on day: {metrics.get('resolvedOnReportDay', 0)}, "
            f"Pending: {metrics.get('pendingComplaints', 0)}, Overdue: {metrics.get('overdueComplaints', 0)}."
        )
        filename = f"KMC-Ward-{int(wn):02d}-Daily-Report-{rep_date}.pdf"
    return subj, body, filename


def retry_failed_email_deliveries(conn, batch_size: int = 100, ref_now_ms: int = None, max_attempts: int = None):
    """
    Fairly processes pending and retry-eligible SMTP deliveries in deterministic FIFO order
    (nextRetryAt, attemptCount, createdAt), attaches Ward/Mayor PDF, uses exponential backoff,
    stops after max_attempts (3) transitioning to terminal FAILED, and never resends SENT rows.
    """
    cur_ms = ref_now_ms if ref_now_ms is not None else now_ms()
    cap_attempts = int(max_attempts if max_attempts is not None else SMTP_MAX_RETRY_ATTEMPTS)
    cur = conn.cursor()
    cur.execute('''
        SELECT d.*, r.reportType, r.reportDate, r.periodStartIst, r.periodEndIst, r.wardNumber, r.recipientName, r.summaryJson, r.generatedAt
        FROM report_delivery_logs d
        JOIN daily_reports r ON r.id = d.reportId
        WHERE d.channel = 'EMAIL'
          AND d.deliveryStatus IN ('RETRY_PENDING', 'RETRYING', 'FAILED')
          AND d.attemptCount < ?
          AND (d.nextRetryAt IS NULL OR d.nextRetryAt <= ?)
        ORDER BY COALESCE(d.nextRetryAt, 0) ASC,
                 d.attemptCount ASC,
                 d.createdAt ASC,
                 CASE WHEN r.reportType = 'MAYOR_CITY' THEN 0 ELSE 1 END ASC,
                 d.id ASC
        LIMIT ?
    ''', (cap_attempts, cur_ms, int(batch_size)))
    rows = [dict(r) for r in cur.fetchall()]
    processed = 0
    for row in rows:
        pdf_bytes = generate_daily_report_pdf_bytes(row)
        subj, body_txt, pdf_filename = _build_report_email_content(row)
        status, err = dispatch_report_email(
            row['recipientEmail'],
            subj,
            body_txt,
            pdf_bytes=pdf_bytes,
            pdf_filename=pdf_filename,
        )
        if status == 'SKIPPED_NOT_CONFIGURED':
            cur.execute('''
                UPDATE report_delivery_logs
                SET deliveryStatus = 'SKIPPED_NOT_CONFIGURED', failureReason = ?, nextRetryAt = NULL
                WHERE id = ? AND deliveryStatus != 'SENT'
            ''', (err, row['id']))
            processed += 1
            continue

        attempts = int(row.get('attemptCount') or 0) + 1
        if status == 'SENT':
            next_status = 'SENT'
            next_retry = None
            delivered_at = cur_ms
            fail_reason = None
        else:
            delivered_at = row.get('deliveredAt')
            fail_reason = err
            if attempts >= cap_attempts:
                next_status = 'FAILED'
                next_retry = None
            else:
                next_status = 'RETRY_PENDING'
                backoff_ms = 60000 * (2 ** (attempts - 1))  # 1m, 2m, 4m...
                next_retry = cur_ms + backoff_ms

        cur.execute('''
            UPDATE report_delivery_logs
            SET deliveryStatus = ?,
                attemptCount = ?,
                failureReason = ?,
                deliveredAt = ?,
                nextRetryAt = ?
            WHERE id = ? AND deliveryStatus != 'SENT'
        ''', (next_status, attempts, fail_reason, delivered_at, next_retry, row['id']))
        processed += 1
    if processed:
        conn.commit()
    return processed


process_email_delivery_queue = retry_failed_email_deliveries


def start_accountability_scheduler(get_db_conn_fn, interval_seconds: int = 30):
    """Starts resilient background scheduler surviving restarts cleanly in Asia/Kolkata."""

    def _loop():
        while True:
            _SCHEDULER_WAKE_EVENT.clear()
            try:
                conn = get_db_conn_fn()
                try:
                    esc_res = process_48h_sla_escalations(conn)
                    if esc_res.get('newEscalations', 0) > 0:
                        print(f"[SLA Scheduler] Escalated {esc_res['newEscalations']} complaint(s): {esc_res['escalatedIssueIds']}")
                    rep_res = check_and_run_scheduled_daily_reports(conn)
                    if rep_res.get('triggered'):
                        print(f"[Daily Report Scheduler] Generated {rep_res.get('createdCount')} reports for {rep_res.get('reportDate')}")
                    process_email_delivery_queue(conn)
                finally:
                    conn.close()
            except Exception as exc:
                print(f"[Accountability Scheduler Error]: {exc}")
            _SCHEDULER_WAKE_EVENT.wait(timeout=interval_seconds)

    t = threading.Thread(target=_loop, daemon=True, name='KmcAccountabilityScheduler')
    t.start()
    return t
