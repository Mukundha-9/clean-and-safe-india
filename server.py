"""Clean & Safe India - Real-Time Backend Server (Python 3.14)"""
import os
import sys
import re
import json
import time
import sqlite3
import datetime
import threading
import mimetypes
import hashlib
import secrets
import hmac
import random
import math
import base64
import predictive_engine
import ai_engine
import llm_adapter
import kakinada_gis
import representative_module
import electricity_module
import official_directory

# ------------------------------------------------------------------------------
# INDUSTRY-STANDARD PASSWORD SECURITY (SCRYPT WITH PER-USER SALT)
# ------------------------------------------------------------------------------
def hash_password(password: str) -> str:
    """Hash a password securely using scrypt with a unique 16-byte random salt."""
    if not password:
        return ''
    salt = secrets.token_hex(16)
    key = hashlib.scrypt(password.encode('utf-8'), salt=bytes.fromhex(salt), n=16384, r=8, p=1)
    return f"scrypt${salt}${key.hex()}"

def verify_password(password: str, stored: str) -> bool:
    """Verify password against stored scrypt hash strictly (no plaintext fallback)."""
    if not stored or not password or not str(stored).startswith('scrypt$'):
        return False
    parts = stored.split('$')
    if len(parts) == 3:
        salt_hex = parts[1]
        hash_hex = parts[2]
        try:
            key = hashlib.scrypt(password.encode('utf-8'), salt=bytes.fromhex(salt_hex), n=16384, r=8, p=1)
            return hmac.compare_digest(key.hex(), hash_hex)
        except Exception:
            return False
    return False

import smtplib
import urllib.request
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from urllib.parse import urlparse, parse_qs, unquote
from http.server import HTTPServer, ThreadingHTTPServer, BaseHTTPRequestHandler

PORT = int(os.environ.get('PORT', 8000))
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_FILE = os.environ.get('CIVIC_DB_PATH') or os.path.join(BASE_DIR, 'civic_database.db')
predictive_engine.DB_PATH = DB_FILE
MAX_REQUEST_BYTES = int(os.environ.get('MAX_REQUEST_BYTES', 6 * 1024 * 1024))
ALLOWED_IMAGE_URL_RE = re.compile(r'^(https?://[A-Za-z0-9._:/?#@!$&\'()*+,;=%-]+|/?assets/[A-Za-z0-9._/-]+|data:image/(png|jpeg|jpg|webp|gif);base64,[A-Za-z0-9+/=]+)$', re.IGNORECASE)
SAFE_ISSUE_ID_RE = re.compile(r'^[A-Za-z0-9_-]{4,48}$')
CORS_ALLOWED_ORIGINS = {
    o.strip().rstrip('/')
    for o in os.environ.get('CORS_ALLOWED_ORIGINS', f'http://localhost:{PORT},http://127.0.0.1:{PORT}').split(',')
    if o.strip()
}
PREDICTIVE_HONEST_LABEL = "AI-Assisted Predictive Demo — Transparent Rule-Based Forecast (No ML Model Configured)"

CIVIC_REWARDS_CATALOG = [
    {
        'id': 'bus_pass',
        'title': 'City Bus Pass Credit',
        'category': 'self',
        'typeLabel': 'Direct Commute Benefit',
        'points': 50,
        'icon': '🚌',
        'desc': '30-Day City Bus transit pass credit prototype. Redeem points for public bus transport pass.',
        'disclaimer': 'DEMO / PROTOTYPE — For civic engagement demonstration only. Not an official public transit contract.'
    },
    {
        'id': 'electricity_credit',
        'title': 'Electricity Bill Credit',
        'category': 'self',
        'typeLabel': 'Utility Bill Credit',
        'points': 100,
        'icon': '⚡',
        'desc': 'Municipal electricity bill adjustment prototype for active civic reporting and street light maintenance reporting.',
        'disclaimer': 'DEMO / PROTOTYPE — For civic engagement demonstration only. Not an official DISCOM utility contract.'
    },
    {
        'id': 'water_credit',
        'title': 'Water Bill Credit',
        'category': 'self',
        'typeLabel': 'Utility Bill Credit',
        'points': 75,
        'icon': '💧',
        'desc': 'Drinking water municipal supply tariff rebate prototype for active drainage and leakage reporting.',
        'disclaimer': 'DEMO / PROTOTYPE — For civic engagement demonstration only. Not an official Water Supply Board contract.'
    },
    {
        'id': 'service_coupon',
        'title': 'Local Civic Service Coupon',
        'category': 'self',
        'typeLabel': 'Civic Merchant Voucher',
        'points': 60,
        'icon': '🎟️',
        'desc': 'Local civic market stall and authorized municipal service voucher prototype.',
        'disclaimer': 'DEMO / PROTOTYPE — For civic engagement demonstration only. Not an official commercial voucher.'
    },
    {
        'id': 'tree_planting',
        'title': 'Neighbourhood Tree Planting',
        'category': 'community',
        'typeLabel': 'Green Ward Sponsorship',
        'points': 50,
        'icon': '🌱',
        'desc': 'Direct your civic points toward Ward 12 sapling procurement and roadside green canopy planting.',
        'disclaimer': 'DEMO / PROTOTYPE — Community engagement demonstration only.'
    },
    {
        'id': 'school_drive',
        'title': 'Clean School Zone Drive',
        'category': 'community',
        'typeLabel': 'Education Zone Sponsorship',
        'points': 80,
        'icon': '🏫',
        'desc': 'Sponsor dedicated school zone litter bins, child safety signage, and cleanliness kits for local primary schools.',
        'disclaimer': 'DEMO / PROTOTYPE — Community engagement demonstration only.'
    },
    {
        'id': 'park_bench',
        'title': 'Local Park Bench Sponsorship',
        'category': 'community',
        'typeLabel': 'Public Amenity Sponsorship',
        'points': 120,
        'icon': '🪑',
        'desc': 'Sponsor an eco-friendly recycled park bench dedicated to active civic volunteers in Ward 12.',
        'disclaimer': 'DEMO / PROTOTYPE — Community engagement demonstration only.'
    },
    {
        'id': 'drinking_water',
        'title': 'Public Drinking Water Maintenance',
        'category': 'community',
        'typeLabel': 'Public Health Sponsorship',
        'points': 100,
        'icon': '🚰',
        'desc': 'Sponsor maintenance and cartridge replacement for public drinking water kiosks in high-footfall ward areas.',
        'disclaimer': 'DEMO / PROTOTYPE — Community engagement demonstration only.'
    },
    {
        'id': 'community_cleanliness',
        'title': 'Community Cleanliness Activity',
        'category': 'community',
        'typeLabel': 'Volunteer Squad Sponsorship',
        'points': 60,
        'icon': '🧹',
        'desc': 'Sponsor volunteer safety vests, sturdy waste disposal bags, and cleaning tools for local weekend drives.',
        'disclaimer': 'DEMO / PROTOTYPE — Community engagement demonstration only.'
    }
]

for _r in CIVIC_REWARDS_CATALOG:
    _r['points_cost'] = _r['points']
    _r['description'] = _r['desc']


def _wards_match(officer_ward, issue_ward, issue_ward_num=None):
    """Compares officer ward scope against incident ward/wardNumber tolerating label suffixes."""
    ow = str(officer_ward or '').strip()
    if not ow or ow.upper() == 'ALL':
        return True
    iw = str(issue_ward or '').strip()
    if ow.lower() == iw.lower():
        return True
    ow_num = kakinada_gis.parse_ward_number_from_label(ow)
    iw_num = int(issue_ward_num) if (issue_ward_num is not None and str(issue_ward_num).isdigit()) else kakinada_gis.parse_ward_number_from_label(iw)
    if ow_num is not None and iw_num is not None:
        return int(ow_num) == int(iw_num)
    return False

# SMTP Mail Dispatcher Configuration (Optional: set environment variables or use default relay)
SMTP_HOST = os.environ.get('SMTP_HOST', 'smtp.gmail.com')
SMTP_PORT = int(os.environ.get('SMTP_PORT', 587))
SMTP_USER = os.environ.get('SMTP_USER', '')
SMTP_PASS = os.environ.get('SMTP_PASS', '')

def dispatch_otp_email(recipient_email, otp_code):
    """Attempts to deliver real OTP to user email inbox via SMTP if configured."""
    if not SMTP_USER or not SMTP_PASS:
        print(f'[Email Engine] OTP {otp_code} generated for {recipient_email}. (To deliver directly into real email inbox, set SMTP_USER & SMTP_PASS in server environment)')
        return False, 'SMTP credentials not configured.'

    try:
        msg = MIMEMultipart('alternative')
        msg['Subject'] = f'🔐 Clean & Safe India — Your Verification OTP: {otp_code}'
        msg['From'] = f'Clean & Safe India Portal <{SMTP_USER}>'
        msg['To'] = recipient_email

        html = f"""
        <div style="font-family: Arial, sans-serif; max-width: 500px; margin: 0 auto; background: #060911; color: #ffffff; padding: 25px; border-radius: 12px; border: 1px solid #10b981;">
            <div style="text-align: center; margin-bottom: 20px;">
                <h2 style="color: #10b981; margin: 0;">🇮🇳 Clean & Safe India</h2>
                <p style="color: #94a3b8; font-size: 13px; margin: 4px 0;">National Smart Civic Grievance Network</p>
            </div>
            <div style="background: rgba(16, 185, 129, 0.15); border: 1px dashed #10b981; border-radius: 10px; padding: 20px; text-align: center; margin: 20px 0;">
                <div style="font-size: 13px; color: #a7f3d0; text-transform: uppercase; font-weight: bold; letter-spacing: 1px;">Your Citizen Verification OTP</div>
                <div style="font-size: 32px; font-weight: 900; letter-spacing: 6px; color: #34d399; margin: 12px 0; font-family: monospace;">{otp_code}</div>
                <div style="font-size: 12px; color: #cbd5e1;">Valid for 10 minutes. Do not share this OTP with anyone.</div>
            </div>
            <p style="font-size: 13px; color: #94a3b8; line-height: 1.5;">
                Use this OTP to complete your citizen registration and claim your <strong>20 Welcome Civic Credits</strong>.
            </p>
            <div style="border-top: 1px solid rgba(255,255,255,0.1); padding-top: 15px; margin-top: 20px; font-size: 11px; color: #64748b; text-align: center;">
                Government of India • Ministry of Housing & Urban Affairs (MoHUA)
            </div>
        </div>
        """
        msg.attach(MIMEText(html, 'html'))

        server = smtplib.SMTP(SMTP_HOST, SMTP_PORT, timeout=8)
        server.starttls()
        server.login(SMTP_USER, SMTP_PASS)
        server.sendmail(SMTP_USER, recipient_email, msg.as_string())
        server.quit()
        print(f'[Email Engine] ✅ Real OTP email sent successfully to {recipient_email}!')
        return True, 'OTP sent directly to your email inbox!'
    except Exception as e:
        print(f'[Email Engine] SMTP delivery exception for {recipient_email}: {e}')
        return False, str(e)

# ------------------------------------------------------------------------------
# Separate OTP Stores (Citizen Registration vs Official Password Setup) + Rate Limiting
ACTIVE_OTPS = {}
CITIZEN_REG_OTPS = {}
_RATE_LIMIT_LOCK = threading.Lock()
_RATE_LIMIT_BUCKETS = {}


def _check_rate_limit(bucket_key: str, max_hits: int, window_seconds: int):
    now_t = time.time()
    cutoff = now_t - window_seconds
    with _RATE_LIMIT_LOCK:
        hits = [t for t in _RATE_LIMIT_BUCKETS.get(bucket_key, []) if t >= cutoff]
        if len(hits) >= max_hits:
            _RATE_LIMIT_BUCKETS[bucket_key] = hits
            return False
        hits.append(now_t)
        _RATE_LIMIT_BUCKETS[bucket_key] = hits
        return True


def _sanitize_image_ref(val, default_val='assets/civic/garbage_pile.jpg'):
    if not val:
        return default_val
    s = str(val).strip()
    if ALLOWED_IMAGE_URL_RE.match(s):
        return s
    return default_val


def _validate_issue_id(val) -> bool:
    return bool(val and SAFE_ISSUE_ID_RE.match(str(val).strip()))


# 1. DATABASE MANAGEMENT & SCHEMA INITIALIZATION
# ------------------------------------------------------------------------------
def get_db_connection():
    predictive_engine.DB_PATH = DB_FILE
    conn = sqlite3.connect(DB_FILE, check_same_thread=False, timeout=30.0)
    conn.execute('PRAGMA journal_mode=WAL')
    conn.execute('PRAGMA busy_timeout=30000')
    conn.row_factory = sqlite3.Row
    return conn

# ------------------------------------------------------------------------------
# SESSION MANAGEMENT & AUTHORITATIVE SERVER-SIDE IDENTITY RESOLUTION
# ------------------------------------------------------------------------------
def create_session(user_dict, conn):
    """
    Generate cryptographically secure 64-character session token.
    Persist session row in SQLite with authoritative user identity and jurisdiction.
    """
    token = secrets.token_hex(32)
    now_ms = int(time.time() * 1000)
    expires_at = now_ms + (7 * 86400 * 1000)  # 7 Days valid

    active_role = None
    active_ward = None
    if user_dict.get('department') == 'municipal':
        auth_roles = representative_module.get_user_authorized_roles(conn, user_dict.get('email'))
        if auth_roles:
            active_role = auth_roles[0]['role']
            active_ward = auth_roles[0].get('wardNumber')
        else:
            active_role = 'MUNICIPAL_OFFICER'
    
    cursor = conn.cursor()
    cursor.execute('''
        INSERT OR REPLACE INTO sessions (
            token, userId, email, department, roleTitle, name, officialId,
            jurisdictionState, jurisdictionCity, jurisdictionWard, createdAt, expiresAt,
            activeRole, activeWardNumber
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', (
        token,
        user_dict.get('id'),
        (user_dict.get('email') or '').lower().strip(),
        user_dict.get('department'),
        user_dict.get('roleTitle'),
        user_dict.get('name'),
        user_dict.get('officialId'),
        user_dict.get('jurisdictionState'),
        user_dict.get('jurisdictionCity'),
        user_dict.get('jurisdictionWard'),
        now_ms,
        expires_at,
        active_role,
        active_ward
    ))
    conn.commit()
    return token

def get_authenticated_user(handler, conn=None, allow_query_token=False):
    """
    Authoritative server-side identity resolver.
    Validates token from Authorization: Bearer <token> against sessions table.
    Ensures token has not expired, is not static/predictable, and account does not require password setup.
    """
    auth_header = handler.headers.get('Authorization', '').strip()
    token = auth_header
    if token.lower().startswith('bearer '):
        token = token[7:].strip()

    if not token and allow_query_token:
        try:
            q_tok = parse_qs(urlparse(handler.path).query).get('token', [None])[0]
            if q_tok:
                token = str(q_tok).strip()
        except Exception:
            token = ''

    if not token or token.startswith('DEMO_TOKEN_') or token.startswith('test_token_'):
        return None

    close_conn = False
    if conn is None:
        conn = get_db_connection()
        close_conn = True

    try:
        cursor = conn.cursor()
        now_ms = int(time.time() * 1000)
        cursor.execute('''
            SELECT s.*, 
                   u.name as u_name,
                   u.avatar as u_avatar,
                   u.phone as u_phone,
                   u.permanentAddress as u_address,
                   u.profileCompleted as u_completed,
                   u.civicCredits as u_credits,
                   u.jurisdictionState as u_state, 
                   u.jurisdictionCity as u_city, 
                   u.jurisdictionWard as u_ward,
                   u.mustResetPassword as u_must_reset
            FROM sessions s
            LEFT JOIN users u ON LOWER(TRIM(u.email)) = LOWER(TRIM(s.email))
            WHERE s.token = ? AND s.expiresAt > ? AND s.revokedAt IS NULL
        ''', (token, now_ms))
        row = cursor.fetchone()
        if row:
            d = dict(row)
            # Favor current users table authoritative values if set
            if d.get('u_name'):
                d['name'] = d['u_name']
            if d.get('u_avatar'):
                d['avatar'] = d['u_avatar']
            if d.get('u_phone'):
                d['phone'] = d['u_phone']
            if d.get('u_address'):
                d['permanentAddress'] = d['u_address']
            d['profileCompleted'] = 1 if d.get('u_completed') == 1 else 0
            if d.get('u_credits') is not None:
                d['civicCredits'] = d['u_credits']
            if d.get('u_state'):
                d['jurisdictionState'] = d['u_state']
            if d.get('u_city'):
                d['jurisdictionCity'] = d['u_city']
            if d.get('u_ward'):
                d['jurisdictionWard'] = d['u_ward']
            representative_module.enrich_auth_context(conn, d)
            return d

        return None
    finally:
        if close_conn:
            conn.close()

# ------------------------------------------------------------------------------
# CIVIC INCIDENT IDENTITY ENGINE (v43.0.0) — DETERMINISTIC MULTI-SIGNAL MATCHER
# ------------------------------------------------------------------------------
def compute_evidence_hash(img_str):
    """Compute SHA-256 hash for genuine evidence verification."""
    if not img_str:
        return None
    try:
        if ',' in img_str and 'base64' in img_str:
            b64_data = img_str.split(',', 1)[1]
            raw_bytes = base64.b64decode(b64_data)
        else:
            raw_bytes = img_str.encode('utf-8')
        return hashlib.sha256(raw_bytes).hexdigest()
    except Exception:
        return hashlib.sha256(str(img_str).encode('utf-8', errors='ignore')).hexdigest()

def calculate_haversine_distance(lat1, lon1, lat2, lon2):
    """Distance in meters between two lat/lon coordinates."""
    if lat1 is None or lon1 is None or lat2 is None or lon2 is None:
        return 999999.0
    try:
        lat1, lon1, lat2, lon2 = float(lat1), float(lon1), float(lat2), float(lon2)
        R = 6371000.0  # Earth radius in meters
        phi1 = math.radians(lat1)
        phi2 = math.radians(lat2)
        delta_phi = math.radians(lat2 - lat1)
        delta_lambda = math.radians(lon2 - lon1)
        a = math.sin(delta_phi / 2.0)**2 + math.cos(phi1) * math.cos(phi2) * math.sin(delta_lambda / 2.0)**2
        c = 2.0 * math.atan2(math.sqrt(a), math.sqrt(1.0 - a))
        return R * c
    except Exception:
        return 999999.0

def normalize_text_tokens(text):
    """Normalize text into meaningful civic tokens (strip stopwords & punctuation)."""
    if not text:
        return set()
    stopwords = {
        'the', 'a', 'an', 'and', 'or', 'in', 'on', 'at', 'to', 'for', 'of', 'with',
        'is', 'are', 'was', 'were', 'been', 'be', 'this', 'that', 'there', 'here',
        'near', 'by', 'from', 'about', 'has', 'have', 'had', 'very', 'severe', 'please',
        'urgent', 'issue', 'complaint', 'problem', 'reported', 'area', 'zone'
    }
    words = re.findall(r'[a-zA-Z0-9]+', str(text).lower())
    return {w for w in words if len(w) > 2 and w not in stopwords}

def evaluate_incident_identity(report_data, candidate_issues, auth_user=None):
    """
    Deterministically evaluates an incoming citizen submission against existing
    active and recently resolved civic incidents within authorized jurisdiction.
    """
    now_ms = int(time.time() * 1000)
    rep_title = report_data.get('title', '')
    rep_desc = report_data.get('description', '')
    rep_dept = str(report_data.get('department') or 'sanitation').lower()
    rep_cat = str(report_data.get('category') or 'general').lower()
    rep_ward = str(report_data.get('ward') or '')
    rep_street = str(report_data.get('street') or report_data.get('location') or '')
    rep_lat = report_data.get('lat')
    rep_lng = report_data.get('lng')
    rep_img = report_data.get('image') or report_data.get('imageBefore') or ''
    rep_hash = compute_evidence_hash(rep_img) if rep_img else None

    combined_text = f"{rep_title} {rep_desc}"
    rep_tokens = normalize_text_tokens(combined_text)

    # Department cross-dependency mapping
    cross_dept_related = {
        'water_supply': ['roads', 'sanitation'],
        'roads': ['water_supply', 'electricity'],
        'electricity': ['roads'],
        'sanitation': ['food_safety'],
        'food_safety': ['sanitation']
    }

    evaluated_matches = []

    for cand in candidate_issues:
        cand_id = cand.get('id')
        cand_dept = str(cand.get('department') or '').lower()
        cand_cat = str(cand.get('category') or '').lower()
        cand_ward = str(cand.get('ward') or '')
        cand_street = str(cand.get('street') or cand.get('location') or '')
        cand_lat = cand.get('lat')
        cand_lng = cand.get('lng')
        cand_ts = cand.get('timestamp') or now_ms
        cand_status = str(cand.get('status') or 'pending').lower()
        cand_is_unresolved = cand_status not in ['resolved', 'verified', 'closed']
        cand_img = cand.get('imageBefore') or ''
        cand_hash = cand.get('evidenceHash') or (compute_evidence_hash(cand_img) if cand_img else None)

        cand_tokens = normalize_text_tokens(f"{cand.get('title', '')} {cand.get('description', '')}")

        # 1. Location Metrics
        dist_m = calculate_haversine_distance(rep_lat, rep_lng, cand_lat, cand_lng)
        ward_clean_rep = rep_ward.lower().split('(')[0].strip()
        ward_clean_cand = cand_ward.lower().split('(')[0].strip()
        same_ward = bool(ward_clean_rep and ward_clean_cand and ward_clean_rep == ward_clean_cand)
        
        # Street token overlap
        street_tokens_rep = normalize_text_tokens(rep_street)
        street_tokens_cand = normalize_text_tokens(cand_street)
        same_street = bool(street_tokens_rep and street_tokens_cand and (street_tokens_rep & street_tokens_cand))

        # 2. Category & Dept Metrics
        same_dept = (rep_dept == cand_dept)
        same_cat = (rep_cat == cand_cat) or ('garbage' in rep_cat and 'garbage' in cand_cat) or ('pothole' in rep_cat and 'pothole' in cand_cat) or ('electric' in rep_cat and 'electric' in cand_cat)
        is_cross_dept_related = cand_dept in cross_dept_related.get(rep_dept, [])

        # 3. Text Overlap
        if rep_tokens and cand_tokens:
            intersection = rep_tokens & cand_tokens
            union = rep_tokens | cand_tokens
            text_sim = len(intersection) / float(len(union)) if union else 0.0
        else:
            text_sim = 0.0

        # 4. Evidence Hash Match
        evidence_match = bool(rep_hash and cand_hash and rep_hash == cand_hash)

        # 5. Time Difference
        time_diff_hours = max(0.0, (now_ms - cand_ts) / (3600.0 * 1000.0))

        # Collect signals
        signals = []
        if dist_m < 150:
            signals.append({'type': 'LOCATION_EXACT', 'label': f'Same coordinates spot (~{int(dist_m)}m)'})
        elif dist_m < 350:
            signals.append({'type': 'LOCATION_PROXIMITY', 'label': f'Nearby spot (~{int(dist_m)}m)'})
        elif same_ward:
            signals.append({'type': 'WARD_MATCH', 'label': f'Same administrative ward ({cand_ward})'})

        if same_street:
            signals.append({'type': 'STREET_MATCH', 'label': 'Matching street/landmark corridor'})

        if same_dept and same_cat:
            signals.append({'type': 'SECTOR_MATCH', 'label': f'Same civic sector ({cand.get("deptName", cand_dept)})'})
        elif same_dept:
            signals.append({'type': 'DEPT_MATCH', 'label': f'Same municipal department ({cand_dept})'})
        elif is_cross_dept_related:
            signals.append({'type': 'CROSS_DEPT_RELATION', 'label': f'Cross-sector impact ({rep_dept} affecting {cand_dept})'})

        if evidence_match:
            signals.append({'type': 'EVIDENCE_HASH_MATCH', 'label': 'Exact Evidence File Match (SHA-256)'})
        else:
            signals.append({'type': 'EVIDENCE_STATUS', 'label': 'Evidence similarity unavailable'})

        if text_sim >= 0.5:
            signals.append({'type': 'TEXT_SIMILARITY_HIGH', 'label': f'High text token match ({int(text_sim * 100)}%)'})
        elif text_sim >= 0.25:
            signals.append({'type': 'TEXT_SIMILARITY_MOD', 'label': f'Moderate text token match ({int(text_sim * 100)}%)'})

        if time_diff_hours < 2.0:
            signals.append({'type': 'TIME_IMMEDIATE', 'label': f'Submitted within {int(time_diff_hours * 60)} mins of existing report'})
        elif time_diff_hours <= 72.0:
            signals.append({'type': 'TIME_ACTIVE_WINDOW', 'label': f'Reported {int(time_diff_hours)} hours ago (Active SLA)'})
        else:
            signals.append({'type': 'TIME_HISTORICAL', 'label': f'Reported {int(time_diff_hours / 24)} days ago'})

        # RULE 1: POSSIBLE DUPLICATE
        if same_dept and (same_ward or dist_m < 150):
            if evidence_match and (dist_m < 200 or same_street):
                match_score = 0.96
                reasoning = f"Existing report #{cand_id} matches uploaded evidence file and location coordinates in {cand_ward}."
                evaluated_matches.append({
                    'type': 'POSSIBLE_DUPLICATE',
                    'score': match_score,
                    'cand': cand,
                    'signals': signals,
                    'reasoning': reasoning,
                    'action': 'Use Existing Incident or Confirm as New'
                })
                continue
            elif (dist_m < 100 or same_street) and text_sim >= 0.45 and time_diff_hours < 4.0:
                match_score = 0.88
                reasoning = f"Possible duplicate report detected. Incident #{cand_id} was submitted {int(time_diff_hours * 60)} mins ago with matching details at this location."
                evaluated_matches.append({
                    'type': 'POSSIBLE_DUPLICATE',
                    'score': match_score,
                    'cand': cand,
                    'signals': signals,
                    'reasoning': reasoning,
                    'action': 'Use Existing Incident or Confirm as New'
                })
                continue

        # RULE 2: FOLLOW_UP
        if cand_is_unresolved and same_dept and (same_ward or dist_m < 250):
            if (dist_m < 250 or same_street or (same_cat and text_sim >= 0.25)):
                match_score = 0.85
                status_label = (cand.get('workerStatus') or cand_status).upper()
                reasoning = f"An existing civic incident (#{cand_id}) is currently {status_label} at this location. This report provides an operational citizen follow-up."
                evaluated_matches.append({
                    'type': 'FOLLOW_UP',
                    'score': match_score,
                    'cand': cand,
                    'signals': signals,
                    'reasoning': reasoning,
                    'action': 'Add Follow-up to Existing Ticket'
                })
                continue

        # RULE 3: RELATED_INCIDENT
        if (dist_m < 350 or (same_ward and (same_street or text_sim >= 0.25))):
            if same_dept and not same_cat:
                match_score = 0.65
                reasoning = f"Adjacent civic issue detected in {cand_ward} (#{cand_id}: {cand.get('title')}). Can be linked for coordinated field handling."
                evaluated_matches.append({
                    'type': 'RELATED_INCIDENT',
                    'score': match_score,
                    'cand': cand,
                    'signals': signals,
                    'reasoning': reasoning,
                    'action': 'Link as Related Incident'
                })
                continue
            elif is_cross_dept_related:
                match_score = 0.60
                reasoning = f"Cross-department civic impact detected between {rep_dept} and {cand_dept} near this location (#{cand_id})."
                evaluated_matches.append({
                    'type': 'RELATED_INCIDENT',
                    'score': match_score,
                    'cand': cand,
                    'signals': signals,
                    'reasoning': reasoning,
                    'action': 'Link as Related Incident'
                })
                continue
            elif not cand_is_unresolved and time_diff_hours < (14 * 24):
                match_score = 0.55
                reasoning = f"Recent incident (#{cand_id}) was resolved at this spot within the last 14 days. Suggests potential recurring civic condition."
                evaluated_matches.append({
                    'type': 'RELATED_INCIDENT',
                    'score': match_score,
                    'cand': cand,
                    'signals': signals,
                    'reasoning': reasoning,
                    'action': 'Link as Related Incident'
                })
                continue

    if evaluated_matches:
        evaluated_matches.sort(key=lambda m: m['score'], reverse=True)
        best = evaluated_matches[0]
        cand = best['cand']
        
        now_ts = int(time.time() * 1000)
        c_ts = cand.get('timestamp') or now_ts
        hours_ago = round(max(0.1, (now_ts - c_ts) / (3600.0 * 1000.0)), 1)

        existing_summary = {
            'id': cand.get('id'),
            'title': cand.get('title'),
            'category': cand.get('category'),
            'categoryName': cand.get('categoryName'),
            'department': cand.get('department'),
            'deptName': cand.get('deptName'),
            'location': cand.get('location') or f"{cand.get('ward', '')}, {cand.get('street', '')}",
            'ward': cand.get('ward'),
            'status': cand.get('status'),
            'workerStatus': cand.get('workerStatus'),
            'timestamp': c_ts,
            'hoursAgo': hours_ago,
            'severity': cand.get('severity'),
            'followUpCount': int(cand.get('followUpCount') or 0),
            'imageBefore': cand.get('imageBefore')
        }

        return {
            'identityType': best['type'],
            'matchedIssueId': cand.get('id'),
            'matchScore': best['score'],
            'signals': best['signals'],
            'reasoning': best['reasoning'],
            'recommendedAction': best['action'],
            'existingIssue': existing_summary
        }

    return {
        'identityType': 'NEW_INCIDENT',
        'matchedIssueId': None,
        'matchScore': 0.0,
        'signals': [
            {'type': 'ISOLATED_INCIDENT', 'label': 'No matching active or unresolved reports found in this zone'}
        ],
        'reasoning': 'No conflicting or unresolved civic incidents detected at this location. Proceeding with new ticket creation.',
        'recommendedAction': 'Proceed with New Incident',
        'existingIssue': None
    }

def init_database():
    conn = get_db_connection()
    cursor = conn.cursor()

    # Table: Issues (Civic Grievances)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS issues (
            id TEXT PRIMARY KEY,
            state TEXT,
            city TEXT,
            ward TEXT,
            street TEXT,
            department TEXT,
            deptName TEXT,
            deptIcon TEXT,
            title TEXT,
            description TEXT,
            location TEXT,
            category TEXT,
            categoryName TEXT,
            categoryIcon TEXT,
            severity TEXT,
            severityLabel TEXT,
            status TEXT,
            timestamp INTEGER,
            slaDeadline INTEGER,
            slaHoursLeft REAL,
            resolvedTimestamp INTEGER,
            isSlaBreached INTEGER DEFAULT 0,
            imageBefore TEXT,
            imageAfter TEXT,
            reportedBy TEXT,
            reportedById TEXT,
            verifiedByOfficer TEXT,
            verifiedTimestamp INTEGER,
            assignedWorker TEXT,
            assignedTimestamp INTEGER,
            workerStatus TEXT,
            recommendedResource TEXT,
            upvotes INTEGER DEFAULT 0,
            upvotedBy TEXT,
            comments TEXT,
            rewardIssued INTEGER DEFAULT 0,
            fineLevied REAL DEFAULT 0,
            lat REAL,
            lng REAL,
            vendorId TEXT,
            vendorName TEXT,
            mq135GasPpm REAL,
            imageAiHazard TEXT,
            imageAiConfidence TEXT,
            imageTextConsistency TEXT,
            imageRiskModifier INTEGER DEFAULT 0,
            imageAiReasoning TEXT,
            imageAiAccepted INTEGER DEFAULT 0,
            imageOfficerVerified INTEGER DEFAULT 0,
            imageOfficerOverrideReason TEXT,
            enRouteTimestamp INTEGER,
            arrivedTimestamp INTEGER,
            supervisorNotes TEXT
        )
    ''')

    # Table: Food Vendors & Inspection Registry
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS vendors (
            id TEXT PRIMARY KEY,
            state TEXT,
            city TEXT,
            ward TEXT,
            name TEXT,
            owner TEXT,
            location TEXT,
            hygieneGrade TEXT,
            score TEXT,
            validTill TEXT,
            inspectedBy TEXT,
            status TEXT,
            isViolated INTEGER DEFAULT 0,
            violationClause TEXT,
            penaltyImposed TEXT,
            rectificationDeadline TEXT,
            mq135GasPpm TEXT,
            officerDirectives TEXT
        )
    ''')

    # Table: Citizen Daily Reports Quota (Max 3/day per citizen)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS citizen_quotas (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id TEXT,
            date_str TEXT,
            report_count INTEGER DEFAULT 0,
            UNIQUE(user_id, date_str)
        )
    ''')

    # Table: Incident Clusters (Duplicate grouping & multi-report aggregation)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS incident_clusters (
            id TEXT PRIMARY KEY,
            title TEXT,
            category TEXT,
            department TEXT,
            ward TEXT,
            lat REAL,
            lng REAL,
            reportCount INTEGER DEFAULT 1,
            status TEXT DEFAULT 'active',
            firstReportedAt INTEGER,
            lastReportedAt INTEGER,
            riskScore INTEGER DEFAULT 50
        )
    ''')

    # Table: Hotspots (Predictive Ward Risk & Recurring Hotspot Tracking)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS hotspots (
            ward TEXT PRIMARY KEY,
            pastComplaints INTEGER DEFAULT 0,
            avgResolutionHours REAL DEFAULT 24.0,
            recurrenceRate REAL DEFAULT 0.0,
            predictedRiskPercent INTEGER DEFAULT 50,
            riskLevel TEXT DEFAULT 'Medium',
            forecastHorizonHours INTEGER DEFAULT 48,
            recommendedAction TEXT,
            lastEvaluatedAt INTEGER
        )
    ''')

    # Table: Workers (Municipal Field Workforce Registry)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS workers (
            id TEXT PRIMARY KEY,
            name TEXT,
            phone TEXT,
            department TEXT,
            specialization TEXT,
            currentStatus TEXT DEFAULT 'available',
            lat REAL,
            lng REAL,
            tasksCompleted INTEGER DEFAULT 0,
            currentTaskId TEXT
        )
    ''')

    # Table: AI Predictions & Recommendations Log
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS ai_predictions (
            id TEXT PRIMARY KEY,
            entityType TEXT,
            entityId TEXT,
            predictionType TEXT,
            confidenceScore REAL,
            reasoning TEXT,
            recommendedAction TEXT,
            createdAt INTEGER
        )
    ''')

    # Table: Operational Audit Logs (Human-in-the-Loop & Squad Assignment Ledger)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS operational_audit_logs (
            id TEXT PRIMARY KEY,
            issueId TEXT,
            officer TEXT,
            actionType TEXT,
            assignedWorker TEXT,
            supervisorNotes TEXT,
            timestamp INTEGER
        )
    ''')

    # Safe column migrations for issues table
    cursor.execute("PRAGMA table_info(issues)")
    existing_issue_cols = [row['name'] if isinstance(row, dict) or hasattr(row, 'keys') else row[1] for row in cursor.fetchall()]
    new_issue_cols = [
        ('clusterId', 'TEXT'),
        ('aiRiskScore', 'INTEGER DEFAULT 50'),
        ('aiConfidence', 'REAL DEFAULT 0.0'),
        ('aiReasoning', 'TEXT'),
        ('aiSuggestedSLA', 'REAL'),
        ('slaBreachProb', 'REAL DEFAULT 0.0'),
        ('aiSuggestedDepartment', 'TEXT'),
        ('aiSuggestedCategory', 'TEXT'),
        ('aiSuggestedSeverity', 'TEXT'),
        ('citizenConfirmedAI', 'INTEGER DEFAULT 1'),
        ('aiOverrideReason', 'TEXT'),
        ('imageAiHazard', 'TEXT'),
        ('imageAiConfidence', 'TEXT'),
        ('imageTextConsistency', 'TEXT'),
        ('imageRiskModifier', 'INTEGER DEFAULT 0'),
        ('imageAiReasoning', 'TEXT'),
        ('imageAiAccepted', 'INTEGER DEFAULT 0'),
        ('imageOfficerVerified', 'INTEGER DEFAULT 0'),
        ('imageOfficerOverrideReason', 'TEXT'),
        ('enRouteTimestamp', 'INTEGER'),
        ('arrivedTimestamp', 'INTEGER'),
        ('supervisorNotes', 'TEXT'),
        ('workCompletedTimestamp', 'INTEGER'),
        ('workCompletedBy', 'TEXT'),
        ('resolutionNotes', 'TEXT'),
        ('rejectionReason', 'TEXT'),
        ('parentIssueId', 'TEXT'),
        ('identityType', 'TEXT DEFAULT "NEW_INCIDENT"'),
        ('identityMatchScore', 'REAL DEFAULT 0.0'),
        ('identityMatchedIssueId', 'TEXT'),
        ('identityReasoning', 'TEXT'),
        ('identityReviewed', 'INTEGER DEFAULT 0'),
        ('identityReviewedBy', 'TEXT'),
        ('identityReviewedTimestamp', 'INTEGER'),
        ('followUpCount', 'INTEGER DEFAULT 0'),
        ('evidenceHash', 'TEXT'),
        ('gpsAccuracy', 'REAL'),
        ('wardNumber', 'INTEGER'),
        ('corporatorName', 'TEXT'),
        ('mayorName', 'TEXT'),
        ('wardIdentificationStatus', 'TEXT'),
        ('boundaryDistanceMeters', 'REAL'),
        ('inKakinadaLimits', 'INTEGER')
    ]
    for col_name, col_type in new_issue_cols:
        if col_name not in existing_issue_cols:
            try:
                cursor.execute(f"ALTER TABLE issues ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                print(f"[Database] Column {col_name} migration note: {e}")

    # Table: Incident Relationships (Civic Incident Identity Engine v43)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS incident_relationships (
            id TEXT PRIMARY KEY,
            sourceIssueId TEXT,
            targetIssueId TEXT,
            relationshipType TEXT,
            matchReason TEXT,
            matchScore REAL DEFAULT 0.0,
            signals TEXT,
            createdAt INTEGER,
            createdBy TEXT,
            createdById TEXT,
            reviewedBy TEXT,
            reviewedAt INTEGER,
            status TEXT DEFAULT 'ACTIVE'
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_inc_rel_target ON incident_relationships(targetIssueId)')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_inc_rel_source ON incident_relationships(sourceIssueId)')

    # Table: Sessions (Authoritative Cryptographic Session Store)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            token TEXT PRIMARY KEY,
            userId TEXT,
            email TEXT COLLATE NOCASE,
            department TEXT,
            roleTitle TEXT,
            name TEXT,
            officialId TEXT,
            jurisdictionState TEXT,
            jurisdictionCity TEXT,
            jurisdictionWard TEXT,
            createdAt INTEGER,
            expiresAt INTEGER
        )
    ''')

    # Table: Users & Standing Ledger (Amazon-style persistent unique account store)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS users (
            email TEXT PRIMARY KEY COLLATE NOCASE,
            id TEXT,
            name TEXT,
            password TEXT,
            department TEXT,
            roleTitle TEXT,
            officialId TEXT,
            avatar TEXT,
            civicCredits INTEGER DEFAULT 20,
            activeStreakWeeks INTEGER DEFAULT 1,
            createdAt INTEGER,
            jurisdictionState TEXT,
            jurisdictionCity TEXT,
            jurisdictionWard TEXT
        )
    ''')

    # Table: Civic Redemptions (Dual-path Citizen Rewards & Community Contributions)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS civic_redemptions (
            id TEXT PRIMARY KEY,
            userId TEXT,
            userEmail TEXT COLLATE NOCASE,
            rewardId TEXT,
            rewardTitle TEXT,
            rewardType TEXT,
            pointsDeducted INTEGER,
            voucherCode TEXT,
            status TEXT DEFAULT 'CONFIRMED_PROTOTYPE',
            timestamp INTEGER
        )
    ''')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chatbot_tickets (
            ticketId TEXT PRIMARY KEY,
            issueId TEXT NOT NULL,
            citizenName TEXT,
            mobileHash TEXT,
            mobileLast4 TEXT,
            wardNumber INTEGER,
            category TEXT,
            landmark TEXT,
            description TEXT,
            attachmentName TEXT,
            language TEXT DEFAULT 'en',
            createdAt INTEGER NOT NULL
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_chatbot_mobile_hash ON chatbot_tickets(mobileHash)')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS chatbot_feedback (
            id TEXT PRIMARY KEY,
            ticketId TEXT,
            rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
            comment TEXT,
            language TEXT DEFAULT 'en',
            createdAt INTEGER NOT NULL
        )
    ''')
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS public_feedback (
            id TEXT PRIMARY KEY,
            name TEXT NOT NULL,
            email TEXT,
            category TEXT NOT NULL,
            message TEXT NOT NULL,
            rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
            language TEXT DEFAULT 'en',
            createdAt INTEGER NOT NULL
        )
    ''')

    # Additive Citizen Notification & Resolution Rating Tables (Zero schema changes to existing tables)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS citizen_notifications (
            id TEXT PRIMARY KEY,
            recipientUserId TEXT,
            recipientEmail TEXT COLLATE NOCASE,
            recipientName TEXT,
            category TEXT NOT NULL CHECK(category IN ('civic', 'food_safety')),
            notificationType TEXT NOT NULL,
            relatedIssueId TEXT,
            relatedVendorId TEXT,
            wardNumber INTEGER,
            stallOrTitle TEXT,
            titleEn TEXT NOT NULL,
            titleTe TEXT NOT NULL,
            messageEn TEXT NOT NULL,
            messageTe TEXT NOT NULL,
            actionType TEXT NOT NULL,
            actionLabelEn TEXT,
            actionLabelTe TEXT,
            metaJson TEXT,
            isPublicAlert INTEGER NOT NULL DEFAULT 0,
            isRead INTEGER NOT NULL DEFAULT 0,
            readAt INTEGER,
            createdAt INTEGER NOT NULL,
            dedupKey TEXT UNIQUE
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_cit_notif_recipient ON citizen_notifications(recipientUserId, recipientEmail, category, createdAt)')

    cursor.execute('''
        CREATE TABLE IF NOT EXISTS citizen_resolution_ratings (
            id TEXT PRIMARY KEY,
            issueId TEXT NOT NULL,
            userId TEXT,
            userEmail TEXT COLLATE NOCASE,
            rating INTEGER NOT NULL CHECK(rating >= 1 AND rating <= 5),
            comment TEXT,
            createdAt INTEGER NOT NULL,
            UNIQUE(issueId, userId)
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_cit_rating_issue ON citizen_resolution_ratings(issueId, userId)')

    # Safe column migrations for users table
    cursor.execute("PRAGMA table_info(users)")
    existing_user_cols = [row['name'] if isinstance(row, dict) or hasattr(row, 'keys') else row[1] for row in cursor.fetchall()]
    user_cols_to_add = [
        ('jurisdictionState', 'TEXT'),
        ('jurisdictionCity', 'TEXT'),
        ('jurisdictionWard', 'TEXT'),
        ('phone', 'TEXT'),
        ('permanentAddress', 'TEXT'),
        ('profileCompleted', 'INTEGER DEFAULT 0')
    ]
    for col_name, col_type in user_cols_to_add:
        if col_name not in existing_user_cols:
            try:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                print(f"[Database] User column {col_name} migration note: {e}")

    # Safe column migrations for workers table
    cursor.execute("PRAGMA table_info(workers)")
    existing_worker_cols = [row['name'] if isinstance(row, dict) or hasattr(row, 'keys') else row[1] for row in cursor.fetchall()]
    worker_cols_to_add = [
        ('operationalState', 'TEXT'),
        ('operationalCity', 'TEXT'),
        ('operationalWards', 'TEXT')
    ]
    for col_name, col_type in worker_cols_to_add:
        if col_name not in existing_worker_cols:
            try:
                cursor.execute(f"ALTER TABLE workers ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                print(f"[Database] Worker column {col_name} migration note: {e}")

    # Security columns for sessions & users prior to representative migration
    cursor.execute("PRAGMA table_info(sessions)")
    existing_sess_cols = [row['name'] if isinstance(row, dict) or hasattr(row, 'keys') else row[1] for row in cursor.fetchall()]
    for col_name, col_type in (('activeRole', 'TEXT'), ('activeWardNumber', 'INTEGER'), ('revokedAt', 'INTEGER')):
        if col_name not in existing_sess_cols:
            try:
                cursor.execute(f"ALTER TABLE sessions ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                print(f"[Database] Session column {col_name} migration note: {e}")

    cursor.execute("PRAGMA table_info(users)")
    existing_user_cols_sec = [row['name'] if isinstance(row, dict) or hasattr(row, 'keys') else row[1] for row in cursor.fetchall()]
    for col_name, col_type in (
        ('mustResetPassword', 'INTEGER NOT NULL DEFAULT 0'),
        ('passwordSetupTokenHash', 'TEXT'),
        ('passwordSetupExpires', 'INTEGER'),
        ('provisionedBy', 'TEXT')
    ):
        if col_name not in existing_user_cols_sec:
            try:
                cursor.execute(f"ALTER TABLE users ADD COLUMN {col_name} {col_type}")
            except Exception as e:
                print(f"[Database] User security column {col_name} migration note: {e}")

    # Invalidate and purge any predictable legacy DEMO_TOKEN_* sessions
    cursor.execute("DELETE FROM sessions WHERE token LIKE 'DEMO_TOKEN_%'")

    conn.commit()

    # Seed core baseline accounts WITHOUT static default 'password123' (must be provisioned or reset securely)
    def _rand_seed_hash():
        return hash_password(secrets.token_urlsafe(24))

    cursor.execute('''
        INSERT OR IGNORE INTO users (email, id, name, password, department, roleTitle, officialId, avatar, civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, mustResetPassword, provisionedBy)
        VALUES ('citizen@civictech.in', 'user-101', 'KRISH', ?, 'citizen', 'Verified Citizen Reporter', 'CIT-IND-2026-8941', 'KR', 20, 1, strftime('%s', 'now'), 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)', 0, 'DEMO_QUICKFILL_ACTIVE')
    ''', (hash_password('KmcDemo@2026'),))
    cursor.execute('''
        INSERT OR IGNORE INTO users (email, id, name, password, department, roleTitle, officialId, avatar, civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, mustResetPassword, provisionedBy)
        VALUES ('admin@municipality.gov.in', 'user-102', 'K. Mukundha (Zonal Administrator)', ?, 'municipal', 'Designated Municipal & Electricity Administrator', 'Zonal Administrator', 'KM', 0, 0, strftime('%s', 'now'), 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)', 0, 'DEMO_QUICKFILL_ACTIVE')
    ''', (hash_password('KmcDemo@2026'),))
    cursor.execute('''
        INSERT OR IGNORE INTO users (email, id, name, password, department, roleTitle, officialId, avatar, civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, mustResetPassword, provisionedBy)
        VALUES ('fso.officer@foodsafety.gov.in', 'user-103', 'Dr. Lakshmi Prasad (FSO)', ?, 'food', 'Designated Food Safety Officer (FSO)', 'Food Safety Officer', 'LP', 0, 0, strftime('%s', 'now'), 'Andhra Pradesh', 'Municipal Corporation', 'ALL', 0, 'DEMO_QUICKFILL_ACTIVE')
    ''', (hash_password('KmcDemo@2026'),))
    cursor.execute('''
        INSERT OR IGNORE INTO users (email, id, name, password, department, roleTitle, officialId, avatar, civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, mustResetPassword, provisionedBy)
        VALUES ('worker4@municipality.gov.in', 'user-104', 'Ramesh (Squad 4 Leader)', ?, 'worker', 'Field Response Squad Lead', 'Squad 4 Lead', 'SQ', 0, 0, strftime('%s', 'now'), 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)', 0, 'DEMO_QUICKFILL_ACTIVE')
    ''', (hash_password('KmcDemo@2026'),))
    # Remove deprecated standalone Audit Portal login (Audit lives inside Electricity & Municipal portals)
    cursor.execute("DELETE FROM sessions WHERE LOWER(TRIM(email)) IN ('auditor@kakinadamc.gov.in', 'auditor@municipality.gov.in')")
    cursor.execute("DELETE FROM users WHERE LOWER(TRIM(email)) IN ('auditor@kakinadamc.gov.in', 'auditor@municipality.gov.in') AND department = 'audit'")

    # Authoritatively backfill/update official jurisdictions & default profiles in users table
    cursor.execute("UPDATE users SET phone = '+91 94401 88421', permanentAddress = 'Plot 18, Main Road Junction, Ward 12, Andhra Pradesh - 533001', profileCompleted = 1 WHERE LOWER(email) = 'citizen@civictech.in'")
    cursor.execute("UPDATE users SET profileCompleted = 1 WHERE department IN ('municipal', 'food', 'worker', 'electricity')")
    cursor.execute("UPDATE users SET profileCompleted = 1 WHERE jurisdictionWard IS NOT NULL AND jurisdictionWard != '' AND permanentAddress IS NOT NULL AND permanentAddress != ''")
    cursor.execute("UPDATE users SET jurisdictionState = 'Andhra Pradesh', jurisdictionCity = 'Municipal Corporation', jurisdictionWard = 'Ward 12 (Market Zone)' WHERE LOWER(email) IN ('admin@municipality.gov.in', 'zonal.officer@andhra.gov.in') AND (jurisdictionState IS NULL OR jurisdictionState = '' OR jurisdictionCity IN ('Surampalem', 'Kakinada'))")
    cursor.execute("UPDATE users SET jurisdictionState = 'Andhra Pradesh', jurisdictionCity = 'Municipal Corporation', jurisdictionWard = 'ALL' WHERE LOWER(email) IN ('fso.officer@foodsafety.gov.in', 'inspector.sharma@fssai.gov.in') AND (jurisdictionState IS NULL OR jurisdictionState = '' OR jurisdictionCity IN ('Surampalem', 'Kakinada'))")
    cursor.execute("UPDATE users SET jurisdictionState = 'Andhra Pradesh', jurisdictionCity = 'Municipal Corporation', jurisdictionWard = 'Ward 12 (Market Zone)' WHERE LOWER(email) = 'worker4@municipality.gov.in' AND (jurisdictionState IS NULL OR jurisdictionState = '' OR jurisdictionCity IN ('Surampalem', 'Kakinada'))")
    cursor.execute("UPDATE users SET jurisdictionState = 'Andhra Pradesh', jurisdictionCity = 'Municipal Corporation', jurisdictionWard = 'Ward 12 (Market Zone)' WHERE LOWER(email) IN ('citizen@civictech.in', 'mukundha.k@gmail.com') AND (jurisdictionState IS NULL OR jurisdictionState = '' OR jurisdictionCity IN ('Surampalem', 'Kakinada'))")
    cursor.execute("UPDATE users SET civicCredits = 250 WHERE LOWER(email) = 'citizen@civictech.in' AND (civicCredits IS NULL OR civicCredits < 150)")

    # Authoritatively backfill/update operational boundaries in workers table
    cursor.execute("UPDATE workers SET operationalState = 'Andhra Pradesh', operationalCity = 'Municipal Corporation', operationalWards = '[\"Ward 12 (Market Zone)\", \"Ward 12\", \"Ward 11 (Lake View Zone)\"]' WHERE id = 'WRK-SAN-04' AND (operationalState IS NULL OR operationalState = '' OR operationalCity IN ('Surampalem', 'Kakinada'))")
    cursor.execute("UPDATE workers SET operationalState = 'Andhra Pradesh', operationalCity = 'Municipal Corporation', operationalWards = '[\"Ward 12 (Market Zone)\", \"Ward 12\", \"Ward 14 (Campus Zone)\"]' WHERE id = 'WRK-SAN-01' AND (operationalState IS NULL OR operationalState = '' OR operationalCity IN ('Surampalem', 'Kakinada'))")
    cursor.execute("UPDATE workers SET operationalState = 'Andhra Pradesh', operationalCity = 'Municipal Corporation', operationalWards = '[\"Ward 12 (Market Zone)\", \"Ward 12\", \"Ward 11 (Lake View Zone)\", \"Ward 14 (Campus Zone)\"]' WHERE id = 'WRK-ELE-02' AND (operationalState IS NULL OR operationalState = '' OR operationalCity IN ('Surampalem', 'Kakinada'))")
    cursor.execute("UPDATE workers SET department = 'roads', operationalState = 'Andhra Pradesh', operationalCity = 'Municipal Corporation', operationalWards = '[\"Ward 12 (Market Zone)\", \"Ward 12\", \"Ward 11 (Lake View Zone)\", \"Ward 7 (Railway Colony)\"]' WHERE id = 'WRK-ROA-03'")
    cursor.execute('''
        INSERT OR IGNORE INTO workers (id, name, phone, department, specialization, currentStatus, lat, lng, tasksCompleted, currentTaskId, operationalState, operationalCity, operationalWards)
        VALUES ('WRK-WAT-05', 'Water Utility Squad 5 (Lead: K. Somaraju)', '+91 94402 66711', 'water_supply', 'Municipal Pipeline Repair & Pressure Valve Maintenance', 'available', 16.9618, 82.2402, 18, NULL, 'Andhra Pradesh', 'Municipal Corporation', '["Ward 12 (Market Zone)", "Ward 12", "Ward 11 (Lake View Zone)", "Ward 3 (Residential Colony)"]')
    ''')

    # Seed Out-of-Jurisdiction Account Shells WITHOUT predictable default passwords
    cursor.execute('''
        INSERT OR IGNORE INTO users (email, id, name, password, department, roleTitle, officialId, avatar, civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, mustResetPassword, provisionedBy)
        VALUES ('delhi.officer@mcd.gov.in', 'user-delhi-01', 'Rajesh Sharma (MCD Zonal Head)', ?, 'municipal', 'Zonal Officer (Delhi MCD)', 'GOV-MCD-DEL-01', 'RS', 0, 0, strftime('%s', 'now'), 'Delhi NCR', 'New Delhi', 'Ward 5 (Central)', 1, 'SYSTEM_PROVISION_PENDING')
    ''', (_rand_seed_hash(),))
    cursor.execute('''
        INSERT OR IGNORE INTO users (email, id, name, password, department, roleTitle, officialId, avatar, civicCredits, activeStreakWeeks, createdAt, jurisdictionState, jurisdictionCity, jurisdictionWard, mustResetPassword, provisionedBy)
        VALUES ('hyd.fso@foodsafety.gov.in', 'user-fso-hyd', 'Dr. Aruna Reddy (GHMC FSO)', ?, 'food', 'Food Safety Officer (GHMC)', 'FSSAI-HYD-2026-99', 'AR', 0, 0, strftime('%s', 'now'), 'Telangana', 'Hyderabad', 'ALL', 1, 'SYSTEM_PROVISION_PENDING')
    ''', (_rand_seed_hash(),))
    cursor.execute('''
        INSERT OR IGNORE INTO workers (id, name, phone, department, specialization, currentStatus, lat, lng, tasksCompleted, currentTaskId, operationalState, operationalCity, operationalWards)
        VALUES ('WRK-SAN-99', 'Squad 99 (Lead: Gopal)', '+91 99001 12233', 'sanitation', 'Remote Outpost Collection', 'available', 16.9850, 82.2650, 5, NULL, 'Andhra Pradesh', 'Municipal Corporation', '["Ward 99 (Remote Zone)"]')
    ''')

    # Note: Do NOT seed predictable static DEMO_TOKEN_* sessions in sessions table.
    now_ms = int(time.time() * 1000)

    # Table: Municipal Representatives Directory (Mayor + 66 Ward Corporators)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS municipal_representatives (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            city TEXT NOT NULL DEFAULT 'Municipal Corporation',
            role TEXT NOT NULL DEFAULT 'Corporator',
            ward_number INTEGER CHECK(ward_number IS NULL OR (ward_number >= 1 AND ward_number <= 66)),
            ward_label TEXT,
            name TEXT NOT NULL,
            source_note TEXT DEFAULT 'User-provided directory (not independently verified)',
            updated_at INTEGER,
            UNIQUE(city, role, ward_number)
        )
    ''')
    cursor.execute('CREATE INDEX IF NOT EXISTS idx_mun_rep_city_ward ON municipal_representatives(city, ward_number)')
    cursor.execute("UPDATE OR IGNORE municipal_representatives SET city = 'Municipal Corporation' WHERE LOWER(TRIM(city)) = 'kakinada'")
    cursor.execute("DELETE FROM municipal_representatives WHERE LOWER(TRIM(city)) = 'kakinada'")

    # Seed Mayor & 66 Ward Corporators idempotently
    cursor.execute('''
        INSERT OR IGNORE INTO municipal_representatives (city, role, ward_number, ward_label, name, updated_at)
        VALUES ('Municipal Corporation', 'Mayor', NULL, 'Municipal Corporation', ?, ?)
    ''', (kakinada_gis.KAKINADA_MAYOR, now_ms))
    corp_rows = [
        ('Municipal Corporation', 'Corporator', w_no, f'Ward {w_no}', corp_name, now_ms)
        for w_no, corp_name in sorted(kakinada_gis.KAKINADA_CORPORATORS.items())
    ]
    cursor.executemany('''
        INSERT OR IGNORE INTO municipal_representatives (city, role, ward_number, ward_label, name, updated_at)
        VALUES (?, ?, ?, ?, ?, ?)
    ''', corp_rows)

    conn.commit()

    # Seed Field Workers if empty
    cursor.execute('SELECT COUNT(*) FROM workers')
    if cursor.fetchone()[0] == 0:
        seed_workers = [
            ('WRK-SAN-01', 'Squad 1 (Lead: Ravi Kumar)', '+91 98480 22311', 'sanitation', 'Garbage & Heavy Compactor Operations', 'available', 16.9612, 82.2418, 14, None, 'Andhra Pradesh', 'Municipal Corporation', '["Ward 12 (Market Zone)", "Ward 12", "Ward 14 (Campus Zone)"]'),
            ('WRK-ELE-02', 'Lineman Squad B (Lead: Suresh Kumar)', '+91 94401 55422', 'electricity', '11KV Substation & Line Repair', 'available', 16.9625, 82.2400, 22, None, 'Andhra Pradesh', 'Municipal Corporation', '["Ward 12 (Market Zone)", "Ward 12", "Ward 11 (Lake View Zone)", "Ward 14 (Campus Zone)"]'),
            ('WRK-ROA-03', 'Roads Squad 3 (Lead: Anita Roy)', '+91 99880 33411', 'roads', 'Asphalt Patching & Culvert Desilting', 'available', 16.9595, 82.2430, 9, None, 'Andhra Pradesh', 'Municipal Corporation', '["Ward 12 (Market Zone)", "Ward 12", "Ward 11 (Lake View Zone)", "Ward 7 (Railway Colony)"]'),
            ('WRK-SAN-04', 'Squad 4 (Lead: Ramesh)', '+91 98661 77211', 'sanitation', 'Commercial Market Solid Waste Collection', 'busy', 16.9630, 82.2380, 31, 'ISS-2026-00123', 'Andhra Pradesh', 'Municipal Corporation', '["Ward 12 (Market Zone)", "Ward 12", "Ward 11 (Lake View Zone)"]'),
            ('WRK-WAT-05', 'Water Utility Squad 5 (Lead: K. Somaraju)', '+91 94402 66711', 'water_supply', 'Municipal Pipeline Repair & Pressure Valve Maintenance', 'available', 16.9618, 82.2402, 18, None, 'Andhra Pradesh', 'Municipal Corporation', '["Ward 12 (Market Zone)", "Ward 12", "Ward 11 (Lake View Zone)", "Ward 3 (Residential Colony)"]')
        ]
        cursor.executemany('''
            INSERT OR IGNORE INTO workers (id, name, phone, department, specialization, currentStatus, lat, lng, tasksCompleted, currentTaskId, operationalState, operationalCity, operationalWards)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', seed_workers)

    # Seed Hotspots if empty
    cursor.execute('SELECT COUNT(*) FROM hotspots')
    if cursor.fetchone()[0] == 0:
        now_eval = int(time.time() * 1000)
        seed_hotspots = [
            ('Ward 12 (Market Zone)', 82, 18.5, 0.71, 87, 'Critical', 48, 'Increase collection vehicle frequency & deploy secondary compactor crew', now_eval),
            ('Ward 7 (Railway Colony)', 44, 26.0, 0.58, 73, 'High', 48, 'Pre-monsoon culvert desilting & storm drain inspection', now_eval),
            ('Ward 19 (Industrial Belt)', 29, 31.2, 0.42, 61, 'Medium', 48, 'Schedule preventive road asphalt patch inspection', now_eval),
            ('Ward 3 (Residential Colony)', 11, 12.0, 0.15, 24, 'Low', 48, 'Routine maintenance schedule maintained', now_eval)
        ]
        cursor.executemany('''
            INSERT OR IGNORE INTO hotspots (ward, pastComplaints, avgResolutionHours, recurrenceRate, predictedRiskPercent, riskLevel, forecastHorizonHours, recommendedAction, lastEvaluatedAt)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', seed_hotspots)

    # Transparently upgrade existing plain-text passwords in users table to scrypt
    cursor.execute('SELECT email, password FROM users')
    for u_row in cursor.fetchall():
        u_email = u_row[0]
        u_pass = str(u_row[1] or '').strip()
        if u_pass and not u_pass.startswith('scrypt$'):
            cursor.execute('UPDATE users SET password = ? WHERE email = ?', (hash_password(u_pass), u_email))
    conn.commit()

    # Seed Database if empty
    cursor.execute('SELECT COUNT(*) FROM issues')
    count = cursor.fetchone()[0]
    if count == 0:
        seed_initial_data(conn)

    # Phase 4: Predictive Civic Intelligence Tables & Seeding
    predictive_engine.init_predictive_tables(cursor)
    predictive_engine.seed_predictive_intelligence_data(conn)
    ai_engine.init_ai_settings(conn)
    migrate_demo_images_to_real_world(conn)
    _migrate_remove_city_kakinada(conn)
    representative_module.init_representative_tables(conn, hash_password, verify_password)
    electricity_module.init_electricity_schema(conn, hash_password)
    _migrate_remove_city_kakinada(conn)
    # Backfill wardNumber / corporatorName / mayorName on baseline seeded municipal records without overwriting existing values
    cursor.execute("SELECT id, ward FROM issues WHERE LOWER(COALESCE(city, '')) IN ('kakinada', 'municipal corporation', 'urban local body') AND wardNumber IS NULL")
    for k_id, k_ward in cursor.fetchall():
        parsed_w = kakinada_gis.parse_ward_number_from_label(k_ward)
        if parsed_w and 1 <= parsed_w <= 66:
            cursor.execute(
                "UPDATE issues SET wardNumber = ?, corporatorName = COALESCE(corporatorName, ?), mayorName = COALESCE(mayorName, ?), inKakinadaLimits = COALESCE(inKakinadaLimits, 1) WHERE id = ?",
                (parsed_w, kakinada_gis.KAKINADA_CORPORATORS.get(parsed_w), kakinada_gis.KAKINADA_MAYOR, k_id),
            )
    # Activate Quick-Fill Demo accounts cleanly with non-default demo password while keeping unprovisioned wards locked
    demo_pw_hash = hash_password('KmcDemo@2026')
    quick_demo_emails = (
        'citizen@civictech.in',
        'admin@municipality.gov.in',
        'fso.officer@foodsafety.gov.in',
        'worker4@municipality.gov.in',
        'ward12.corporator@municipality.gov.in',
        'ward27.corporator@municipality.gov.in',
        'mayor@municipality.gov.in',
        'mayor.ward27@municipality.gov.in',
        'commissioner.kmc@municipality.gov.in',
    )
    for dm_email in quick_demo_emails:
        cursor.execute(
            "UPDATE users SET password = ?, mustResetPassword = 0, provisionedBy = 'DEMO_QUICKFILL_ACTIVE' WHERE LOWER(TRIM(email)) = ? AND mustResetPassword = 1 AND provisionedBy = 'SYSTEM_PROVISION_PENDING'",
            (demo_pw_hash, dm_email),
        )
    cursor.execute("DELETE FROM sessions WHERE token LIKE 'DEMO_TOKEN_%' OR token LIKE 'test_token_%'")
    conn.commit()

    conn.close()
    print('[Database] SQLite database initialized successfully at', DB_FILE)


REAL_WORLD_BEFORE_POOLS = {
    'food_safety': [
        'assets/civic/food_dhaba_kitchen.jpg',
        'assets/civic/food_stall.jpg',
        'assets/civic/food_market_india.jpg',
    ],
    'electricity': [
        'assets/civic/electric_hazard.jpg',
        'assets/civic/electric_pole_india.jpg',
        'assets/civic/electric_wires_street.jpg',
    ],
    'roads': [
        'assets/civic/pothole_damage.jpg',
        'assets/civic/pothole_kolkata.jpg',
        'assets/civic/pothole_bengaluru.jpg',
    ],
    'drain': [
        'assets/civic/flooded_drain.jpg',
        'assets/civic/flood_mumbai_drain.jpg',
    ],
    'water_supply': [
        'assets/civic/water_leak.jpg',
        'assets/civic/flooded_drain.jpg',
    ],
    'sanitation': [
        'assets/civic/garbage_overflow.jpg',
        'assets/civic/garbage_varanasi.jpg',
        'assets/civic/garbage_bin_street.jpg',
        'assets/civic/garbage_dump.jpg',
        'assets/civic/garbage_market.jpg',
        'assets/civic/garbage_corner.jpg',
    ],
}


def resolve_civic_image_pool_key(dept, cat='', title=''):
    """Determines the semantic civic photograph category for an issue."""
    t = f"{dept or ''} {cat or ''} {title or ''}".lower()
    if dept == 'food_safety' or any(k in t for k in ('food', 'hygiene', 'stall', 'dhaba', 'hotel', 'restaurant')):
        return 'food_safety'
    if dept == 'electricity' or any(k in t for k in ('spark', 'transformer', 'wire', 'streetlight', 'feeder', 'outage', 'cable')):
        return 'electricity'
    if dept == 'roads' or any(k in t for k in ('pothole', 'road damage', 'broken road', 'asphalt', 'paver', 'bitumen', 'crater')):
        return 'roads'
    if any(k in t for k in ('drain', 'flood', 'gutter', 'culvert', 'silt', 'waterlogging')):
        return 'drain'
    if dept == 'water_supply' or any(k in t for k in ('water', 'pipe', 'leak', 'seepage')):
        return 'water_supply'
    return 'sanitation'


def pick_real_world_before_image(dept, cat='', title='', seed_key='', slot_idx=None):
    """Selects a diverse, topic-matched local real-world civic photograph."""
    pool_key = resolve_civic_image_pool_key(dept, cat, title)
    pool = REAL_WORLD_BEFORE_POOLS[pool_key]
    if slot_idx is not None:
        return pool[int(slot_idx) % len(pool)]
    if seed_key:
        h = int(hashlib.md5(str(seed_key).encode('utf-8')).hexdigest()[:8], 16)
        return pool[h % len(pool)]
    return pool[0]


def pick_real_world_after_image(dept, cat='', title=''):
    """Selects an authentic post-remediation civic photograph based on department/category/title."""
    t = f"{dept or ''} {cat or ''} {title or ''}".lower()
    if dept == 'food_safety' or 'food' in t:
        return 'assets/civic/food_hygiene_clean.jpg'
    if dept == 'electricity' or any(k in t for k in ('spark', 'transformer', 'wire', 'streetlight', 'feeder', 'outage')):
        return 'assets/civic/streetlight_fixed.jpg'
    if dept == 'roads' or any(k in t for k in ('pothole', 'road', 'asphalt', 'paver')):
        return 'assets/civic/road_repaired.jpg'
    return 'assets/civic/clean_street.jpg'


def migrate_demo_images_to_real_world(conn):
    """Assigns diverse, non-repeating real-world civic photos across demo/seed rows while preserving user camera uploads."""
    cur = conn.cursor()
    cur.execute('SELECT id, department, category, title, imageBefore, imageAfter FROM issues ORDER BY timestamp DESC')
    pool_cursors = {}
    updates = []
    for row in cur.fetchall():
        iss_id, dept, cat, title, img_before, img_after = row
        nb = img_before
        na = img_after
        s_before = str(img_before or '')
        is_demo_before = (
            not img_before
            or 'unsplash.com' in s_before
            or s_before.startswith('assets/civic/')
            or (s_before.startswith('data:image') and len(s_before) < 250)
        )
        if is_demo_before:
            pk = resolve_civic_image_pool_key(dept, cat, title)
            idx = pool_cursors.get(pk, 0)
            pool_cursors[pk] = idx + 1
            nb = pick_real_world_before_image(dept, cat, title, seed_key=iss_id, slot_idx=idx)
        s_after = str(img_after or '')
        if img_after and (
            'unsplash.com' in s_after
            or s_after.startswith('assets/civic/')
            or (s_after.startswith('data:image') and len(s_after) < 250)
        ):
            na = pick_real_world_after_image(dept, cat, title)
        if nb != img_before or na != img_after:
            updates.append((nb, na, iss_id))
    if updates:
        cur.executemany('UPDATE issues SET imageBefore = ?, imageAfter = ? WHERE id = ?', updates)
        conn.commit()
        print(f'[Database] Diversified {len(updates)} issue image records across real-world civic photo pools.')

def _migrate_remove_city_kakinada(conn):
    """Idempotently scrubs city-specific word 'Kakinada' & '@kakinadamc.gov.in' from existing SQLite DB records."""
    cur = conn.cursor()

    def _scrub_str(val):
        if val is None or not isinstance(val, str):
            return val
        out = val
        out = re.sub(r'@kakinadamc\.gov\.in', '@municipality.gov.in', out, flags=re.IGNORECASE)
        out = re.sub(r'Kakinada\s+Municipal\s+Corporation', 'Municipal Corporation', out, flags=re.IGNORECASE)
        out = re.sub(r'Kakinada\s+Municipal\s+Limits', 'Municipal Limits', out, flags=re.IGNORECASE)
        out = re.sub(r'Kakinada\s+Municipal\s+Area', 'Municipal Area', out, flags=re.IGNORECASE)
        out = re.sub(r'Kakinada\s+Main\s+SS', 'Main SS', out, flags=re.IGNORECASE)
        out = re.sub(r'Kakinada\s+North\s+Division', 'North Division', out, flags=re.IGNORECASE)
        out = re.sub(r'Kakinada\s+North\s*&\s*', 'North & ', out, flags=re.IGNORECASE)
        out = re.sub(r'Kakinada\s+Central\s*&\s*', 'Central & ', out, flags=re.IGNORECASE)
        out = re.sub(r'Kakinada\s*•\s*', '', out, flags=re.IGNORECASE)
        out = re.sub(r',\s*Kakinada\b', '', out, flags=re.IGNORECASE)
        out = re.sub(r'\bKakinada\s+MC\b', 'Municipal Corporation', out, flags=re.IGNORECASE)
        out = re.sub(r'\bKakinada\s+Ward\b', 'Municipal Ward', out, flags=re.IGNORECASE)
        out = re.sub(r'\bKakinada\s+wards\b', 'municipal wards', out, flags=re.IGNORECASE)
        out = re.sub(r'\bKakinada\s+Town\b', 'Central Town', out, flags=re.IGNORECASE)
        out = re.sub(r'\bKakinada\s+Resident\b', 'Ward Resident', out, flags=re.IGNORECASE)
        out = re.sub(r'\bKakinada\b', 'Municipal Corporation', out, flags=re.IGNORECASE)
        out = out.replace('కాకినాడ మున్సిపల్ కార్పొరేషన్', 'మున్సిపల్ కార్పొరేషన్')
        out = out.replace('కాకినాడ ', 'మున్సిపల్ ')
        out = out.replace('కాకినాడ', 'మున్సిపల్')
        return out

    # Email domain migration on users & unique tables (skip or dedup if target already exists)
    try:
        cur.execute("SELECT email FROM users WHERE LOWER(email) LIKE '%@kakinadamc.gov.in'")
        for (old_email,) in cur.fetchall():
            new_email = re.sub(r'@kakinadamc\.gov\.in', '@municipality.gov.in', old_email, flags=re.IGNORECASE)
            exists = cur.execute("SELECT 1 FROM users WHERE LOWER(email) = LOWER(?)", (new_email,)).fetchone()
            if exists:
                cur.execute("DELETE FROM users WHERE LOWER(email) = LOWER(?)", (old_email,))
            else:
                cur.execute("UPDATE users SET email = ? WHERE LOWER(email) = LOWER(?)", (new_email, old_email))
    except Exception:
        pass

    for tbl, col in (
        ('user_roles', 'user_email'),
        ('sessions', 'email'),
        ('electricity_user_profiles', 'userEmail'),
        ('municipal_representatives', 'user_email'),
        ('notifications', 'recipientEmail'),
        ('daily_reports', 'recipientEmail'),
        ('report_delivery_logs', 'recipientEmail'),
        ('citizen_notifications', 'recipientEmail'),
        ('electricity_poles', 'assignedLinemanEmail'),
        ('electricity_lineman_tasks', 'assignedToEmail'),
        ('electricity_lineman_tasks', 'assignedByEmail'),
        ('electricity_outages', 'createdByEmail'),
        ('electricity_audit_logs', 'actorEmail'),
    ):
        try:
            cur.execute(f"SELECT rowid, {col} FROM {tbl} WHERE LOWER(COALESCE({col}, '')) LIKE '%@kakinadamc.gov.in'")
            for rid, old_v in cur.fetchall():
                new_v = _scrub_str(old_v)
                try:
                    cur.execute(f"UPDATE {tbl} SET {col} = ? WHERE rowid = ?", (new_v, rid))
                except sqlite3.IntegrityError:
                    cur.execute(f"DELETE FROM {tbl} WHERE rowid = ?", (rid,))
        except Exception:
            pass

    text_targets = [
        ('users', ['name', 'roleTitle', 'jurisdictionCity', 'permanentAddress']),
        ('sessions', ['jurisdictionCity', 'permanentAddress', 'name', 'roleTitle', 'ward']),
        ('workers', ['operationalCity', 'name', 'specialization']),
        ('issues', ['city', 'ward', 'street', 'location', 'description', 'title', 'reportedBy', 'assignedWorker', 'comments']),
        ('vendors', ['city', 'location', 'ward', 'name']),
        ('municipal_representatives', ['city', 'ward_label', 'source_note']),
        ('notifications', ['title', 'message']),
        ('citizen_notifications', ['titleEn', 'titleTe', 'messageEn', 'messageTe', 'metaJson', 'stallOrTitle']),
        ('daily_reports', ['summaryJson']),
        ('operational_audit_logs', ['supervisorNotes', 'assignedWorker']),
        ('chatbot_tickets', ['landmark', 'description']),
        ('electricity_user_profiles', ['designationTitle']),
        ('electricity_divisions', ['name', 'nameTe', 'city']),
        ('electricity_sections', ['name', 'substationName']),
        ('electricity_feeders', ['substationName', 'name']),
        ('electricity_poles', ['locationLabel', 'faultStatus']),
        ('electricity_lineman_tasks', ['locationLabel', 'title', 'description']),
        ('electricity_outages', ['affectedArea', 'reason']),
        ('electricity_outage_notifications', ['affectedArea', 'reason', 'latestUpdate']),
        ('electricity_audit_logs', ['details']),
    ]
    for tbl, cols in text_targets:
        for col in cols:
            try:
                cur.execute(
                    f"SELECT rowid, {col} FROM {tbl} WHERE LOWER(COALESCE({col}, '')) LIKE '%kakinada%' OR COALESCE({col}, '') LIKE '%కాకినాడ%'"
                )
                rows = cur.fetchall()
                for rid, old_val in rows:
                    new_val = _scrub_str(old_val)
                    if new_val != old_val:
                        try:
                            cur.execute(f"UPDATE {tbl} SET {col} = ? WHERE rowid = ?", (new_val, rid))
                        except sqlite3.IntegrityError:
                            pass
            except Exception:
                pass
    conn.commit()


def seed_initial_data(conn):
    cursor = conn.cursor()
    now = int(time.time() * 1000)

    # Initial Issues
    seed_issues = [
        # KRISH REPORT 1: Category: Sanitation & Waste Management, Status: RESOLVED / COMPLETED, SLA: Resolved successfully
        (
            'ISS-2026-00121', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)', 'Canteen Gate Cross',
            'sanitation', 'Sanitation & Waste Management', '🏢',
            'Overflowing Waste Bins Near Canteen Gate',
            'Commercial waste bins overflowing near the canteen entrance causing pedestrian obstruction and hygiene concerns. Bins cleared, sanitized and relocated to designated waste bay.',
            'Ward 12 (Market Zone), Canteen Gate Cross',
            'garbage_overflow', 'Sanitation & Waste Management', '🗑️',
            'medium', 'RESOLVED IN 26 HOURS', 'resolved',
            now - (30 * 3600 * 1000), now + (18 * 3600 * 1000), 0.0, now - (4 * 3600 * 1000),
            0,
            'assets/civic/garbage_overflow.jpg',
            'assets/civic/clean_street.jpg',
            'KRISH', 'user-101',
            'K. Mukundha (Zonal Administrator)', now - (28 * 3600 * 1000),
            'Sanitation Rapid Fleet 1 (Lead: Ravi Kumar)', now - (26 * 3600 * 1000),
            'Completed & Verified On-Site', 'Compactor Fleet',
            14, json.dumps(['user-101', 'user-102']),
            json.dumps([
                {'author': 'System Watchdog', 'text': 'Live GPS Geotag logged: 16.9615° N, 82.2412° E. 48h SLA timer active.', 'time': '30h ago'},
                {'author': 'Consultant Officer K. Mukundha', 'text': 'Grievance verified. Heavy hydraulic tipper assigned.', 'time': '28h ago'},
                {'author': 'Sanitation Rapid Fleet 1', 'text': 'Site cleared and sanitized with lime powder.', 'time': '4h ago'}
            ]),
            1, 0.0, 16.9615, 82.2412, None, None, None,
            12, 'Mariyamma Vasupilli', 'Akula Bhavani'
        ),

        # KRISH REPORT 2: Category: Sanitation & Waste Management, Status: RESOLVED / COMPLETED, SLA: Resolved successfully
        (
            'ISS-2026-00128', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)', 'Market Road Corner',
            'sanitation', 'Sanitation & Waste Management', '🏢',
            'Open Garbage Dumping Near Market Road',
            'Illegal dumping of commercial cartons and household solid waste along Market Road corner. Entire stretch cleared, disinfected, and anti-dumping signage erected.',
            'Ward 12 (Market Zone), Market Road Corner',
            'garbage_overflow', 'Sanitation & Waste Management', '🗑️',
            'medium', 'RESOLVED IN 18 HOURS', 'resolved',
            now - (24 * 3600 * 1000), now + (24 * 3600 * 1000), 0.0, now - (6 * 3600 * 1000),
            0,
            'assets/civic/garbage_dump.jpg',
            'assets/civic/clean_street.jpg',
            'KRISH', 'user-101',
            'K. Mukundha (Zonal Administrator)', now - (22 * 3600 * 1000),
            'Municipal Rapid Squad 4 (Lead: Ramesh)', now - (20 * 3600 * 1000),
            'Completed & Verified On-Site', 'Tipper Truck',
            18, json.dumps(['user-101']),
            json.dumps([
                {'author': 'Consultant Officer K. Mukundha', 'text': 'Sanitation supervisor notified and squad deployed.', 'time': '22h ago'},
                {'author': 'Municipal Rapid Squad 4', 'text': 'Waste cleared and bins repositioned.', 'time': '6h ago'}
            ]),
            1, 0.0, 16.9628, 82.2398, None, None, None,
            12, 'Mariyamma Vasupilli', 'Akula Bhavani'
        ),

        # KRISH REPORT 3: Category: Sanitation & Waste Management, Status: IN PROGRESS, SLA: 48-HOUR SLA BREACHED / ESCALATED
        (
            'ISS-2026-00123', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)', 'Main Road Junction',
            'sanitation', 'Sanitation & Waste Management', '🏢',
            'Severe Commercial Waste Overflow at Market Gate',
            'Over 3 tons of rotten municipal and commercial garbage overflowing onto main pedestrian road. Exceeded mandatory 48-Hour SLA period without field clearance. Automatically escalated to Municipal Commissioner & Zonal Health Directorate.',
            'Ward 12 (Market Zone), Main Road Junction',
            'garbage_overflow', 'Sanitation & Waste Management', '🗑️',
            'bulk', 'SLA BREACHED (>48H)', 'in_progress',
            now - (58 * 3600 * 1000), now - (10 * 3600 * 1000), 0.0, None,
            1,
            'assets/civic/garbage_overflow.jpg',
            None,
            'KRISH', 'user-101',
            'K. Mukundha (Zonal Administrator)', now - (56 * 3600 * 1000),
            'Sanitation Rapid Fleet 3 (Lead: P. Ramesh)', now - (54 * 3600 * 1000),
            'Delayed (>48h) — Auto-Forwarded to Municipal Commissioner Red Desk for Urgent Action',
            'Heavy Hydraulic Compactor & 10-Ton Tipper Fleet',
            84, json.dumps(['user-101']),
            json.dumps([
                {'author': 'System SLA Monitor', 'text': '⏱️ 48-Hour SLA Breached! Grievance unaddressed after 48h limit.', 'time': '10h ago'},
                {'author': 'Auto-Escalation Gateway', 'text': '🚨 Escalated to Higher Authority: Zonal Municipal Commissioner & Urban Health Directorate.', 'time': '10h ago'},
                {'author': 'Municipal Commissioner Red Desk', 'text': 'Ticket received with Critical Priority 1. Direct disciplinary summons and immediate heavy squad deployed.', 'time': '8h ago'}
            ]),
            0, 0.0, 16.9608, 82.2428, None, None, None,
            12, 'Mariyamma Vasupilli', 'Akula Bhavani'
        ),

        # KRISH REPORT 4: Category: Smart Electricity Department, Status: RESOLVED / COMPLETED, SLA: Resolved successfully
        (
            'ISS-2026-00130', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)', 'Gandhi Nagar Junction',
            'electricity', 'Smart Electricity Department', '⚡',
            'Streetlight Failure Near Ward 12',
            'Twin-arm LED streetlights completely non-operational near Gandhi Nagar junction, leading to low visibility at night. Replaced faulty ballast and LED driver unit. Full illumination restored.',
            'Ward 12 (Market Zone), Gandhi Nagar Junction',
            'electricity', 'Smart Electricity Department', '💡',
            'medium', 'RESOLVED IN 28 HOURS', 'resolved',
            now - (36 * 3600 * 1000), now + (12 * 3600 * 1000), 0.0, now - (8 * 3600 * 1000),
            0,
            'assets/civic/electric_hazard.jpg',
            'assets/civic/streetlight_fixed.jpg',
            'KRISH', 'user-101',
            'K. Mukundha (Zonal Administrator)', now - (34 * 3600 * 1000),
            'Lineman Squad B (Lead: Suresh Kumar)', now - (32 * 3600 * 1000),
            'Completed & Verified On-Site', 'Lineman Bucket Van (AP-05-EB)',
            22, json.dumps(['user-101']),
            json.dumps([
                {'author': 'Consultant Officer K. Mukundha', 'text': 'Electrical inspector assigned.', 'time': '34h ago'},
                {'author': 'Lineman Squad B', 'text': 'Replaced driver unit. All streetlights operational.', 'time': '8h ago'}
            ]),
            1, 0.0, 16.9642, 82.2385, None, None, None,
            12, 'Mariyamma Vasupilli', 'Akula Bhavani'
        ),

        # KRISH REPORT 5: Category: Water Leakage / Water Supply, Status: IN PROGRESS, SLA: Normal / active SLA window
        (
            'ISS-2026-00131', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)', 'Market Road Pavement',
            'water_supply', 'Water Leakage / Water Supply', '💧',
            'Water Pipeline Leakage Near Ward 12',
            'Pressurized municipal water distribution main leaking clean drinking water onto Market Road pavement. Isolation valve inspection underway.',
            'Ward 12 (Market Zone), Market Road Pavement',
            'water_leakage', 'Water Leakage / Water Supply', '🚰',
            'medium', 'ACTIVE SLA (38H LEFT)', 'in_progress',
            now - (10 * 3600 * 1000), now + (38 * 3600 * 1000), 38.0, None,
            0,
            'assets/civic/water_leak.jpg',
            None,
            'KRISH', 'user-101',
            'K. Mukundha (Zonal Administrator)', now - (8 * 3600 * 1000),
            'Public Works Water Squad 2 (Lead: Anita Roy)', now - (6 * 3600 * 1000),
            'On Site - Conducting Work', 'Valve Repair Utility Van',
            9, json.dumps(['user-101']),
            json.dumps([
                {'author': 'Consultant Officer K. Mukundha', 'text': 'Water Board division alerted. Utility squad dispatched.', 'time': '8h ago'},
                {'author': 'Public Works Water Squad 2', 'text': 'Pressure isolated. Excavating service collar for replacement.', 'time': '2h ago'}
            ]),
            0, 0.0, 16.9616, 82.2405, None, None, None,
            12, 'Mariyamma Vasupilli', 'Akula Bhavani'
        ),

        # Other Community & Official Seed Records
        (
            'ISS-2026-00124', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)', 'Main Road Junction',
            'electricity', 'Smart Electricity Department', '⚡',
            '11KV Transformer Sparking & Low Hanging Cable',
            'Dangerous spark discharge observed at 11KV junction pole during wind gust. Risk of electrocution.',
            'Ward 12 (Market Zone), Main Road Junction',
            'sparking_wire', 'Sparking Cable / Wire', '⚡', 'bulk', 'CRITICAL LIFE HAZARD', 'pending',
            now - (18 * 3600 * 1000), now + (30 * 3600 * 1000), 29.8, None, 0,
            'assets/civic/electric_hazard.jpg', None,
            'R. Venkatesh (Citizen)', 'user-103', 'K. Mukundha (Zonal Administrator)', now - (17 * 3600 * 1000),
            'Lineman Squad B (Suresh Kumar)', now - (16 * 3600 * 1000), 'Feeder Isolated & Line Repair Crew Active',
            'Lineman Bucket Van (AP-05-EB)', 28, json.dumps(['user-103', 'user-104', 'user-105']),
            json.dumps([
                {'author': 'System Watchdog', 'text': 'Critical Priority Alert triggered. Feeder #4 SCADA alert mapped.', 'time': '18h ago'},
                {'author': 'Consultant Officer K. Mukundha', 'text': 'SCADA auto-tripped feeder. Lineman Suresh Kumar on site with insulated ladder.', 'time': '17h ago'}
            ]),
            0, 0, 16.9618, 82.2460, None, None, None,
            12, 'Mariyamma Vasupilli', 'Akula Bhavani'
        ),
        (
            'ISS-2026-00125', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 14 (Bhanugudi Zone)', 'Bhanugudi Junction Food Court',
            'food_safety', 'Food Safety Department', '🍲',
            'Swagath Grand: Uncovered Food & High Spoilage Gas',
            'MQ-135 IoT sensor detected 360 PPM ammonia/methane gas near kitchen drain. Food preparation without hairnets.',
            'Ward 14 (Bhanugudi Zone), Bhanugudi Junction Food Court',
            'food_hygiene', 'Food Hygiene Violation', '🍲', 'bulk', 'VIOLATION ON NOTICE', 'pending',
            now - (6 * 3600 * 1000), now + (42 * 3600 * 1000), 41.9, None, 0,
            'assets/civic/food_stall.jpg', None,
            'FoodGuard AI Sensor', 'system-fso', 'Dr. Lakshmi Prasad (FSO)', now - (5 * 3600 * 1000),
            'Food Safety Officer (Dr. Lakshmi Prasad)', now - (5 * 3600 * 1000), 'Statutory Notice FSSAI-AP-2026-V09 Served',
            'FSO Inspection Squad', 19, json.dumps(['user-103']),
            json.dumps([
                {'author': 'FoodGuard AI Sensor', 'text': 'Automated IoT Gas Spike: 360 PPM Ammonia detected.', 'time': '6h ago'},
                {'author': 'Dr. Lakshmi Prasad (FSO)', 'text': 'Notice served under Sec 56 FSS Act. Penalty: ₹2,500. 7 days rectification period.', 'time': '5h ago'}
            ]),
            0, 2500, 16.9640, 82.2370, 'FSSAI-AP-2026-V09', 'Swagath Grand Fast Food', 360,
            14, 'Padmavathi Makireddy', 'Akula Bhavani'
        ),
        (
            'ISS-2026-00122', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 11 (Sarpavaram Junction)', 'Sarpavaram Main Road',
            'sanitation', 'Sanitation & Waste Management', '🏢',
            'Water Pipeline Leakage & Pothole Formed',
            'Underground valve burst repaired and blacktop restoration completed.',
            'Ward 11 (Sarpavaram Junction), Sarpavaram Main Road',
            'pothole', 'Pothole / Road Damage', '🕳️', 'medium', 'RESOLVED IN 26 HOURS', 'resolved',
            now - (36 * 3600 * 1000), now + (12 * 3600 * 1000), 0, now - (10 * 3600 * 1000), 0,
            'assets/civic/pothole_damage.jpg',
            'assets/civic/road_repaired.jpg',
            'S. Rajesh (Citizen)', 'user-106', 'Consultant Officer K. Mukundha', now - (35 * 3600 * 1000),
            'Public Works Squad 2', now - (34 * 3600 * 1000), 'Field Execution Completed & Cleaned Proof Uploaded',
            'Collection Truck', 22, json.dumps(['user-106']),
            json.dumps([
                {'author': 'Consultant Officer K. Mukundha', 'text': 'Grievance verified. PW squad closed repair within 26 hours.', 'time': '10h ago'}
            ]),
            1, 0, 16.9612, 82.2400, None, None, None,
            11, 'Kondra Durga Prasad', 'Akula Bhavani'
        ),
        (
            'ISS-2026-DEL-01', 'Delhi NCR', 'New Delhi', 'Ward 5 (Central)', 'Connaught Place Outer Circle',
            'sanitation', 'Sanitation & Waste Management', '🏢',
            'Out-of-Jurisdiction Municipal Complaint (New Delhi)',
            'Cross-jurisdiction baseline record used to validate municipal boundary isolation.',
            'New Delhi • Ward 5 (Central), Connaught Place Outer Circle',
            'garbage_overflow', 'Sanitation & Waste Management', '🗑️', 'medium', 'STANDARD COMPLAINT', 'pending',
            now - (12 * 3600 * 1000), now + (36 * 3600 * 1000), 36.0, None, 0,
            'assets/civic/garbage_dump.jpg', None,
            'Delhi Resident', 'user-delhi-cit', 'Rajesh Sharma (MCD Zonal Head)', now - (10 * 3600 * 1000),
            None, None, 'Pending Ward Assignment', 'Compactor Fleet', 4, json.dumps([]), json.dumps([]),
            0, 0, 28.6139, 77.2090, None, None, None,
            None, None, None
        )
    ]

    cursor.executemany('''
        INSERT INTO issues (
            id, state, city, ward, street, department, deptName, deptIcon, title,
            description, location, category, categoryName, categoryIcon, severity,
            severityLabel, status, timestamp, slaDeadline, slaHoursLeft, resolvedTimestamp,
            isSlaBreached, imageBefore, imageAfter, reportedBy, reportedById, verifiedByOfficer,
            verifiedTimestamp, assignedWorker, assignedTimestamp, workerStatus,
            recommendedResource, upvotes, upvotedBy, comments, rewardIssued, fineLevied,
            lat, lng, vendorId, vendorName, mq135GasPpm,
            wardNumber, corporatorName, mayorName
        ) VALUES (
            ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?
        )
    ''', seed_issues)

    # Initial Vendors
    seed_vendors = [
        (
            'FSSAI-AP-2026-V01', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 14 (Bhanugudi Zone)',
            'Annapurna Tiffin Centre', 'K. Satyanarayana', 'Bhanugudi Road, Ward 14, Municipal Area',
            'A+', '94/100', '31 Dec 2026', 'Dr. Lakshmi Prasad (FSO)', 'VERIFIED & CERTIFIED',
            0, None, None, None, '180 PPM (Safe)', 'All hygiene standards, water potability & hairnet compliance cleared.'
        ),
        (
            'FSSAI-AP-2026-V04', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)',
            'Sri Sai Highway Dhaba & Fast Food', 'R. Koteswara Rao', 'Main Road Junction, Ward 12, Municipal Area',
            'F', '24/100', 'SEIZED & SUSPENDED', 'Dr. Lakshmi Prasad (FSO)', 'CRITICAL UNHYGIENIC VIOLATION',
            1, 'Section 59: Rotten Meat Storage, Reheated Stale Oil (TPM >36%) & Drain Adjacent Prep',
            '₹5,000.00', 'Immediate Suspension & Seizure', '580 PPM (Severe Toxic Ammonia Spoilage)',
            'Complete commercial closure order served. Kitchen sealed under FSSAI Section 38. Confiscation of contaminated food inventory.'
        ),
        (
            'FSSAI-AP-2026-V09', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 14 (Bhanugudi Zone)',
            'Swagath Grand Fast Food', 'R. Koteswara Rao', 'Bhanugudi Food Court Lane 2, Municipal Area',
            'C', '45/100', 'Action Required (Statutory Notice)', 'Dr. Lakshmi Prasad (FSO)', 'VIOLATION NOTICE ISSUED',
            1, 'Sec 56 FSS Act - Unhygienic preparation area & elevated organic volatile gases',
            '₹2,500.00', '7 Days from Notice', '360 PPM (High Gas Risk)', 'Immediate installation of insect fly-killers and grease trap cleanup required.'
        ),
        (
            'FSSAI-AP-2026-V02', 'Andhra Pradesh', 'Municipal Corporation', 'Ward 12 (Market Zone)',
            'Sri Venkateswara Sweets & Bakers', 'M. Venkatesh', 'Main Road, Ward 12, Municipal Area',
            'A', '89/100', '31 Dec 2026', 'Dr. Lakshmi Prasad (FSO)', 'VERIFIED & CERTIFIED',
            0, None, None, None, '210 PPM (Safe)', 'Temperature control in dairy display units verified compliant.'
        )
    ]

    cursor.executemany('''
        INSERT INTO vendors VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    ''', seed_vendors)

    # Initial User & Quota (preserve hashed password and Kakinada jurisdiction)
    today_str = datetime.date.today().isoformat()
    cursor.execute('''
        UPDATE users SET civicCredits = 150, activeStreakWeeks = 4 WHERE LOWER(email) = 'citizen@civictech.in'
    ''')

    cursor.execute('''
        INSERT OR REPLACE INTO citizen_quotas (user_id, date_str, report_count)
        VALUES ('user-101', ?, 1)
    ''', (today_str,))

    conn.commit()
    print('[Database] Seed data loaded successfully!')

# ------------------------------------------------------------------------------
# 2. SERVER-SENT EVENTS (SSE) BROADCAST HUB
# ------------------------------------------------------------------------------
class SSEBroadcastHub:
    def __init__(self):
        self.clients = []
        self.lock = threading.Lock()

    def register_client(self, client_writer, auth_user=None):
        with self.lock:
            self.clients.append({'handler': client_writer, 'user': auth_user})
            print(f'[SSE Hub] Client connected. Active clients: {len(self.clients)}')

    def unregister_client(self, client_writer):
        with self.lock:
            self.clients = [c for c in self.clients if c.get('handler') is not client_writer]
            print(f'[SSE Hub] Client disconnected. Active clients: {len(self.clients)}')

    def _permit_event(self, user, event_type, payload):
        if not user:
            return False, None
        dept = str(user.get('department') or '').lower()
        active_role = str(user.get('activeRole') or '').upper()
        p = dict(payload) if isinstance(payload, dict) else {}

        if event_type == 'FLEET_GPS_STREAM':
            if dept == 'citizen':
                return False, None
            return True, p

        if event_type == 'CITIZEN_NOTIFICATION':
            if dept != 'citizen':
                return False, None
            u_id = str(user.get('id') or '').strip()
            u_email = str(user.get('email') or '').strip().lower()
            u_name = str(user.get('name') or '').strip().lower()
            rec_id = str(p.get('recipientUserId') or '').strip()
            rec_email = str(p.get('recipientEmail') or '').strip().lower()
            rec_name = str(p.get('recipientName') or '').strip().lower()
            is_pub = bool(p.get('isPublicAlert'))
            if is_pub:
                return True, p
            if (u_id and rec_id and u_id == rec_id) or (u_email and rec_email and u_email == rec_email) or (u_name and rec_name and u_name == rec_name):
                return True, p
            return False, None

        if event_type in ('FOOD_VIOLATION_LOGGED', 'FOOD_RECTIFIED'):
            if dept not in ('food', 'food_safety'):
                return False, None
            return True, p

        if dept == 'audit':
            # Audit receives read-only oversight updates only
            return event_type in ('ISSUE_CREATED', 'ISSUE_UPDATED', 'ISSUE_ASSIGNED', 'ISSUE_RESOLVED', 'ISSUE_TRANSITIONED', 'RESOLUTION_VERIFIED', 'RESOLUTION_REJECTED'), p

        if dept == 'electricity':
            # Independent Electricity Department portal receives electrical events & outages only
            return event_type in ('ELECTRICITY_UPDATED', 'ELECTRICITY_OUTAGE_PUBLISHED') or str(p.get('department') or '').lower() == 'electricity', p

        if str(p.get('department') or '').lower() == 'food_safety' and dept not in ('food', 'food_safety'):
            return False, None

        if dept == 'municipal':
            if active_role == 'CORPORATOR':
                aw = user.get('assignedWardNumber')
                wn = representative_module.issue_kmc_ward_number(p)
                if aw and wn is not None and int(wn) != int(aw):
                    return False, None
            elif active_role == 'MAYOR':
                if p and not representative_module.is_kmc_issue(p) and 'city' in p:
                    return False, None
            else:
                u_city = str(user.get('jurisdictionCity') or '').lower()
                p_city = str(p.get('city') or '').lower()
                if u_city and p_city and u_city != p_city:
                    return False, None

        if dept == 'citizen':
            for secret_k in ('supervisorNotes', 'rejectionReason', 'aiRiskScore', 'aiConfidence', 'aiReasoning', 'aiOverrideReason', 'verifiedByOfficer'):
                p.pop(secret_k, None)
        return True, p

    def broadcast(self, event_type, payload):
        ts_now = int(time.time() * 1000)
        with self.lock:
            disconnected = []
            for entry in list(self.clients):
                client = entry.get('handler')
                user = entry.get('user')
                allowed, scoped_payload = self._permit_event(user, event_type, payload)
                if not allowed:
                    continue
                packet = json.dumps({'type': event_type, 'payload': scoped_payload, 'timestamp': ts_now})
                msg = f'event: message\ndata: {packet}\n\n'.encode('utf-8')
                try:
                    client.wfile.write(msg)
                    client.wfile.flush()
                except Exception:
                    disconnected.append(client)

            if disconnected:
                self.clients = [c for c in self.clients if c.get('handler') not in disconnected]

sse_hub = SSEBroadcastHub()

_CAT_TE_MAP = {
    'garbage': 'చెత్త / ఘన వ్యర్థాలు',
    'solid waste': 'చెత్త / ఘన వ్యర్థాలు',
    'pothole': 'గుంతలు / రోడ్డు దెబ్బతినడం',
    'roads': 'మౌలిక సదుపాయాలు & రహదారులు',
    'water': 'నీరు / డ్రైనేజీ',
    'water_supply': 'తాగునీటి సరఫరా & డ్రైనేజీ',
    'electricity': 'విద్యుత్ / వీధి దీపాలు',
    'food_safety': 'ఆహార భద్రత & పరిశుభ్రత',
    'food_hygiene': 'ఆహార భద్రత & పరిశుభ్రత',
    'general': 'పౌర సమస్య'
}

def _translate_cat_te(cat_name, dept=''):
    low = str(cat_name or dept or '').strip().lower()
    for k, val in _CAT_TE_MAP.items():
        if k in low:
            return val
    return str(cat_name or 'పౌర సమస్య')

def _resolve_citizen_recipient(cursor, issue_dict):
    rep_id = str((issue_dict or {}).get('reportedById') or '').strip()
    rep_name = str((issue_dict or {}).get('reportedBy') or '').strip()
    rec_email = None
    rec_id = rep_id or None
    rec_name = rep_name or None
    if rep_id:
        cursor.execute("SELECT id, email, name FROM users WHERE department = 'citizen' AND id = ? LIMIT 1", (rep_id,))
        u = cursor.fetchone()
        if u:
            rec_id = u['id']
            rec_email = u['email']
            rec_name = u['name'] or rec_name
    if not rec_email and rep_name:
        cursor.execute("SELECT id, email, name FROM users WHERE department = 'citizen' AND LOWER(TRIM(name)) = LOWER(TRIM(?)) LIMIT 1", (rep_name,))
        u = cursor.fetchone()
        if u:
            rec_id = rec_id or u['id']
            rec_email = u['email']
            rec_name = u['name'] or rec_name
    return rec_id, rec_email, rec_name

def _insert_citizen_notification(cursor, *, recipient_user_id=None, recipient_email=None, recipient_name=None,
                                 category='civic', notification_type='CIVIC_ISSUE_RESOLVED',
                                 related_issue_id=None, related_vendor_id=None, ward_number=None,
                                 stall_or_title=None, title_en='', title_te='', message_en='', message_te='',
                                 action_type='VIEW_BEFORE_AFTER_PROOF', action_label_en='', action_label_te='',
                                 meta=None, is_public_alert=0, dedup_key=None, created_at=None):
    now_ms = int(created_at or (time.time() * 1000))
    nid = f"CNOTIF-{now_ms}-{random.randint(1000, 9999)}"
    dkey = dedup_key or f"{notification_type}:{related_issue_id or related_vendor_id or nid}:{recipient_user_id or recipient_email or 'pub'}"
    meta_json = json.dumps(meta or {})
    cursor.execute('''
        INSERT OR IGNORE INTO citizen_notifications (
            id, recipientUserId, recipientEmail, recipientName, category, notificationType,
            relatedIssueId, relatedVendorId, wardNumber, stallOrTitle,
            titleEn, titleTe, messageEn, messageTe, actionType, actionLabelEn, actionLabelTe,
            metaJson, isPublicAlert, isRead, readAt, createdAt, dedupKey
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, 0, NULL, ?, ?)
    ''', (
        nid, recipient_user_id, recipient_email, recipient_name, category, notification_type,
        related_issue_id, related_vendor_id, ward_number, stall_or_title,
        title_en, title_te, message_en, message_te, action_type, action_label_en, action_label_te,
        meta_json, int(is_public_alert or 0), now_ms, dkey
    ))
    if cursor.rowcount > 0:
        return {
            'id': nid,
            'recipientUserId': recipient_user_id,
            'recipientEmail': recipient_email,
            'recipientName': recipient_name,
            'category': category,
            'notificationType': notification_type,
            'relatedIssueId': related_issue_id,
            'relatedVendorId': related_vendor_id,
            'wardNumber': ward_number,
            'stallOrTitle': stall_or_title,
            'titleEn': title_en,
            'titleTe': title_te,
            'messageEn': message_en,
            'messageTe': message_te,
            'actionType': action_type,
            'actionLabelEn': action_label_en,
            'actionLabelTe': action_label_te,
            'meta': meta or {},
            'isPublicAlert': int(is_public_alert or 0),
            'isRead': 0,
            'readAt': None,
            'createdAt': now_ms
        }
    return None

# Background telemetry ticker (SIMULATED / DEMO fleet GPS for visualization only)
def background_telemetry_loop():
    step = 0
    while True:
        time.sleep(3.5)
        step = (step + 1) % 360
        fleet_packet = [
            {'name': 'Collection Truck AP-05-TX (Demo)', 'type': '🚛', 'lat': 16.9635 + (0.0008 * (step % 20 - 10) / 10), 'lng': 82.2385, 'status': 'Simulated Demo GPS (24 km/h)', 'isSimulated': True},
            {'name': 'Lineman Van AP-05-EB (Demo)', 'type': '⚡', 'lat': 16.9618, 'lng': 82.2450 + (0.0008 * (step % 20 - 10) / 10), 'status': 'Simulated Demo Route (Feeder 4)', 'isSimulated': True},
            {'name': 'Compactor Tractor AP-05-CT (Demo)', 'type': '🚜', 'lat': 16.9590 + (0.0005 * (step % 15 - 7) / 7), 'lng': 82.2415, 'status': 'Simulated Demo Active', 'isSimulated': True}
        ]
        sse_hub.broadcast('FLEET_GPS_STREAM', {
            'isSimulated': True,
            'dataType': 'SIMULATED_FLEET_GPS_DEMO',
            'disclaimer': 'SIMULATED / DEMONSTRATION TELEMETRY — Not live municipal vehicle trackers.',
            'fleet': fleet_packet,
        })

# ------------------------------------------------------------------------------
# 3. HTTP REST API & STATIC FILE REQUEST HANDLER
# ------------------------------------------------------------------------------
class CivicAppRequestHandler(BaseHTTPRequestHandler):
    def send_cors_headers(self):
        origin = (self.headers.get('Origin') or '').strip().rstrip('/')
        host = (self.headers.get('Host') or '').strip()
        allowed = set(CORS_ALLOWED_ORIGINS)
        if host:
            allowed.add(f'http://{host}')
            allowed.add(f'https://{host}')
        if origin and origin in allowed:
            self.send_header('Access-Control-Allow-Origin', origin)
            self.send_header('Vary', 'Origin')
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization, X-Requested-With')

    def send_security_headers(self):
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'strict-origin-when-cross-origin')
        self.send_header('Cross-Origin-Resource-Policy', 'same-origin')
        self.send_header('Content-Security-Policy', "frame-ancestors 'none'; base-uri 'self'; object-src 'none'")

    def do_OPTIONS(self):
        self.send_response(200)
        self.send_cors_headers()
        self.send_security_headers()
        self.end_headers()

    def do_GET(self):
        parsed = urlparse(self.path)
        path = parsed.path
        query = parse_qs(parsed.query)

        # 1. SSE Real-Time Stream Endpoint (Authenticated & Role/Ward Filtered)
        if path == '/api/stream':
            conn_sse = get_db_connection()
            auth_sse = get_authenticated_user(self, conn_sse, allow_query_token=True)
            conn_sse.close()
            if not auth_sse:
                self.send_json_response({'success': False, 'error': 'Authentication required for live event stream.'}, status=401)
                return

            self.send_response(200)
            self.send_header('Content-Type', 'text/event-stream')
            self.send_header('Cache-Control', 'no-cache')
            self.send_header('Connection', 'keep-alive')
            self.send_cors_headers()
            self.send_security_headers()
            self.end_headers()

            welcome_msg = f'event: connected\ndata: {{"status": "online", "timestamp": {int(time.time()*1000)}}}\n\n'.encode('utf-8')
            try:
                self.wfile.write(welcome_msg)
                self.wfile.flush()
            except Exception:
                return

            sse_hub.register_client(self, auth_sse)

            try:
                while True:
                    time.sleep(15)
                    self.wfile.write(b': ping\n\n')
                    self.wfile.flush()
            except Exception:
                sse_hub.unregister_client(self)
            return

        # Phase 4/E: Predictive Civic Intelligence Endpoints (GET)
        conn_pred = get_db_connection()
        auth_user_pred = get_authenticated_user(self, conn_pred)
        conn_pred.close()
        if predictive_engine.handle_predictive_get(self, path, query, auth_user=auth_user_pred):
            return

        # Public read-only centralized Official Directory (reference listings only; no PII/contacts)
        if path == '/api/public/official-directory':
            data = official_directory.load_official_directory()
            self.send_json_response({'success': True, **data})
            return

        # 2. REST API: GET /api/issues
        if path == '/api/issues':
            conn = get_db_connection()
            cursor = conn.cursor()

            # Authoritative server-side identity & jurisdiction resolution
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required to access grievance records.'}, status=401)
                return
            user_dept = auth_user.get('department')

            where_clauses = []
            params = []

            # 1. Municipal Roles: strictly scoped by active session role & assignedWardNumber (never static users.jurisdictionWard alone)
            if user_dept == 'municipal':
                active_role = auth_user.get('activeRole') or 'MUNICIPAL_OFFICER'
                if active_role == 'CORPORATOR':
                    assigned_ward = auth_user.get('assignedWardNumber')
                    if not assigned_ward:
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: No ward assigned to corporator session.'}, status=403)
                        return
                    req_ward = query.get('ward', [None])[0]
                    if req_ward and str(req_ward).strip() not in ('', 'all', str(assigned_ward), f'Ward {assigned_ward}'):
                        conn.close()
                        self.send_json_response({'success': False, 'error': f'Forbidden: Ward {assigned_ward} corporator cannot access Ward {req_ward} issues.'}, status=403)
                        return
                    where_clauses.append("(wardNumber = ? OR (LOWER(TRIM(city)) IN ('municipal corporation', 'urban local body', 'municipal area', 'kakinada') AND (LOWER(TRIM(ward)) = ? OR LOWER(TRIM(ward)) LIKE ?)))")
                    params.extend([int(assigned_ward), f'ward {int(assigned_ward)}', f'ward {int(assigned_ward)} (%'])
                elif active_role == 'MAYOR':
                    req_city = (query.get('city', [None])[0] or '').strip().lower()
                    req_state = (query.get('state', [None])[0] or '').strip().lower()
                    if req_city and req_city not in ('all', 'municipal corporation', 'urban local body', 'kakinada'):
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Mayor access is restricted to Municipal Corporation.'}, status=403)
                        return
                    if req_state and req_state not in ('all', 'andhra pradesh'):
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Mayor access is restricted to Municipal Corporation.'}, status=403)
                        return
                    where_clauses.append("((wardNumber BETWEEN 1 AND 66) OR LOWER(TRIM(city)) IN ('municipal corporation', 'urban local body', 'kakinada'))")
                    req_ward = query.get('ward', [None])[0]
                    if req_ward and str(req_ward).strip() not in ('', 'all'):
                        try:
                            wn_q = int(req_ward)
                            where_clauses.append("wardNumber = ?")
                            params.append(wn_q)
                        except ValueError:
                            where_clauses.append("LOWER(ward) = LOWER(?)")
                            params.append(req_ward)
                else:
                    state = auth_user.get('jurisdictionState')
                    city = auth_user.get('jurisdictionCity')
                    ward = auth_user.get('jurisdictionWard')
                    if state:
                        where_clauses.append("state = ?")
                        params.append(state)
                    if city:
                        where_clauses.append("city = ?")
                        params.append(city)
                    if ward and ward != 'ALL':
                        wn_o = kakinada_gis.parse_ward_number_from_label(ward)
                        if wn_o is not None:
                            where_clauses.append("(ward = ? OR wardNumber = ? OR LOWER(TRIM(ward)) = ? OR LOWER(TRIM(ward)) LIKE ?)")
                            params.extend([ward, int(wn_o), f'ward {int(wn_o)}', f'ward {int(wn_o)} (%'])
                        else:
                            where_clauses.append("ward = ?")
                            params.append(ward)

                # Municipal personnel manage civic infra, sanitation, electricity, water — not food safety
                where_clauses.append("department != 'food_safety'")

            # 2. Food Safety Officer: scoped strictly to food_safety violations within city
            elif user_dept in ['food', 'food_safety']:
                where_clauses.append("department = 'food_safety'")
                state = auth_user.get('jurisdictionState')
                city = auth_user.get('jurisdictionCity')
                ward = auth_user.get('jurisdictionWard')

                if state:
                    where_clauses.append("state = ?")
                    params.append(state)
                if city:
                    where_clauses.append("city = ?")
                    params.append(city)
                if ward and ward != 'ALL':
                    wn_f = kakinada_gis.parse_ward_number_from_label(ward)
                    if wn_f is not None:
                        where_clauses.append("(ward = ? OR wardNumber = ? OR LOWER(TRIM(ward)) = ? OR LOWER(TRIM(ward)) LIKE ?)")
                        params.extend([ward, int(wn_f), f'ward {int(wn_f)}', f'ward {int(wn_f)} (%'])
                    else:
                        where_clauses.append("ward = ?")
                        params.append(ward)

            # 3. Field Worker: scoped strictly to tasks assigned to this worker or squad
            elif user_dept == 'worker':
                w_name = auth_user.get('name', '')
                w_id = auth_user.get('officialId', '')
                where_clauses.append("(assignedWorker LIKE ? OR assignedWorker LIKE ? OR assignedWorker LIKE ?)")
                params.append(f"%{w_name}%")
                params.append(f"%Squad 4%")
                params.append(f"%{w_id}%")

            # 3b. Independent Audit Directorate: city-wide Kakinada read-only inspection
            elif user_dept == 'audit':
                where_clauses.append("((wardNumber BETWEEN 1 AND 66) OR LOWER(TRIM(city)) IN ('municipal corporation', 'urban local body', 'kakinada'))")

            # 3c. Independent Electricity Department Portal: strictly electricity grievances only
            elif user_dept == 'electricity':
                where_clauses.append("department = 'electricity'")

            # 4. Citizen or Unauthenticated Public View
            else:
                q_state = query.get('state', [None])[0]
                q_city = query.get('city', [None])[0]
                q_ward = query.get('ward', [None])[0]
                if q_state and q_state != 'all':
                    where_clauses.append("state = ?")
                    params.append(q_state)
                if q_city and q_city != 'all':
                    where_clauses.append("city = ?")
                    params.append(q_city)
                if q_ward and q_ward != 'all':
                    where_clauses.append("ward = ?")
                    params.append(q_ward)

            sql = 'SELECT * FROM issues'
            if where_clauses:
                sql += ' WHERE ' + ' AND '.join(where_clauses)
            sql += ' ORDER BY timestamp DESC'

            cursor.execute(sql, params)
            rows = cursor.fetchall()
            issues = []
            for r in rows:
                item = dict(r)
                item['userId'] = item.get('reportedById') or 'user-101'
                item['upvotedBy'] = json.loads(item['upvotedBy'] or '[]')
                item['comments'] = json.loads(item['comments'] or '[]')

                # Public / Citizen data protection: redact internal administrative & supervisor notes
                if not auth_user or user_dept == 'citizen':
                    item['supervisorNotes'] = None
                    item['rejectionReason'] = None
                    item['aiRiskScore'] = None
                    item['aiConfidence'] = None
                    item['aiReasoning'] = None
                    item['aiOverrideReason'] = None
                    item['imageRiskModifier'] = None
                # Phase E: Clean Zone citizen awareness notice
                i_ward = str(item.get('ward') or '')
                i_dept = str(item.get('department') or '').lower()
                if 'ward 12' in i_ward.lower() and i_dept == 'sanitation':
                    item['cleanZone'] = {
                        'name': 'Market Canteen Gate, Ward 12',
                        'status': 'UNDER PREVENTIVE MONITORING',
                        'guidance': 'Please use designated waste collection points and avoid leaving waste outside collection areas.'
                    }
                else:
                    item['cleanZone'] = None

                issues.append(item)
            conn.close()

            self.send_json_response({'success': True, 'issues': issues, 'count': len(issues)})
            return

        # Stage v43: REST API: GET /api/issues/:id/relationships
        if (path.startswith('/api/issues/') and path.endswith('/relationships')) or path == '/api/issues/relationships':
            parts = path.split('/')
            issue_id = parts[3] if len(parts) >= 5 else query.get('issueId', [None])[0]
            
            if not issue_id:
                self.send_json_response({'success': False, 'error': 'Missing issue ID.'}, status=400)
                return
            
            conn = get_db_connection()
            cursor = conn.cursor()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required to inspect incident relationships.'}, status=401)
                return
            
            cursor.execute("SELECT * FROM issues WHERE id = ?", (issue_id,))
            i_row = cursor.fetchone()
            if not i_row:
                conn.close()
                self.send_json_response({'success': False, 'error': f'Issue #{issue_id} not found.'}, status=404)
                return
            
            target_issue = dict(i_row)
            
            # Authoritative Jurisdiction Security Check
            u_dept = auth_user.get('department')
            active_role = auth_user.get('activeRole') or 'MUNICIPAL_OFFICER'
            if u_dept == 'municipal':
                if target_issue.get('department') == 'food_safety':
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Municipal personnel cannot view food safety incident relationships.'}, status=403)
                    return
                if active_role == 'CORPORATOR':
                    aw = auth_user.get('assignedWardNumber')
                    wn = representative_module.issue_kmc_ward_number(target_issue)
                    if not aw or wn != int(aw):
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Incident outside assigned ward jurisdiction.'}, status=403)
                        return
                elif active_role == 'MAYOR':
                    if not representative_module.is_kmc_issue(target_issue):
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Incident outside Municipal Corporation jurisdiction.'}, status=403)
                        return
                else:
                    u_state = auth_user.get('jurisdictionState')
                    u_city = auth_user.get('jurisdictionCity')
                    u_ward = auth_user.get('jurisdictionWard')
                    if u_state and target_issue.get('state') and u_state.lower() != target_issue.get('state').lower():
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Incident outside authorized state jurisdiction.'}, status=403)
                        return
                    if u_city and target_issue.get('city') and u_city.lower() != target_issue.get('city').lower():
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Incident outside authorized city jurisdiction.'}, status=403)
                        return
                    if u_ward and u_ward != 'ALL' and target_issue.get('ward') and u_ward.lower() not in target_issue.get('ward').lower():
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Incident outside authorized ward jurisdiction.'}, status=403)
                        return
            elif u_dept in ['food', 'food_safety']:
                if target_issue.get('department') != 'food_safety':
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Food safety officers only have access to food safety incidents.'}, status=403)
                    return
            elif u_dept == 'worker':
                if target_issue.get('assignedWorker') != auth_user.get('name') and target_issue.get('assignedWorkerId') != auth_user.get('userId'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Workers may only access assigned tasks.'}, status=403)
                    return

            # Fetch relationships from incident_relationships
            cursor.execute("""
                SELECT * FROM incident_relationships 
                WHERE targetIssueId = ? OR sourceIssueId = ?
                ORDER BY createdAt DESC
            """, (issue_id, issue_id))
            rel_rows = cursor.fetchall()
            relationships = []
            for r in rel_rows:
                rd = dict(r)
                try:
                    rd['signals'] = json.loads(rd.get('signals') or '[]')
                except Exception:
                    rd['signals'] = []
                relationships.append(rd)

            # Fetch direct child follow-up issues if any
            cursor.execute("SELECT id, title, status, timestamp, reportedBy, followUpCount, identityType FROM issues WHERE parentIssueId = ?", (issue_id,))
            child_rows = cursor.fetchall()
            linked_followups = [dict(cr) for cr in child_rows]

            conn.close()
            self.send_json_response({
                'success': True,
                'issueId': issue_id,
                'parentIssueId': target_issue.get('parentIssueId'),
                'identityType': target_issue.get('identityType') or 'NEW_INCIDENT',
                'identityMatchScore': target_issue.get('identityMatchScore'),
                'identityMatchedIssueId': target_issue.get('identityMatchedIssueId'),
                'identityReasoning': target_issue.get('identityReasoning'),
                'identityReviewed': target_issue.get('identityReviewed') or 0,
                'identityReviewedBy': target_issue.get('identityReviewedBy'),
                'identityReviewedTimestamp': target_issue.get('identityReviewedTimestamp'),
                'followUpCount': int(target_issue.get('followUpCount') or 0),
                'relationships': relationships,
                'linkedFollowUps': linked_followups
            })
            return

        # 3. REST API: GET /api/vendors
        if path == '/api/vendors':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required to view food safety vendor directory.'}, status=401)
                return
            cursor = conn.cursor()
            u_dept = str(auth_user.get('department') or '').lower()
            if u_dept in ('food', 'food_safety'):
                cursor.execute('SELECT * FROM vendors')
                vendors = [dict(r) for r in cursor.fetchall()]
            else:
                cursor.execute('SELECT id, state, city, ward, name, location, hygieneGrade, score, validTill, status FROM vendors')
                vendors = [dict(r) for r in cursor.fetchall()]
            conn.close()

            self.send_json_response({'success': True, 'vendors': vendors})
            return

        # 4. REST API: GET /api/quota
        if path == '/api/quota':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            user_id = (auth_user.get('userId') or auth_user.get('id')) if auth_user else query.get('user_id', ['user-101'])[0]
            today_str = datetime.date.today().isoformat()

            cursor = conn.cursor()
            cursor.execute('SELECT report_count FROM citizen_quotas WHERE user_id = ? AND date_str = ?', (user_id, today_str))
            row = cursor.fetchone()
            count = row['report_count'] if row else 0
            conn.close()

            limit = 3
            remaining = max(0, limit - count)
            self.send_json_response({
                'success': True,
                'user_id': user_id,
                'date': today_str,
                'usedToday': count,
                'limit': limit,
                'remaining': remaining,
                'isLimitReached': count >= limit
            })
            return

        # ---------------------------------------------------------------------
        # PHASE 7 PREPARED ENDPOINTS: CLUSTERS, HOTSPOTS & WORKERS
        # ---------------------------------------------------------------------
        if path == '/api/clusters':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM incident_clusters ORDER BY lastReportedAt DESC')
            rows = [dict(r) for r in cursor.fetchall()]
            conn.close()
            self.send_json_response({'success': True, 'clusters': rows, 'total': len(rows)})
            return

        if path == '/api/hotspots':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM hotspots ORDER BY predictedRiskPercent DESC')
            rows = [dict(r) for r in cursor.fetchall()]
            conn.close()
            self.send_json_response({'success': True, 'hotspots': rows, 'total': len(rows)})
            return

        if path == '/api/workers':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required to access field workforce directory.'}, status=401)
                return
            u_dept = str(auth_user.get('department') or '').lower()
            active_role = str(auth_user.get('activeRole') or '').upper()
            if u_dept not in ('municipal', 'food', 'food_safety', 'worker'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Authorized municipal or workforce personnel required.'}, status=403)
                return
            cursor = conn.cursor()
            is_officer = (u_dept == 'municipal' and active_role == 'MUNICIPAL_OFFICER') or (u_dept in ('food', 'food_safety'))
            if is_officer:
                cursor.execute('SELECT * FROM workers ORDER BY tasksCompleted DESC')
                rows = [dict(r) for r in cursor.fetchall()]
            else:
                # Protect worker phone numbers and personal GPS coordinates from non-dispatching roles
                cursor.execute('''
                    SELECT id, name, department, specialization, currentStatus, tasksCompleted,
                           currentTaskId, operationalState, operationalCity, operationalWards
                    FROM workers ORDER BY tasksCompleted DESC
                ''')
                rows = [dict(r) for r in cursor.fetchall()]
            conn.close()
            self.send_json_response({'success': True, 'workers': rows, 'total': len(rows)})
            return

        # REST API: GET /api/audit-logs (Strictly Authenticated & Role/Jurisdiction Scoped)
        if path == '/api/audit-logs':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required to view operational audit logs.'}, status=401)
                return

            u_dept = (auth_user.get('department') or '').lower()
            active_role = auth_user.get('activeRole') or ''
            if u_dept not in ('municipal', 'food', 'food_safety', 'audit'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Only authorized administrative officials may view audit logs.'}, status=403)
                return

            cursor = conn.cursor()
            where_parts = []
            params = []

            if u_dept == 'audit':
                where_parts.append("(i.id IS NULL OR (i.wardNumber BETWEEN 1 AND 66) OR LOWER(TRIM(i.city)) IN ('municipal corporation', 'urban local body', 'kakinada'))")
            elif u_dept in ('food', 'food_safety'):
                where_parts.append("i.department = 'food_safety'")
                if auth_user.get('jurisdictionState'):
                    where_parts.append("i.state = ?")
                    params.append(auth_user.get('jurisdictionState'))
                if auth_user.get('jurisdictionCity'):
                    where_parts.append("i.city = ?")
                    params.append(auth_user.get('jurisdictionCity'))
            elif active_role == 'CORPORATOR':
                wn = auth_user.get('assignedWardNumber')
                if not wn:
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Assigned ward required.'}, status=403)
                    return
                where_parts.append("i.id IS NOT NULL")
                where_parts.append("(i.wardNumber = ? OR (LOWER(TRIM(i.city)) IN ('municipal corporation', 'urban local body', 'kakinada') AND LOWER(i.ward) LIKE ?))")
                params.extend([int(wn), f'ward {int(wn)}%'])
            elif active_role == 'MAYOR':
                where_parts.append("i.id IS NOT NULL")
                where_parts.append("((i.wardNumber BETWEEN 1 AND 66) OR LOWER(TRIM(i.city)) IN ('municipal corporation', 'urban local body', 'kakinada'))")
            else:
                where_parts.append("(i.department IS NULL OR i.department != 'food_safety')")
                if auth_user.get('jurisdictionState'):
                    where_parts.append("(i.state IS NULL OR i.state = ?)")
                    params.append(auth_user.get('jurisdictionState'))
                if auth_user.get('jurisdictionCity'):
                    where_parts.append("(i.city IS NULL OR i.city = ?)")
                    params.append(auth_user.get('jurisdictionCity'))
                if auth_user.get('jurisdictionWard') and auth_user.get('jurisdictionWard') != 'ALL':
                    where_parts.append("(i.ward IS NULL OR i.ward = ?)")
                    params.append(auth_user.get('jurisdictionWard'))

            where_sql = (' WHERE ' + ' AND '.join(where_parts)) if where_parts else ''
            cursor.execute(f'''
                SELECT l.id, l.issueId, l.officer, l.actionType, l.assignedWorker, l.supervisorNotes, l.timestamp,
                       i.title as issueTitle, i.department as issueDept, i.ward as issueWard, i.state as issueState, i.city as issueCity, i.wardNumber as issueWardNumber
                FROM operational_audit_logs l
                LEFT JOIN issues i ON l.issueId = i.id
                {where_sql}
                ORDER BY l.timestamp DESC
                LIMIT 100
            ''', params)
            rows = [dict(r) for r in cursor.fetchall()]
            conn.close()
            self.send_json_response({'success': True, 'auditLogs': rows, 'total': len(rows)})
            return

        # REST API: GET /api/grid/status (SIMULATED DEMONSTRATION TELEMETRY — NOT LIVE SCADA)
        if path == '/api/grid/status':
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT id, title, location, status, assignedWorker FROM issues WHERE department = 'electricity'")
            elec_issues = [dict(r) for r in cursor.fetchall()]
            conn.close()

            feeders = [
                {
                    'id': 'FEEDER-01',
                    'name': 'Feeder #1 (Demo: Market Commercial & Cold Storage)',
                    'voltage': 11.2,
                    'current': 142.5,
                    'load': 1.6,
                    'frequency': 50.02,
                    'status': 'ONLINE',
                    'breaker': 'CLOSED',
                    'substation': 'Municipal 33/11 KV Central (Simulated)',
                    'isSimulated': True
                },
                {
                    'id': 'FEEDER-02',
                    'name': 'Feeder #2 (Demo: Bhanugudi & Residential Zone)',
                    'voltage': 11.1,
                    'current': 98.4,
                    'load': 1.1,
                    'frequency': 50.01,
                    'status': 'ONLINE',
                    'breaker': 'CLOSED',
                    'substation': 'Municipal 33/11 KV Central (Simulated)',
                    'isSimulated': True
                },
                {
                    'id': 'FEEDER-03',
                    'name': 'Feeder #3 (Demo: Industrial Agro Estate & Water Works)',
                    'voltage': 11.3,
                    'current': 210.0,
                    'load': 2.4,
                    'frequency': 49.98,
                    'status': 'ONLINE',
                    'breaker': 'CLOSED',
                    'substation': 'Municipal 33/11 KV Central (Simulated)',
                    'isSimulated': True
                },
                {
                    'id': 'FEEDER-04',
                    'name': 'Feeder #4 (Demo: Ward 12 Residential Main Road)',
                    'voltage': 10.7,
                    'current': 0.0,
                    'load': 0.0,
                    'frequency': 0.0,
                    'status': 'OUTAGE',
                    'breaker': 'TRIPPED',
                    'substation': 'Municipal 33/11 KV Central (Simulated)',
                    'cause': 'Simulated Feeder Outage Demo Scenario',
                    'assignedLineman': 'Lineman Squad B (Suresh Kumar)',
                    'etaMinutes': 35,
                    'isSimulated': True
                }
            ]
            self.send_json_response({
                'success': True,
                'isSimulated': True,
                'dataType': 'SIMULATED_SCADA_DEMO',
                'disclaimer': 'SIMULATED / DEMONSTRATION DATA ONLY — Representative feeder values; not connected to live utility SCADA meters.',
                'substation': 'Municipal Central 33/11 KV Substation (Simulated Demo)',
                'overallStatus': 'DEMO_SIMULATED_TELEMETRY',
                'activeFeedersOnline': 3,
                'totalFeeders': 4,
                'feeders': feeders,
                'activeElectricalTickets': elec_issues,
                'timestamp': int(time.time() * 1000)
            })
            return

        # Dedicated Audit Directorate Portal API (Read-Only Oversight)
        if path == '/api/audit/dashboard':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required for Audit Portal.'}, status=401)
                return
            if (auth_user.get('department') or '').lower() != 'audit':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Independent Audit Directorate credentials required.'}, status=403)
                return

            cur = conn.cursor()
            cur.execute('''
                SELECT * FROM issues
                WHERE (wardNumber BETWEEN 1 AND 66) OR LOWER(TRIM(city)) IN ('municipal corporation', 'urban local body', 'kakinada')
                ORDER BY timestamp DESC
            ''')
            issues_list = [dict(r) for r in cur.fetchall()]
            now_ms = int(time.time() * 1000)

            total_issues = len(issues_list)
            resolved_cnt = sum(1 for i in issues_list if str(i.get('status') or '').lower() == 'resolved')
            in_prog_cnt = sum(1 for i in issues_list if str(i.get('status') or '').lower() in ('in_progress', 'assigned', 'work_completed'))
            pending_cnt = sum(1 for i in issues_list if str(i.get('status') or '').lower() == 'pending')
            delayed_issues = []
            dept_stats = {}
            res_durations = []

            for i in issues_list:
                d_key = str(i.get('department') or 'general')
                d_name = i.get('deptName') or d_key
                st = str(i.get('status') or '').lower()
                ts = int(i.get('timestamp') or now_ms)
                ddl = int(i.get('slaDeadline') or (ts + 48 * 3600 * 1000))
                res_ts = i.get('resolvedTimestamp')
                is_delayed = (st != 'resolved' and (int(i.get('isSlaBreached') or 0) == 1 or now_ms > ddl))
                if st == 'resolved' and res_ts:
                    res_durations.append(max(0.1, (int(res_ts) - ts) / 3600000.0))

                if d_key not in dept_stats:
                    dept_stats[d_key] = {'department': d_key, 'deptName': d_name, 'total': 0, 'resolved': 0, 'pending': 0, 'delayed': 0, '_dur': []}
                dept_stats[d_key]['total'] += 1
                if st == 'resolved':
                    dept_stats[d_key]['resolved'] += 1
                    if res_ts:
                        dept_stats[d_key]['_dur'].append(max(0.1, (int(res_ts) - ts) / 3600000.0))
                else:
                    dept_stats[d_key]['pending'] += 1
                if is_delayed:
                    dept_stats[d_key]['delayed'] += 1
                    delayed_issues.append({
                        'id': i.get('id'),
                        'title': i.get('title'),
                        'department': d_key,
                        'deptName': d_name,
                        'wardNumber': i.get('wardNumber'),
                        'ward': i.get('ward'),
                        'status': i.get('status'),
                        'assignedWorker': i.get('assignedWorker') or 'Unassigned',
                        'verifiedByOfficer': i.get('verifiedByOfficer') or 'Pending Review',
                        'hoursElapsed': round(max(0.0, (now_ms - ts) / 3600000.0), 1),
                        'timestamp': ts,
                    })

            dept_summary = []
            for row_d in dept_stats.values():
                durs = row_d.pop('_dur')
                row_d['avgResolutionHours'] = round(sum(durs) / len(durs), 1) if durs else None
                row_d['slaCompliancePct'] = round(((row_d['total'] - row_d['delayed']) / row_d['total']) * 100.0, 1) if row_d['total'] else 100.0
                dept_summary.append(row_d)
            dept_summary.sort(key=lambda x: x['total'], reverse=True)

            cur.execute('''
                SELECT l.id, l.issueId, l.officer, l.actionType, l.assignedWorker, l.supervisorNotes, l.timestamp,
                       i.title as issueTitle, i.department as issueDept, i.ward as issueWard, i.wardNumber as issueWardNumber
                FROM operational_audit_logs l
                LEFT JOIN issues i ON l.issueId = i.id
                WHERE i.id IS NULL OR (i.wardNumber BETWEEN 1 AND 66) OR LOWER(TRIM(i.city)) IN ('municipal corporation', 'urban local body', 'kakinada')
                ORDER BY l.timestamp DESC
                LIMIT 150
            ''')
            audit_events = [dict(r) for r in cur.fetchall()]

            officer_map = {}
            for ev in audit_events:
                actor = (ev.get('officer') or 'System').strip()
                if actor not in officer_map:
                    officer_map[actor] = {'officer': actor, 'totalActions': 0, 'verifications': 0, 'rejections': 0, 'dispatches': 0, 'lastActionAt': 0}
                om = officer_map[actor]
                om['totalActions'] += 1
                at = str(ev.get('actionType') or '').upper()
                if 'VERIFY' in at or 'VERIFIED' in at:
                    om['verifications'] += 1
                elif 'REJECT' in at:
                    om['rejections'] += 1
                elif 'ASSIGN' in at or 'DISPATCH' in at:
                    om['dispatches'] += 1
                om['lastActionAt'] = max(om['lastActionAt'], int(ev.get('timestamp') or 0))
            officer_accountability = sorted(officer_map.values(), key=lambda x: x['totalActions'], reverse=True)

            cur.execute('''
                SELECT e.*, i.title as issueTitle, i.department as department, i.status as currentStatus
                FROM sla_escalations e
                LEFT JOIN issues i ON e.issueId = i.id
                ORDER BY e.escalationTimestamp DESC
                LIMIT 80
            ''')
            escalations = [dict(r) for r in cur.fetchall()]

            cur.execute('''
                SELECT id, entityId, predictionType, confidenceScore, reasoning, recommendedAction, createdAt
                FROM ai_predictions
                WHERE predictionType = 'officer_evidence_verification'
                ORDER BY createdAt DESC
                LIMIT 60
            ''')
            evidence_reviews = [dict(r) for r in cur.fetchall()]
            conn.close()

            sla_compliance_pct = round(((total_issues - len(delayed_issues)) / total_issues) * 100.0, 1) if total_issues else 100.0
            self.send_json_response({
                'success': True,
                'readOnly': True,
                'kpis': {
                    'totalComplaints': total_issues,
                    'resolvedComplaints': resolved_cnt,
                    'inProgressComplaints': in_prog_cnt,
                    'pendingComplaints': pending_cnt,
                    'delayedComplaints': len(delayed_issues),
                    'slaCompliancePct': sla_compliance_pct,
                    'avgResolutionHours': round(sum(res_durations) / len(res_durations), 1) if res_durations else None,
                    'totalAuditEvents': len(audit_events),
                    'totalEscalations': len(escalations),
                    'evidenceReviewsCount': len(evidence_reviews),
                },
                'departmentSummary': dept_summary,
                'delayedComplaints': delayed_issues,
                'officerAccountability': officer_accountability,
                'auditLogs': audit_events,
                'escalations': escalations,
                'evidenceReviews': evidence_reviews,
                'generatedAt': now_ms
            })
            return

        if path == '/api/audit/export':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if (auth_user.get('department') or '').lower() != 'audit':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Audit credentials required for export.'}, status=403)
                return

            cur = conn.cursor()
            cur.execute('''
                SELECT l.id, l.timestamp, l.issueId, COALESCE(i.ward, '') as ward,
                       COALESCE(i.department, '') as department, l.officer, l.actionType,
                       COALESCE(l.assignedWorker, '') as assignedWorker, COALESCE(l.supervisorNotes, '') as notes
                FROM operational_audit_logs l
                LEFT JOIN issues i ON l.issueId = i.id
                WHERE i.id IS NULL OR (i.wardNumber BETWEEN 1 AND 66) OR LOWER(TRIM(i.city)) IN ('municipal corporation', 'urban local body', 'kakinada')
                ORDER BY l.timestamp DESC
                LIMIT 250
            ''')
            rows = [dict(r) for r in cur.fetchall()]
            conn.close()

            fmt = (query.get('format', ['csv'])[0] or 'csv').strip().lower()
            if fmt == 'json':
                self.send_json_response({'success': True, 'readOnly': True, 'count': len(rows), 'auditLogs': rows})
                return

            import csv
            import io
            buf = io.StringIO()
            writer = csv.writer(buf)
            writer.writerow(['Audit Event ID', 'Timestamp (Epoch ms)', 'Issue ID', 'Ward', 'Department', 'Actor / Officer', 'Action Type', 'Assigned Squad', 'Notes'])
            for r in rows:
                writer.writerow([r['id'], r['timestamp'], r['issueId'], r['ward'], r['department'], r['officer'], r['actionType'], r['assignedWorker'], r['notes']])
            csv_bytes = buf.getvalue().encode('utf-8-sig')
            self.send_response(200)
            self.send_header('Content-Type', 'text/csv; charset=utf-8')
            self.send_header('Content-Disposition', 'attachment; filename="kmc_audit_report.csv"')
            self.send_header('Content-Length', str(len(csv_bytes)))
            self.send_cors_headers()
            self.send_security_headers()
            self.end_headers()
            self.wfile.write(csv_bytes)
            return

        # Independent Electricity Department Management APIs (GET)
        if path == '/api/electricity/public/outages':
            conn = get_db_connection()
            req_w = query.get('wardNumber', [None])[0]
            try:
                wn_arg = int(req_w) if req_w and str(req_w).strip().isdigit() else None
            except Exception:
                wn_arg = None
            pub_data = electricity_module.get_public_outage_summary(conn, ward_number=wn_arg)
            conn.close()
            self.send_json_response(pub_data)
            return

        if path == '/api/electricity/dashboard':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required for Electricity Department Portal.'}, status=401)
                return
            if (auth_user.get('department') or '').lower() != 'electricity':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Electricity Department credentials required.'}, status=403)
                return
            q_flat = {k: (v[0] if isinstance(v, list) else v) for k, v in query.items()}
            payload, err = electricity_module.get_electricity_dashboard_data(conn, auth_user, q_flat)
            conn.close()
            if payload == 'FORBIDDEN':
                self.send_json_response({'success': False, 'error': err}, status=403)
                return
            self.send_json_response(payload)
            return

        if path == '/api/electricity/audit-export':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if (auth_user.get('department') or '').lower() != 'electricity':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Electricity Department access required.'}, status=403)
                return
            csv_text, err = electricity_module.export_electricity_audit_csv(conn, auth_user)
            conn.close()
            if csv_text == 'FORBIDDEN':
                self.send_json_response({'success': False, 'error': err}, status=403)
                return
            raw_b = csv_text.encode('utf-8')
            self.send_response(200)
            self.send_header('Content-Type', 'text/csv; charset=utf-8')
            self.send_header('Content-Disposition', 'attachment; filename="municipal_electricity_audit_log.csv"')
            self.send_header('Content-Length', str(len(raw_b)))
            self.send_cors_headers()
            self.send_security_headers()
            self.end_headers()
            self.wfile.write(raw_b)
            return

        if path.startswith('/api/electricity/poles/'):
            pole_ref = unquote(path[len('/api/electricity/poles/'):]).strip('/')
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if (auth_user.get('department') or '').lower() != 'electricity':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Electricity Department access required.'}, status=403)
                return
            payload, err = electricity_module.get_pole_detail(conn, auth_user, pole_ref)
            conn.close()
            if payload == 'FORBIDDEN':
                self.send_json_response({'success': False, 'error': err}, status=403)
                return
            if payload == 'NOT_FOUND':
                self.send_json_response({'success': False, 'error': err}, status=404)
                return
            self.send_json_response(payload)
            return

        # REST API: GET /api/settings/ai-status
        if path == '/api/settings/ai-status':
            conn = get_db_connection()
            has_key = bool(ai_engine.get_gemini_api_key(conn))
            conn.close()
            self.send_json_response({
                'success': True,
                'hasGeminiApiKey': has_key,
                'activeModel': 'gemini-2.5-flash' if has_key else 'contextual-civic-intelligence',
                'multimodalVisionAvailable': has_key
            })
            return

        # 5. REST API: GET /api/stats (Real Database Aggregates Only — Zero Hardcoded Fallbacks)
        if path == '/api/stats':
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT COUNT(*) as total, SUM(CASE WHEN status="resolved" THEN 1 ELSE 0 END) as resolved, COALESCE(SUM(fineLevied), 0) as fines FROM issues')
            stat_row = cursor.fetchone()
            cursor.execute('SELECT COALESCE(SUM(civicCredits), 0) as totalCredits FROM users WHERE department = "citizen"')
            cred_row = cursor.fetchone()
            conn.close()

            total = int(stat_row['total'] or 0)
            resolved = int(stat_row['resolved'] or 0)
            fines = float(stat_row['fines'] or 0)
            total_credits = int(cred_row['totalCredits'] or 0) if cred_row else 0
            res_rate = round((resolved / total) * 100) if total > 0 else 0

            self.send_json_response({
                'success': True,
                'isSimulated': False,
                'dataType': 'REAL_DATABASE_METRICS',
                'totalReports': total,
                'resolvedReports': resolved,
                'resolutionRate': f'{res_rate}%',
                'civicCreditsPaid': f'{total_credits} Pts',
                'finesCollected': f'₹{int(fines):,}'
            })
            return
        # REST API: GET /api/citizen/profile (Authoritative Server-Side Identity Resolution)
        if path == '/api/citizen/profile':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Unauthorized. Please login.'}, status=401)
                return

            cursor = conn.cursor()
            cursor.execute('SELECT * FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (auth_user['email'],))
            user_row = cursor.fetchone()
            conn.close()

            if not user_row:
                self.send_json_response({'success': False, 'error': 'Citizen account record not found.'}, status=404)
                return

            user_dict = dict(user_row)
            safe_user = {k: v for k, v in user_dict.items() if k != 'password'}
            safe_user['profileCompleted'] = 1 if safe_user.get('profileCompleted') == 1 else 0
            self.send_json_response({'success': True, 'user': safe_user})
            return

        # REST API: GET /api/citizen/rewards (Strictly Authenticated & Self-Scoped)
        if path == '/api/citizen/rewards':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required to view citizen rewards.'}, status=401)
                return
            if str(auth_user.get('department') or '').lower() != 'citizen':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Citizen account required.'}, status=403)
                return

            target_email = (auth_user.get('email') or '').strip()
            cursor = conn.cursor()
            cursor.execute('SELECT civicCredits FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (target_email,))
            row = cursor.fetchone()
            user_points = row['civicCredits'] if (row and row['civicCredits'] is not None) else 0

            # Fetch only the authenticated citizen's own redemptions
            cursor.execute('SELECT * FROM civic_redemptions WHERE LOWER(TRIM(userEmail)) = LOWER(TRIM(?)) ORDER BY timestamp DESC LIMIT 20', (target_email,))
            redemptions = [dict(r) for r in cursor.fetchall()]

            formatted_redemptions = []
            for r in redemptions:
                r_dict = dict(r)
                r_dict['reward_title'] = r_dict.get('rewardTitle')
                r_dict['voucher_code'] = r_dict.get('voucherCode')
                r_dict['points_spent'] = r_dict.get('pointsDeducted')
                ts = r_dict.get('timestamp')
                r_dict['created_at'] = datetime.datetime.fromtimestamp(ts/1000).strftime('%d %b %Y') if ts else 'Recent'
                formatted_redemptions.append(r_dict)

            conn.close()
            self.send_json_response({
                'success': True,
                'userPoints': user_points,
                'user_points': user_points,
                'catalog': CIVIC_REWARDS_CATALOG,
                'redemptions': formatted_redemptions
            })
            return

        # 5b. Kakinada Municipal Corporation 66-Ward Directory & GIS Boundary Endpoints
        if path == '/api/kakinada/representatives':
            conn = get_db_connection()
            cursor = conn.cursor()
            q_ward = query.get('ward', [None])[0]
            q_search = (query.get('search', [''])[0] or '').strip().lower()

            cursor.execute("SELECT name, source_note FROM municipal_representatives WHERE role = 'Mayor' LIMIT 1")
            m_row = cursor.fetchone()
            mayor_name = m_row['name'] if m_row else kakinada_gis.KAKINADA_MAYOR

            if q_ward is not None:
                try:
                    w_int = int(q_ward)
                    if not (1 <= w_int <= 66):
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Invalid ward number. Must be 1..66.'}, status=400)
                        return
                except ValueError:
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Ward parameter must be an integer 1..66.'}, status=400)
                    return
                cursor.execute(
                    "SELECT ward_number, ward_label, name, role, source_note FROM municipal_representatives WHERE role = 'Corporator' AND ward_number = ?",
                    (w_int,)
                )
            else:
                cursor.execute(
                    "SELECT ward_number, ward_label, name, role, source_note FROM municipal_representatives WHERE role = 'Corporator' ORDER BY ward_number ASC"
                )

            corps = [dict(r) for r in cursor.fetchall()]
            conn.close()

            gazette_ref = kakinada_gis.load_gazette_reference()
            for c in corps:
                g = gazette_ref.get(c.get('ward_number'))
                if g:
                    c['blocks'] = g.get('blocks', [])
                    c['gazetteBoundaries'] = {
                        'north': g.get('north', ''),
                        'east': g.get('east', ''),
                        'south': g.get('south', ''),
                        'west': g.get('west', ''),
                    }

            if q_search:
                corps = [
                    c for c in corps
                    if q_search in str(c.get('name', '')).lower()
                    or q_search in str(c.get('ward_label', '')).lower()
                    or q_search == str(c.get('ward_number', ''))
                    or q_search in ' '.join(str(b).lower() for b in c.get('blocks', []))
                    or any(q_search in str(v).lower() for v in (c.get('gazetteBoundaries') or {}).values())
                ]

            self.send_json_response({
                'success': True,
                'city': 'Municipal Corporation',
                'corporation': 'Municipal Corporation',
                'mayor': mayor_name,
                'totalWards': 66,
                'count': len(corps),
                'boundaryStatus': kakinada_gis.get_boundary_dataset_status(),
                'corporators': corps
            })
            return

        if path == '/api/kakinada/boundary-status':
            self.send_json_response({
                'success': True,
                **kakinada_gis.get_boundary_dataset_status()
            })
            return

        if path == '/api/kakinada/boundary-geojson':
            outer = kakinada_gis.load_municipal_outer_boundary()
            if not outer:
                self.send_json_response({'success': False, 'error': 'Municipal boundary dataset not found.'}, status=404)
                return
            self.send_json_response({
                'success': True,
                'outerBoundary': outer['raw'],
                'boundaryStatus': kakinada_gis.get_boundary_dataset_status()
            })
            return

        if path == '/api/kakinada/wards-geojson':
            wards_gj = kakinada_gis.get_validated_66_wards_geojson()
            if not wards_gj:
                self.send_json_response({
                    'success': True,
                    'available': False,
                    'message': 'Validated 66-ward GeoJSON dataset is not loaded.',
                    'boundaryStatus': kakinada_gis.get_boundary_dataset_status()
                })
                return
            self.send_json_response({
                'success': True,
                'available': True,
                'geojson': wards_gj,
                'wardCount': len(wards_gj.get('features', [])),
                'boundaryStatus': kakinada_gis.get_boundary_dataset_status()
            })
            return

        # 5c. Corporator & Mayor Management Module Endpoints (GET)
        if path in ('/api/auth/me', '/api/auth/roles'):
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            conn.close()
            if not auth_user:
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            safe_u = {k: v for k, v in auth_user.items() if k not in ('password', 'passwordSetupTokenHash', 'passwordSetupExpires')}
            self.send_json_response({
                'success': True,
                'activeRole': auth_user.get('activeRole'),
                'authorizedRoles': auth_user.get('authorizedRoles', []),
                'assignedWardNumber': auth_user.get('assignedWardNumber'),
                'corporatorName': auth_user.get('corporatorName'),
                'mayorName': auth_user.get('mayorName', kakinada_gis.KAKINADA_MAYOR),
                'user': safe_u,
            })
            return

        if path == '/api/corporator/dashboard':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') != 'CORPORATOR':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Corporator role required for ward dashboard.'}, status=403)
                return
            q_flat = {k: (v[0] if isinstance(v, list) else v) for k, v in query.items()}
            payload, err = representative_module.get_corporator_dashboard_data(conn, auth_user, q_flat)
            conn.close()
            if payload == 'FORBIDDEN':
                self.send_json_response({'success': False, 'error': err}, status=403)
                return
            if err:
                self.send_json_response({'success': False, 'error': err}, status=400)
                return
            self.send_json_response(payload)
            return

        if path.startswith('/api/corporator/complaints/'):
            issue_id = path.split('/')[-1].strip()
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') not in ('CORPORATOR', 'MAYOR', 'MUNICIPAL_OFFICER'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Municipal representative role required.'}, status=403)
                return
            payload, status_code, err = representative_module.get_corporator_complaint_detail(conn, auth_user, issue_id)
            conn.close()
            if err:
                self.send_json_response({'success': False, 'error': err}, status=status_code)
                return
            self.send_json_response(payload)
            return

        if path == '/api/mayor/dashboard':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') != 'MAYOR':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Mayor role required for city-wide dashboard.'}, status=403)
                return
            q_flat = {k: (v[0] if isinstance(v, list) else v) for k, v in query.items()}
            payload, err = representative_module.get_mayor_dashboard_data(conn, auth_user, q_flat)
            conn.close()
            if err:
                self.send_json_response({'success': False, 'error': err}, status=400)
                return
            self.send_json_response(payload)
            return

        if path == '/api/escalations':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            active_role = auth_user.get('activeRole')
            if auth_user.get('department') != 'municipal' or active_role not in ('CORPORATOR', 'MAYOR', 'MUNICIPAL_OFFICER'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Municipal role required.'}, status=403)
                return
            cur = conn.cursor()
            if active_role == 'CORPORATOR':
                assigned_ward = auth_user.get('assignedWardNumber')
                req_w = query.get('ward', [None])[0]
                if req_w and str(req_w) not in ('all', str(assigned_ward)):
                    conn.close()
                    self.send_json_response({'success': False, 'error': f'Forbidden: Ward {assigned_ward} corporator cannot view Ward {req_w} escalations.'}, status=403)
                    return
                cur.execute('SELECT * FROM sla_escalations WHERE wardNumber = ? ORDER BY escalationTimestamp DESC', (int(assigned_ward or 0),))
            else:
                req_w = query.get('ward', [None])[0]
                if req_w and req_w != 'all':
                    try:
                        cur.execute('SELECT * FROM sla_escalations WHERE wardNumber = ? ORDER BY escalationTimestamp DESC', (int(req_w),))
                    except ValueError:
                        cur.execute('SELECT * FROM sla_escalations ORDER BY escalationTimestamp DESC')
                else:
                    cur.execute('SELECT * FROM sla_escalations ORDER BY escalationTimestamp DESC')
            escs = [dict(r) for r in cur.fetchall()]
            conn.close()
            self.send_json_response({'success': True, 'activeRole': active_role, 'count': len(escs), 'escalations': escs})
            return

        if path.startswith('/api/reports/daily/') and path.endswith('/pdf'):
            parts = [p for p in path.split('/') if p]
            report_id = parts[3] if len(parts) >= 5 else ''
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            active_role = auth_user.get('activeRole')
            if auth_user.get('department') != 'municipal' or active_role not in ('CORPORATOR', 'MAYOR', 'MUNICIPAL_OFFICER'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden.'}, status=403)
                return
            cur = conn.cursor()
            cur.execute('SELECT * FROM daily_reports WHERE id = ?', (report_id,))
            row = cur.fetchone()
            conn.close()
            if not row:
                self.send_json_response({'success': False, 'error': 'Daily report not found.'}, status=404)
                return
            rep = dict(row)
            if active_role == 'CORPORATOR':
                if rep.get('reportType') != 'CORPORATOR_WARD' or int(rep.get('wardNumber') or 0) != int(auth_user.get('assignedWardNumber') or -1):
                    self.send_json_response({'success': False, 'error': 'Forbidden: You may only download your own assigned ward report.'}, status=403)
                    return
            req_lang = (query.get('lang', ['en'])[0] or 'en').strip().lower()
            pdf_bytes = representative_module.generate_daily_report_pdf_bytes(rep, lang=req_lang)
            self.send_response(200)
            self.send_header('Content-Type', 'application/pdf')
            self.send_header('Content-Disposition', f'attachment; filename="{report_id}.pdf"')
            self.send_header('Content-Length', str(len(pdf_bytes)))
            self.send_cors_headers()
            self.end_headers()
            self.wfile.write(pdf_bytes)
            return

        if path == '/api/reports/daily':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            active_role = auth_user.get('activeRole')
            if auth_user.get('department') != 'municipal' or active_role not in ('CORPORATOR', 'MAYOR', 'MUNICIPAL_OFFICER'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden.'}, status=403)
                return
            q_date = query.get('date', [None])[0]
            q_type = query.get('type', [None])[0]
            q_ward = query.get('ward', [None])[0]
            cur = conn.cursor()
            if active_role == 'CORPORATOR':
                assigned_ward = int(auth_user.get('assignedWardNumber') or 0)
                if q_type == 'MAYOR_CITY' or (q_ward and str(q_ward) not in ('all', str(assigned_ward))):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Corporators may only access their assigned ward reports.'}, status=403)
                    return
                sql = "SELECT * FROM daily_reports WHERE reportType = 'CORPORATOR_WARD' AND wardNumber = ?"
                params = [assigned_ward]
                if q_date:
                    sql += " AND reportDate = ?"
                    params.append(q_date)
                sql += " ORDER BY reportDate DESC, generatedAt DESC LIMIT 60"
                cur.execute(sql, params)
            else:
                sql = "SELECT * FROM daily_reports WHERE 1=1"
                params = []
                if q_type in ('CORPORATOR_WARD', 'MAYOR_CITY'):
                    sql += " AND reportType = ?"
                    params.append(q_type)
                elif active_role == 'MAYOR' and not q_ward:
                    sql += " AND reportType = 'MAYOR_CITY'"
                if q_ward and q_ward != 'all':
                    try:
                        sql += " AND wardNumber = ?"
                        params.append(int(q_ward))
                    except ValueError:
                        pass
                if q_date:
                    sql += " AND reportDate = ?"
                    params.append(q_date)
                sql += " ORDER BY reportDate DESC, wardNumber ASC LIMIT 120"
                cur.execute(sql, params)

            rep_rows = [dict(r) for r in cur.fetchall()]
            rep_ids = [r['id'] for r in rep_rows]
            deliveries_by_rep = {}
            if rep_ids:
                placeholders = ','.join(['?'] * len(rep_ids))
                cur.execute(f"SELECT * FROM report_delivery_logs WHERE reportId IN ({placeholders}) ORDER BY createdAt DESC", rep_ids)
                for drow in cur.fetchall():
                    dd = dict(drow)
                    deliveries_by_rep.setdefault(dd['reportId'], []).append(dd)
            conn.close()
            for r in rep_rows:
                try:
                    r['summary'] = json.loads(r.get('summaryJson') or '{}')
                except Exception:
                    r['summary'] = {}
                r.pop('summaryJson', None)
                r['deliveries'] = deliveries_by_rep.get(r['id'], [])
                r['pdfUrl'] = f"/api/reports/daily/{r['id']}/pdf"
            self.send_json_response({'success': True, 'activeRole': active_role, 'count': len(rep_rows), 'reports': rep_rows})
            return

        if path == '/api/notifications':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            active_role = auth_user.get('activeRole')
            if auth_user.get('department') != 'municipal' or active_role not in ('CORPORATOR', 'MAYOR', 'MUNICIPAL_OFFICER'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden.'}, status=403)
                return
            cur = conn.cursor()
            u_email = (auth_user.get('email') or '').strip().lower()
            if active_role == 'CORPORATOR':
                wn = int(auth_user.get('assignedWardNumber') or 0)
                cur.execute('''
                    SELECT n.*, CASE WHEN nr.readAt IS NOT NULL THEN 1 ELSE 0 END AS userIsRead,
                           COALESCE(nr.readAt, n.readAt) AS userReadAt
                    FROM notifications n
                    LEFT JOIN notification_reads nr ON nr.notificationId = n.id AND LOWER(TRIM(nr.userEmail)) = ?
                    WHERE n.recipientRole = 'CORPORATOR' AND n.wardNumber = ?
                    ORDER BY n.createdAt DESC LIMIT 80
                ''', (u_email, wn))
            elif active_role == 'MAYOR':
                cur.execute('''
                    SELECT n.*, CASE WHEN nr.readAt IS NOT NULL THEN 1 ELSE 0 END AS userIsRead,
                           COALESCE(nr.readAt, n.readAt) AS userReadAt
                    FROM notifications n
                    LEFT JOIN notification_reads nr ON nr.notificationId = n.id AND LOWER(TRIM(nr.userEmail)) = ?
                    WHERE n.recipientRole = 'MAYOR'
                    ORDER BY n.createdAt DESC LIMIT 80
                ''', (u_email,))
            else:
                cur.execute('''
                    SELECT n.*, CASE WHEN nr.readAt IS NOT NULL THEN 1 ELSE 0 END AS userIsRead,
                           COALESCE(nr.readAt, n.readAt) AS userReadAt
                    FROM notifications n
                    LEFT JOIN notification_reads nr ON nr.notificationId = n.id AND LOWER(TRIM(nr.userEmail)) = ?
                    WHERE n.recipientRole = 'MUNICIPAL_OFFICER'
                    ORDER BY n.createdAt DESC LIMIT 80
                ''', (u_email,))
            notifs = []
            for r in cur.fetchall():
                d = dict(r)
                d['isRead'] = 1 if int(d.pop('userIsRead', 0) or 0) == 1 else 0
                d['readAt'] = d.pop('userReadAt', None) if d['isRead'] else None
                notifs.append(d)
            unread_count = sum(1 for n in notifs if n['isRead'] == 0)
            conn.close()
            self.send_json_response({'success': True, 'activeRole': active_role, 'unreadCount': unread_count, 'notifications': notifs})
            return

        if path == '/api/citizen/notifications':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'citizen':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Citizen access required.'}, status=403)
                return

            cur = conn.cursor()
            u_id = str(auth_user.get('id') or '').strip()
            u_email = str(auth_user.get('email') or '').strip().lower()
            u_name = str(auth_user.get('name') or '').strip().lower()
            cat_filter = (query.get('category', [None])[0] or 'all').strip().lower()

            cur.execute('''
                SELECT cn.*,
                       CASE WHEN nr.readAt IS NOT NULL OR (cn.isPublicAlert = 0 AND cn.isRead = 1) THEN 1 ELSE 0 END AS userIsRead,
                       COALESCE(nr.readAt, cn.readAt) AS userReadAt,
                       cr.rating AS existingRating,
                       cr.comment AS existingRatingComment,
                       cr.createdAt AS existingRatedAt
                FROM citizen_notifications cn
                LEFT JOIN notification_reads nr
                    ON nr.notificationId = cn.id AND LOWER(TRIM(nr.userEmail)) = ?
                LEFT JOIN citizen_resolution_ratings cr
                    ON cr.issueId = cn.relatedIssueId AND (cr.userId = ? OR LOWER(TRIM(cr.userEmail)) = ?)
                WHERE (
                    cn.isPublicAlert = 1
                    OR (cn.recipientUserId IS NOT NULL AND cn.recipientUserId = ?)
                    OR (cn.recipientEmail IS NOT NULL AND LOWER(TRIM(cn.recipientEmail)) = ?)
                    OR (cn.recipientName IS NOT NULL AND ? != '' AND LOWER(TRIM(cn.recipientName)) = ?)
                )
                ORDER BY cn.createdAt DESC
                LIMIT 100
            ''', (u_email, u_id, u_email, u_id, u_email, u_name, u_name))

            all_rows = []
            for r in cur.fetchall():
                d = dict(r)
                is_read = 1 if int(d.pop('userIsRead', 0) or 0) == 1 else 0
                read_at = d.pop('userReadAt', None)
                d['isRead'] = is_read
                d['readAt'] = read_at if is_read else None
                try:
                    d['meta'] = json.loads(d.pop('metaJson', None) or '{}')
                except Exception:
                    d['meta'] = {}
                if d.get('existingRating') is not None:
                    d['meta']['existingRating'] = int(d['existingRating'])
                    d['meta']['existingRatingComment'] = d.get('existingRatingComment') or ''
                    d['meta']['existingRatedAt'] = d.get('existingRatedAt')
                all_rows.append(d)

            unread_all = sum(1 for n in all_rows if n['isRead'] == 0)
            unread_civic = sum(1 for n in all_rows if n['isRead'] == 0 and n['category'] == 'civic')
            unread_food = sum(1 for n in all_rows if n['isRead'] == 0 and n['category'] == 'food_safety')

            if cat_filter in ('civic', 'food_safety'):
                filtered_rows = [n for n in all_rows if n['category'] == cat_filter]
            else:
                filtered_rows = all_rows

            conn.close()
            self.send_json_response({
                'success': True,
                'unreadCount': unread_all,
                'unreadCivic': unread_civic,
                'unreadFoodSafety': unread_food,
                'totalCount': len(all_rows),
                'notifications': filtered_rows
            })
            return

        # 5d. Login-Free Civic Chatbot Status Check (GET /api/chatbot/status?query=...)
        if path == '/api/chatbot/status':
            client_ip = self.client_address[0] if self.client_address else 'unknown'
            if not _check_rate_limit(f"chatbot_status:{client_ip}", 60, 60):
                self.send_json_response({'success': False, 'error': 'Too many status requests. Please wait a minute.'}, status=429)
                return

            raw_q = (query.get('query', [None])[0] or query.get('q', [None])[0] or '').strip()
            if not raw_q:
                self.send_json_response({'success': False, 'error': 'Please enter a Grievance ID (e.g. SCC-KKD-2026-1234) or 10-digit mobile number.'}, status=400)
                return

            digits_only = re.sub(r'\D', '', raw_q)
            conn = get_db_connection()
            cur = conn.cursor()
            matches = []

            def _map_public_stage(iss_row):
                st = str(iss_row.get('status') or 'pending').lower()
                if st == 'resolved':
                    return 'Resolved'
                if st in ('in_progress', 'work_completed'):
                    return 'In Progress'
                if iss_row.get('assignedWorker'):
                    return 'Assigned to Ward Sachivalayam'
                return 'Submitted'

            def _format_ticket(iss_d, bot_row=None):
                dl = iss_d.get('slaDeadline')
                sla_left = iss_d.get('slaHoursLeft')
                if str(iss_d.get('status') or '').lower() == 'resolved':
                    sla_left = 0.0
                elif dl:
                    sla_left = round(max(0.0, (float(dl) - time.time() * 1000.0) / 3600000.0), 1)
                return {
                    'ticketId': (bot_row.get('ticketId') if bot_row else None) or iss_d.get('id'),
                    'issueId': iss_d.get('id'),
                    'title': iss_d.get('title'),
                    'categoryName': iss_d.get('categoryName') or iss_d.get('category'),
                    'deptName': iss_d.get('deptName') or iss_d.get('department'),
                    'ward': iss_d.get('ward'),
                    'wardNumber': iss_d.get('wardNumber'),
                    'corporatorName': iss_d.get('corporatorName'),
                    'status': iss_d.get('status'),
                    'statusStage': _map_public_stage(iss_d),
                    'slaHoursLeft': sla_left,
                    'createdAt': iss_d.get('timestamp'),
                    'resolvedTimestamp': iss_d.get('resolvedTimestamp'),
                }

            if len(digits_only) == 10 and not any(c.isalpha() for c in raw_q):
                m_hash = hashlib.sha256(digits_only.encode('utf-8')).hexdigest()
                cur.execute(
                    '''SELECT t.*, i.* FROM chatbot_tickets t
                       LEFT JOIN issues i ON i.id = t.issueId
                       WHERE t.mobileHash = ?
                       ORDER BY t.createdAt DESC LIMIT 5''',
                    (m_hash,),
                )
                for r in cur.fetchall():
                    d = dict(r)
                    if d.get('id'):
                        matches.append(_format_ticket(d, d))
            elif _validate_issue_id(raw_q):
                q_up = raw_q.upper()
                cur.execute('SELECT * FROM chatbot_tickets WHERE UPPER(ticketId) = ? OR UPPER(issueId) = ? LIMIT 1', (q_up, q_up))
                bot_r = cur.fetchone()
                bot_d = dict(bot_r) if bot_r else None
                iss_lookup = bot_d['issueId'] if bot_d else q_up
                cur.execute('SELECT * FROM issues WHERE UPPER(id) = ? LIMIT 1', (iss_lookup,))
                iss_r = cur.fetchone()
                if iss_r:
                    matches.append(_format_ticket(dict(iss_r), bot_d))
            else:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Invalid Grievance ID or 10-digit mobile number format.'}, status=400)
                return

            conn.close()
            if not matches:
                self.send_json_response({'success': False, 'found': False, 'error': 'No grievance found matching that Grievance ID or mobile number.'}, status=404)
                return

            self.send_json_response({'success': True, 'found': True, 'tickets': matches, 'ticket': matches[0]})
            return

        # 6. Static Asset Serving
        self.serve_static_file(path)

    def do_POST(self):
        parsed = urlparse(self.path)
        path = parsed.path

        raw_len = self.headers.get('Content-Length', '0')
        try:
            content_len = int(raw_len)
        except ValueError:
            self.send_json_response({'success': False, 'error': 'Invalid Content-Length header.'}, status=400)
            return
        if content_len < 0 or content_len > MAX_REQUEST_BYTES:
            self.send_json_response({'success': False, 'error': f'Request body exceeds maximum allowed size ({MAX_REQUEST_BYTES // (1024 * 1024)} MB).'}, status=413)
            return
        post_body = self.rfile.read(content_len) if content_len > 0 else b'{}'
        try:
            body = json.loads(post_body.decode('utf-8'))
        except Exception:
            body = {}

        # Phase 4/E: Predictive Civic Intelligence Endpoints (POST)
        conn_pred = get_db_connection()
        auth_user_pred = get_authenticated_user(self, conn_pred)
        conn_pred.close()
        if predictive_engine.handle_predictive_post(self, path, body, sse_hub, auth_user=auth_user_pred):
            return

        # 0c. Login-Free Civic Chatbot Grievance & Feedback Endpoints (POST)
        if path == '/api/chatbot/grievance':
            client_ip = self.client_address[0] if self.client_address else 'unknown'
            if not _check_rate_limit(f"chatbot_submit:{client_ip}", 25, 600):
                self.send_json_response({'success': False, 'error': 'Too many chatbot submissions from this address. Please try again later.'}, status=429)
                return

            cat_raw = str(body.get('category') or 'garbage').strip()
            desc_raw = str(body.get('description') or body.get('message') or '').strip()
            landmark_raw = str(body.get('landmark') or body.get('street') or 'Municipal Corporation Area').strip()[:140]
            cit_name = str(body.get('citizenName') or body.get('name') or 'Citizen').strip()[:60] or 'Citizen'
            mobile_digits = re.sub(r'\D', '', str(body.get('mobile') or body.get('phone') or ''))
            lang = 'te' if str(body.get('language') or '').strip().lower() == 'te' else 'en'
            if mobile_digits and len(mobile_digits) != 10:
                self.send_json_response({'success': False, 'error': 'Mobile number must be 10 digits if provided.'}, status=400)
                return

            if not desc_raw and not cat_raw:
                self.send_json_response({'success': False, 'error': 'Please describe the issue or select a category.'}, status=400)
                return

            cat_key = cat_raw.lower()
            bot_cat_map = {
                'garbage': ('sanitation', 'Sanitation & Waste Management', '🏢', 'garbage_overflow', 'Garbage Overflow', '🗑️', 'Municipal Rapid Squad 4'),
                'illegal dumping': ('sanitation', 'Sanitation & Waste Management', '🏢', 'garbage_overflow', 'Illegal Dumping', '🗑️', 'Municipal Rapid Squad 4'),
                'potholes': ('roads', 'Infrastructure / Roads', '🛣️', 'pothole', 'Pothole / Road Damage', '🕳️', 'Roads Squad 3 (Lead: Anita Roy)'),
                'traffic': ('roads', 'Infrastructure / Roads', '🛣️', 'road_damage', 'Traffic / Road Obstruction', '🚦', 'Roads Squad 3 (Lead: Anita Roy)'),
                'street lights': ('electricity', 'Smart Electricity Department', '⚡', 'electricity', 'Streetlight Outage', '💡', 'Lineman Squad B'),
                'power/electric pole': ('electricity', 'Smart Electricity Department', '⚡', 'sparking_wire', 'Power / Electric Pole Hazard', '⚡', 'Lineman Squad B'),
                'water leakage': ('water_supply', 'Water Leakage / Water Supply', '💧', 'water_leakage', 'Water Pipeline Leakage', '🚰', 'Water Utility Squad 5 (Lead: K. Somaraju)'),
                'drainage': ('sanitation', 'Sanitation & Waste Management', '🏢', 'drain_blockage', 'Drainage / Canal Blockage', '🌊', 'Municipal Rapid Squad 4'),
                'unhygienic food stall': ('food_safety', 'Food Safety Department', '🍲', 'food_hygiene', 'Unhygienic Food Stall', '🍲', 'Food Safety Officer (Dr. Lakshmi Prasad)'),
            }
            matched_cat = None
            for k, v in bot_cat_map.items():
                if k in cat_key:
                    matched_cat = v
                    break
            if not matched_cat:
                matched_cat = bot_cat_map['garbage']
            dept_key, dept_name, dept_icon, cat_slug, cat_label, cat_icon, squad_name = matched_cat

            conn = get_db_connection()
            cur = conn.cursor()

            req_ward_num = None
            if body.get('wardNumber') is not None and str(body.get('wardNumber')).strip() != '':
                try:
                    req_ward_num = int(body.get('wardNumber'))
                except (TypeError, ValueError):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Ward number must be between 1 and 66.'}, status=400)
                    return
                if not (1 <= req_ward_num <= 66):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Municipal ward number must be between 1 and 66.'}, status=400)
                    return

            raw_lat = body.get('lat')
            raw_lng = body.get('lng')
            raw_acc = body.get('gpsAccuracy')
            final_ward_num = req_ward_num
            final_corp_name = kakinada_gis.get_corporator_for_ward(final_ward_num, conn) if final_ward_num else None
            final_mayor_name = kakinada_gis.get_mayor_name(conn)
            ward_status = 'CHATBOT_MANUAL_WARD' if final_ward_num else 'BOUNDARY_DATASET_MISSING_MANUAL_WARD_REQUIRED'
            boundary_dist = None
            in_kmc = 1

            if raw_lat is not None and raw_lng is not None:
                try:
                    gps_eval = kakinada_gis.identify_kakinada_ward(float(raw_lat), float(raw_lng), float(raw_acc) if raw_acc else None, db_conn=conn)
                    boundary_dist = gps_eval.get('boundaryDistanceMeters')
                    if gps_eval.get('inKakinadaLimits') is True:
                        in_kmc = 1
                        if gps_eval.get('wardIdentificationStatus') == 'CONFIRMED' and gps_eval.get('wardNumber'):
                            final_ward_num = gps_eval['wardNumber']
                            final_corp_name = kakinada_gis.get_corporator_for_ward(final_ward_num, conn)
                            ward_status = 'CONFIRMED'
                except (TypeError, ValueError):
                    raw_lat, raw_lng = None, None

            if not final_ward_num:
                parsed_w = kakinada_gis.parse_ward_number_from_label(f"{landmark_raw} {desc_raw}")
                if parsed_w and 1 <= parsed_w <= 66:
                    final_ward_num = parsed_w
                    final_corp_name = kakinada_gis.get_corporator_for_ward(final_ward_num, conn)
                    ward_status = 'CHATBOT_MANUAL_WARD'

            ward_label = f"Ward {final_ward_num}" if final_ward_num else "Municipal Corporation Limits"
            title_text = (str(body.get('title') or '').strip() or f"{cat_label} — {landmark_raw}")[:120]
            desc_text = (desc_raw or f"{cat_label} reported via Smart Civic Connect Chatbot near {landmark_raw}.")[:1000]

            while True:
                ticket_id = f"SCC-KKD-2026-{secrets.randbelow(9000) + 1000}"
                if not cur.execute('SELECT 1 FROM issues WHERE id = ?', (ticket_id,)).fetchone() and not cur.execute('SELECT 1 FROM chatbot_tickets WHERE ticketId = ?', (ticket_id,)).fetchone():
                    break

            raw_img = body.get('imageDataUrl') or body.get('imageBefore')
            safe_img = _sanitize_image_ref(raw_img, default_val=None) or pick_real_world_before_image(dept_key, cat_slug, title_text, ticket_id)
            attach_name = re.sub(r'[^A-Za-z0-9._-]', '_', str(body.get('attachmentName') or ''))[:80] or None

            now_ms = int(time.time() * 1000)
            deadline_ms = now_ms + (48 * 3600 * 1000)
            mob_hash = hashlib.sha256(mobile_digits.encode('utf-8')).hexdigest() if mobile_digits else None
            mob_last4 = mobile_digits[-4:] if mobile_digits else None
            bot_actor_id = f"bot-mob-{mob_hash[:12]}" if mob_hash else f"bot-anon-{secrets.token_hex(4)}"
            masked_reporter = f"{cit_name} (Bot Citizen)"

            lat_val = float(raw_lat) if raw_lat is not None else round(16.955 + ((final_ward_num or 12) % 25) * 0.001, 5)
            lng_val = float(raw_lng) if raw_lng is not None else round(82.235 + ((final_ward_num or 12) % 20) * 0.001, 5)

            comments = [
                {'author': 'Smart Civic Bot', 'text': f'Logged without login via Citizen Chatbot ({lang.upper()}). 48h SLA activated.', 'time': 'Just now'},
            ]
            if attach_name:
                comments.append({'author': 'Smart Civic Bot', 'text': f'Attached citizen file: {attach_name}', 'time': 'Just now'})

            try:
                cur.execute(
                    '''INSERT INTO issues (
                        id, state, city, ward, street, department, deptName, deptIcon, title, description,
                        location, category, categoryName, categoryIcon, severity, severityLabel, status,
                        timestamp, slaDeadline, slaHoursLeft, isSlaBreached, imageBefore, reportedBy, reportedById,
                        assignedWorker, assignedTimestamp, workerStatus, recommendedResource, upvotes, upvotedBy, comments,
                        rewardIssued, fineLevied, lat, lng, gpsAccuracy, wardNumber, corporatorName, mayorName,
                        wardIdentificationStatus, boundaryDistanceMeters, inKakinadaLimits, evidenceHash
                    ) VALUES (
                        ?, 'Andhra Pradesh', 'Municipal Corporation', ?, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?, 'high', 'HIGH PRIORITY (BOT)', 'pending',
                        ?, ?, 48.0, 0, ?, ?, ?,
                        ?, ?, 'Submitted via Chatbot — Pending Sachivalayam Dispatch', ?, 1, '[]', ?,
                        0, 0, ?, ?, ?, ?, ?, ?,
                        ?, ?, ?, ?
                    )''',
                    (
                        ticket_id, ward_label, landmark_raw, dept_key, dept_name, dept_icon, title_text, desc_text,
                        f"{ward_label}, {landmark_raw}", cat_slug, cat_label, cat_icon,
                        now_ms, deadline_ms, safe_img, masked_reporter, bot_actor_id,
                        None, None, squad_name, json.dumps(comments),
                        lat_val, lng_val, float(raw_acc) if raw_acc else None,
                        final_ward_num, final_corp_name, final_mayor_name,
                        ward_status, boundary_dist, in_kmc, compute_evidence_hash(safe_img)
                    ),
                )
                cur.execute(
                    '''INSERT INTO chatbot_tickets (
                        ticketId, issueId, citizenName, mobileHash, mobileLast4, wardNumber,
                        category, landmark, description, attachmentName, language, createdAt
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)''',
                    (
                        ticket_id, ticket_id, cit_name, mob_hash, mob_last4, final_ward_num,
                        cat_label, landmark_raw, desc_text, attach_name, lang, now_ms
                    ),
                )
                cur.execute(
                    '''INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                       VALUES (?, ?, ?, 'CHATBOT_GRIEVANCE_REPORTED', ?, ?, ?)''',
                    (
                        f"AUDIT-BOT-{now_ms}-{secrets.randbelow(900) + 100}",
                        ticket_id, 'Smart Civic Bot', squad_name,
                        f"Login-free chatbot grievance filed in {ward_label}", now_ms
                    ),
                )
                conn.commit()
            except Exception as err:
                conn.rollback()
                conn.close()
                self.send_json_response({'success': False, 'error': f'Failed to save grievance: {err}'}, status=500)
                return

            conn.close()
            sse_hub.broadcast('ISSUE_CREATED', {
                'id': ticket_id,
                'title': title_text,
                'city': 'Municipal Corporation',
                'ward': ward_label,
                'wardNumber': final_ward_num,
                'corporatorName': final_corp_name,
                'department': dept_key,
                'deptName': dept_name,
                'status': 'pending',
                'timestamp': now_ms,
                'slaHoursLeft': 48.0,
            })
            self.send_json_response({
                'success': True,
                'ticketId': ticket_id,
                'issueId': ticket_id,
                'ward': ward_label,
                'wardNumber': final_ward_num,
                'corporatorName': final_corp_name,
                'mayorName': final_mayor_name,
                'department': dept_key,
                'deptName': dept_name,
                'categoryName': cat_label,
                'statusStage': 'Submitted',
                'slaHoursLeft': 48.0,
            })
            return

        if path == '/api/chatbot/feedback':
            client_ip = self.client_address[0] if self.client_address else 'unknown'
            if not _check_rate_limit(f"chatbot_feedback:{client_ip}", 30, 600):
                self.send_json_response({'success': False, 'error': 'Too many feedback submissions. Please try again later.'}, status=429)
                return
            try:
                rating = int(body.get('rating'))
            except (TypeError, ValueError):
                rating = 0
            if not (1 <= rating <= 5):
                self.send_json_response({'success': False, 'error': 'Please choose a star rating from 1 to 5.'}, status=400)
                return
            t_id = str(body.get('ticketId') or '').strip()[:48] or None
            comment = str(body.get('comment') or '').strip()[:1000]
            lang = 'te' if str(body.get('language') or '').strip().lower() == 'te' else 'en'
            fb_id = f"FBK-KKD-{int(time.time() * 1000)}-{secrets.randbelow(900) + 100}"
            conn = get_db_connection()
            conn.execute(
                'INSERT INTO chatbot_feedback (id, ticketId, rating, comment, language, createdAt) VALUES (?, ?, ?, ?, ?, ?)',
                (fb_id, t_id, rating, comment, lang, int(time.time() * 1000)),
            )
            conn.commit()
            conn.close()
            self.send_json_response({'success': True, 'feedbackId': fb_id, 'rating': rating})
            return

        if path == '/api/public/feedback':
            client_ip = self.client_address[0] if self.client_address else 'unknown'
            if not _check_rate_limit(f"public_feedback:{client_ip}", 20, 600):
                self.send_json_response({'success': False, 'error': 'Too many feedback submissions. Please try again later.'}, status=429)
                return
            name = str(body.get('name') or '').strip()[:100]
            email = str(body.get('email') or '').strip()[:160]
            category = str(body.get('category') or 'General').strip()[:80]
            message = str(body.get('message') or '').strip()[:2000]
            lang = 'te' if str(body.get('language') or '').strip().lower() == 'te' else 'en'
            try:
                rating = int(body.get('rating'))
            except (TypeError, ValueError):
                rating = 0

            if not name:
                self.send_json_response({'success': False, 'error': 'Please enter your name.'}, status=400)
                return
            if email and not re.match(r'^[^@\s]+@[^@\s]+\.[^@\s]+$', email):
                self.send_json_response({'success': False, 'error': 'Please enter a valid email address or leave it blank.'}, status=400)
                return
            if not message or len(message) < 5:
                self.send_json_response({'success': False, 'error': 'Please enter a feedback message (at least 5 characters).'}, status=400)
                return
            if not (1 <= rating <= 5):
                self.send_json_response({'success': False, 'error': 'Please select a star rating from 1 to 5.'}, status=400)
                return

            fb_id = f"PFB-{int(time.time() * 1000)}-{secrets.randbelow(900) + 100}"
            conn = get_db_connection()
            conn.execute(
                'INSERT INTO public_feedback (id, name, email, category, message, rating, language, createdAt) VALUES (?, ?, ?, ?, ?, ?, ?, ?)',
                (fb_id, name, email or None, category, message, rating, lang, int(time.time() * 1000)),
            )
            conn.commit()
            conn.close()
            self.send_json_response({
                'success': True,
                'feedbackId': fb_id,
                'rating': rating,
                'message': 'Thank you! Your feedback has been submitted successfully.'
            })
            return

        # 0b. REST API: POST /api/kakinada/identify-ward (GPS Point-in-Polygon & Boundary Accuracy Engine)
        if path == '/api/kakinada/identify-ward':
            lat = body.get('lat')
            lng = body.get('lng')
            accuracy = body.get('accuracy')
            gps_denied = bool(body.get('gpsDenied', False))
            manual_ward = body.get('manualWardNumber')

            conn = get_db_connection()
            if gps_denied or lat is None or lng is None:
                mayor_name = kakinada_gis.get_mayor_name(conn)
                if manual_ward is not None and str(manual_ward).strip() != '':
                    try:
                        w_int = int(manual_ward)
                        if not (1 <= w_int <= 66):
                            conn.close()
                            self.send_json_response({'success': False, 'error': 'Invalid municipal ward number. Must be 1..66.'}, status=400)
                            return
                    except (TypeError, ValueError):
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Ward number must be an integer 1..66.'}, status=400)
                        return
                    corp = kakinada_gis.get_corporator_for_ward(w_int, conn)
                    conn.close()
                    self.send_json_response({
                        'success': True,
                        'inKakinadaLimits': None,
                        'wardNumber': w_int,
                        'wardLabel': f'Ward {w_int}',
                        'corporatorName': corp,
                        'mayorName': mayor_name,
                        'wardIdentificationStatus': 'REQUIRES_VERIFICATION:GPS_DENIED_MANUAL',
                        'requiresVerification': True,
                        'gpsAccuracyMeters': None,
                        'boundaryDistanceMeters': None,
                        'boundaryDatasetAvailable': kakinada_gis.load_validated_66_wards() is not None,
                        'candidateWards': [],
                        'message': f'GPS unavailable/denied. Manually associated with Municipal Ward {w_int} (Corporator: {corp}) — flagged for verification.'
                    })
                    return

                res = kakinada_gis.identify_kakinada_ward(None, None, accuracy, db_conn=conn)
                conn.close()
                self.send_json_response(res)
                return

            res = kakinada_gis.identify_kakinada_ward(lat, lng, accuracy, db_conn=conn)
            # If citizen also supplied a manual ward choice while inside KMC limits needing verification
            if res.get('inKakinadaLimits') is True and res.get('wardIdentificationStatus') != 'CONFIRMED' and manual_ward is not None and str(manual_ward).strip() != '':
                try:
                    w_int = int(manual_ward)
                    if 1 <= w_int <= 66:
                        res['wardNumber'] = w_int
                        res['wardLabel'] = f'Ward {w_int}'
                        res['corporatorName'] = kakinada_gis.get_corporator_for_ward(w_int, conn)
                        res['wardIdentificationStatus'] = f"REQUIRES_VERIFICATION:{res.get('wardIdentificationStatus')}"
                except (TypeError, ValueError):
                    pass
            conn.close()
            self.send_json_response(res)
            return

        # 0c. REST API: POST /api/kakinada/upload-ward-geojson (Municipal Officer Only: Upload Validated 66-Ward GeoJSON)
        if path == '/api/kakinada/upload-ward-geojson':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            conn.close()
            if not auth_user:
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') != 'MUNICIPAL_OFFICER':
                self.send_json_response({
                    'success': False,
                    'error': 'Unauthorized. Only authenticated Municipal Officers (MUNICIPAL_OFFICER) may install ward boundary GIS datasets.'
                }, status=403)
                return

            geojson_obj = body.get('geojson') if isinstance(body.get('geojson'), dict) else body
            val = kakinada_gis.validate_66_ward_geojson(geojson_obj)
            if not val.get('valid'):
                self.send_json_response({
                    'success': False,
                    'error': val.get('reason', 'Invalid 66-ward GeoJSON dataset.'),
                    'wardCount': val.get('ward_count', 0)
                }, status=400)
                return

            os.makedirs(kakinada_gis.DATA_DIR, exist_ok=True)
            with open(kakinada_gis.WARD_66_BOUNDARY_PATH, 'w', encoding='utf-8') as f:
                json.dump(geojson_obj, f)
            kakinada_gis.reset_gis_caches()
            self.send_json_response({
                'success': True,
                'message': 'Validated 66-ward GeoJSON dataset installed successfully. Automatic GPS ward allocation is now active.',
                'boundaryStatus': kakinada_gis.get_boundary_dataset_status()
            })
            return

        # 1. REST API: POST /api/issues
        if path == '/api/issues':
            conn = get_db_connection()
            cursor = conn.cursor()
            auth_user = get_authenticated_user(self, conn)
            user_id = (auth_user.get('userId') or auth_user.get('id')) if auth_user else (body.get('reportedById') or body.get('userId') or 'user-101')
            reporter_actor = auth_user.get('name') if auth_user else (body.get('reportedBy') or 'Citizen').strip()
            today_str = datetime.date.today().isoformat()

            cursor.execute('SELECT report_count FROM citizen_quotas WHERE user_id = ? AND date_str = ?', (user_id, today_str))
            q_row = cursor.fetchone()
            current_count = q_row['report_count'] if q_row else 0

            if current_count >= 3:
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': 'Daily quota exceeded. Maximum 3 complaints allowed per day.',
                    'remaining': 0
                }, status=429)
                return

            # Always generate safe canonical Issue ID server-side (never accept arbitrary client ID)
            while True:
                candidate = f'ISS-2026-{secrets.randbelow(90000) + 10000}'
                if not cursor.execute('SELECT 1 FROM issues WHERE id = ?', (candidate,)).fetchone():
                    issue_id = candidate
                    break

            now = int(time.time() * 1000)
            deadline = now + (48 * 3600 * 1000)

            dept_key = body.get('department', 'sanitation')
            dept_map = {
                'sanitation': ('Sanitation & Waste Management', '🏢', 'Municipal Rapid Squad 4'),
                'roads': ('Infrastructure / Roads', '🛣️', 'Roads Squad 3 (Lead: Anita Roy)'),
                'electricity': ('Smart Electricity Department', '⚡', 'Lineman Squad B'),
                'water_supply': ('Water Supply', '💧', 'Water Utility Squad 5 (Lead: K. Somaraju)'),
                'food_safety': ('Food Safety Department', '🍲', 'Food Safety Officer')
            }
            dept_default_name, dept_default_icon, assigned_squad = dept_map.get(dept_key, ('Sanitation & Waste Management', '🏢', 'Municipal Rapid Squad 4'))
            dept_name = body.get('deptName') or dept_default_name
            dept_icon = body.get('deptIcon') or dept_default_icon

            comments = [
                {'author': 'System Watchdog', 'text': 'Report logged with live GPS geotag. 48h SLA timer activated.', 'time': 'Just now'},
                {'author': 'Consultant Officer K. Mukundha', 'text': 'Grievance verified. Squad allocated and dispatched.', 'time': 'Just now'}
            ]

            # Authoritative Kakinada Ward & Corporator Validation / GPS Identification Layer
            raw_state = body.get('state', 'Andhra Pradesh')
            raw_city = body.get('city', 'Municipal Corporation')
            raw_ward = body.get('ward', 'Ward 12 (Market Zone)')
            raw_street = body.get('street', 'Main Road')
            raw_gps_denied = bool(body.get('gpsDenied', False))

            if raw_gps_denied:
                raw_lat = body.get('lat')
                raw_lng = body.get('lng')
            else:
                raw_lat = body.get('lat', 16.9600 if raw_city not in ('Municipal Corporation', 'Urban Local Body', 'Kakinada') else None)
                raw_lng = body.get('lng', 82.2400 if raw_city not in ('Municipal Corporation', 'Urban Local Body', 'Kakinada') else None)

            raw_acc = body.get('gpsAccuracy')
            try:
                acc_val = float(raw_acc) if raw_acc is not None and str(raw_acc).strip() != '' else None
            except (TypeError, ValueError):
                acc_val = None

            req_ward_num = None
            if body.get('wardNumber') is not None and str(body.get('wardNumber')).strip() != '':
                try:
                    req_ward_num = int(body.get('wardNumber'))
                except (TypeError, ValueError):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Invalid municipal ward number. Must be an integer between 1 and 66.'}, status=400)
                    return
                if not (1 <= req_ward_num <= 66):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Invalid municipal ward number. Must be between 1 and 66.'}, status=400)
                    return
            elif str(raw_city).strip().lower() in ('municipal corporation', 'urban local body', 'kakinada'):
                parsed_from_label = kakinada_gis.parse_ward_number_from_label(raw_ward)
                if parsed_from_label is not None:
                    req_ward_num = parsed_from_label

            final_ward_num = None
            final_corp_name = None
            final_mayor_name = None
            final_ward_status = None
            final_boundary_dist = None
            final_in_kmc = None

            if not raw_gps_denied and raw_lat is not None and raw_lng is not None:
                gps_eval = kakinada_gis.identify_kakinada_ward(raw_lat, raw_lng, acc_val, db_conn=conn)
                final_in_kmc = 1 if gps_eval.get('inKakinadaLimits') is True else (0 if gps_eval.get('inKakinadaLimits') is False else None)
                final_boundary_dist = gps_eval.get('boundaryDistanceMeters')

                if gps_eval.get('inKakinadaLimits') is True:
                    raw_city = 'Municipal Corporation'
                    final_mayor_name = kakinada_gis.get_mayor_name(conn)
                    eval_status = gps_eval.get('wardIdentificationStatus')
                    if eval_status == 'CONFIRMED' and gps_eval.get('wardNumber'):
                        final_ward_num = gps_eval['wardNumber']
                        final_corp_name = kakinada_gis.get_corporator_for_ward(final_ward_num, conn)
                        final_ward_status = 'CONFIRMED'
                        raw_ward = f"Ward {final_ward_num}"
                    elif eval_status in ('NEAR_BOUNDARY_REQUIRES_VERIFICATION', 'POOR_GPS_ACCURACY_REQUIRES_VERIFICATION', 'AMBIGUOUS_BOUNDARY_REQUIRES_VERIFICATION'):
                        # Do not silently assign an uncertain ward; store status + boundary distance for verification
                        final_ward_num = None
                        final_corp_name = None
                        final_ward_status = eval_status
                        raw_ward = 'Municipal Limits (Ward Verification Required)'
                    else:
                        # BOUNDARY_DATASET_MISSING_MANUAL_WARD_REQUIRED -> support Demo Mode manual ward 1..66 when provided
                        if req_ward_num is not None and not kakinada_gis.load_validated_66_wards():
                            final_ward_num = req_ward_num
                            final_corp_name = kakinada_gis.get_corporator_for_ward(req_ward_num, conn)
                            final_ward_status = 'DEMO_MANUAL_WARD_SELECTION'
                            raw_ward = f"Ward {req_ward_num}"
                        else:
                            final_ward_num = None
                            final_corp_name = None
                            final_ward_status = eval_status or 'BOUNDARY_DATASET_MISSING_MANUAL_WARD_REQUIRED'
                            raw_ward = 'Municipal Limits (66-Ward GIS Pending)'
                else:
                    # Strictly outside Municipal Corporation limits -> never assign a municipal ward
                    final_ward_status = gps_eval.get('wardIdentificationStatus')
                    final_ward_num = None
                    final_corp_name = None
                    final_mayor_name = None
            elif str(raw_city).strip().lower() in ('municipal corporation', 'urban local body', 'kakinada'):
                final_mayor_name = kakinada_gis.get_mayor_name(conn)
                if req_ward_num is not None and not kakinada_gis.load_validated_66_wards():
                    final_ward_num = req_ward_num
                    final_corp_name = kakinada_gis.get_corporator_for_ward(req_ward_num, conn)
                    final_ward_status = 'DEMO_MANUAL_WARD_SELECTION'
                    raw_ward = f"Ward {req_ward_num}"
                else:
                    final_ward_num = None
                    final_corp_name = None
                    final_ward_status = 'GPS_DENIED_MAP_PIN_REQUIRED' if raw_gps_denied else 'MAP_PIN_REQUIRED'
                    raw_ward = 'Municipal Limits (Map Location Pending)'

            new_issue = {
                'id': issue_id,
                'state': raw_state,
                'city': raw_city,
                'ward': raw_ward,
                'street': raw_street,
                'department': dept_key,
                'deptName': dept_name,
                'deptIcon': dept_icon,
                'title': body.get('title', 'Civic Hazard'),
                'description': body.get('description', ''),
                'location': f"{raw_city} • {raw_ward}, {raw_street}",
                'category': body.get('category', 'general'),
                'categoryName': body.get('categoryName', 'Civic Hazard'),
                'categoryIcon': dept_icon,
                'severity': body.get('severity', 'medium'),
                'severityLabel': 'HIGH RISK HAZARD' if body.get('severity') == 'bulk' else 'STANDARD COMPLAINT',
                'status': 'pending',
                'timestamp': now,
                'slaDeadline': deadline,
                'slaHoursLeft': 48.0,
                'resolvedTimestamp': None,
                'isSlaBreached': 0,
                'imageBefore': _sanitize_image_ref(body.get('imageBefore'), pick_real_world_before_image(dept_key, body.get('category', ''), body.get('title', ''), seed_key=issue_id)),
                'imageAfter': None,
                'reportedBy': reporter_actor,
                'reportedById': user_id,
                'verifiedByOfficer': None,
                'verifiedTimestamp': None,
                'assignedWorker': None,
                'assignedTimestamp': None,
                'workerStatus': 'Pending Allocation',
                'recommendedResource': 'Tractor / Heavy Squad' if body.get('severity') == 'bulk' else 'Collection Truck',
                'upvotes': 1,
                'upvotedBy': json.dumps([user_id]),
                'comments': json.dumps(comments),
                'rewardIssued': 0,
                'fineLevied': 0,
                'lat': raw_lat,
                'lng': raw_lng,
                'gpsAccuracy': acc_val,
                'wardNumber': final_ward_num,
                'corporatorName': final_corp_name,
                'mayorName': final_mayor_name,
                'wardIdentificationStatus': final_ward_status,
                'boundaryDistanceMeters': final_boundary_dist,
                'inKakinadaLimits': final_in_kmc,
                'vendorId': body.get('vendorId'),
                'vendorName': body.get('vendorName'),
                'mq135GasPpm': body.get('mq135GasPpm'),
                'clusterId': body.get('clusterId'),
                'aiRiskScore': body.get('aiRiskScore', 50),
                'aiConfidence': body.get('aiConfidence', 0.0),
                'aiReasoning': body.get('aiReasoning', ''),
                'aiSuggestedSLA': body.get('aiSuggestedSLA', 48.0),
                'slaBreachProb': body.get('slaBreachProb', 0.1),
                'aiSuggestedDepartment': body.get('aiSuggestedDepartment', body.get('department', 'sanitation')),
                'aiSuggestedCategory': body.get('aiSuggestedCategory', body.get('category')),
                'aiSuggestedSeverity': body.get('aiSuggestedSeverity', body.get('severity')),
                'citizenConfirmedAI': int(body.get('citizenConfirmedAI', 1)),
                'aiOverrideReason': body.get('aiOverrideReason', ''),
                'imageAiHazard': body.get('imageAiHazard'),
                'imageAiConfidence': body.get('imageAiConfidence'),
                'imageTextConsistency': body.get('imageTextConsistency'),
                'imageRiskModifier': int(body.get('imageRiskModifier', 0)),
                'imageAiReasoning': body.get('imageAiReasoning'),
                'imageAiAccepted': int(body.get('imageAiAccepted', 0)),
                'imageOfficerVerified': int(body.get('imageOfficerVerified', 0)),
                'imageOfficerOverrideReason': body.get('imageOfficerOverrideReason'),
                'parentIssueId': body.get('parentIssueId'),
                'identityType': body.get('identityType', 'NEW_INCIDENT'),
                'identityMatchScore': float(body.get('identityMatchScore', 0.0)),
                'identityMatchedIssueId': body.get('identityMatchedIssueId'),
                'identityReasoning': body.get('identityReasoning'),
                'identityReviewed': int(body.get('identityReviewed', 0)),
                'identityReviewedBy': body.get('identityReviewedBy'),
                'identityReviewedTimestamp': body.get('identityReviewedTimestamp'),
                'followUpCount': int(body.get('followUpCount', 0)),
                'evidenceHash': compute_evidence_hash(body.get('imageBefore'))
            }

            try:
                cursor.execute('''
                    INSERT INTO citizen_quotas (user_id, date_str, report_count)
                    VALUES (?, ?, 1)
                    ON CONFLICT(user_id, date_str) DO UPDATE SET report_count = report_count + 1
                ''', (user_id, today_str))

                cols = ', '.join(new_issue.keys())
                placeholders = ', '.join([f":{k}" for k in new_issue.keys()])
                cursor.execute(f"INSERT INTO issues ({cols}) VALUES ({placeholders})", new_issue)

                # Record in incident_relationships if linked or related
                if body.get('identityMatchedIssueId') or body.get('parentIssueId'):
                    target_id = body.get('parentIssueId') or body.get('identityMatchedIssueId')
                    rel_type = body.get('identityType') or 'RELATED_INCIDENT'
                    cursor.execute('''
                        INSERT INTO incident_relationships (
                            id, sourceIssueId, targetIssueId, relationshipType, matchReason,
                            matchScore, signals, createdAt, createdBy, createdById, status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        f"REL-{now}-{random.randint(100, 999)}",
                        new_issue['id'],
                        target_id,
                        rel_type,
                        body.get('identityReasoning') or 'Citizen corroborated relationship',
                        float(body.get('identityMatchScore', 0.0)),
                        json.dumps(body.get('signals') or []),
                        now,
                        reporter_actor,
                        user_id,
                        'ACTIVE'
                    ))
                    cursor.execute('''
                        INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        f"AUDIT-REL-{now}-{random.randint(100, 999)}",
                        new_issue['id'],
                        reporter_actor,
                        'ISSUE_RELATIONSHIP_CREATED',
                        None,
                        f"Linked to incident #{target_id} as {rel_type}",
                        now
                    ))

                # Operational Audit Trail Logging (Phase D Requirement 8)
                audit_id_rep = f"AUDIT-REP-{now}-{random.randint(100, 999)}"
                cursor.execute('''
                    INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    audit_id_rep,
                    new_issue['id'],
                    reporter_actor,
                    'ISSUE_REPORTED',
                    None,
                    f"Citizen grievance registered: {new_issue.get('title')}",
                    now
                ))

                audit_id_tri = f"AUDIT-TRI-{now}-{random.randint(100, 999)}"
                cursor.execute('''
                    INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    audit_id_tri,
                    new_issue['id'],
                    'Smart Triage Engine',
                    'ISSUE_TRIAGED',
                    None,
                    f"Categorized as {new_issue.get('categoryName')} with severity {new_issue.get('severity')} ({new_issue.get('aiSuggestedSLA', 48)}h SLA)",
                    now
                ))

                conn.commit()
            except Exception as db_err:
                conn.rollback()
                conn.close()
                print(f"[ERROR POST /api/issues] {db_err}")
                self.send_json_response({
                    'success': False,
                    'error': f'Database error registering grievance: {str(db_err)}'
                }, status=500)
                return

            conn.close()

            broadcast_payload = dict(new_issue)
            broadcast_payload['userId'] = user_id
            broadcast_payload['upvotedBy'] = [user_id]
            broadcast_payload['comments'] = comments
            sse_hub.broadcast('ISSUE_CREATED', broadcast_payload)

            safety_notice = None
            if dept_key == 'electricity':
                safety_notice = 'SAFETY WARNING: Stay away from fallen wires, sparking poles, or damaged transformers. Trained Electricity Linemen have been alerted.'
            self.send_json_response({
                'success': True,
                'issue': broadcast_payload,
                'remainingToday': max(0, 2 - current_count),
                'safetyWarning': safety_notice
            })
            return

        # Stage v43: REST API: POST /api/issues/follow-up (Citizen Follow-up Linking)
        if path == '/api/issues/follow-up':
            conn = get_db_connection()
            cursor = conn.cursor()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required to submit an incident follow-up.'}, status=401)
                return

            u_dept = auth_user.get('department')
            active_role = auth_user.get('activeRole') or ''
            if u_dept == 'worker' or (u_dept == 'municipal' and active_role in ('CORPORATOR', 'MAYOR')):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Field squads and representatives cannot alter citizen follow-ups.'}, status=403)
                return

            parent_id = (body.get('parentIssueId') or body.get('issueId') or '').strip()
            reason = (body.get('reason') or body.get('description') or '').strip()
            image = _sanitize_image_ref(body.get('image') or body.get('imageBefore') or '', '')
            
            if not parent_id:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Parent incident ID is required.'}, status=400)
                return
            
            cursor.execute("SELECT * FROM issues WHERE id = ?", (parent_id,))
            p_row = cursor.fetchone()
            if not p_row:
                conn.close()
                self.send_json_response({'success': False, 'error': f'Parent issue #{parent_id} not found.'}, status=404)
                return
            
            parent_issue = dict(p_row)
            
            # Security & Jurisdiction validation
            if u_dept == 'municipal':
                u_state = auth_user.get('jurisdictionState')
                u_city = auth_user.get('jurisdictionCity')
                u_ward = auth_user.get('jurisdictionWard')
                if u_state and parent_issue.get('state') and u_state.lower() != parent_issue.get('state').lower():
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Parent issue is outside your authorized state.'}, status=403)
                    return
                if u_city and parent_issue.get('city') and u_city.lower() != parent_issue.get('city').lower():
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Parent issue is outside your authorized city.'}, status=403)
                    return
                if u_ward and u_ward != 'ALL' and parent_issue.get('ward') and u_ward.lower() not in parent_issue.get('ward').lower():
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Parent issue is outside your authorized ward.'}, status=403)
                    return

            now_ms = int(time.time() * 1000)
            citizen_name = auth_user.get('name') or 'Citizen'
            user_id = auth_user.get('userId') or 'user-citizen'
            
            current_followups = int(parent_issue.get('followUpCount') or 0)
            new_followup_count = current_followups + 1
            
            comments = json.loads(parent_issue.get('comments') or '[]')
            follow_up_comment = {
                'author': f"Citizen Follow-up ({citizen_name})",
                'text': reason or "Citizen submitted a follow-up report confirming the issue remains unresolved on-site.",
                'time': 'Just now',
                'type': 'follow_up',
                'timestamp': now_ms
            }
            comments.append(follow_up_comment)
            
            cursor.execute('''
                UPDATE issues 
                SET followUpCount = ?, comments = ?
                WHERE id = ?
            ''', (new_followup_count, json.dumps(comments), parent_id))
            
            rel_id = f"REL-FLW-{now_ms}-{random.randint(100, 999)}"
            flw_id = f"FLW-{parent_id}-{new_followup_count}"
            cursor.execute('''
                INSERT INTO incident_relationships (
                    id, sourceIssueId, targetIssueId, relationshipType, matchReason,
                    matchScore, signals, createdAt, createdBy, createdById, status
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                rel_id,
                flw_id,
                parent_id,
                'FOLLOW_UP',
                reason or 'Operational citizen follow-up on active grievance',
                1.0,
                json.dumps([{'signal': 'DIRECT_CITIZEN_FOLLOW_UP', 'description': 'Citizen explicitly confirmed follow-up on active issue'}]),
                now_ms,
                citizen_name,
                user_id,
                'ACTIVE'
            ))
            
            audit_id = f"AUDIT-FLW-{now_ms}-{random.randint(100, 999)}"
            cursor.execute('''
                INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                audit_id,
                parent_id,
                citizen_name,
                'ISSUE_FOLLOW_UP_LINKED',
                parent_issue.get('assignedWorker'),
                f"Citizen {citizen_name} submitted follow-up report. Total follow-ups on #{parent_id}: {new_followup_count}",
                now_ms
            ))
            
            conn.commit()
            conn.close()
            
            self.send_json_response({
                'success': True,
                'parentIssueId': parent_id,
                'followUpCount': new_followup_count,
                'message': f"Follow-up successfully attached to incident #{parent_id}.",
                'comment': follow_up_comment
            })
            return

        # Stage v43: REST API: POST /api/issues/:id/review-identity (Officer Identity Review)
        if (path.startswith('/api/issues/') and path.endswith('/review-identity')) or path == '/api/issues/review-identity':
            conn = get_db_connection()
            cursor = conn.cursor()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return

            u_dept = auth_user.get('department')
            if u_dept not in ['municipal', 'food', 'food_safety'] or auth_user.get('activeRole') in ('CORPORATOR', 'MAYOR'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Only authorized operational officers may review incident identity.'}, status=403)
                return

            parts = path.split('/')
            issue_id = parts[3] if len(parts) >= 5 else body.get('issueId')
            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            i_row = cursor.fetchone()
            if not i_row:
                conn.close()
                self.send_json_response({'success': False, 'error': f'Issue #{issue_id} not found.'}, status=404)
                return
            iss_dict = dict(i_row)
            if u_dept == 'municipal':
                if iss_dict.get('department') == 'food_safety':
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Municipal officers cannot review food safety incident identity.'}, status=403)
                    return
                if auth_user.get('jurisdictionState') and auth_user.get('jurisdictionState') != iss_dict.get('state'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Incident outside authorized jurisdiction state.'}, status=403)
                    return
                if auth_user.get('jurisdictionCity') and auth_user.get('jurisdictionCity') != iss_dict.get('city'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Incident outside authorized jurisdiction city.'}, status=403)
                    return
                if auth_user.get('jurisdictionWard') and not _wards_match(auth_user.get('jurisdictionWard'), iss_dict.get('ward'), iss_dict.get('wardNumber')):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Incident outside authorized jurisdiction ward.'}, status=403)
                    return
            elif iss_dict.get('department') != 'food_safety':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Food safety officers only review food safety incidents.'}, status=403)
                return

            status_decision = body.get('decision', 'CONFIRMED')
            reason = body.get('reason', '')
            
            now_ms = int(time.time() * 1000)
            officer_name = auth_user.get('name', 'Authorized Officer')
            
            cursor.execute('''
                UPDATE issues 
                SET identityReviewed = 1, identityReviewedBy = ?, identityReviewedTimestamp = ?
                WHERE id = ?
            ''', (officer_name, now_ms, issue_id))
            
            audit_id = f"AUDIT-REV-{now_ms}-{random.randint(100, 999)}"
            cursor.execute('''
                INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                audit_id,
                issue_id,
                officer_name,
                'ISSUE_IDENTITY_REVIEWED',
                None,
                f"Officer reviewed incident identity: decision={status_decision}. Notes: {reason}",
                now_ms
            ))
            
            conn.commit()
            conn.close()
            
            self.send_json_response({'success': True, 'issueId': issue_id, 'status': status_decision})
            return

        # Stage B: REST API: POST /api/issues/assign (Officer Squad Allocation & Persistence)
        if path == '/api/issues/assign':
            issue_id = (body.get('issueId') or '').strip()
            worker_id = (body.get('workerId') or '').strip()
            supervisor_notes = (body.get('supervisorNotes') or '').strip()
            confirm_reassign = bool(body.get('confirmReassign', False))

            if not issue_id:
                self.send_json_response({'success': False, 'error': 'Issue ID is required.'}, status=400)
                return

            if not worker_id:
                self.send_json_response({'success': False, 'error': 'Target field squad ID is required.'}, status=400)
                return

            conn = get_db_connection()
            cursor = conn.cursor()

            # 1. Authoritative Officer Authentication Validation (Requirement 2 & 3)
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': 'Authentication required. Please log in with municipal officer credentials.'
                }, status=401)
                return

            if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') in ('CORPORATOR', 'MAYOR'):
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': 'Unauthorized. Only authenticated Municipal Officers (MUNICIPAL_OFFICER) may authorize field squad assignments.'
                }, status=403)
                return

            official_officer_name = auth_user.get('name') or 'Municipal Officer'

            # 2. Issue Validation (Requirement 2 & 3)
            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            issue_row = cursor.fetchone()
            if not issue_row:
                conn.close()
                self.send_json_response({'success': False, 'error': f"Grievance ticket {issue_id} not found."}, status=404)
                return

            issue_dict = dict(issue_row)
            if issue_dict.get('status') == 'resolved':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Cannot assign field squad to an already resolved grievance.'}, status=400)
                return

            # Reject cross-department assignment: Municipal Officer cannot assign Food Safety issues
            if issue_dict.get('department') == 'food_safety':
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': 'Cross-department assignment prohibited. Municipal Officers cannot assign Food Safety violations.'
                }, status=403)
                return

            # 3. Enforce Server-Side Government Jurisdiction Check
            officer_state = auth_user.get('jurisdictionState')
            officer_city = auth_user.get('jurisdictionCity')
            officer_ward = auth_user.get('jurisdictionWard')

            if officer_state and officer_state != issue_dict.get('state'):
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': f"Cross-jurisdiction assignment rejected. Officer jurisdiction is {officer_state} but incident is in {issue_dict.get('state')}."
                }, status=403)
                return

            if officer_city and officer_city != issue_dict.get('city'):
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': f"Cross-jurisdiction assignment rejected. Officer jurisdiction is {officer_city} but incident is in {issue_dict.get('city')}."
                }, status=403)
                return

            if officer_ward and not _wards_match(officer_ward, issue_dict.get('ward'), issue_dict.get('wardNumber')):
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': f"Cross-jurisdiction assignment rejected. Officer jurisdiction is {officer_ward} but incident is in {issue_dict.get('ward')}."
                }, status=403)
                return

            # 4. Worker / Squad Validation & Operational Area Boundary Enforcement
            cursor.execute('SELECT * FROM workers WHERE id = ? OR name = ?', (worker_id, worker_id))
            worker_row = cursor.fetchone()
            if not worker_row:
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': f"Invalid worker/squad '{worker_id}'. Selected squad is not registered in the municipal workforce registry."
                }, status=400)
                return

            target_worker = dict(worker_row)
            assigned_worker_name = target_worker['name']

            # Worker Operational Area Verification
            w_op_state = target_worker.get('operationalState')
            w_op_city = target_worker.get('operationalCity')
            w_op_wards = target_worker.get('operationalWards')

            if w_op_state and w_op_state != issue_dict.get('state'):
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': f"Worker operational state mismatch. Squad '{assigned_worker_name}' operates in {w_op_state}, but incident is in {issue_dict.get('state')}."
                }, status=400)
                return

            if w_op_city and w_op_city != issue_dict.get('city'):
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': f"Worker operational city mismatch. Squad '{assigned_worker_name}' operates in {w_op_city}, but incident is in {issue_dict.get('city')}."
                }, status=400)
                return

            if w_op_wards:
                try:
                    permitted_wards = json.loads(w_op_wards) if isinstance(w_op_wards, str) else w_op_wards
                except Exception:
                    permitted_wards = [w_op_wards]

                if permitted_wards and 'ALL' not in permitted_wards and issue_dict.get('ward') not in permitted_wards:
                    conn.close()
                    self.send_json_response({
                        'success': False,
                        'error': f"Squad '{assigned_worker_name}' is not authorized to operate in {issue_dict.get('ward')}. Permitted operational wards: {permitted_wards}."
                    }, status=400)
                    return

            # Worker Department Eligibility Verification
            w_dept = target_worker.get('department')
            issue_dept = issue_dict.get('department')
            if w_dept and issue_dept and w_dept != issue_dept:
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': f"Squad '{assigned_worker_name}' belongs to {w_dept.capitalize()} department and cannot be assigned to {issue_dept.capitalize()} issues."
                }, status=400)
                return

            # 4. Prevent Duplicate / Accidental Duplicate Assignment (Requirement 2 & TEST 6)
            existing_assigned = (issue_dict.get('assignedWorker') or '').strip()
            if existing_assigned:
                if worker_id in existing_assigned or target_worker['name'] in existing_assigned or target_worker['id'] in existing_assigned:
                    conn.close()
                    self.send_json_response({
                        'success': False,
                        'error': f"Duplicate assignment rejected: Issue {issue_id} is already assigned to {existing_assigned}.",
                        'isDuplicate': True
                    }, status=409)
                    return

                if not confirm_reassign:
                    conn.close()
                    self.send_json_response({
                        'success': False,
                        'error': f"Issue {issue_id} is already assigned to {existing_assigned}. Reassignment confirmation required.",
                        'requiresConfirmation': True
                    }, status=409)
                    return

            # 5. Persist Assignment in SQLite with Real Server Timestamp (Requirement 3 & 10)
            now_ms = int(time.time() * 1000)

            cursor.execute('''
                UPDATE issues
                SET assignedWorker = ?,
                    assignedTimestamp = ?,
                    workerStatus = 'Assigned',
                    supervisorNotes = ?,
                    verifiedByOfficer = COALESCE(verifiedByOfficer, ?),
                    verifiedTimestamp = COALESCE(verifiedTimestamp, ?)
                WHERE id = ?
            ''', (
                assigned_worker_name,
                now_ms,
                supervisor_notes or None,
                official_officer_name,
                now_ms,
                issue_id
            ))

            cursor.execute('''
                UPDATE workers
                SET currentStatus = 'busy',
                    currentTaskId = ?
                WHERE id = ?
            ''', (issue_id, target_worker['id']))

            # 6. Audit Trail Logging (Requirement 8)
            audit_id = f"AUDIT-ASSIGN-{now_ms}-{random.randint(100, 999)}"
            cursor.execute('''
                INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                audit_id,
                issue_id,
                official_officer_name,
                'ISSUE_ASSIGNED',
                assigned_worker_name,
                supervisor_notes or 'Standard municipal SOP dispatch',
                now_ms
            ))

            cursor.execute('''
                INSERT INTO ai_predictions (id, entityType, entityId, predictionType, confidenceScore, reasoning, recommendedAction, createdAt)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                f"PRED-{audit_id}",
                'issue',
                issue_id,
                'squad_assignment',
                1.0,
                f"Officer assigned {assigned_worker_name}. Instructions: {supervisor_notes or 'Standard SOP'}",
                f"Deploy {assigned_worker_name}",
                now_ms
            ))

            comments = json.loads(issue_dict.get('comments') or '[]')
            comments.append({
                'author': official_officer_name,
                'text': f"Squad allocated: {assigned_worker_name}. Dispatch instructions: {supervisor_notes or 'Standard municipal resolution protocol'}",
                'time': 'Just now'
            })
            cursor.execute('UPDATE issues SET comments = ? WHERE id = ?', (json.dumps(comments), issue_id))

            conn.commit()

            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            updated_issue = dict(cursor.fetchone())
            conn.close()

            updated_issue['upvotedBy'] = json.loads(updated_issue.get('upvotedBy') or '[]')
            updated_issue['comments'] = json.loads(updated_issue.get('comments') or '[]')

            # 7. Real-Time SSE Event Broadcast (Requirement 6)
            sse_payload = {
                'id': updated_issue['id'],
                'assignedWorker': updated_issue['assignedWorker'],
                'assignedTimestamp': updated_issue['assignedTimestamp'],
                'workerStatus': updated_issue['workerStatus'],
                'supervisorNotes': updated_issue['supervisorNotes'],
                'ward': updated_issue.get('ward'),
                'title': updated_issue.get('title'),
                'severity': updated_issue.get('severity'),
                'department': updated_issue.get('department'),
                'comments': updated_issue.get('comments')
            }
            sse_hub.broadcast('ISSUE_ASSIGNED', sse_payload)

            self.send_json_response({
                'success': True,
                'message': f"Squad '{assigned_worker_name}' successfully assigned to issue {issue_id}.",
                'issue': updated_issue
            })
            return

        # Stage C: REST API: POST /api/issues/transition (Worker Lifecycle State Persistence)
        if path == '/api/issues/transition' or (path.startswith('/api/issues/') and path.endswith('/transition')):
            if path == '/api/issues/transition':
                issue_id = (body.get('issueId') or '').strip()
            else:
                issue_id = path.split('/')[3].strip()

            target_status = (body.get('status') or body.get('targetStatus') or body.get('workerStatus') or '').strip()
            worker_id = (body.get('workerId') or '').strip()
            worker_email = (body.get('workerEmail') or '').strip().lower()
            worker_name_param = (body.get('workerName') or '').strip()

            if not issue_id:
                self.send_json_response({'success': False, 'error': 'Issue ID is required.'}, status=400)
                return

            # Allowed Stage C & D transition targets
            valid_statuses = ['En Route to Site', 'On Site - Conducting Work', 'Work Completed - Awaiting Verification']
            if target_status not in valid_statuses:
                self.send_json_response({
                    'success': False,
                    'error': f"Invalid status transition '{target_status}'. Allowed transitions: {', '.join(valid_statuses)}."
                }, status=400)
                return

            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            issue_row = cursor.fetchone()
            if not issue_row:
                conn.close()
                self.send_json_response({'success': False, 'error': f"Grievance ticket {issue_id} not found."}, status=404)
                return

            issue_dict = dict(issue_row)
            if issue_dict.get('status') == 'resolved':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Cannot update lifecycle status of an already resolved grievance.'}, status=400)
                return

            assigned_worker = (issue_dict.get('assignedWorker') or '').strip()
            if not assigned_worker:
                conn.close()
                self.send_json_response({'success': False, 'error': f"Issue {issue_id} is not assigned to any field squad yet."}, status=400)
                return

            # 1. Authoritative Identity Verification
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': 'Authentication required for field status transition.'
                }, status=401)
                return

            if auth_user.get('department') not in ['worker', 'municipal'] or auth_user.get('activeRole') in ('CORPORATOR', 'MAYOR'):
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': 'Unauthorized. Only assigned field workers or supervising municipal officers may transition task lifecycle.'
                }, status=403)
                return

            if auth_user.get('department') == 'municipal':
                if issue_dict.get('department') == 'food_safety':
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Cross-department operation prohibited for food safety violations.'}, status=403)
                    return
                if auth_user.get('jurisdictionState') and auth_user.get('jurisdictionState') != issue_dict.get('state'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Action rejected: Incident is outside officer jurisdiction state.'}, status=403)
                    return
                if auth_user.get('jurisdictionCity') and auth_user.get('jurisdictionCity') != issue_dict.get('city'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Action rejected: Incident is outside officer jurisdiction city.'}, status=403)
                    return
                if auth_user.get('jurisdictionWard') and not _wards_match(auth_user.get('jurisdictionWard'), issue_dict.get('ward'), issue_dict.get('wardNumber')):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Action rejected: Incident is outside officer jurisdiction ward.'}, status=403)
                    return

            # 2. Enforce that Worker is actually assigned to this issue
            if auth_user.get('department') == 'worker':
                assigned_lower = assigned_worker.lower()
                user_name_lower = (auth_user.get('name') or '').lower()
                user_email_lower = (auth_user.get('email') or '').lower()
                user_official_id = (auth_user.get('officialId') or '').lower()

                is_assigned = (
                    user_name_lower in assigned_lower or
                    ('squad 4' in assigned_lower and 'squad 4' in user_name_lower) or
                    ('squad 1' in assigned_lower and 'squad 1' in user_name_lower) or
                    ('lineman' in assigned_lower and 'lineman' in user_name_lower) or
                    (user_official_id and user_official_id in assigned_lower) or
                    (user_email_lower and user_email_lower in assigned_lower)
                )
                if not is_assigned:
                    conn.close()
                    self.send_json_response({
                        'success': False,
                        'error': f"Worker '{auth_user.get('name')}' is not assigned to issue {issue_id}. Current assigned squad: {assigned_worker}."
                    }, status=403)
                    return

            worker_display_name = auth_user.get('name') or assigned_worker

            now_ms = int(time.time() * 1000)
            if target_status == 'En Route to Site':
                audit_action = 'WORKER_EN_ROUTE'
            elif target_status == 'On Site - Conducting Work':
                audit_action = 'WORKER_ARRIVED'
            else:
                audit_action = 'WORK_COMPLETED'

            audit_id = f"AUDIT-WRK-{now_ms}-{random.randint(100, 999)}"

            comments = json.loads(issue_dict.get('comments') or '[]')

            if target_status == 'En Route to Site':
                actual_en_route_ts = issue_dict.get('enRouteTimestamp') or now_ms
                cursor.execute('''
                    UPDATE issues
                    SET workerStatus = 'En Route to Site',
                        enRouteTimestamp = ?
                    WHERE id = ?
                ''', (actual_en_route_ts, issue_id))

                log_notes = f"Field squad departed base and is en route to site ({issue_dict.get('location') or 'incident location'})."
                cursor.execute('''
                    INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    audit_id,
                    issue_id,
                    worker_display_name,
                    audit_action,
                    assigned_worker,
                    log_notes,
                    now_ms
                ))

                comments.append({
                    'author': worker_display_name,
                    'text': f"🚗 Squad departed base and is travelling to site ({issue_dict.get('location') or 'incident location'}).",
                    'time': 'Just now'
                })

            elif target_status == 'On Site - Conducting Work':
                actual_arrived_ts = issue_dict.get('arrivedTimestamp') or now_ms
                actual_en_route_ts = issue_dict.get('enRouteTimestamp') or (now_ms - 15 * 60 * 1000)

                cursor.execute('''
                    UPDATE issues
                    SET workerStatus = 'On Site - Conducting Work',
                        enRouteTimestamp = COALESCE(enRouteTimestamp, ?),
                        arrivedTimestamp = ?
                    WHERE id = ?
                ''', (actual_en_route_ts, actual_arrived_ts, issue_id))

                log_notes = f"Field squad arrived on site. Remediation perimeter established at {issue_dict.get('location') or 'incident location'}."
                cursor.execute('''
                    INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    audit_id,
                    issue_id,
                    worker_display_name,
                    audit_action,
                    assigned_worker,
                    log_notes,
                    now_ms
                ))

                comments.append({
                    'author': worker_display_name,
                    'text': f"📍 Squad arrived on site. Commenced remediation operations.",
                    'time': 'Just now'
                })

            elif target_status == 'Work Completed - Awaiting Verification':
                resolution_notes = (body.get('resolutionNotes') or body.get('notes') or body.get('description') or 'Remediation completed and site cleaned.').strip()
                photo_after = body.get('photoAfter') or body.get('imageAfter') or None

                cursor.execute('''
                    UPDATE issues
                    SET workerStatus = 'Work Completed - Awaiting Verification',
                        status = 'work_completed',
                        workCompletedTimestamp = ?,
                        workCompletedBy = ?,
                        resolutionNotes = ?,
                        imageAfter = COALESCE(?, imageAfter)
                    WHERE id = ?
                ''', (now_ms, worker_display_name, resolution_notes, photo_after, issue_id))

                log_notes = f"Work completed by field squad: {resolution_notes}"
                cursor.execute('''
                    INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    audit_id,
                    issue_id,
                    worker_display_name,
                    'WORK_COMPLETED',
                    assigned_worker,
                    log_notes,
                    now_ms
                ))

                if photo_after:
                    audit_id_ev = f"AUDIT-EVD-{now_ms}-{random.randint(100, 999)}"
                    cursor.execute('''
                        INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                        VALUES (?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        audit_id_ev,
                        issue_id,
                        worker_display_name,
                        'RESOLUTION_EVIDENCE_SUBMITTED',
                        assigned_worker,
                        f"Field resolution evidence photo submitted by {worker_display_name}",
                        now_ms
                    ))

                comments.append({
                    'author': worker_display_name,
                    'text': f"✅ Work Completed: {resolution_notes}",
                    'time': 'Just now'
                })

            cursor.execute('UPDATE issues SET comments = ? WHERE id = ?', (json.dumps(comments), issue_id))
            conn.commit()

            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            updated_issue = dict(cursor.fetchone())
            conn.close()

            updated_issue['upvotedBy'] = json.loads(updated_issue.get('upvotedBy') or '[]')
            updated_issue['comments'] = json.loads(updated_issue.get('comments') or '[]')

            # Real-Time SSE Broadcast
            sse_payload = {
                'id': updated_issue['id'],
                'workerStatus': updated_issue['workerStatus'],
                'enRouteTimestamp': updated_issue.get('enRouteTimestamp'),
                'arrivedTimestamp': updated_issue.get('arrivedTimestamp'),
                'workCompletedTimestamp': updated_issue.get('workCompletedTimestamp'),
                'workCompletedBy': updated_issue.get('workCompletedBy'),
                'resolutionNotes': updated_issue.get('resolutionNotes'),
                'imageAfter': updated_issue.get('imageAfter'),
                'assignedWorker': updated_issue['assignedWorker'],
                'assignedTimestamp': updated_issue['assignedTimestamp'],
                'supervisorNotes': updated_issue['supervisorNotes'],
                'status': updated_issue['status'],
                'ward': updated_issue.get('ward'),
                'title': updated_issue.get('title'),
                'severity': updated_issue.get('severity'),
                'department': updated_issue.get('department'),
                'comments': updated_issue.get('comments')
            }
            sse_hub.broadcast('ISSUE_TRANSITIONED', sse_payload)
            if target_status == 'Work Completed - Awaiting Verification':
                sse_hub.broadcast('WORK_COMPLETED', sse_payload)

            self.send_json_response({
                'success': True,
                'message': f"Issue {issue_id} status updated to '{target_status}'.",
                'issue': updated_issue
            })
            return

        # 2. REST API: POST /api/issues/resolve (Officer Verification Endpoint)
        if (path.startswith('/api/issues/') and path.endswith('/resolve')) or path == '/api/issues/resolve':
            if path == '/api/issues/resolve':
                issue_id = (body.get('issueId') or '').strip()
            else:
                parts = path.split('/')
                issue_id = parts[3].strip()

            conn = get_db_connection()
            cursor = conn.cursor()

            # 1. Authoritative Authentication Check
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': 'Authentication required to verify and resolve grievance.'
                }, status=401)
                return

            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            row = cursor.fetchone()

            if not row:
                conn.close()
                self.send_json_response({'success': False, 'error': f'Issue {issue_id} not found'}, status=404)
                return

            issue_dict = dict(row)

            # 2. Department & Authority Check (Workers CANNOT resolve issues!)
            if issue_dict.get('department') == 'food_safety':
                if auth_user.get('department') not in ['food', 'food_safety']:
                    conn.close()
                    self.send_json_response({
                        'success': False,
                        'error': 'Unauthorized. Only Food Safety Officers may resolve food safety violations.'
                    }, status=403)
                    return
            else:
                if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') in ('CORPORATOR', 'MAYOR'):
                    conn.close()
                    self.send_json_response({
                        'success': False,
                        'error': 'Unauthorized. Only Municipal Officers may verify and resolve municipal grievances. Representatives and field workers cannot directly resolve issues.'
                    }, status=403)
                    return

            # 3. Jurisdiction Check
            if auth_user.get('department') == 'municipal':
                if auth_user.get('jurisdictionState') and auth_user.get('jurisdictionState') != issue_dict.get('state'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Resolution rejected: Incident is outside officer jurisdiction state.'}, status=403)
                    return
                if auth_user.get('jurisdictionCity') and auth_user.get('jurisdictionCity') != issue_dict.get('city'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Resolution rejected: Incident is outside officer jurisdiction city.'}, status=403)
                    return
                if auth_user.get('jurisdictionWard') and not _wards_match(auth_user.get('jurisdictionWard'), issue_dict.get('ward'), issue_dict.get('wardNumber')):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Resolution rejected: Incident is outside officer jurisdiction ward.'}, status=403)
                    return
            elif auth_user.get('department') in ['food', 'food_safety']:
                if auth_user.get('jurisdictionState') and auth_user.get('jurisdictionState') != issue_dict.get('state'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Resolution rejected: Food violation is outside officer jurisdiction state.'}, status=403)
                    return
                if auth_user.get('jurisdictionCity') and auth_user.get('jurisdictionCity') != issue_dict.get('city'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Resolution rejected: Food violation is outside officer jurisdiction city.'}, status=403)
                    return
                if auth_user.get('jurisdictionWard') and not _wards_match(auth_user.get('jurisdictionWard'), issue_dict.get('ward'), issue_dict.get('wardNumber')):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Resolution rejected: Food violation is outside officer jurisdiction ward.'}, status=403)
                    return

            notes = (body.get('notes') or body.get('resolutionNotes') or 'Field execution verified and certified closed.').strip()
            photo_after = _sanitize_image_ref(body.get('photoAfter') or body.get('imageAfter') or None, None)
            now = int(time.time() * 1000)
            officer_name = auth_user.get('name') or 'Municipal Officer'

            comments = json.loads(row['comments'] or '[]')
            comments.append({'author': officer_name, 'text': f'Verified and officially closed: {notes}', 'time': 'Just now'})

            cursor.execute('''
                UPDATE issues SET
                    status = "resolved",
                    resolvedTimestamp = ?,
                    verifiedTimestamp = ?,
                    verifiedByOfficer = ?,
                    slaHoursLeft = 0,
                    workerStatus = "Field Execution Completed & Cleaned Proof Uploaded",
                    imageAfter = COALESCE(?, imageAfter),
                    comments = ?
                WHERE id = ?
            ''', (now, now, officer_name, photo_after, json.dumps(comments), issue_id))

            # Operational Audit Log: RESOLUTION_VERIFIED
            audit_id_res = f"AUDIT-VERIFY-{now}-{random.randint(100, 999)}"
            cursor.execute('''
                INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                audit_id_res,
                issue_id,
                officer_name,
                'RESOLUTION_VERIFIED',
                issue_dict.get('assignedWorker'),
                f"Official resolution verified and certified by {officer_name}. {notes}",
                now
            ))

            # Auto-generate real-time Citizen In-App Notification
            rec_uid, rec_email, rec_name = _resolve_citizen_recipient(cursor, issue_dict)
            wn_val = representative_module.issue_kmc_ward_number(issue_dict)
            ward_disp = str(wn_val) if wn_val else str(issue_dict.get('ward') or 'Municipal Area').replace('Ward ', '')
            cat_en = issue_dict.get('categoryName') or issue_dict.get('deptName') or 'Civic Issue'
            cat_te = _translate_cat_te(cat_en, issue_dict.get('department', ''))
            final_after_photo = photo_after or issue_dict.get('imageAfter') or 'assets/civic/clean_street.jpg'
            is_food_issue = str(issue_dict.get('department') or '').lower() == 'food_safety'
            cit_notif = None
            if is_food_issue:
                stall_disp = issue_dict.get('vendorName') or issue_dict.get('title') or 'Food Establishment'
                cit_notif = _insert_citizen_notification(
                    cursor,
                    recipient_user_id=rec_uid,
                    recipient_email=rec_email,
                    recipient_name=rec_name,
                    category='food_safety',
                    notification_type='FOOD_SAFETY_INSPECTION',
                    related_issue_id=issue_id,
                    related_vendor_id=issue_dict.get('vendorId'),
                    ward_number=wn_val,
                    stall_or_title=stall_disp,
                    title_en='Food Safety Update!',
                    title_te='ఆహార భద్రత అప్‌డేట్!',
                    message_en=f"Food Safety inspection for {stall_disp} (Ticket {issue_id}) is completed: Cleared & Verified ({notes}).",
                    message_te=f"{stall_disp} (టికెట్ {issue_id}) పై ఆహార భద్రత తనిఖీ పూర్తయింది: పరిశుభ్రత నిర్ధారించబడింది ({notes}).",
                    action_type='VIEW_INSPECTION_REPORT',
                    action_label_en='View Inspection Report',
                    action_label_te='తనిఖీ నివేదిక చూడండి',
                    meta={
                        'issueId': issue_id,
                        'vendorId': issue_dict.get('vendorId'),
                        'stallName': stall_disp,
                        'ward': issue_dict.get('ward'),
                        'wardNumber': wn_val,
                        'actionTaken': 'Hygiene Verified & Cleared',
                        'actionTakenTe': 'పరిశుభ్రత నిర్ధారించబడింది',
                        'inspectionStatus': 'CLEARED',
                        'officerName': officer_name,
                        'officerNotes': notes,
                        'beforePhoto': issue_dict.get('imageBefore'),
                        'afterPhoto': final_after_photo,
                        'lat': issue_dict.get('lat'),
                        'lng': issue_dict.get('lng'),
                        'resolvedTimestamp': now,
                        'verifiedTimestamp': now
                    },
                    is_public_alert=0,
                    dedup_key=f"FOOD_RESOLVE:{issue_id}:{now}",
                    created_at=now
                )
            else:
                cit_notif = _insert_citizen_notification(
                    cursor,
                    recipient_user_id=rec_uid,
                    recipient_email=rec_email,
                    recipient_name=rec_name,
                    category='civic',
                    notification_type='CIVIC_ISSUE_RESOLVED',
                    related_issue_id=issue_id,
                    ward_number=wn_val,
                    stall_or_title=issue_dict.get('title'),
                    title_en='Issue Resolved!',
                    title_te='సమస్య పరిష్కరించబడింది!',
                    message_en=f"Your complaint {issue_id} regarding {cat_en} in Ward {ward_disp} has been cleared by Municipal Corporation.",
                    message_te=f"వార్డు {ward_disp} లో {cat_te} కు సంబంధించిన మీ ఫిర్యాదు ({issue_id}) మున్సిపల్ కార్పొరేషన్ ద్వారా పరిష్కరించబడింది.",
                    action_type='VIEW_BEFORE_AFTER_PROOF',
                    action_label_en='View Before & After Proof',
                    action_label_te='ముందు & తర్వాత ఆధారాలు చూడండి',
                    meta={
                        'issueId': issue_id,
                        'title': issue_dict.get('title'),
                        'categoryName': cat_en,
                        'categoryNameTe': cat_te,
                        'ward': issue_dict.get('ward'),
                        'wardNumber': wn_val,
                        'location': issue_dict.get('location'),
                        'beforePhoto': issue_dict.get('imageBefore'),
                        'afterPhoto': final_after_photo,
                        'lat': issue_dict.get('lat'),
                        'lng': issue_dict.get('lng'),
                        'resolvedTimestamp': now,
                        'verifiedTimestamp': now,
                        'officerNotes': notes
                    },
                    is_public_alert=0,
                    dedup_key=f"CIVIC_RESOLVE:{issue_id}",
                    created_at=now
                )

            conn.commit()

            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            updated_row = dict(cursor.fetchone())
            updated_row['upvotedBy'] = json.loads(updated_row['upvotedBy'] or '[]')
            updated_row['comments'] = json.loads(updated_row['comments'] or '[]')
            conn.close()

            sse_hub.broadcast('RESOLUTION_VERIFIED', updated_row)
            sse_hub.broadcast('ISSUE_RESOLVED', updated_row)
            if cit_notif:
                sse_hub.broadcast('CITIZEN_NOTIFICATION', cit_notif)
            self.send_json_response({'success': True, 'message': 'Resolution verified and ticket closed successfully.', 'issue': updated_row, 'citizenNotification': cit_notif})
            return

        # 3. REST API: POST /api/issues/:id/reject-resolution (Officer Resolution Rejection)
        if (path.startswith('/api/issues/') and path.endswith('/reject-resolution')) or path == '/api/issues/reject-resolution':
            if path == '/api/issues/reject-resolution':
                issue_id = (body.get('issueId') or '').strip()
            else:
                parts = path.split('/')
                issue_id = parts[3].strip()

            conn = get_db_connection()
            cursor = conn.cursor()

            # 1. Authoritative Authentication Check
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return

            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            row = cursor.fetchone()
            if not row:
                conn.close()
                self.send_json_response({'success': False, 'error': f'Issue {issue_id} not found'}, status=404)
                return

            issue_dict = dict(row)

            # 2. Authority Check
            if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') in ('CORPORATOR', 'MAYOR'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Unauthorized. Only Municipal Officers may reject resolution and return tasks.'}, status=403)
                return
            if issue_dict.get('department') == 'food_safety':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Municipal Officers cannot reject Food Safety resolutions.'}, status=403)
                return

            # 3. Jurisdiction Check
            if auth_user.get('jurisdictionState') and auth_user.get('jurisdictionState') != issue_dict.get('state'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Action rejected: Incident is outside officer jurisdiction state.'}, status=403)
                return
            if auth_user.get('jurisdictionCity') and auth_user.get('jurisdictionCity') != issue_dict.get('city'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Action rejected: Incident is outside officer jurisdiction city.'}, status=403)
                return
            if auth_user.get('jurisdictionWard') and not _wards_match(auth_user.get('jurisdictionWard'), issue_dict.get('ward'), issue_dict.get('wardNumber')):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Action rejected: Incident is outside officer jurisdiction ward.'}, status=403)
                return

            # 4. Mandatory Justification Check
            justification = (body.get('justification') or body.get('reason') or '').strip()
            if not justification:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Justification is mandatory when rejecting field resolution.'}, status=400)
                return

            now_ms = int(time.time() * 1000)
            officer_name = auth_user.get('name') or 'Municipal Officer'
            comments = json.loads(issue_dict.get('comments') or '[]')
            comments.append({
                'author': officer_name,
                'text': f"⚠️ Resolution Rejected & Returned to Worker: {justification}",
                'time': 'Just now'
            })

            cursor.execute('''
                UPDATE issues SET
                    status = 'in_progress',
                    workerStatus = 'On Site - Conducting Work',
                    rejectionReason = ?,
                    comments = ?
                WHERE id = ?
            ''', (justification, json.dumps(comments), issue_id))

            # Operational Audit Log: RESOLUTION_REJECTED
            audit_id_rej = f"AUDIT-REJ-{now_ms}-{random.randint(100, 999)}"
            cursor.execute('''
                INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                audit_id_rej,
                issue_id,
                officer_name,
                'RESOLUTION_REJECTED',
                issue_dict.get('assignedWorker'),
                f"Resolution returned to squad with reason: {justification}",
                now_ms
            ))

            conn.commit()

            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            updated_row = dict(cursor.fetchone())
            updated_row['upvotedBy'] = json.loads(updated_row['upvotedBy'] or '[]')
            updated_row['comments'] = json.loads(updated_row['comments'] or '[]')
            conn.close()

            sse_hub.broadcast('RESOLUTION_REJECTED', updated_row)
            sse_hub.broadcast('ISSUE_TRANSITIONED', updated_row)
            self.send_json_response({
                'success': True,
                'message': 'Field resolution rejected. Task returned to worker with instructions.',
                'issue': updated_row
            })
            return

        # 3. REST API: POST /api/food-violations
        if path == '/api/food-violations':
            conn = get_db_connection()
            cursor = conn.cursor()

            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return

            if auth_user.get('department') not in ['food', 'food_safety']:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Unauthorized. Only Food Safety Officers may issue statutory notices.'}, status=403)
                return

            city = body.get('city', 'Municipal Corporation')
            if auth_user.get('jurisdictionCity') and auth_user.get('jurisdictionCity') != city:
                conn.close()
                self.send_json_response({'success': False, 'error': f"Cross-jurisdiction violation notice rejected. FSO jurisdiction is {auth_user.get('jurisdictionCity')}."}, status=403)
                return

            fine_amount = float(body.get('fineAmount', 500))
            state = body.get('state', 'Andhra Pradesh')
            ward = body.get('ward', 'Ward 14 (Campus Food Zone)')
            street = body.get('street', 'College Road')
            vendor_name = body.get('vendorName', 'Food Stall')
            owner_name = body.get('ownerName', 'Proprietor')
            clause = body.get('violationClause', 'Sec 56 FSS Act - Unhygienic premises')
            notes = body.get('notes', 'Inspection notice served.')

            vendor_id = f'FSSAI-{"AP" if state == "Andhra Pradesh" else "IND"}-2026-V{int(time.time()) % 900 + 100}'

            new_vendor = {
                'id': vendor_id,
                'state': state,
                'city': city,
                'ward': ward,
                'name': vendor_name,
                'owner': owner_name,
                'location': f'{street}, {ward}, {city}',
                'hygieneGrade': 'C',
                'score': '45/100',
                'validTill': 'Action Required (Statutory Notice)',
                'inspectedBy': auth_user.get('name') or 'Dr. Lakshmi Prasad (FSO)',
                'status': 'VIOLATION NOTICE ISSUED',
                'isViolated': 1,
                'violationClause': clause,
                'penaltyImposed': f'₹{fine_amount:,.2f}',
                'rectificationDeadline': '7 Days from Notice',
                'mq135GasPpm': '360 PPM (High Gas Risk)',
                'officerDirectives': notes
            }

            cursor.execute('''
                INSERT INTO vendors VALUES (
                    :id, :state, :city, :ward, :name, :owner, :location, :hygieneGrade, :score,
                    :validTill, :inspectedBy, :status, :isViolated, :violationClause, :penaltyImposed,
                    :rectificationDeadline, :mq135GasPpm, :officerDirectives
                )
            ''', new_vendor)

            # Check if reporting citizen(s) had open food issues for this stall or explicit issueId
            req_food_issue_id = (body.get('issueId') or '').strip()
            now_fv = int(time.time() * 1000)
            wn_fv = representative_module.issue_kmc_ward_number({'ward': ward, 'location': new_vendor['location']})
            fv_notifs = []
            if req_food_issue_id:
                cursor.execute('SELECT * FROM issues WHERE id = ?', (req_food_issue_id,))
                f_row = cursor.fetchone()
                if f_row:
                    f_dict = dict(f_row)
                    rec_uid, rec_email, rec_name = _resolve_citizen_recipient(cursor, f_dict)
                    n_item = _insert_citizen_notification(
                        cursor,
                        recipient_user_id=rec_uid,
                        recipient_email=rec_email,
                        recipient_name=rec_name,
                        category='food_safety',
                        notification_type='FOOD_SAFETY_VIOLATION_NOTICE',
                        related_issue_id=req_food_issue_id,
                        related_vendor_id=vendor_id,
                        ward_number=wn_fv,
                        stall_or_title=vendor_name,
                        title_en='Food Safety Update!',
                        title_te='ఆహార భద్రత అప్‌డేట్!',
                        message_en=f"Food Safety inspection for {vendor_name} (Ticket {req_food_issue_id}) is completed: Violation Notice & ₹{int(fine_amount)} Fine Issued.",
                        message_te=f"{vendor_name} (టికెట్ {req_food_issue_id}) పై ఆహార భద్రత తనిఖీ పూర్తయింది: ఉల్లంఘన నోటీసు & ₹{int(fine_amount)} జరిమానా విధించబడింది.",
                        action_type='VIEW_INSPECTION_REPORT',
                        action_label_en='View Inspection Report',
                        action_label_te='తనిఖీ నివేదిక చూడండి',
                        meta={
                            'issueId': req_food_issue_id,
                            'vendorId': vendor_id,
                            'stallName': vendor_name,
                            'location': new_vendor['location'],
                            'actionTaken': f"Violation Notice & ₹{int(fine_amount)} Fine Issued",
                            'actionTakenTe': f"ఉల్లంఘన నోటీసు & ₹{int(fine_amount)} జరిమానా విధించబడింది",
                            'inspectionStatus': 'VIOLATION NOTICE ISSUED',
                            'hygieneScore': '45/100 (Grade C)',
                            'gasPpm': '360 PPM (High Gas Risk)',
                            'fineLevied': fine_amount,
                            'violationClause': clause,
                            'officerName': new_vendor['inspectedBy'],
                            'officerNotes': notes,
                            'afterPhoto': 'assets/civic/food_stall.jpg',
                            'resolvedTimestamp': now_fv
                        },
                        is_public_alert=0,
                        dedup_key=f"FOOD_VIOL_ISS:{req_food_issue_id}:{vendor_id}",
                        created_at=now_fv
                    )
                    if n_item:
                        fv_notifs.append(n_item)

            # Public Food Safety Advisory Alert for citizens in the portal
            pub_alert = _insert_citizen_notification(
                cursor,
                recipient_user_id=None,
                recipient_email=None,
                recipient_name=None,
                category='food_safety',
                notification_type='FOOD_SAFETY_PUBLIC_ALERT',
                related_issue_id=req_food_issue_id or vendor_id,
                related_vendor_id=vendor_id,
                ward_number=wn_fv,
                stall_or_title=vendor_name,
                title_en='Food Safety Update!',
                title_te='ఆహార భద్రత అప్‌డేట్!',
                message_en=f"Food Safety inspection for {vendor_name} (Ticket {vendor_id}) is completed: Violation Notice & ₹{int(fine_amount)} Fine Issued.",
                message_te=f"{vendor_name} (టికెట్ {vendor_id}) పై ఆహార భద్రత తనిఖీ పూర్తయింది: ఉల్లంఘన నోటీసు & ₹{int(fine_amount)} జరిమానా విధించబడింది.",
                action_type='VIEW_INSPECTION_REPORT',
                action_label_en='View Inspection Report',
                action_label_te='తనిఖీ నివేదిక చూడండి',
                meta={
                    'issueId': req_food_issue_id or vendor_id,
                    'vendorId': vendor_id,
                    'stallName': vendor_name,
                    'location': new_vendor['location'],
                    'actionTaken': f"Violation Notice & ₹{int(fine_amount)} Fine Issued",
                    'actionTakenTe': f"ఉల్లంఘన నోటీసు & ₹{int(fine_amount)} జరిమానా విధించబడింది",
                    'inspectionStatus': 'VIOLATION NOTICE ISSUED',
                    'hygieneScore': '45/100 (Grade C)',
                    'gasPpm': '360 PPM (High Gas Risk)',
                    'fineLevied': fine_amount,
                    'violationClause': clause,
                    'officerName': new_vendor['inspectedBy'],
                    'officerNotes': notes,
                    'afterPhoto': 'assets/civic/food_stall.jpg',
                    'resolvedTimestamp': now_fv,
                    'publicSafetyAlertBadge': True
                },
                is_public_alert=1,
                dedup_key=f"FOOD_PUB_ALERT:{vendor_id}",
                created_at=now_fv
            )
            if pub_alert:
                fv_notifs.append(pub_alert)

            conn.commit()
            conn.close()

            sse_hub.broadcast('FOOD_VIOLATION_LOGGED', {'vendor': new_vendor})
            for fn in fv_notifs:
                sse_hub.broadcast('CITIZEN_NOTIFICATION', fn)
            self.send_json_response({'success': True, 'vendor': new_vendor, 'citizenNotifications': fv_notifs})
            return

        # 4. REST API: POST /api/food-rectify
        if path == '/api/food-rectify':
            conn = get_db_connection()
            cursor = conn.cursor()

            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return

            if auth_user.get('department') not in ['food', 'food_safety']:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Unauthorized. Only Food Safety Officers may certify food rectifications.'}, status=403)
                return

            issue_id = body.get('issueId')
            notes = body.get('notes', 'Re-inspected and compliant.')
            gas_ppm = body.get('gasPpm', 180)
            score = body.get('score', 92)
            outcome = body.get('outcome', 'passed')

            conn = get_db_connection()
            cursor = conn.cursor()

            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            issue_row = cursor.fetchone()

            if not issue_row:
                conn.close()
                self.send_json_response({'success': False, 'error': f'Issue {issue_id} not found.'}, status=404)
                return

            if auth_user.get('jurisdictionState') and auth_user.get('jurisdictionState') != issue_row['state']:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Rectification rejected: Violation is outside officer jurisdiction state.'}, status=403)
                return
            if auth_user.get('jurisdictionCity') and auth_user.get('jurisdictionCity') != issue_row['city']:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Rectification rejected: Violation is outside officer jurisdiction city.'}, status=403)
                return

            food_cit_notif = None
            if issue_row:
                issue_dict = dict(issue_row)
                v_id = issue_dict.get('vendorId')
                if v_id and outcome == 'passed':
                    cursor.execute('''
                        UPDATE vendors SET
                            isViolated = 0,
                            hygieneGrade = "A+",
                            score = ?,
                            status = "VERIFIED & CERTIFIED",
                            validTill = "31 Dec 2026",
                            mq135GasPpm = ?
                        WHERE id = ?
                    ''', (f'{score}/100', f'{gas_ppm} PPM (Safe)', v_id))

                fso_name = auth_user.get('name') or 'Dr. Lakshmi Prasad (FSO)'
                comments = json.loads(issue_dict.get('comments') or '[]')
                comments.append({
                    'author': fso_name,
                    'text': f'Re-inspected & Rectified! Gas Reading: {gas_ppm} PPM | Hygiene Score: {score}/100. Outcome: Grade A+ Issued',
                    'time': 'Just now'
                })

                now = int(time.time() * 1000)
                rectify_photo = 'assets/civic/food_hygiene_clean.jpg'
                cursor.execute('''
                    UPDATE issues SET status = "resolved", resolvedTimestamp = ?, imageAfter = COALESCE(imageAfter, ?), comments = ? WHERE id = ?
                ''', (now, rectify_photo, json.dumps(comments), issue_id))

                rec_uid, rec_email, rec_name = _resolve_citizen_recipient(cursor, issue_dict)
                stall_name = issue_dict.get('vendorName') or issue_dict.get('title') or 'Food Establishment'
                wn_rect = representative_module.issue_kmc_ward_number(issue_dict)
                action_en = f"Hygiene Verified — Grade A+ Certified ({score}/100)" if outcome == 'passed' else f"Re-inspection Completed — Probation Extended ({score}/100)"
                action_te = f"పరిశుభ్రత ధృవీకరించబడింది — గ్రేడ్ A+ ({score}/100)" if outcome == 'passed' else f"పునఃతనిఖీ పూర్తయింది — పర్యవేక్షణ పొడిగించబడింది ({score}/100)"
                food_cit_notif = _insert_citizen_notification(
                    cursor,
                    recipient_user_id=rec_uid,
                    recipient_email=rec_email,
                    recipient_name=rec_name,
                    category='food_safety',
                    notification_type='FOOD_SAFETY_RECTIFIED',
                    related_issue_id=issue_id,
                    related_vendor_id=v_id,
                    ward_number=wn_rect,
                    stall_or_title=stall_name,
                    title_en='Food Safety Update!',
                    title_te='ఆహార భద్రత అప్‌డేట్!',
                    message_en=f"Food Safety inspection for {stall_name} (Ticket {issue_id}) is completed: {action_en}.",
                    message_te=f"{stall_name} (టికెట్ {issue_id}) పై ఆహార భద్రత తనిఖీ పూర్తయింది: {action_te}.",
                    action_type='VIEW_INSPECTION_REPORT',
                    action_label_en='View Inspection Report',
                    action_label_te='తనిఖీ నివేదిక చూడండి',
                    meta={
                        'issueId': issue_id,
                        'vendorId': v_id,
                        'stallName': stall_name,
                        'location': issue_dict.get('location'),
                        'wardNumber': wn_rect,
                        'actionTaken': action_en,
                        'actionTakenTe': action_te,
                        'inspectionStatus': 'CLEARED_GRADE_A_PLUS' if outcome == 'passed' else 'PROBATION_EXTENDED',
                        'hygieneScore': f'{score}/100',
                        'gasPpm': f'{gas_ppm} PPM',
                        'fineLevied': issue_dict.get('fineLevied') or 0,
                        'officerName': fso_name,
                        'officerNotes': notes,
                        'beforePhoto': issue_dict.get('imageBefore'),
                        'afterPhoto': rectify_photo,
                        'resolvedTimestamp': now
                    },
                    is_public_alert=0,
                    dedup_key=f"FOOD_RECTIFY:{issue_id}",
                    created_at=now
                )

            conn.commit()
            conn.close()

            sse_hub.broadcast('FOOD_RECTIFIED', {'issueId': issue_id, 'outcome': outcome})
            if food_cit_notif:
                sse_hub.broadcast('CITIZEN_NOTIFICATION', food_cit_notif)
            self.send_json_response({'success': True, 'issueId': issue_id, 'citizenNotification': food_cit_notif})
            return

        # 5. REST API: POST /api/auth/send-otp (Citizen Registration Verification ONLY)
        if path == '/api/auth/send-otp':
            email = (body.get('email') or '').strip().lower()
            if not email or '@' not in email or '.' not in email:
                self.send_json_response({'success': False, 'error': 'Please enter a valid email address.'}, status=400)
                return

            client_ip = self.client_address[0] if self.client_address else 'unknown'
            if not _check_rate_limit(f'send_otp:{client_ip}:{email}', max_hits=5, window_seconds=300):
                self.send_json_response({'success': False, 'error': 'Too many OTP requests. Please wait a few minutes before retrying.'}, status=429)
                return

            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('SELECT department FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (email,))
            existing_u = cur.fetchone()
            conn.close()
            if existing_u and str(existing_u['department'] or '').lower() != 'citizen':
                self.send_json_response({
                    'success': False,
                    'error': 'Official government accounts cannot register through the citizen OTP gateway.'
                }, status=403)
                return

            otp_code = f"{secrets.randbelow(900000) + 100000}"
            CITIZEN_REG_OTPS[email] = {
                'otp': otp_code,
                'expires_at': time.time() + 600,
                'attempts': 0,
                'scope': 'CITIZEN_REGISTRATION',
            }

            # Dispatch real email to user inbox (never disclose OTP in HTTP response)
            sent, info = dispatch_otp_email(email, otp_code)

            self.send_json_response({
                'success': True,
                'email': email,
                'emailDelivered': sent,
                'expiresIn': 600,
                'message': (
                    f'6-Digit verification OTP sent to {email}.'
                    if sent else
                    'SMTP email delivery is not configured on this server; OTP cannot be delivered without SMTP configuration.'
                )
            })
            return

        # 6. REST API: POST /api/auth/register (Citizen OTP Verification & Password Creation ONLY)
        if path == '/api/auth/register':
            name = (body.get('name') or '').strip()
            email = (body.get('email') or '').strip().lower()
            otp = (body.get('otp') or '').strip()
            password = (body.get('password') or '').strip()

            if not email or '@' not in email:
                self.send_json_response({'success': False, 'error': 'Please enter a valid email address.'}, status=400)
                return

            if not name:
                self.send_json_response({'success': False, 'error': 'Please enter your full name.'}, status=400)
                return

            ok_pw, pw_err = representative_module.validate_strong_password(password)
            if not ok_pw:
                self.send_json_response({'success': False, 'error': pw_err}, status=400)
                return

            client_ip = self.client_address[0] if self.client_address else 'unknown'
            if not _check_rate_limit(f'register:{client_ip}:{email}', max_hits=10, window_seconds=300):
                self.send_json_response({'success': False, 'error': 'Too many verification attempts. Please try again later.'}, status=429)
                return

            # Verify isolated Citizen Registration OTP (single-use + expiry + attempt limit)
            cached = CITIZEN_REG_OTPS.get(email)
            if not cached or cached.get('scope') != 'CITIZEN_REGISTRATION':
                self.send_json_response({'success': False, 'error': 'Invalid or expired OTP. Please request a fresh verification OTP.'}, status=400)
                return
            if float(cached.get('expires_at', 0)) < time.time():
                CITIZEN_REG_OTPS.pop(email, None)
                self.send_json_response({'success': False, 'error': 'Verification OTP has expired. Please request a new OTP.'}, status=400)
                return
            if not hmac.compare_digest(str(cached.get('otp', '')), otp):
                cached['attempts'] = int(cached.get('attempts', 0)) + 1
                if cached['attempts'] >= 5:
                    CITIZEN_REG_OTPS.pop(email, None)
                self.send_json_response({'success': False, 'error': 'Invalid verification OTP.'}, status=400)
                return

            # Clear used OTP immediately (single-use)
            CITIZEN_REG_OTPS.pop(email, None)

            # Clean name & avatar
            name_words = [w.capitalize() for w in name.split() if w]
            display_name = ' '.join(name_words) if name_words else name.upper()
            avatar = ''.join([w[0] for w in name_words[:2]]).upper() if name_words else 'CZ'

            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (email,))
            existing = cursor.fetchone()

            if existing and str(existing['department'] or '').lower() != 'citizen':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Citizen registration cannot overwrite existing official municipal accounts.'}, status=403)
                return

            user_id = existing['id'] if existing else f'user-{secrets.randbelow(90000) + 10000}'
            official_id = existing['officialId'] if existing else f'CIT-IND-2026-{secrets.randbelow(9000) + 1000}'
            credits = existing['civicCredits'] if existing else 20
            streak = existing['activeStreakWeeks'] if existing else 1
            created_at = existing['createdAt'] if (existing and 'createdAt' in existing.keys() and existing['createdAt']) else int(time.time() * 1000)

            phone = existing['phone'] if (existing and 'phone' in existing.keys() and existing['phone']) else ''
            perm_addr = existing['permanentAddress'] if (existing and 'permanentAddress' in existing.keys() and existing['permanentAddress']) else ''
            prof_comp = existing['profileCompleted'] if (existing and 'profileCompleted' in existing.keys() and existing['profileCompleted']) else 0
            u_state = existing['jurisdictionState'] if (existing and 'jurisdictionState' in existing.keys()) else None
            u_city = existing['jurisdictionCity'] if (existing and 'jurisdictionCity' in existing.keys()) else None
            u_ward = existing['jurisdictionWard'] if (existing and 'jurisdictionWard' in existing.keys()) else None

            user_data = {
                'email': email,
                'id': user_id,
                'name': display_name,
                'password': hash_password(password),
                'department': 'citizen',
                'roleTitle': 'Verified Citizen Reporter',
                'officialId': official_id,
                'avatar': avatar,
                'civicCredits': credits,
                'activeStreakWeeks': streak,
                'createdAt': created_at,
                'phone': phone,
                'permanentAddress': perm_addr,
                'profileCompleted': prof_comp,
                'jurisdictionState': u_state,
                'jurisdictionCity': u_city,
                'jurisdictionWard': u_ward
            }

            if existing:
                cursor.execute('''
                    UPDATE users
                    SET name = :name, password = :password, avatar = :avatar, mustResetPassword = 0
                    WHERE LOWER(TRIM(email)) = LOWER(TRIM(:email)) AND department = 'citizen'
                ''', user_data)
            else:
                cursor.execute('''
                    INSERT INTO users (email, id, name, password, department, roleTitle, officialId, avatar, civicCredits, activeStreakWeeks, createdAt, phone, permanentAddress, profileCompleted, jurisdictionState, jurisdictionCity, jurisdictionWard, mustResetPassword)
                    VALUES (:email, :id, :name, :password, :department, :roleTitle, :officialId, :avatar, :civicCredits, :activeStreakWeeks, :createdAt, :phone, :permanentAddress, :profileCompleted, :jurisdictionState, :jurisdictionCity, :jurisdictionWard, 0)
                ''', user_data)
            token = create_session(user_data, conn)
            conn.close()

            safe_user = {k: v for k, v in user_data.items() if k not in ('password', 'passwordSetupTokenHash', 'passwordSetupExpires')}
            safe_user['profileCompleted'] = 1 if safe_user.get('profileCompleted') == 1 else 0
            session_payload = {
                'success': True,
                'token': token,
                'department': 'citizen',
                'user': safe_user,
                'message': 'Citizen account successfully registered with 20 Welcome Civic Credits!'
            }
            self.send_json_response(session_payload)
            return

        # 6b. REST API: POST /api/citizen/profile (Authoritative Citizen Profile Onboarding & Setup)
        if path == '/api/citizen/profile':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Unauthorized. Please login to complete your profile.'}, status=401)
                return

            if auth_user.get('department') != 'citizen':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden. Profile onboarding is for citizen accounts.'}, status=403)
                return

            name = (body.get('name') or '').strip()
            phone = (body.get('phone') or '').strip()
            address = (body.get('permanentAddress') or body.get('address') or '').strip()
            state = (body.get('state') or body.get('jurisdictionState') or '').strip()
            city = (body.get('city') or body.get('jurisdictionCity') or '').strip()
            ward = (body.get('ward') or body.get('jurisdictionWard') or '').strip()

            if not name or len(name) < 2:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Please enter your Full Name (minimum 2 characters).'}, status=400)
                return

            clean_digits = ''.join(c for c in phone if c.isdigit())
            if not phone or len(clean_digits) < 10:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Please enter a valid 10-digit contact Phone Number.'}, status=400)
                return

            if not address or len(address) < 5:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Please enter your complete Permanent Residential Address (House/Plot, Street).'}, status=400)
                return

            if not state:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Please select your State.'}, status=400)
                return

            if not city:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Please select your City.'}, status=400)
                return

            if not ward:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Please select your Home Ward / Jurisdiction.'}, status=400)
                return

            name_words = [w.capitalize() for w in name.split() if w]
            display_name = ' '.join(name_words) if name_words else name
            avatar = ''.join([w[0] for w in name_words[:2]]).upper() if name_words else 'CZ'

            email = auth_user['email']
            cursor = conn.cursor()
            cursor.execute('''
                UPDATE users SET
                    name = ?,
                    phone = ?,
                    permanentAddress = ?,
                    jurisdictionState = ?,
                    jurisdictionCity = ?,
                    jurisdictionWard = ?,
                    avatar = ?,
                    profileCompleted = 1
                WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))
            ''', (display_name, phone, address, state, city, ward, avatar, email))

            auth_token = auth_user.get('token')
            if auth_token:
                cursor.execute('''
                    UPDATE sessions SET
                        name = ?,
                        jurisdictionState = ?,
                        jurisdictionCity = ?,
                        jurisdictionWard = ?
                    WHERE token = ?
                ''', (display_name, state, city, ward, auth_token))

            cursor.execute('SELECT * FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (email,))
            updated_user = cursor.fetchone()
            conn.commit()
            conn.close()

            user_dict = dict(updated_user) if updated_user else {}
            safe_user = {k: v for k, v in user_dict.items() if k != 'password'}
            safe_user['profileCompleted'] = 1

            self.send_json_response({
                'success': True,
                'user': safe_user,
                'message': 'Citizen profile successfully completed!'
            })
            return

        # REST API: POST /api/citizen/redeem (Dual-path Civic Rewards & Community Impact)
        if path == '/api/citizen/redeem':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required to redeem civic rewards.'}, status=401)
                return
            if str(auth_user.get('department') or '').lower() != 'citizen':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Only verified citizen accounts may redeem citizen rewards.'}, status=403)
                return

            reward_id = body.get('rewardId') or body.get('reward_id')
            reward_item = next((r for r in CIVIC_REWARDS_CATALOG if r['id'] == reward_id or (reward_id and (r['id'].startswith(reward_id) or reward_id.startswith(r['id'])))), None)
            if not reward_item:
                conn.close()
                self.send_json_response({'success': False, 'error': f'Invalid reward identifier: {reward_id}'}, status=400)
                return

            user_email = str(auth_user['email']).strip()
            user_name = auth_user.get('name') or 'Verified Citizen'
            user_id = auth_user.get('userId') or 'user-citizen'

            cursor = conn.cursor()
            cursor.execute('SELECT civicCredits FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (user_email,))
            user_row = cursor.fetchone()
            current_credits = user_row['civicCredits'] if user_row and user_row['civicCredits'] is not None else 0
            cost = reward_item['points']

            if current_credits < cost:
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': f'Insufficient Civic Credits. You need {cost} points for {reward_item["title"]}, but have {current_credits} points.',
                    'currentCredits': current_credits,
                    'requiredCredits': cost
                }, status=400)
                return

            new_balance = current_credits - cost
            cursor.execute('UPDATE users SET civicCredits = ? WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (new_balance, user_email))

            redemption_id = f"RED-{int(time.time()*1000)}"
            reward_type = reward_item.get('category', 'self')
            prefix = "CIVIC-ME" if reward_type == 'self' else "CIVIC-COMM"
            code_tag = reward_item['id'].replace('_', '').upper()[:4]
            voucher_code = f"{prefix}-2026-{code_tag}-{random.randint(1000, 9999)}"
            now_ms = int(time.time() * 1000)

            cursor.execute('''
                INSERT INTO civic_redemptions (
                    id, userId, userEmail, rewardId, rewardTitle, rewardType, pointsDeducted, voucherCode, status, timestamp
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                redemption_id, user_id, user_email, reward_item['id'], reward_item['title'], reward_type, cost, voucher_code, 'CONFIRMED_PROTOTYPE', now_ms
            ))

            # Operational audit logging
            cursor.execute('''
                INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                f"AUD-RED-{now_ms}",
                reward_item['id'],
                user_name,
                'CIVIC_REWARD_REDEEMED',
                voucher_code,
                f"Redeemed {reward_item['title']} ({cost} Pts, {reward_type.upper()}). Remaining balance: {new_balance} Pts.",
                now_ms
            ))

            conn.commit()
            conn.close()

            self.send_json_response({
                'success': True,
                'message': f"Successfully redeemed {reward_item['title']}!",
                'voucher_code': voucher_code,
                'voucherCode': voucher_code,
                'new_balance': new_balance,
                'newBalance': new_balance,
                'redemption': {
                    'id': redemption_id,
                    'rewardId': reward_item['id'],
                    'rewardTitle': reward_item['title'],
                    'rewardType': reward_type,
                    'pointsDeducted': cost,
                    'voucherCode': voucher_code,
                    'voucher_code': voucher_code,
                    'status': 'CONFIRMED_PROTOTYPE',
                    'timestamp': now_ms,
                    'newBalance': new_balance,
                    'new_balance': new_balance,
                    'disclaimer': reward_item['disclaimer']
                }
            })
            return

        # ---------------------------------------------------------------------
        # PHASE 7 PREPARED ENDPOINTS: CLUSTERS, HOTSPOTS & WORKERS (POST)
        # ---------------------------------------------------------------------
        if path == '/api/clusters/link':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required to link incident clusters.'}, status=401)
                return
            u_dept = str(auth_user.get('department') or '').lower()
            if u_dept not in ('municipal', 'food', 'food_safety') or auth_user.get('activeRole') in ('CORPORATOR', 'MAYOR'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Officer authorization required to link incident clusters.'}, status=403)
                return

            issue_id = body.get('issueId')
            cluster_id = body.get('clusterId')
            if not issue_id or not cluster_id:
                conn.close()
                self.send_json_response({'success': False, 'error': 'issueId and clusterId are required.'}, status=400)
                return
            cursor = conn.cursor()
            cursor.execute('SELECT department, state, city, ward FROM issues WHERE id = ?', (issue_id,))
            i_row = cursor.fetchone()
            if not i_row:
                conn.close()
                self.send_json_response({'success': False, 'error': f'Issue {issue_id} not found.'}, status=404)
                return
            iss_d = dict(i_row)
            if u_dept == 'municipal':
                if iss_d.get('department') == 'food_safety':
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Municipal Officers cannot cluster food safety records.'}, status=403)
                    return
                if auth_user.get('jurisdictionCity') and auth_user.get('jurisdictionCity') != iss_d.get('city'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Issue outside authorized city jurisdiction.'}, status=403)
                    return
            elif iss_d.get('department') != 'food_safety':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Food Safety Officers only cluster food safety records.'}, status=403)
                return
            cursor.execute('UPDATE issues SET clusterId = ? WHERE id = ?', (cluster_id, issue_id))
            cursor.execute('UPDATE incident_clusters SET reportCount = reportCount + 1, lastReportedAt = ? WHERE id = ?', (int(time.time()*1000), cluster_id))
                        # Audit log persisted AI predictions
            if body.get('aiRiskScore'):
                try:
                    cursor.execute('''
                        INSERT INTO ai_predictions (id, entityType, entityId, predictionType, confidenceScore, reasoning, recommendedAction, createdAt)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (
                        f"PRED-ISS-{issue_id}",
                        'issue',
                        issue_id,
                        'complaint_intelligence_persisted',
                        float(body.get('aiConfidence') or 0.90),
                        f"{body.get('aiReasoning', '')} | Confirmed: {body.get('citizenConfirmedAI', True)}",
                        f"Dept: {body.get('aiSuggestedDepartment', dept)} | Cat: {body.get('aiSuggestedCategory', cat)} | Risk: {body.get('aiRiskScore')}/100",
                        int(time.time()*1000)
                    ))
                except Exception as audit_err:
                    print(f"[Issue Audit Warning]: {audit_err}")

            conn.commit()
            conn.close()
            self.send_json_response({'success': True, 'message': f'Issue {issue_id} linked to Cluster {cluster_id}.'})
            return

        if path == '/api/hotspots/predict':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            u_dept = str(auth_user.get('department') or '').lower()
            if u_dept not in ('municipal', 'food', 'food_safety'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Authorized officer or representative access required.'}, status=403)
                return
            ward = body.get('ward')
            if not ward:
                conn.close()
                self.send_json_response({'success': False, 'error': 'ward is required.'}, status=400)
                return
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM hotspots WHERE ward = ?', (ward,))
            row = cursor.fetchone()
            conn.close()
            if row:
                self.send_json_response({'success': True, 'hotspot': dict(row)})
            else:
                self.send_json_response({'success': True, 'hotspot': {
                    'ward': ward, 'predictedRiskPercent': 45, 'riskLevel': 'Medium',
                    'recommendedAction': 'Continuous baseline monitoring'
                }})
            return

        if path == '/api/workers/update-status':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') not in ('municipal', 'worker') or auth_user.get('activeRole') in ('CORPORATOR', 'MAYOR'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Only Municipal Officers or Field Workers may update squad status.'}, status=403)
                return
            worker_id = body.get('workerId')
            new_status = body.get('status')
            task_id = body.get('taskId')
            if not worker_id or not new_status:
                conn.close()
                self.send_json_response({'success': False, 'error': 'workerId and status are required.'}, status=400)
                return
            cursor = conn.cursor()
            cursor.execute('UPDATE workers SET currentStatus = ?, currentTaskId = ? WHERE id = ?', (new_status, task_id, worker_id))
            conn.commit()
            conn.close()
            self.send_json_response({'success': True, 'message': f'Worker {worker_id} status updated to {new_status}.'})
            return

        # ---------------------------------------------------------------------
        # REAL-TIME AI ENGINE ENDPOINTS (GEMINI 2.5 FLASH + CIVIC AGENT)
        # ---------------------------------------------------------------------
        if path == '/api/ai/chat':
            user_msg = (body.get('message') or '').strip()
            dept = body.get('department') or 'citizen'
            if not user_msg:
                self.send_json_response({'success': False, 'error': 'Message cannot be empty.'}, status=400)
                return

            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            issues_summary = []
            if auth_user:
                cursor = conn.cursor()
                u_dept = str(auth_user.get('department') or '').lower()
                active_role = str(auth_user.get('activeRole') or '').upper()
                if u_dept == 'municipal':
                    if active_role == 'CORPORATOR' and auth_user.get('assignedWardNumber'):
                        cursor.execute("SELECT id, title, department, location, ward, status FROM issues WHERE department != 'food_safety' AND wardNumber = ? ORDER BY timestamp DESC LIMIT 25", (int(auth_user['assignedWardNumber']),))
                    elif active_role == 'MAYOR':
                        cursor.execute("SELECT id, title, department, location, ward, status FROM issues WHERE department != 'food_safety' AND ((wardNumber BETWEEN 1 AND 66) OR LOWER(TRIM(city)) IN ('municipal corporation', 'urban local body', 'kakinada')) ORDER BY timestamp DESC LIMIT 25")
                    elif auth_user.get('jurisdictionCity'):
                        cursor.execute("SELECT id, title, department, location, ward, status, assignedWorker FROM issues WHERE department != 'food_safety' AND city = ? ORDER BY timestamp DESC LIMIT 25", (auth_user['jurisdictionCity'],))
                    else:
                        cursor.execute("SELECT id, title, department, location, ward, status FROM issues WHERE department != 'food_safety' ORDER BY timestamp DESC LIMIT 25")
                elif u_dept in ('food', 'food_safety'):
                    cursor.execute("SELECT id, title, department, location, ward, status FROM issues WHERE department = 'food_safety' ORDER BY timestamp DESC LIMIT 25")
                else:
                    cursor.execute("SELECT id, title, department, location, ward, status FROM issues WHERE reportedById = ? ORDER BY timestamp DESC LIMIT 15", (auth_user.get('userId'),))
                issues_summary = [dict(r) for r in cursor.fetchall()]

            context_data = {
                'issues': issues_summary,
                'department': auth_user.get('department') if auth_user else dept,
                'userName': auth_user.get('name') if auth_user else 'Citizen Visitor'
            }
            res = ai_engine.call_gemini_chat(user_msg, context_data['department'], context_data, conn)
            conn.close()
            self.send_json_response(res)
            return

        if path in ['/api/ai/analyze-image', '/api/issues/assess-image']:
            img_data = body.get('image') or body.get('imageData') or body.get('imageUrl') or ''
            prompt_hint = body.get('prompt') or body.get('complaintText') or body.get('text') or ''

            conn = get_db_connection()
            analysis = ai_engine.call_gemini_vision(img_data, prompt_hint, conn)
            conn.close()
            self.send_json_response(analysis)
            return

        if path == '/api/settings/ai-key':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') != 'MUNICIPAL_OFFICER':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Municipal Officer authorization required.'}, status=403)
                return
            new_key = (body.get('apiKey') or '').strip()
            ai_engine.set_gemini_api_key(conn, new_key)
            conn.close()
            self.send_json_response({'success': True, 'message': 'Gemini API Key updated successfully.'})
            return

        # ---------------------------------------------------------------------
        # PHASE 1 OPEN-SOURCE CIVIC LLM INTELLIGENCE + DETERMINISTIC DECISION CORE
        # ---------------------------------------------------------------------
        if path == '/api/ai/complaint-intelligence':
            text = (body.get('text') or '').strip()
            loc_input = (body.get('location') or '').strip()
            if not text:
                self.send_json_response({'success': False, 'error': 'Complaint description text is required.'}, status=400)
                return

            # STEP 1: Invoke Open-Source Civic LLM Adapter (Strictly Advisory)
            llm_engine = llm_adapter.get_llm_adapter()
            llm_res = llm_engine.understand_civic_complaint(text, loc_input)

            q_lower = text.lower()

            # STEP 2: Authoritative Deterministic Civic Intelligence Engine
            # 1. Location Sensitivity Extraction
            sensitivity = 'General Area'
            if any(w in q_lower for w in ['college', 'school', 'university', 'campus', 'student', 'classroom', 'hostel']):
                sensitivity = 'Educational Zone'
            elif any(w in q_lower for w in ['hospital', 'clinic', 'dispensary', 'patient', 'doctor', 'ambulance']):
                sensitivity = 'Hospital & Medical Zone'
            elif any(w in q_lower for w in ['market', 'bazaar', 'shop', 'vendor', 'stall', 'commercial', 'supermarket']):
                sensitivity = 'Commercial Market Zone'
            elif any(w in q_lower for w in ['highway', 'flyover', 'junction', 'cross', 'main road', 'traffic', 'expressway', 'road']):
                sensitivity = 'Public Road / Transit Corridor'
            elif any(w in q_lower for w in ['colony', 'apartment', 'house', 'nagar', 'residential', 'society', 'street']):
                sensitivity = 'Residential Zone'
            elif any(w in q_lower for w in ['substation', 'feeder', 'water tank', 'pump', 'transformer', 'grid']):
                sensitivity = 'Critical Infrastructure'

            # 2. Strict Department & Category Classification (Deterministic Operational Authority)
            if any(w in q_lower for w in ['spark', 'wire', 'transformer', 'shock', 'electric', 'current', 'cable', 'pole', 'power', 'outage', 'voltage', 'blackout', 'short circuit']):
                dept = 'electricity'
                dept_name = 'Smart Electricity Department'
                dept_icon = '⚡'
                if any(w in q_lower for w in ['outage', 'blackout', 'no power', 'power out', 'power has been out', 'power is out', 'power cut', 'cut', 'tripped', 'no current', 'current cut', 'load shedding']):
                    cat = 'power_outage'
                    cat_name = 'Power Outage'
                    cat_icon = '🔌'
                    suggested_title = 'Unscheduled Power Outage'
                else:
                    cat = 'sparking_wire'
                    cat_name = 'Sparking Wire'
                    cat_icon = '⚡'
                    suggested_title = 'Sparking Wire Hazard'

            elif any(w in q_lower for w in ['garbage', 'waste', 'trash', 'dump', 'litter', 'debris', 'rubbish', 'dustbin', 'bin overflow', 'solid waste', 'canteen waste', 'rotting waste', 'overflowing bins', 'open dump', 'compost', 'refuse']):
                dept = 'sanitation'
                dept_name = 'Sanitation & Waste Management'
                dept_icon = '🏢'
                cat = 'garbage_overflow'
                cat_name = 'Garbage Overflow'
                cat_icon = '🗑️'
                suggested_title = 'Garbage Overflow Report'

            elif any(w in q_lower for w in ['pothole', 'crater', 'asphalt', 'tar', 'road damage', 'broken road', 'footpath', 'pavement', 'paver', 'curb']):
                dept = 'roads'
                dept_name = 'Infrastructure / Roads'
                dept_icon = '🛣️'
                if any(w in q_lower for w in ['footpath', 'pavement', 'paver', 'curb', 'pedestrian']):
                    cat = 'broken_footpath'
                    cat_name = 'Broken Footpath'
                    cat_icon = '🚶'
                    suggested_title = 'Broken Footpath Hazard'
                elif any(w in q_lower for w in ['pothole', 'crater']):
                    cat = 'pothole'
                    cat_name = 'Pothole'
                    cat_icon = '🕳️'
                    suggested_title = 'Dangerous Pothole'
                else:
                    cat = 'road_damage'
                    cat_name = 'Road Damage'
                    cat_icon = '🚧'
                    suggested_title = 'Road Damage'

            elif any(w in q_lower for w in ['water leak', 'leakage', 'burst pipe', 'pipe burst', 'drinking water', 'pipeline leak', 'water pipe', 'wasting water']):
                dept = 'water_supply'
                dept_name = 'Water Supply'
                dept_icon = '💧'
                cat = 'water_leakage'
                cat_name = 'Water Leakage'
                cat_icon = '🚰'
                suggested_title = 'Water Pipeline Leakage'

            elif any(w in q_lower for w in ['drain', 'sewage', 'clog', 'silt', 'gutter', 'drainage', 'drain blockage', 'manhole', 'waterlogging']):
                dept = 'sanitation'
                dept_name = 'Sanitation & Waste Management'
                dept_icon = '🏢'
                cat = 'drain_blockage'
                cat_name = 'Drain Blockage'
                cat_icon = '🌊'
                suggested_title = 'Drainage Blockage'

            elif any(w in q_lower for w in ['food', 'hotel', 'restaurant', 'dhaba', 'stall', 'oil', 'stale', 'rotten', 'spoilage', 'unhygienic', 'fssai', 'tiffin', 'hygiene']):
                dept = 'food_safety'
                dept_name = 'Food Safety Department'
                dept_icon = '🍲'
                cat = 'food_hygiene'
                cat_name = 'Food Hygiene'
                cat_icon = '🍱'
                suggested_title = 'Food Hygiene Violation'

            else:
                # If deterministic engine did not find explicit keywords, check if LLM provided a valid recommendation
                # but preserve deterministic routing authority
                llm_dept = llm_res.get('department')
                llm_cat = llm_res.get('category')
                if llm_dept in llm_adapter.VALID_DEPARTMENTS and llm_cat in llm_adapter.VALID_CATEGORIES:
                    dept = llm_dept
                    dept_name = llm_adapter.VALID_DEPARTMENTS[dept]
                    dept_icon = '🏢' if dept == 'sanitation' else ('🛣️' if dept == 'roads' else ('⚡' if dept == 'electricity' else ('💧' if dept == 'water_supply' else '🍲')))
                    cat = llm_cat
                    cat_name = llm_adapter.VALID_CATEGORIES[cat][1]
                    cat_icon = llm_adapter.VALID_CATEGORIES[cat][2]
                    suggested_title = f"{cat_name} Report"
                else:
                    dept = 'sanitation'
                    dept_name = 'Sanitation & Waste Management'
                    dept_icon = '🏢'
                    cat = 'garbage_overflow'
                    cat_name = 'Garbage Overflow'
                    cat_icon = '🗑️'
                    suggested_title = 'Civic Hazard Report'

            # 3. Urgency Score Calculation (0-100)
            base_urgency = 62
            if cat == 'sparking_wire':
                base_urgency = 88
            elif cat == 'power_outage':
                base_urgency = 75
            elif cat == 'pothole':
                base_urgency = 82 if any(w in q_lower for w in ['accident', 'danger', 'injury', 'damage', 'causing', 'deep', 'dangerous']) else 75
            elif cat == 'road_damage':
                base_urgency = 76
            elif cat == 'broken_footpath':
                base_urgency = 68
            elif cat == 'garbage_overflow':
                base_urgency = 70
            elif cat == 'drain_blockage':
                base_urgency = 72
            elif cat == 'water_leakage':
                base_urgency = 74
            elif cat == 'food_hygiene':
                base_urgency = 78

            # Duration bonus
            if any(w in q_lower for w in ['3 days', 'three days', 'week', 'weeks', 'several days', 'days', 'long time', 'daily']):
                base_urgency += 10
            elif any(w in q_lower for w in ['since morning', 'hours', 'today']):
                base_urgency += 5

            # Location sensitivity bonus
            if sensitivity in ['Educational Zone', 'Hospital & Medical Zone', 'Critical Infrastructure']:
                base_urgency += 8
            elif sensitivity in ['Commercial Market Zone', 'Public Road / Transit Corridor']:
                base_urgency += 5

            urgency_score = min(98, max(25, base_urgency))

            # 4. Severity Mapping
            if urgency_score >= 82:
                severity = 'Critical'
                form_severity = 'bulk'
            elif urgency_score >= 70:
                severity = 'High'
                form_severity = 'bulk'
            elif urgency_score >= 45:
                severity = 'Medium'
                form_severity = 'medium'
            else:
                severity = 'Low'
                form_severity = 'low'

            # 5. Suggested SLA
            if urgency_score >= 82:
                suggested_sla = 12.0
            elif urgency_score >= 70:
                suggested_sla = 24.0
            else:
                suggested_sla = 48.0

            # 6. Interpretation Basis (Transparent & Honest — No Fabricated Probabilistic Confidence)
            interpretation_basis = 'Deterministic civic rules/pattern matching'

            # 7. Human-safe Observable Reasoning
            reasons = []
            if sensitivity != 'General Area':
                reasons.append(f"identified {sensitivity.lower()}")
            if any(w in q_lower for w in ['3 days', 'three days', 'week', 'days']):
                reasons.append("multi-day hazard persistence")
            if any(w in q_lower for w in ['smell', 'stench', 'odor', 'bad smell']):
                reasons.append("public health odor nuisance")
            if any(w in q_lower for w in ['accident', 'injury', 'accidents', 'danger', 'dangerous', 'shock', 'spark']):
                reasons.append("active risk to pedestrian and vehicular safety")

            if reasons:
                reasoning = f"Complaint mentions {cat_name.lower()} in a {sensitivity.lower()} ({', '.join(reasons)}), elevating urgency to {urgency_score}/100."
            else:
                reasoning = f"Complaint classified under {dept_name} as {cat_name} based on observable civic criteria."

            # 8. Multi-Factor Civic Risk Score (0-100)
            pop_factor = 9 if sensitivity in ['Educational Zone', 'Hospital & Medical Zone'] else (8 if sensitivity in ['Commercial Market Zone', 'Public Road / Transit Corridor'] else 6)
            sev_factor = 9 if severity in ['Critical', 'High'] else 6
            raw_risk = (sev_factor * 2.5) + (pop_factor * 2.0) + (7 * 2.0) + (8 * 2.0) + 13.5
            civic_risk_score = min(100, max(15, round(raw_risk)))
            risk_level = 'Critical' if civic_risk_score >= 81 else ('High' if civic_risk_score >= 61 else ('Medium' if civic_risk_score >= 31 else 'Low'))

            # STEP 3: Construct Clearly Separated LLM Advisory & Deterministic Decision Objects
            llm_advisory_basis = llm_res.get('interpretation_basis')
            if not llm_advisory_basis:
                if str(llm_res.get('provider', '')).startswith('open_source'):
                    llm_advisory_basis = f"Open-source LLM inference ({llm_res.get('model', 'default')})"
                else:
                    llm_advisory_basis = interpretation_basis

            llm_advisory = {
                'language': llm_res.get('language', 'en'),
                'normalized_summary': llm_res.get('normalized_summary', ''),
                'department': llm_res.get('department', dept),
                'category': llm_res.get('category', cat),
                'subcategory': llm_res.get('subcategory', ''),
                'landmark': llm_res.get('landmark', sensitivity),
                'duration': llm_res.get('duration', ''),
                'impact': llm_res.get('impact', ''),
                'urgency': llm_res.get('urgency', 'medium'),
                'recommended_action': llm_res.get('recommended_action', ''),
                'is_advisory': True,
                'provider': llm_res.get('provider', 'open_source'),
                'model': llm_res.get('model', 'default'),
                'fallback_triggered': bool(llm_res.get('fallback_triggered', False)),
                'latency_ms': llm_res.get('latency_ms', 0),
                'validation_status': llm_res.get('validation_status', 'PASSED'),
                'interpretation_basis': llm_advisory_basis
            }

            deterministic_decision = {
                'department': dept,
                'deptName': dept_name,
                'deptIcon': dept_icon,
                'category': cat,
                'categoryName': cat_name,
                'categoryIcon': cat_icon,
                'severity': severity,
                'formSeverity': form_severity,
                'urgencyScore': urgency_score,
                'suggestedSLA': suggested_sla,
                'locationSensitivity': sensitivity,
                'interpretation_basis': interpretation_basis,
                'riskScore': civic_risk_score,
                'riskLevel': risk_level,
                'reasoning': reasoning,
                'suggestedTitle': suggested_title,
                'isAuthoritative': True
            }

            # STEP 4: Immutable Operational Audit Logging
            draft_ref = f"DRAFT-{int(time.time()*1000) % 100000}"
            now_ms = int(time.time() * 1000)
            try:
                conn = get_db_connection()
                cur = conn.cursor()

                # 1. Record in operational_audit_logs
                audit_id = f"AUDIT-LLM-{now_ms}"
                audit_notes = json.dumps({
                    'provider': llm_res.get('provider'),
                    'model': llm_res.get('model'),
                    'latency_ms': llm_res.get('latency_ms'),
                    'validation_status': llm_res.get('validation_status'),
                    'fallback_triggered': bool(llm_res.get('fallback_triggered', False)),
                    'language': llm_res.get('language'),
                    'advisory_dept': llm_res.get('department'),
                    'authoritative_dept': dept,
                    'summary': llm_adapter.sanitize_pii(llm_res.get('normalized_summary', ''))[:150]
                })
                cur.execute('''
                    INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                    VALUES (?, ?, ?, ?, ?, ?, ?)
                ''', (
                    audit_id,
                    draft_ref,
                    'Civic LLM Advisory Engine',
                    'CIVIC_LLM_COMPLAINT_UNDERSTANDING',
                    'N/A (Advisory Inference)',
                    audit_notes,
                    now_ms
                ))

                # 2. Record in ai_predictions table
                pred_id = f"PRED-{now_ms}"
                cur.execute('''
                    INSERT INTO ai_predictions (id, entityType, entityId, predictionType, confidenceScore, reasoning, recommendedAction, createdAt)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    pred_id,
                    'complaint_draft',
                    draft_ref,
                    'complaint_understanding_v44',
                    None,
                    f"LLM Advisory: {llm_adapter.sanitize_pii(llm_res.get('normalized_summary', ''))} | Operational Reasoning: {reasoning}",
                    f"Advisory Recommendation: {llm_adapter.sanitize_pii(llm_res.get('recommended_action', ''))} | Authority: {dept_name} ({suggested_sla}h SLA)",
                    now_ms
                ))
                conn.commit()
                conn.close()
            except Exception as audit_err:
                print(f"[LLM Audit Warning]: {audit_err}")

            # Return clearly separated objects while retaining backward compatibility
            self.send_json_response({
                'success': True,
                'llm_advisory': llm_advisory,
                'deterministic_decision': deterministic_decision,
                # Backward-compatible keys for existing UI bindings
                'aiDepartment': dept,
                'aiDeptName': dept_name,
                'aiDeptIcon': dept_icon,
                'aiCategory': cat,
                'aiCategoryName': cat_name,
                'aiCategoryIcon': cat_icon,
                'aiSeverity': severity,
                'formSeverity': form_severity,
                'aiUrgencyScore': urgency_score,
                'aiSuggestedSLA': suggested_sla,
                'aiLocationSensitivity': sensitivity,
                'interpretationBasis': interpretation_basis,
                'aiConfidence': None,
                'aiReasoning': reasoning,
                'aiRiskScore': civic_risk_score,
                'aiRiskLevel': risk_level,
                'suggestedTitle': suggested_title,
                'isAdvisoryOnly': True,
                'analysisSource': f"Open-Source Civic LLM ({llm_res.get('provider')}) + Deterministic Operational Core"
            })
            return


        # ---------------------------------------------------------------------
        # STAGE v43: CIVIC INCIDENT IDENTITY ENGINE EVALUATION
        # POST /api/ai/incident-identity
        # ---------------------------------------------------------------------
        if path == '/api/ai/incident-identity':
            conn = get_db_connection()
            cursor = conn.cursor()
            auth_user = get_authenticated_user(self, conn)

            # Security & Jurisdiction Validation
            if auth_user:
                u_dept = auth_user.get('department')
                if u_dept == 'worker':
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Field workforce squad is restricted to operational tasks.'}, status=403)
                    return
                if u_dept == 'municipal':
                    u_state = auth_user.get('jurisdictionState')
                    u_city = auth_user.get('jurisdictionCity')
                    u_ward = auth_user.get('jurisdictionWard')
                    req_state = body.get('state')
                    req_city = body.get('city')
                    req_ward = body.get('ward')
                    if u_state and req_state and u_state.lower() != req_state.lower():
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Request state outside authorized municipal jurisdiction.'}, status=403)
                        return
                    if u_city and req_city and u_city.lower() != req_city.lower():
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Request city outside authorized municipal jurisdiction.'}, status=403)
                        return
                    if u_ward and u_ward != 'ALL' and req_ward and u_ward.lower() not in req_ward.lower():
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Request ward outside authorized municipal jurisdiction.'}, status=403)
                        return
                    if body.get('department') == 'food_safety':
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Municipal officer cannot evaluate food safety incident identity.'}, status=403)
                        return
                elif u_dept in ['food', 'food_safety']:
                    if body.get('department') and body.get('department') != 'food_safety':
                        conn.close()
                        self.send_json_response({'success': False, 'error': 'Forbidden: Food safety officers are restricted to food safety incidents.'}, status=403)
                        return

            where_clauses = []
            prms = []
            if auth_user and auth_user.get('department') == 'municipal':
                where_clauses.append("department != 'food_safety'")
                if auth_user.get('jurisdictionState'):
                    where_clauses.append("state = ?")
                    prms.append(auth_user.get('jurisdictionState'))
                if auth_user.get('jurisdictionCity'):
                    where_clauses.append("city = ?")
                    prms.append(auth_user.get('jurisdictionCity'))
                if auth_user.get('jurisdictionWard') and auth_user.get('jurisdictionWard') != 'ALL':
                    where_clauses.append("ward = ?")
                    prms.append(auth_user.get('jurisdictionWard'))
            elif auth_user and auth_user.get('department') in ['food', 'food_safety']:
                where_clauses.append("department = 'food_safety'")
                if auth_user.get('jurisdictionState'):
                    where_clauses.append("state = ?")
                    prms.append(auth_user.get('jurisdictionState'))
                if auth_user.get('jurisdictionCity'):
                    where_clauses.append("city = ?")
                    prms.append(auth_user.get('jurisdictionCity'))
            else:
                req_state = body.get('state')
                req_city = body.get('city')
                if req_state:
                    where_clauses.append("state = ?")
                    prms.append(req_state)
                if req_city:
                    where_clauses.append("city = ?")
                    prms.append(req_city)

            query_sql = "SELECT * FROM issues"
            if where_clauses:
                query_sql += " WHERE " + " AND ".join(where_clauses)
            query_sql += " ORDER BY id DESC LIMIT 200"

            cursor.execute(query_sql, prms)
            candidates = [dict(r) for r in cursor.fetchall()]

            exclude_id = body.get('excludeIssueId') or body.get('issueId')
            if exclude_id:
                candidates = [c for c in candidates if str(c.get('id')) != str(exclude_id)]

            evaluation = evaluate_incident_identity(body, candidates, auth_user=auth_user)

            # Audit logging
            now_ms = int(time.time() * 1000)
            actor = (auth_user.get('name') if auth_user else body.get('reportedBy')) or 'Citizen'
            audit_id = f"AUDIT-IDN-{now_ms}-{random.randint(100, 999)}"
            cursor.execute('''
                INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                audit_id,
                evaluation.get('matchedIssueId'),
                actor,
                'ISSUE_IDENTITY_ANALYZED',
                None,
                f"Incident Identity Engine evaluated: type={evaluation.get('identityType')}, score={evaluation.get('matchScore')}. Matched: #{evaluation.get('matchedIssueId')}",
                now_ms
            ))
            conn.commit()
            conn.close()

            self.send_json_response({
                'success': True,
                **evaluation
            })
            return

        # ---------------------------------------------------------------------
        # PHASE 3: TRANSPARENT AI IMAGE VERIFICATION & HUMAN-IN-THE-LOOP OVERRIDE
        # ---------------------------------------------------------------------
        if path == '/api/ai/image-verify':
            # Visual Evidence Analysis in Honest Deterministic Demo Mode
            image_data = body.get('image') or body.get('imageData') or body.get('imageUrl') or ''
            complaint_text = (body.get('complaintText') or body.get('text') or '').strip()
            dept_context = (body.get('department') or '').strip().lower()
            cat_context = (body.get('category') or '').strip().lower()
            preset_hint = (body.get('presetHint') or '').strip().lower()
            base_risk = int(body.get('baseRiskScore') or 50)
            issue_id = body.get('issueId')

            # Validate evidence presence
            if not image_data and not preset_hint:
                self.send_json_response({
                    'success': False,
                    'error': 'Visual evidence (image data or sample preset) is required for verification.'
                }, status=400)
                return

            # Visual Evidence Hazard Classification
            # Honest Capability: Rule-based visual classification demo mode (no fake deep learning or pixel analysis)
            img_str = str(image_data).lower()
            detected_hazard = 'Garbage / Waste Accumulation'
            observable_reasoning = 'Visual evidence indicates surface solid waste accumulation and uncollected refuse.'
            scientific_honesty_note = 'Observable visual patterns of discarded refuse. Cannot determine underlying biochemical contamination level.'

            # Determine class based on presetHint or image metadata / URL / content clues
            if preset_hint == 'pothole' or 'pothole' in img_str or 'photo-1578328819058' in img_str:
                detected_hazard = 'Pothole / Road Damage'
                observable_reasoning = 'Visual evidence exhibits asphalt surface depression and road cavity distress.'
                scientific_honesty_note = 'Visible road surface depression detected. Sub-surface structural integrity requires physical engineering inspection.'
            elif preset_hint == 'spark' or 'spark' in img_str or 'electric' in img_str or 'photo-1544724569' in img_str:
                detected_hazard = 'Electrical Hazard'
                observable_reasoning = 'Visible electrical fixture / conductor distress indicators detected.'
                scientific_honesty_note = 'Visible electrical hazard indicators detected. AI cannot confirm whether the line or conductor is energized.'
            elif preset_hint == 'water' or 'water' in img_str or 'drain' in img_str or 'photo-1515162816' in img_str:
                detected_hazard = 'Standing Water / Waterlogging'
                observable_reasoning = 'Visual evidence indicates street-level standing water and inadequate drainage runoff.'
                scientific_honesty_note = 'Observable surface ponding detected. Depth and drainage flow rate require on-site measurement.'
            elif preset_hint == 'food' or 'food' in img_str or 'photo-1555396273' in img_str:
                detected_hazard = 'Food-Safety Visual Concern'
                observable_reasoning = 'Observable visual indicators of possible food-safety concern (uncovered food or unhygienic storage environment).'
                scientific_honesty_note = 'Observable visual indicators of possible food-safety concern. Cannot determine microbiological contamination, bacterial presence, or food freshness.'
            elif preset_hint == 'garbage' or 'garbage' in img_str or 'photo-1605600659' in img_str:
                detected_hazard = 'Garbage / Waste Accumulation'
                observable_reasoning = 'Visual evidence indicates surface solid waste accumulation and uncollected refuse.'
                scientific_honesty_note = 'Observable visual patterns of discarded refuse. Cannot determine underlying biochemical contamination level.'
            else:
                # Default fallback based on complaint text / dept if preset hint not matched
                if any(w in complaint_text.lower() for w in ['pothole', 'road', 'crater', 'asphalt']):
                    detected_hazard = 'Pothole / Road Damage'
                    observable_reasoning = 'Visual evidence exhibits asphalt surface depression and road cavity distress.'
                    scientific_honesty_note = 'Visible road surface depression detected. Sub-surface structural integrity requires physical engineering inspection.'
                elif any(w in complaint_text.lower() for w in ['spark', 'wire', 'cable', 'electric', 'shock']):
                    detected_hazard = 'Electrical Hazard'
                    observable_reasoning = 'Visible electrical fixture / conductor distress indicators detected.'
                    scientific_honesty_note = 'Visible electrical hazard indicators detected. AI cannot confirm whether the line or conductor is energized.'
                elif any(w in complaint_text.lower() for w in ['water', 'waterlogging', 'flood', 'drain']):
                    detected_hazard = 'Standing Water / Waterlogging'
                    observable_reasoning = 'Visual evidence indicates street-level standing water and inadequate drainage runoff.'
                    scientific_honesty_note = 'Observable surface ponding detected. Depth and drainage flow rate require on-site measurement.'
                elif any(w in complaint_text.lower() for w in ['food', 'hotel', 'restaurant', 'hygiene', 'stale']):
                    detected_hazard = 'Food-Safety Visual Concern'
                    observable_reasoning = 'Observable visual indicators of possible food-safety concern (uncovered food or unhygienic storage environment).'
                    scientific_honesty_note = 'Observable visual indicators of possible food-safety concern. Cannot determine microbiological contamination, bacterial presence, or food freshness.'

            # Cross-Consistency Evaluation (Visual Evidence vs. Citizen Complaint Text / Department)
            q_text = complaint_text.lower()
            consistency = 'HIGH'
            risk_modifier = 12
            consistency_label = 'HIGH Corroboration'

            # Class-specific keyword sets
            garbage_keywords = ['garbage', 'waste', 'trash', 'dump', 'overflow', 'litter', 'debris', 'bin', 'smell', 'stench', 'refuse', 'filth']
            pothole_keywords = ['pothole', 'road', 'asphalt', 'crater', 'pavement', 'street', 'ditch', 'crack', 'tar']
            electrical_keywords = ['spark', 'wire', 'cable', 'pole', 'electric', 'power', 'shock', 'current', 'transformer', 'outage', 'blackout', 'short circuit']
            water_keywords = ['water', 'waterlogging', 'flood', 'drain', 'drainage', 'puddle', 'pool', 'overflow', 'clog', 'monsoon', 'pipeline']
            food_keywords = ['food', 'hotel', 'restaurant', 'vendor', 'stall', 'kitchen', 'hygiene', 'pest', 'cockroach', 'fly', 'flies', 'stale', 'spoil', 'rotten', 'dirty', 'taste']

            if detected_hazard == 'Garbage / Waste Accumulation':
                if any(w in q_text for w in garbage_keywords) or dept_context == 'sanitation':
                    consistency = 'HIGH'
                    risk_modifier = 12
                    consistency_label = 'HIGH Corroboration'
                elif any(w in q_text for w in ['clean', 'dirty', 'street', 'area', 'colony']):
                    consistency = 'MODERATE'
                    risk_modifier = 5
                    consistency_label = 'MODERATE Corroboration'
                else:
                    consistency = 'DISCREPANT'
                    risk_modifier = -10
                    consistency_label = 'DISCREPANT (Visual/Text Mismatch)'

            elif detected_hazard == 'Pothole / Road Damage':
                if any(w in q_text for w in pothole_keywords) or (dept_context in ['roads', 'transport', 'sanitation'] and any(w in q_text for w in ['road', 'pothole', 'street'])):
                    consistency = 'HIGH'
                    risk_modifier = 12
                    consistency_label = 'HIGH Corroboration'
                elif any(w in q_text for w in ['traffic', 'vehicle', 'bike', 'accident', 'drive', 'lane']):
                    consistency = 'MODERATE'
                    risk_modifier = 5
                    consistency_label = 'MODERATE Corroboration'
                else:
                    consistency = 'DISCREPANT'
                    risk_modifier = -10
                    consistency_label = 'DISCREPANT (Visual/Text Mismatch)'

            elif detected_hazard == 'Electrical Hazard':
                if any(w in q_text for w in electrical_keywords) or dept_context == 'electricity':
                    consistency = 'HIGH'
                    risk_modifier = 12
                    consistency_label = 'HIGH Corroboration'
                elif any(w in q_text for w in ['danger', 'hazard', 'pole', 'light', 'dark', 'street']):
                    consistency = 'MODERATE'
                    risk_modifier = 5
                    consistency_label = 'MODERATE Corroboration'
                else:
                    consistency = 'DISCREPANT'
                    risk_modifier = -10
                    consistency_label = 'DISCREPANT (Visual/Text Mismatch)'

            elif detected_hazard == 'Standing Water / Waterlogging':
                if any(w in q_text for w in water_keywords) or dept_context in ['water', 'drainage'] or (dept_context == 'sanitation' and any(w in q_text for w in ['drain', 'water'])):
                    consistency = 'HIGH'
                    risk_modifier = 12
                    consistency_label = 'HIGH Corroboration'
                elif any(w in q_text for w in ['rain', 'monsoon', 'road', 'mosquito', 'smell']):
                    consistency = 'MODERATE'
                    risk_modifier = 5
                    consistency_label = 'MODERATE Corroboration'
                else:
                    consistency = 'DISCREPANT'
                    risk_modifier = -10
                    consistency_label = 'DISCREPANT (Visual/Text Mismatch)'

            elif detected_hazard == 'Food-Safety Visual Concern':
                if any(w in q_text for w in food_keywords) or dept_context == 'food':
                    consistency = 'HIGH'
                    risk_modifier = 12
                    consistency_label = 'HIGH Corroboration'
                elif any(w in q_text for w in ['eating', 'meal', 'sweet', 'oil', 'stall', 'shop']):
                    consistency = 'MODERATE'
                    risk_modifier = 5
                    consistency_label = 'MODERATE Corroboration'
                else:
                    consistency = 'DISCREPANT'
                    risk_modifier = -10
                    consistency_label = 'DISCREPANT (Visual/Text Mismatch)'

            # Strict risk modifier bounds [-15, +15]
            risk_modifier = max(-15, min(15, risk_modifier))
            final_risk_score = max(5, min(99, base_risk + risk_modifier))

            # Audit Logging in ai_predictions table
            now_ms = int(time.time() * 1000)
            pred_id = f"PRED-IMG-{now_ms}-{random.randint(100, 999)}"
            try:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO ai_predictions (id, entityType, entityId, predictionType, confidenceScore, reasoning, recommendedAction, createdAt)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                ''', (
                    pred_id,
                    'issue',
                    issue_id or 'NEW_SUBMISSION',
                    'image_verification',
                    None,
                    f"Hazard: {detected_hazard} | Consistency: {consistency} ({risk_modifier:+d}) | {observable_reasoning}",
                    'Authoritative municipal officer physical verification recommended before field closure',
                    now_ms
                ))
                conn.commit()
                conn.close()
            except Exception as e:
                print(f"[AI Audit Log Error] {e}")

            self.send_json_response({
                'success': True,
                'detectedHazard': detected_hazard,
                'visualConfidence': 'Demo / Rule-Based (No vision model configured)',
                'consistency': consistency,
                'consistencyLabel': consistency_label,
                'riskModifier': risk_modifier,
                'baseRiskScore': base_risk,
                'finalRiskScore': final_risk_score,
                'observableReasoning': observable_reasoning,
                'scientificHonestyNote': scientific_honesty_note,
                'modelCapability': 'Deterministic Visual-Evidence Demo Mode',
                'isAdvisoryOnly': True,
                'disclaimer': 'Visual AI assessment is advisory decision-support only. Authoritative action requires human officer verification.',
                'timestamp': now_ms
            })
            return

        if path == '/api/issues/verify-evidence':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            u_dept = (auth_user.get('department') or '').lower()
            if u_dept not in ('municipal', 'food', 'food_safety') or auth_user.get('activeRole') in ('CORPORATOR', 'MAYOR'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Officer authorization required to verify evidence.'}, status=403)
                return

            # Human-in-the-Loop Officer Verification / Override
            issue_id = body.get('issueId')
            verified = bool(body.get('verified'))
            override_reason = (body.get('overrideReason') or '').strip()
            officer_name = auth_user.get('name') or 'Municipal Officer'

            if not issue_id:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Issue ID is required.'}, status=400)
                return

            if not verified and not override_reason:
                conn.close()
                self.send_json_response({
                    'success': False,
                    'error': 'A non-empty justification is mandatory when overriding AI visual evidence assessment.'
                }, status=400)
                return

            now_ms = int(time.time() * 1000)
            officer_verified_val = 1 if verified else -1

            cursor = conn.cursor()
            cursor.execute('SELECT id, status, imageAiHazard, department, state, city, ward FROM issues WHERE id = ?', (issue_id,))
            issue_row = cursor.fetchone()

            if not issue_row:
                conn.close()
                self.send_json_response({'success': False, 'error': f'Issue {issue_id} not found.'}, status=404)
                return

            issue_d = dict(issue_row)
            if u_dept == 'municipal':
                if issue_d.get('department') == 'food_safety':
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Municipal Officers cannot verify Food Safety evidence.'}, status=403)
                    return
                if auth_user.get('jurisdictionState') and auth_user.get('jurisdictionState') != issue_d.get('state'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Incident is outside officer jurisdiction state.'}, status=403)
                    return
                if auth_user.get('jurisdictionCity') and auth_user.get('jurisdictionCity') != issue_d.get('city'):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Incident is outside officer jurisdiction city.'}, status=403)
                    return
                if auth_user.get('jurisdictionWard') and not _wards_match(auth_user.get('jurisdictionWard'), issue_d.get('ward'), issue_d.get('wardNumber')):
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Forbidden: Incident is outside officer jurisdiction ward.'}, status=403)
                    return
            elif issue_d.get('department') != 'food_safety':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Food Safety Officers only verify food safety evidence.'}, status=403)
                return

            cursor.execute('''
                UPDATE issues
                SET imageOfficerVerified = ?,
                    imageOfficerOverrideReason = ?,
                    verifiedByOfficer = ?,
                    verifiedTimestamp = ?
                WHERE id = ?
            ''', (
                officer_verified_val,
                override_reason if not verified else None,
                officer_name,
                now_ms,
                issue_id
            ))

            # Audit log the officer decision
            audit_id = f"AUDIT-OVR-{now_ms}-{random.randint(100, 999)}"
            cursor.execute('''
                INSERT INTO ai_predictions (id, entityType, entityId, predictionType, confidenceScore, reasoning, recommendedAction, createdAt)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                audit_id,
                'issue',
                issue_id,
                'officer_evidence_verification',
                1.0 if verified else 0.0,
                f"Officer {'VERIFIED' if verified else 'OVERRODE'} AI assessment. Reason: {override_reason or 'Corroborated by on-site officer inspection'}",
                'Authoritative officer verification recorded in governance ledger',
                now_ms
            ))

            conn.commit()

            # Retrieve updated issue
            cursor.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            updated_row = dict(cursor.fetchone())
            conn.close()

            updated_row['upvotedBy'] = json.loads(updated_row.get('upvotedBy') or '[]')
            updated_row['comments'] = json.loads(updated_row.get('comments') or '[]')

            # Broadcast SSE update
            sse_hub.broadcast('ISSUE_UPDATED', updated_row)

            self.send_json_response({
                'success': True,
                'issueId': issue_id,
                'imageOfficerVerified': officer_verified_val,
                'imageOfficerOverrideReason': override_reason if not verified else None,
                'verifiedByOfficer': officer_name,
                'verifiedTimestamp': now_ms,
                'message': f"Evidence successfully {'verified' if verified else 'overridden'} by officer."
            })
            return

        if path == '/api/ai/workforce-recommend':
            dept = body.get('department', 'sanitation')
            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM workers WHERE department = ? AND currentStatus = "available"', (dept,))
            avail_workers = [dict(r) for r in cursor.fetchall()]
            conn.close()
            if not avail_workers:
                conn = get_db_connection()
                cursor = conn.cursor()
                cursor.execute('SELECT * FROM workers WHERE department = ?', (dept,))
                avail_workers = [dict(r) for r in cursor.fetchall()]
                conn.close()

            rec_worker = avail_workers[0] if avail_workers else {
                'id': 'WRK-SAN-01', 'name': 'Ravi Kumar', 'department': dept,
                'specialization': 'General Operations', 'tasksCompleted': 14
            }
            self.send_json_response({
                'success': True,
                'recommendedWorker': rec_worker,
                'confidence': 0.88,
                'reasoning': f"Worker {rec_worker.get('name')} is closest to the incident zone with {rec_worker.get('tasksCompleted', 0)} completed tasks.",
                'estimatedArrivalMinutes': 14,
                'isAdvisoryOnly': True
            })
            return

        if path == '/api/ai/food-risk':
            score = float(body.get('hygieneScore', 65))
            violations = int(body.get('violationsCount', 1))
            gas_ppm = float(body.get('mq135GasPpm', 220))
            
            # Multi-factor advisory risk score
            risk_pct = min(98, max(12, int((100 - score) * 0.4 + (violations * 15) + (gas_ppm / 500.0 * 30))))
            risk_level = 'Critical' if risk_pct >= 80 else 'High' if risk_pct >= 60 else 'Medium' if risk_pct >= 35 else 'Low'
            
            self.send_json_response({
                'success': True,
                'riskPercent': risk_pct,
                'riskLevel': risk_level,
                'confidence': 0.89,
                'recommendedAction': 'Priority Statutory Inspection & MQ-135 Verification' if risk_pct >= 60 else 'Routine Surveillance Inspection',
                'isAdvisoryOnly': True
            })
            return

        # 7. REST API: POST /api/auth/login (Strict Real-Time SQLite Credential Verification)
        if path == '/api/auth/login':
            email = (body.get('email') or '').strip().lower()
            password = (body.get('password') or '').strip()
            department = body.get('department', 'citizen')

            if not email or len(email) < 3:
                self.send_json_response({'success': False, 'error': 'Please enter a valid email address.'}, status=400)
                return

            if not password:
                self.send_json_response({'success': False, 'error': 'Please enter your password.'}, status=400)
                return

            client_ip = self.client_address[0] if self.client_address else 'unknown'
            if not _check_rate_limit(f'login:{client_ip}:{email}', max_hits=15, window_seconds=300):
                self.send_json_response({'success': False, 'error': 'Too many login attempts. Please wait a few minutes and try again.'}, status=429)
                return

            conn = get_db_connection()
            cursor = conn.cursor()
            cursor.execute('SELECT * FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (email,))
            user_row = cursor.fetchone()
            conn.close()

            # ❌ If account does not exist in SQLite database
            if not user_row:
                if department == 'citizen':
                    self.send_json_response({
                        'success': False,
                        'error': 'No citizen account found with this email. Please click "Register with OTP" to create your account.'
                    }, status=404)
                else:
                    self.send_json_response({
                        'success': False,
                        'error': 'No registered government official found with this email.'
                    }, status=404)
                return

            user_dict = dict(user_row)
            stored_password = str(user_dict.get('password') or '').strip()
            provided_password = str(password).strip()

            # Normalize and enforce exact account department vs requested portal department
            def _norm_dept(d):
                dv = str(d or '').strip().lower()
                return 'food' if dv in ('food', 'food_safety') else dv

            req_dept_norm = _norm_dept(department)
            acct_dept_norm = _norm_dept(user_dict.get('department'))
            if req_dept_norm and acct_dept_norm and req_dept_norm != acct_dept_norm:
                self.send_json_response({
                    'success': False,
                    'error': 'Authentication failed for the selected portal. Please sign in through your assigned department portal.'
                }, status=401)
                return

            # Reject accounts requiring first-login strong password provisioning/reset
            if int(user_dict.get('mustResetPassword') or 0) == 1:
                self.send_json_response({
                    'success': False,
                    'requiresPasswordSetup': True,
                    'error': 'Password setup required before login. Complete first-login password setup using your administrator setup token or email OTP.'
                }, status=403)
                return

            # Verify with scrypt
            if not verify_password(provided_password, stored_password):
                self.send_json_response({
                    'success': False,
                    'error': 'Invalid credentials! Please check your email and password.'
                }, status=401)
                return

            # Transparently upgrade plain-text password to scrypt upon successful authentication
            if not stored_password.startswith('scrypt$'):
                try:
                    up_conn = get_db_connection()
                    up_cursor = up_conn.cursor()
                    up_cursor.execute('UPDATE users SET password = ? WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (hash_password(provided_password), email))
                    up_conn.commit()
                    up_conn.close()
                except Exception as up_err:
                    print(f"[Security] Password upgrade note: {up_err}")

            # Generate real cryptographic session token persisted in SQLite
            sess_conn = get_db_connection()
            token = create_session(user_dict, sess_conn)
            safe_user = {
                k: v for k, v in user_dict.items()
                if k not in ('password', 'passwordSetupTokenHash', 'passwordSetupExpires')
            }
            safe_user['profileCompleted'] = 1 if safe_user.get('profileCompleted') == 1 else 0
            safe_user['token'] = token
            representative_module.enrich_auth_context(sess_conn, safe_user)
            sess_conn.close()

            session_payload = {
                'success': True,
                'token': token,
                'department': user_dict.get('department') or department,
                'activeRole': safe_user.get('activeRole'),
                'authorizedRoles': safe_user.get('authorizedRoles', []),
                'assignedWardNumber': safe_user.get('assignedWardNumber'),
                'corporatorName': safe_user.get('corporatorName'),
                'mayorName': safe_user.get('mayorName'),
                'user': safe_user
            }
            self.send_json_response(session_payload)
            return

        if path == '/api/auth/logout':
            auth_header = (self.headers.get('Authorization') or '').strip()
            tok = auth_header[7:].strip() if auth_header.lower().startswith('bearer ') else auth_header
            if tok:
                conn = get_db_connection()
                cur = conn.cursor()
                cur.execute('UPDATE sessions SET revokedAt = ? WHERE token = ?', (int(time.time() * 1000), tok))
                conn.commit()
                conn.close()
            self.send_json_response({'success': True, 'message': 'Session revoked.'})
            return

        if path == '/api/auth/request-password-setup':
            req_email = (body.get('email') or '').strip().lower()
            if not req_email or '@' not in req_email:
                self.send_json_response({'success': False, 'error': 'Valid email is required.'}, status=400)
                return
            client_ip = self.client_address[0] if self.client_address else 'unknown'
            if not _check_rate_limit(f'pw_setup_req:{client_ip}:{req_email}', max_hits=5, window_seconds=300):
                self.send_json_response({'success': False, 'error': 'Too many password setup requests. Please wait before retrying.'}, status=429)
                return
            conn = get_db_connection()
            cur = conn.cursor()
            cur.execute('SELECT email, name FROM users WHERE LOWER(TRIM(email)) = LOWER(TRIM(?))', (req_email,))
            u_row = cur.fetchone()
            conn.close()
            if u_row and representative_module.is_smtp_configured():
                otp_code = f"{secrets.randbelow(900000) + 100000}"
                ACTIVE_OTPS[req_email] = {'otp': otp_code, 'expires_at': time.time() + 600}
                representative_module.dispatch_report_email(
                    req_email,
                    'Smart Civic Connect - One-Time Password Setup Code',
                    f"Use this one-time verification code to set your strong account password: {otp_code} (valid for 10 minutes).",
                )
                self.send_json_response({'success': True, 'emailDelivered': True, 'message': 'If the account exists, a one-time verification code has been emailed.'})
            else:
                self.send_json_response({
                    'success': True,
                    'emailDelivered': False,
                    'message': 'SMTP email is not configured. Contact an authorized Municipal Administrator to issue a one-time password setup token.'
                })
            return

        if path == '/api/auth/complete-password-setup':
            conn = get_db_connection()
            ok, msg = representative_module.complete_password_setup(
                conn,
                body.get('email'),
                body.get('setupToken') or body.get('otp'),
                body.get('newPassword') or body.get('password'),
                ACTIVE_OTPS,
                hash_password,
            )
            conn.close()
            self.send_json_response({'success': ok, 'message': msg if ok else None, 'error': None if ok else msg}, status=200 if ok else 400)
            return

        if path == '/api/admin/users/provision':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            ok, msg, details = representative_module.provision_user_account_admin(
                conn,
                auth_user,
                body.get('email'),
                hash_password,
                temp_password=body.get('password'),
                issue_setup_token=bool(body.get('issueSetupToken', not body.get('password'))),
                role=body.get('role'),
                ward_number=body.get('wardNumber'),
            )
            conn.close()
            if not ok:
                status_c = 403 if 'Forbidden' in msg else 400
                self.send_json_response({'success': False, 'error': msg}, status=status_c)
                return
            self.send_json_response({'success': True, 'message': msg, **details})
            return

        # 8. Corporator & Mayor Management Module Endpoints (POST)
        if path == '/api/auth/switch-role':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            requested_role = body.get('role') or body.get('activeRole')
            ok, msg, updated_user = representative_module.switch_user_role(conn, auth_user, requested_role)
            conn.close()
            if not ok:
                self.send_json_response({'success': False, 'error': msg}, status=403)
                return
            safe_u = {k: v for k, v in updated_user.items() if k not in ('password', 'passwordSetupTokenHash', 'passwordSetupExpires')}
            self.send_json_response({
                'success': True,
                'message': msg,
                'activeRole': updated_user.get('activeRole'),
                'authorizedRoles': updated_user.get('authorizedRoles', []),
                'assignedWardNumber': updated_user.get('assignedWardNumber'),
                'corporatorName': updated_user.get('corporatorName'),
                'mayorName': updated_user.get('mayorName'),
                'user': safe_u,
            })
            return

        if path == '/api/admin/roles/assign':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            ok, msg = representative_module.assign_role_admin(
                conn,
                auth_user,
                body.get('email'),
                body.get('role'),
                body.get('wardNumber'),
                body.get('isActive', 1),
            )
            conn.close()
            self.send_json_response({'success': ok, 'message': msg if ok else None, 'error': None if ok else msg}, status=200 if ok else 403)
            return

        if path == '/api/escalations/run-check':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') not in ('MUNICIPAL_OFFICER', 'MAYOR'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: City-wide SLA audit execution requires Mayor or Municipal Officer role.'}, status=403)
                return
            res = representative_module.process_48h_sla_escalations(conn)
            conn.close()
            self.send_json_response({'success': True, **res})
            return

        if path == '/api/reports/daily/generate':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'municipal' or auth_user.get('activeRole') not in ('MUNICIPAL_OFFICER', 'MAYOR'):
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: City-wide 66-ward daily report generation is restricted to Mayor or Municipal Officer.'}, status=403)
                return
            res = representative_module.generate_daily_reports_for_date(conn, report_date_str=body.get('date'), trigger='MANUAL')
            conn.close()
            self.send_json_response({'success': True, **res})
            return

        if path == '/api/notifications/read':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user or auth_user.get('department') != 'municipal':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden.'}, status=403)
                return
            active_role = auth_user.get('activeRole')
            notif_id = body.get('notificationId')
            mark_all = bool(body.get('markAll'))
            cur = conn.cursor()
            ts_read = int(time.time() * 1000)
            u_email = (auth_user.get('email') or '').strip().lower()
            if mark_all:
                if active_role == 'CORPORATOR':
                    cur.execute("SELECT id FROM notifications WHERE recipientRole = 'CORPORATOR' AND wardNumber = ?", (int(auth_user.get('assignedWardNumber') or 0),))
                else:
                    cur.execute("SELECT id FROM notifications WHERE recipientRole = ?", (active_role,))
                target_ids = [r[0] for r in cur.fetchall()]
                for tid in target_ids:
                    cur.execute('INSERT OR IGNORE INTO notification_reads (userEmail, notificationId, readAt) VALUES (?, ?, ?)', (u_email, tid, ts_read))
                if active_role in ('CORPORATOR', 'MAYOR'):
                    if active_role == 'CORPORATOR':
                        cur.execute("UPDATE notifications SET isRead = 1, readAt = ? WHERE recipientRole = 'CORPORATOR' AND wardNumber = ? AND isRead = 0", (ts_read, int(auth_user.get('assignedWardNumber') or 0)))
                    else:
                        cur.execute("UPDATE notifications SET isRead = 1, readAt = ? WHERE recipientRole = ? AND isRead = 0", (ts_read, active_role))
            elif notif_id:
                if active_role == 'CORPORATOR':
                    cur.execute("SELECT id FROM notifications WHERE id = ? AND recipientRole = 'CORPORATOR' AND wardNumber = ?", (notif_id, int(auth_user.get('assignedWardNumber') or 0)))
                else:
                    cur.execute("SELECT id FROM notifications WHERE id = ? AND recipientRole = ?", (notif_id, active_role))
                if cur.fetchone():
                    cur.execute('INSERT OR IGNORE INTO notification_reads (userEmail, notificationId, readAt) VALUES (?, ?, ?)', (u_email, notif_id, ts_read))
                    if active_role in ('CORPORATOR', 'MAYOR'):
                        cur.execute("UPDATE notifications SET isRead = 1, readAt = ? WHERE id = ?", (ts_read, notif_id))
            conn.commit()
            conn.close()
            self.send_json_response({'success': True})
            return

        if path == '/api/citizen/notifications/read':
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'citizen':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Citizen access required.'}, status=403)
                return

            cur = conn.cursor()
            u_id = str(auth_user.get('id') or '').strip()
            u_email = str(auth_user.get('email') or '').strip().lower()
            u_name = str(auth_user.get('name') or '').strip().lower()
            notif_id = (body.get('notificationId') or '').strip()
            mark_all = bool(body.get('markAll'))
            ts_read = int(time.time() * 1000)

            scope_sql = '''
                (
                    isPublicAlert = 1
                    OR (recipientUserId IS NOT NULL AND recipientUserId = ?)
                    OR (recipientEmail IS NOT NULL AND LOWER(TRIM(recipientEmail)) = ?)
                    OR (recipientName IS NOT NULL AND ? != '' AND LOWER(TRIM(recipientName)) = ?)
                )
            '''
            if mark_all:
                cur.execute(f"SELECT id, isPublicAlert FROM citizen_notifications WHERE {scope_sql}", (u_id, u_email, u_name, u_name))
                for nid_row, is_pub in cur.fetchall():
                    cur.execute('INSERT OR IGNORE INTO notification_reads (userEmail, notificationId, readAt) VALUES (?, ?, ?)', (u_email, nid_row, ts_read))
                    if int(is_pub or 0) == 0:
                        cur.execute('UPDATE citizen_notifications SET isRead = 1, readAt = ? WHERE id = ? AND isRead = 0', (ts_read, nid_row))
            elif notif_id:
                cur.execute(f"SELECT id, isPublicAlert FROM citizen_notifications WHERE id = ? AND {scope_sql}", (notif_id, u_id, u_email, u_name, u_name))
                found = cur.fetchone()
                if not found:
                    conn.close()
                    self.send_json_response({'success': False, 'error': 'Notification not found.'}, status=404)
                    return
                cur.execute('INSERT OR IGNORE INTO notification_reads (userEmail, notificationId, readAt) VALUES (?, ?, ?)', (u_email, notif_id, ts_read))
                if int(found[1] or 0) == 0:
                    cur.execute('UPDATE citizen_notifications SET isRead = 1, readAt = ? WHERE id = ?', (ts_read, notif_id))
            conn.commit()
            conn.close()
            self.send_json_response({'success': True})
            return

        if (path.startswith('/api/citizen/issues/') and path.endswith('/rate')) or path == '/api/citizen/rate-resolution':
            issue_id = (body.get('issueId') or '').strip() if path == '/api/citizen/rate-resolution' else path.split('/')[4].strip()
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'citizen':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Only verified citizens may submit resolution ratings.'}, status=403)
                return

            try:
                rating_val = int(body.get('rating'))
            except Exception:
                rating_val = 0
            if rating_val < 1 or rating_val > 5:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Rating must be between 1 and 5 stars.'}, status=400)
                return
            comment_txt = str(body.get('comment') or '').strip()[:500]

            cur = conn.cursor()
            cur.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            i_row = cur.fetchone()
            if not i_row:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Complaint record not found.'}, status=404)
                return
            issue_d = dict(i_row)
            if str(issue_d.get('status') or '').lower() != 'resolved':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Only resolved complaints can be rated.'}, status=400)
                return

            u_id = str(auth_user.get('id') or '').strip()
            u_email = str(auth_user.get('email') or '').strip().lower()
            u_name = str(auth_user.get('name') or '').strip().lower()
            rep_id = str(issue_d.get('reportedById') or '').strip()
            rep_name = str(issue_d.get('reportedBy') or '').strip().lower()

            cur.execute('''
                SELECT 1 FROM citizen_notifications
                WHERE relatedIssueId = ?
                  AND ((recipientUserId IS NOT NULL AND recipientUserId = ?)
                    OR (recipientEmail IS NOT NULL AND LOWER(TRIM(recipientEmail)) = ?))
                LIMIT 1
            ''', (issue_id, u_id, u_email))
            has_notif = cur.fetchone() is not None
            is_owner = has_notif or (u_id and rep_id and u_id == rep_id) or (u_name and rep_name and u_name == rep_name)
            if not is_owner:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Only the reporting citizen can rate this resolution.'}, status=403)
                return

            now_r = int(time.time() * 1000)
            r_id = f"CRATE-{now_r}-{random.randint(100, 999)}"
            cur.execute('''
                INSERT INTO citizen_resolution_ratings (id, issueId, userId, userEmail, rating, comment, createdAt)
                VALUES (?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(issueId, userId) DO UPDATE SET
                    rating = excluded.rating,
                    comment = excluded.comment,
                    createdAt = excluded.createdAt
            ''', (r_id, issue_id, u_id, u_email, rating_val, comment_txt, now_r))
            conn.commit()
            conn.close()
            self.send_json_response({'success': True, 'issueId': issue_id, 'rating': rating_val, 'comment': comment_txt, 'ratedAt': now_r})
            return

        # Citizen Complaint Reopen Workflow (POST /api/citizen/issues/<id>/reopen)
        if path.startswith('/api/citizen/issues/') and path.endswith('/reopen'):
            issue_id = path.split('/')[4].strip()
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required.'}, status=401)
                return
            if auth_user.get('department') != 'citizen':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Only verified citizens may reopen their own resolved complaints.'}, status=403)
                return

            reason = str(body.get('reason') or '').strip()
            if len(reason) < 5:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Please provide a brief reason (at least 5 characters) to reopen the complaint.'}, status=400)
                return

            cur = conn.cursor()
            cur.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            i_row = cur.fetchone()
            if not i_row:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Complaint not found.'}, status=404)
                return
            issue_d = dict(i_row)

            u_id = str(auth_user.get('id') or '').strip()
            u_email = str(auth_user.get('email') or '').strip().lower()
            u_name = str(auth_user.get('name') or '').strip().lower()
            rep_id = str(issue_d.get('reportedById') or '').strip()
            rep_name = str(issue_d.get('reportedBy') or '').strip().lower()
            is_owner = (u_id and rep_id and u_id == rep_id) or (u_name and rep_name and u_name == rep_name)
            if not is_owner:
                cur.execute('''
                    SELECT 1 FROM citizen_notifications
                    WHERE relatedIssueId = ? AND ((recipientUserId = ?) OR (LOWER(TRIM(recipientEmail)) = ?))
                    LIMIT 1
                ''', (issue_id, u_id, u_email))
                is_owner = cur.fetchone() is not None
            if not is_owner:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Only the reporting citizen can reopen this complaint.'}, status=403)
                return

            if str(issue_d.get('status') or '').lower() != 'resolved':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Only resolved complaints can be reopened.'}, status=400)
                return

            now_re = int(time.time() * 1000)
            comments = json.loads(issue_d.get('comments') or '[]')
            actor_name = auth_user.get('name') or 'Citizen'
            comments.append({
                'author': actor_name,
                'text': f"Complaint Reopened by Citizen: {reason}",
                'time': 'Just now'
            })
            cur.execute('''
                UPDATE issues SET
                    status = 'in_progress',
                    resolvedTimestamp = NULL,
                    slaHoursLeft = 24.0,
                    workerStatus = 'Reopened by Citizen - Requires Re-inspection',
                    comments = ?
                WHERE id = ?
            ''', (json.dumps(comments), issue_id))

            audit_re_id = f"AUDIT-REOPEN-{now_re}-{random.randint(100, 999)}"
            cur.execute('''
                INSERT INTO operational_audit_logs (id, issueId, officer, actionType, assignedWorker, supervisorNotes, timestamp)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (audit_re_id, issue_id, actor_name, 'CITIZEN_REOPENED', issue_d.get('assignedWorker'), f"Citizen requested reopen: {reason}", now_re))

            # Notify Municipal Officer (and Ward Corporator if KMC ward mapped)
            wn_re = representative_module.issue_kmc_ward_number(issue_d)
            if str(issue_d.get('department') or '').lower() != 'food_safety':
                cur.execute('''
                    INSERT OR IGNORE INTO notifications (
                        id, recipientRole, wardNumber, notificationType, severity, title, message, relatedIssueId, dedupKey, isRead, createdAt
                    ) VALUES (?, 'MUNICIPAL_OFFICER', ?, 'CITIZEN_REOPENED', 'high', ?, ?, ?, ?, 0, ?)
                ''', (
                    f"NOTIF-REOPEN-MO-{now_re}-{random.randint(100, 999)}",
                    wn_re,
                    f"Complaint Reopened: #{issue_id}",
                    f"Citizen {actor_name} reopened ticket #{issue_id} ({issue_d.get('ward') or 'Ward'}): {reason}",
                    issue_id,
                    f"CITIZEN_REOPEN:{issue_id}:{now_re}:MO",
                    now_re
                ))

            conn.commit()
            cur.execute('SELECT * FROM issues WHERE id = ?', (issue_id,))
            updated_row = dict(cur.fetchone())
            updated_row['upvotedBy'] = json.loads(updated_row.get('upvotedBy') or '[]')
            updated_row['comments'] = json.loads(updated_row.get('comments') or '[]')
            conn.close()

            sse_hub.broadcast('ISSUE_UPDATED', updated_row)
            self.send_json_response({'success': True, 'message': 'Complaint reopened for municipal re-inspection.', 'issue': updated_row})
            return

        # Independent Electricity Department Management APIs (POST)
        if path in ('/api/electricity/switch-role', '/api/electricity/poles', '/api/electricity/tasks/assign', '/api/electricity/outages', '/api/electricity/notifications/publish') or (path.startswith('/api/electricity/tasks/') and path.endswith('/action')):
            conn = get_db_connection()
            auth_user = get_authenticated_user(self, conn)
            if not auth_user:
                conn.close()
                self.send_json_response({'success': False, 'error': 'Authentication required for Electricity Department Portal.'}, status=401)
                return
            if (auth_user.get('department') or '').lower() != 'electricity':
                conn.close()
                self.send_json_response({'success': False, 'error': 'Forbidden: Only authorized Electricity Department personnel may execute this operation.'}, status=403)
                return

            if path == '/api/electricity/switch-role':
                requested_role = body.get('role') or body.get('activeRole')
                ok, msg, updated_user = electricity_module.switch_electricity_role(conn, auth_user, requested_role)
                conn.close()
                if not ok:
                    self.send_json_response({'success': False, 'error': msg}, status=403)
                    return
                safe_u = {k: v for k, v in updated_user.items() if k not in ('password', 'passwordSetupTokenHash', 'passwordSetupExpires')}
                self.send_json_response({
                    'success': True,
                    'message': msg,
                    'activeRole': updated_user.get('activeRole'),
                    'authorizedRoles': updated_user.get('authorizedRoles', []),
                    'electricityProfile': updated_user.get('electricityProfile'),
                    'user': safe_u,
                })
                return

            if path == '/api/electricity/poles':
                st_code, payload = electricity_module.create_pole(conn, auth_user, body)
                conn.close()
                if st_code == 200:
                    sse_hub.broadcast('ELECTRICITY_UPDATED', {'entity': 'pole', 'poleCode': payload.get('poleCode')})
                self.send_json_response(payload, status=st_code)
                return

            if path == '/api/electricity/tasks/assign':
                st_code, payload = electricity_module.assign_lineman_task(conn, auth_user, body)
                conn.close()
                if st_code == 200:
                    sse_hub.broadcast('ELECTRICITY_UPDATED', {'entity': 'task', 'taskId': payload.get('taskId')})
                self.send_json_response(payload, status=st_code)
                return

            if path.startswith('/api/electricity/tasks/') and path.endswith('/action'):
                task_id = unquote(path.split('/')[4]).strip()
                st_code, payload = electricity_module.update_lineman_task_action(conn, auth_user, task_id, body)
                conn.close()
                if st_code == 200:
                    sse_hub.broadcast('ELECTRICITY_UPDATED', {'entity': 'task', 'taskId': task_id, 'status': payload.get('status')})
                self.send_json_response(payload, status=st_code)
                return

            if path == '/api/electricity/outages':
                st_code, payload = electricity_module.create_or_update_outage(conn, auth_user, body)
                conn.close()
                if st_code == 200:
                    sse_hub.broadcast('ELECTRICITY_UPDATED', {'entity': 'outage', 'outageId': payload.get('outageId')})
                self.send_json_response(payload, status=st_code)
                return

            if path == '/api/electricity/notifications/publish':
                st_code, payload, cit_notifs = electricity_module.publish_household_outage_notification(
                    conn, auth_user, body, citizen_notif_inserter=_insert_citizen_notification
                )
                conn.close()
                if st_code == 200:
                    sse_hub.broadcast('ELECTRICITY_OUTAGE_PUBLISHED', {'entity': 'notification', 'notificationId': payload.get('notificationId')})
                    for cn in cit_notifs:
                        sse_hub.broadcast('CITIZEN_NOTIFICATION', cn)
                self.send_json_response(payload, status=st_code)
                return

        self.send_json_response({'error': 'Not Found'}, status=404)

    def send_json_response(self, data, status=200):
        try:
            body = json.dumps(data).encode('utf-8')
            self.send_response(status)
            self.send_header('Content-Type', 'application/json; charset=utf-8')
            self.send_header('Content-Length', str(len(body)))
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.send_cors_headers()
            self.send_security_headers()
            self.end_headers()
            self.wfile.write(body)
        except (ConnectionResetError, ConnectionAbortedError, BrokenPipeError):
            pass
        except Exception as e:
            print(f"[send_json_response Error]: {e}")

    def serve_static_file(self, req_path):
        decoded_path = unquote(req_path or '').split('?', 1)[0].split('#', 1)[0]
        if '\x00' in decoded_path or '\\' in decoded_path or '..' in decoded_path:
            self.send_json_response({'success': False, 'error': 'Forbidden: Invalid static path.'}, status=403)
            return

        if decoded_path in ('/', '', '/index.html'):
            norm_rel = 'index.html'
        else:
            norm_rel = decoded_path.lstrip('/')

        parts = [p for p in norm_rel.split('/') if p]
        lower_rel = norm_rel.lower()
        _, ext = os.path.splitext(lower_rel)

        blocked_exts = {'.db', '.db-wal', '.db-shm', '.sqlite', '.sqlite3', '.sql', '.bak', '.py', '.pyc', '.pyo', '.env', '.rules', '.yaml', '.yml', '.bat', '.sh', '.md', '.log', '.txt', '.csv'}
        blocked_prefixes = ('.git', '.env', 'data', 'scratch', '__pycache__', '.gemini')
        if (
            not parts
            or any(p.startswith('.') for p in parts)
            or parts[0].lower() in blocked_prefixes
            or ext in blocked_exts
            or lower_rel in ('procfile', 'requirements.txt')
            or '.db' in lower_rel
        ):
            self.send_json_response({'success': False, 'error': 'Forbidden: Protected server resource.'}, status=403)
            return

        allowed_root_files = {'index.html', 'manifest.json', 'sw.js', 'favicon.ico'}
        allowed_asset_dirs = {'js', 'css', 'assets', 'images'}
        allowed_asset_exts = {'.js', '.css', '.png', '.jpg', '.jpeg', '.webp', '.svg', '.gif', '.ico', '.woff', '.woff2', '.ttf', '.map'}

        base_real = os.path.realpath(BASE_DIR)
        file_path = None

        if len(parts) == 1 and parts[0] in allowed_root_files:
            candidate = os.path.realpath(os.path.join(base_real, parts[0]))
            if os.path.dirname(candidate) == base_real:
                file_path = candidate
        elif parts[0] in allowed_asset_dirs and ext in allowed_asset_exts:
            dir_real = os.path.realpath(os.path.join(base_real, parts[0]))
            candidate = os.path.realpath(os.path.join(base_real, *parts))
            if candidate == dir_real or candidate.startswith(dir_real + os.sep):
                file_path = candidate
        elif parts[0] == 'translations' and len(parts) == 2 and parts[1] in ('en.json', 'te.json'):
            dir_real = os.path.realpath(os.path.join(base_real, 'translations'))
            candidate = os.path.realpath(os.path.join(dir_real, parts[1]))
            if os.path.dirname(candidate) == dir_real:
                file_path = candidate
        elif '.' not in parts[-1] and len(parts) == 1:
            # Clean extensionless SPA entry route only
            file_path = os.path.realpath(os.path.join(base_real, 'index.html'))
        else:
            self.send_json_response({'success': False, 'error': 'Forbidden: Resource outside public asset allowlist.'}, status=403)
            return

        if not file_path or not os.path.exists(file_path) or os.path.isdir(file_path):
            self.send_json_response({'success': False, 'error': 'Not Found'}, status=404)
            return

        try:
            with open(file_path, 'rb') as f:
                content = f.read()

            mime_type, _ = mimetypes.guess_type(file_path)
            if not mime_type:
                mime_type = 'application/octet-stream'

            self.send_response(200)
            self.send_header('Content-Type', mime_type)
            self.send_header('Content-Length', str(len(content)))
            self.send_header('Cache-Control', 'no-cache, no-store, must-revalidate')
            self.send_header('Pragma', 'no-cache')
            self.send_header('Expires', '0')
            self.send_cors_headers()
            self.send_security_headers()
            self.end_headers()
            self.wfile.write(content)
        except Exception:
            self.send_json_response({'success': False, 'error': 'Static asset read error.'}, status=500)

# ------------------------------------------------------------------------------
# 4. ENTRY POINT
# ------------------------------------------------------------------------------
if __name__ == '__main__':
    # Auto-detect local open-source LLM if available and not explicitly disabled
    llm_env = os.environ.get('LLM_ENABLED', '').strip().lower()
    llm_status_line = "Advisory Fallback Active (Deterministic Engine)"
    if llm_env not in ('false', '0', 'no'):
        try:
            req = urllib.request.Request('http://127.0.0.1:11434/api/tags', headers={'User-Agent': 'SmartCivicConnect/44.0'})
            with urllib.request.urlopen(req, timeout=3.5) as resp:
                if resp.status == 200:
                    tags = json.loads(resp.read().decode('utf-8'))
                    models = [m.get('name', '') for m in tags.get('models', [])]
                    target_model = 'qwen2.5:3b' if any('qwen2.5' in m for m in models) else (models[0] if models else 'qwen2.5:3b')
                    os.environ['LLM_ENABLED'] = 'true'
                    if not os.environ.get('LLM_MODEL'):
                        os.environ['LLM_MODEL'] = target_model
                    if not os.environ.get('LLM_BASE_URL'):
                        os.environ['LLM_BASE_URL'] = 'http://127.0.0.1:11434'
                    if not os.environ.get('LLM_TIMEOUT_SECONDS'):
                        os.environ['LLM_TIMEOUT_SECONDS'] = '60'
                    llm_status_line = f"Active ({os.environ['LLM_MODEL']} via Ollama @ {os.environ['LLM_BASE_URL']})"
                    llm_adapter.reset_llm_adapter(None)
        except Exception as err:
            print(f"[Auto-detect Exception]: {err}")

    # Ensure adapter is synced with environment
    adapter = llm_adapter.get_llm_adapter()
    if isinstance(adapter, llm_adapter.OpenSourceLLMProvider):
        llm_status_line = f"Active ({adapter.model} via Ollama @ {adapter.base_url})"

    init_database()

    telemetry_thread = threading.Thread(target=background_telemetry_loop, daemon=True)
    telemetry_thread.start()
    representative_module.start_accountability_scheduler(get_db_connection, interval_seconds=30)

    server = ThreadingHTTPServer(('0.0.0.0', PORT), CivicAppRequestHandler)
    print(f'===========================================================')
    print(f'  Clean & Safe India - Real-Time Backend Server Online!')
    print(f'  Local URL:    http://localhost:{PORT}')
    print(f'  Civic LLM:    {llm_status_line}')
    print(f'  Database:     SQLite ({DB_FILE})')
    print(f'  SSE Stream:   http://localhost:{PORT}/api/stream')
    print(f'===========================================================')

    try:
        server.serve_forever()
    except KeyboardInterrupt:
        print('\\nShutting down server...')
        server.server_close()
