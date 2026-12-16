"""
Smart Civic Connect — Kakinada Municipal Corporation (KMC) Geospatial & Representative Directory Engine
Module: kakinada_gis.py

Provides:
1. Authoritative Kakinada Municipal Corporation 66-Ward Corporator & Mayor Directory (user-provided).
2. Genuine Ray-Casting Point-in-Polygon (Polygon / MultiPolygon with holes) & geodesic edge-distance math.
3. Official APSAC Kakinada Municipal Corporation Outer Boundary verification (data/kakinada_municipal_boundary.geojson).
4. Validated 66-Ward GeoJSON loader & validator (data/kakinada_66_wards.geojson) with zero-fabrication safeguards.
5. GPS accuracy, boundary proximity, outside-limits, and manual verification handling.
"""

import os
import json
import math
import re
from typing import Any, Dict, List, Optional, Tuple

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.path.join(BASE_DIR, 'data')
MUNICIPAL_BOUNDARY_PATH = os.path.join(DATA_DIR, 'kakinada_municipal_boundary.geojson')
WARD_66_BOUNDARY_PATH = os.path.join(DATA_DIR, 'kakinada_66_wards.geojson')
GAZETTE_REF_PATH = os.path.join(DATA_DIR, 'kakinada_66_wards_gazette_ref.json')

# Configurable accuracy & boundary proximity thresholds (meters)
POOR_GPS_ACCURACY_THRESHOLD_METERS = 100.0
MIN_BOUNDARY_BUFFER_METERS = 20.0

# ------------------------------------------------------------------------------
# KAKINADA MUNICIPAL CORPORATION REPRESENTATIVE DIRECTORY (USER-PROVIDED DATA)
# Preserved verbatim without altering spellings or claiming external verification.
# ------------------------------------------------------------------------------
KAKINADA_MAYOR = "Akula Bhavani"

KAKINADA_CORPORATORS: Dict[int, str] = {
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


# ------------------------------------------------------------------------------
# GEOSPATIAL ALGORITHMS (PURE PYTHON, WGS84 EPSG:4326)
# ------------------------------------------------------------------------------
def haversine_meters(lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """Great-circle distance in meters between two WGS84 coordinates."""
    r = 6371000.0
    phi1 = math.radians(lat1)
    phi2 = math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlam = math.radians(lng2 - lng1)
    a = math.sin(dphi / 2.0) ** 2 + math.cos(phi1) * math.cos(phi2) * math.sin(dlam / 2.0) ** 2
    return 2.0 * r * math.atan2(math.sqrt(a), math.sqrt(max(0.0, 1.0 - a)))


def point_to_segment_meters(lat: float, lng: float, lat1: float, lng1: float, lat2: float, lng2: float) -> float:
    """
    Accurate local tangent-plane distance in meters from point (lat, lng)
    to line segment [(lat1, lng1), (lat2, lng2)].
    """
    ref_lat = math.radians(lat)
    m_per_deg_lat = 111132.92
    m_per_deg_lng = 111412.84 * math.cos(ref_lat)

    px, py = lng * m_per_deg_lng, lat * m_per_deg_lat
    ax, ay = lng1 * m_per_deg_lng, lat1 * m_per_deg_lat
    bx, by = lng2 * m_per_deg_lng, lat2 * m_per_deg_lat

    dx = bx - ax
    dy = by - ay
    seg_len_sq = dx * dx + dy * dy
    if seg_len_sq <= 1e-12:
        return math.hypot(px - ax, py - ay)

    t = ((px - ax) * dx + (py - ay) * dy) / seg_len_sq
    t = max(0.0, min(1.0, t))
    proj_x = ax + t * dx
    proj_y = ay + t * dy
    return math.hypot(px - proj_x, py - proj_y)


def point_on_ring_boundary(lat: float, lng: float, ring: List[List[float]], tol_meters: float = 0.5) -> bool:
    """Returns True if point lies directly on a ring edge within tolerance."""
    if len(ring) < 2:
        return False
    for i in range(len(ring) - 1):
        lng1, lat1 = float(ring[i][0]), float(ring[i][1])
        lng2, lat2 = float(ring[i + 1][0]), float(ring[i + 1][1])
        if point_to_segment_meters(lat, lng, lat1, lng1, lat2, lng2) <= tol_meters:
            return True
    return False


def point_in_ring(lat: float, lng: float, ring: List[List[float]]) -> bool:
    """
    Ray-casting algorithm for a single closed GeoJSON linear ring [[lng, lat], ...].
    Includes boundary points within 0.5m tolerance.
    """
    if not ring or len(ring) < 3:
        return False
    if point_on_ring_boundary(lat, lng, ring):
        return True

    inside = False
    n = len(ring)
    j = n - 1
    for i in range(n):
        xi, yi = float(ring[i][0]), float(ring[i][1])
        xj, yj = float(ring[j][0]), float(ring[j][1])
        intersects = ((yi > lat) != (yj > lat)) and (
            lng < (xj - xi) * (lat - yi) / ((yj - yi) if abs(yj - yi) > 1e-15 else 1e-15) + xi
        )
        if intersects:
            inside = not inside
        j = i
    return inside


def point_in_polygon_coords(lat: float, lng: float, poly_coords: List[List[List[float]]]) -> bool:
    """Checks GeoJSON Polygon coordinates: outer ring [0] and optional interior holes [1:]."""
    if not poly_coords or not point_in_ring(lat, lng, poly_coords[0]):
        return False
    for hole in poly_coords[1:]:
        if point_in_ring(lat, lng, hole):
            return False
    return True


def point_in_geometry(lat: float, lng: float, geometry: Dict[str, Any]) -> bool:
    """Supports GeoJSON Polygon and MultiPolygon."""
    if not geometry:
        return False
    gtype = geometry.get('type')
    coords = geometry.get('coordinates') or []
    if gtype == 'Polygon':
        return point_in_polygon_coords(lat, lng, coords)
    if gtype == 'MultiPolygon':
        return any(point_in_polygon_coords(lat, lng, poly) for poly in coords)
    return False


def min_distance_to_geometry_edges_meters(lat: float, lng: float, geometry: Dict[str, Any]) -> float:
    """Returns minimum distance in meters from (lat, lng) to any edge of Polygon/MultiPolygon."""
    gtype = (geometry or {}).get('type')
    coords = (geometry or {}).get('coordinates') or []
    rings: List[List[List[float]]] = []
    if gtype == 'Polygon':
        rings = coords
    elif gtype == 'MultiPolygon':
        for poly in coords:
            rings.extend(poly)

    min_dist = float('inf')
    for ring in rings:
        if len(ring) < 2:
            continue
        for i in range(len(ring) - 1):
            lng1, lat1 = float(ring[i][0]), float(ring[i][1])
            lng2, lat2 = float(ring[i + 1][0]), float(ring[i + 1][1])
            d = point_to_segment_meters(lat, lng, lat1, lng1, lat2, lng2)
            if d < min_dist:
                min_dist = d
        # Close ring explicitly if unclosed
        if ring[0][0] != ring[-1][0] or ring[0][1] != ring[-1][1]:
            d = point_to_segment_meters(lat, lng, float(ring[-1][1]), float(ring[-1][0]), float(ring[0][1]), float(ring[0][0]))
            if d < min_dist:
                min_dist = d
    return min_dist


def _compute_bbox(geometry: Dict[str, Any]) -> Tuple[float, float, float, float]:
    """Computes (min_lat, min_lng, max_lat, max_lng) bounding box for fast spatial pre-filtering."""
    gtype = geometry.get('type')
    coords = geometry.get('coordinates') or []
    pts: List[List[float]] = []
    if gtype == 'Polygon':
        for ring in coords:
            pts.extend(ring)
    elif gtype == 'MultiPolygon':
        for poly in coords:
            for ring in poly:
                pts.extend(ring)
    if not pts:
        return (0.0, 0.0, 0.0, 0.0)
    lngs = [float(p[0]) for p in pts]
    lats = [float(p[1]) for p in pts]
    return (min(lats), min(lngs), max(lats), max(lngs))


def extract_ward_number(props: Dict[str, Any]) -> Optional[int]:
    """Extracts canonical integer ward number (1..66) from standard GIS attribute keys."""
    if not isinstance(props, dict):
        return None
    candidate_keys = [
        'ward_number', 'ward_no', 'WARD_NO', 'Ward_No', 'WardNo',
        'ward', 'WARD', 'Ward', 'div_no', 'DIV_NO', 'division_no',
        'ward_id', 'WARD_ID', 'name', 'NAME', 'ward_name', 'WARD_NAME'
    ]
    for key in candidate_keys:
        if key in props and props[key] is not None:
            raw = str(props[key]).strip()
            if raw.isdigit():
                num = int(raw)
                if 1 <= num <= 66:
                    return num
            m = re.search(r'(?:ward|division|div|w)?\s*[-_#:]?\s*(\d{1,2})\b', raw, re.IGNORECASE)
            if m and not raw.upper().startswith('RW'):  # Reject legacy Revenue Ward IDs like RW01
                num = int(m.group(1))
                if 1 <= num <= 66:
                    return num
    return None


# ------------------------------------------------------------------------------
# DATASET LOADING & VALIDATION
# ------------------------------------------------------------------------------
_CACHED_MUNICIPAL_OUTER: Optional[Dict[str, Any]] = None
_CACHED_66_WARDS: Optional[Dict[str, Any]] = None
_CACHED_GAZETTE_REF: Optional[Dict[int, Dict[str, Any]]] = None


def load_gazette_reference(path: Optional[str] = None) -> Dict[int, Dict[str, Any]]:
    """Loads the official October 21, 2026 AP Gazette 66-ward boundary descriptions (Roc.No.8100/2026/G1)."""
    global _CACHED_GAZETTE_REF
    if path is None:
        path = GAZETTE_REF_PATH
    if path == GAZETTE_REF_PATH and _CACHED_GAZETTE_REF is not None:
        return _CACHED_GAZETTE_REF
    if not os.path.exists(path):
        return {}
    try:
        with open(path, 'r', encoding='utf-8') as f:
            raw = json.load(f)
        by_ward: Dict[int, Dict[str, Any]] = {}
        for item in raw.get('wards') or []:
            w_no = int(item['ward_number'])
            if 1 <= w_no <= 66:
                by_ward[w_no] = item
        if path == GAZETTE_REF_PATH:
            _CACHED_GAZETTE_REF = by_ward
        return by_ward
    except Exception:
        return {}


def load_municipal_outer_boundary(path: str = MUNICIPAL_BOUNDARY_PATH) -> Optional[Dict[str, Any]]:
    """Loads official APSAC Kakinada Municipal Corporation outer boundary GeoJSON."""
    global _CACHED_MUNICIPAL_OUTER
    if path == MUNICIPAL_BOUNDARY_PATH and _CACHED_MUNICIPAL_OUTER is not None:
        return _CACHED_MUNICIPAL_OUTER
    if not os.path.exists(path):
        return None
    try:
        with open(path, 'r', encoding='utf-8') as f:
            gj = json.load(f)
        features = gj.get('features') or []
        if not features:
            return None
        geom = features[0].get('geometry')
        if not geom:
            return None
        result = {
            'source': (gj.get('metadata') or {}).get('source', 'APSAC Gatishakti/MAUD/MapServer/9'),
            'ulb_code': (features[0].get('properties') or {}).get('ulb_code', '1060'),
            'geometry': geom,
            'bbox': _compute_bbox(geom),
            'properties': features[0].get('properties') or {},
            'raw': gj
        }
        if path == MUNICIPAL_BOUNDARY_PATH:
            _CACHED_MUNICIPAL_OUTER = result
        return result
    except Exception:
        return None


def validate_66_ward_geojson(gj: Dict[str, Any]) -> Dict[str, Any]:
    """
    Validates a candidate GeoJSON FeatureCollection against the October 2026
    66-ward Kakinada Municipal Corporation delimitation requirements.
    Rejects legacy 36-revenue-ward or 50-ward datasets and incomplete files.
    """
    if not isinstance(gj, dict) or gj.get('type') != 'FeatureCollection':
        return {'valid': False, 'reason': 'Dataset must be a valid GeoJSON FeatureCollection.', 'ward_count': 0}

    features = gj.get('features') or []
    if len(features) < 66:
        return {
            'valid': False,
            'reason': f"Dataset contains {len(features)} features; 66 ward polygons (Wards 1–66) are required. Legacy 36-revenue-ward or 50-ward datasets are rejected.",
            'ward_count': len(features)
        }

    ward_geoms: Dict[int, List[Dict[str, Any]]] = {}
    for ft in features:
        props = ft.get('properties') or {}
        geom = ft.get('geometry') or {}
        if geom.get('type') not in ('Polygon', 'MultiPolygon'):
            continue
        w_no = extract_ward_number(props)
        if w_no is None or not (1 <= w_no <= 66):
            continue
        ward_geoms.setdefault(w_no, []).append({
            'ward_number': w_no,
            'geometry': geom,
            'bbox': _compute_bbox(geom),
            'properties': props
        })

    found_wards = set(ward_geoms.keys())
    expected_wards = set(range(1, 67))
    missing_wards = sorted(expected_wards - found_wards)
    if missing_wards:
        return {
            'valid': False,
            'reason': f"Incomplete 66-ward coverage. Missing wards: {missing_wards[:10]}{'...' if len(missing_wards) > 10 else ''}.",
            'ward_count': len(found_wards),
            'missing_wards': missing_wards
        }

    # Validate WGS84 CRS & Kakinada Municipal Corporation spatial bounds (reject projected/other-city files)
    gazette_ref = load_gazette_reference()
    flat_features = []
    for w_no in sorted(ward_geoms.keys()):
        for item in ward_geoms[w_no]:
            b_min_lat, b_min_lng, b_max_lat, b_max_lng = item['bbox']
            if not (-90.0 <= b_min_lat <= 90.0 and -90.0 <= b_max_lat <= 90.0 and -180.0 <= b_min_lng <= 180.0 and -180.0 <= b_max_lng <= 180.0):
                return {
                    'valid': False,
                    'reason': f"Ward {w_no} coordinates are not valid WGS84 (EPSG:4326) latitude/longitude.",
                    'ward_count': 66
                }
            if b_max_lat < 16.85 or b_min_lat > 17.10 or b_max_lng < 82.10 or b_min_lng > 82.38:
                return {
                    'valid': False,
                    'reason': f"Ward {w_no} bounding box ({b_min_lat:.4f},{b_min_lng:.4f}) lies outside Kakinada Municipal Corporation limits.",
                    'ward_count': 66
                }
            if w_no in gazette_ref:
                item['gazette_blocks'] = gazette_ref[w_no].get('blocks', [])
            flat_features.append(item)

    return {
        'valid': True,
        'reason': 'Validated WGS84 GeoJSON FeatureCollection containing all 66 Kakinada Municipal Corporation wards (1–66).',
        'ward_count': 66,
        'features': flat_features,
        'gazetteReference': 'AP Gazette W.No.42 / G.673 (Roc.No.8100/2026/G1 dt. 18.10.2026)' if len(gazette_ref) == 66 else None,
        'metadata': gj.get('metadata') or {}
    }


def get_boundary_dataset_status(ward_geojson_path: Optional[str] = None) -> Dict[str, Any]:
    """Returns transparent runtime status of both municipal outer and 66-ward boundary datasets."""
    if ward_geojson_path is None:
        ward_geojson_path = WARD_66_BOUNDARY_PATH
    outer = load_municipal_outer_boundary()
    ward_loaded = False
    ward_reason = (
        "Authoritative October 2026 66-ward polygon dataset (data/kakinada_66_wards.geojson) is missing. "
        "Official public portals investigated (APSAC MAUD/Gatishakti only publish 36 legacy Revenue Wards RW01–RW30A; "
        "CDMA public portal only exposes Ward Secretariats; AP eGazette notifications are text/PDF). "
        "Provide an authoritative GeoJSON exported from the Oct 2026 KMC Gazette / APSAC / KMC GIS cell at data/kakinada_66_wards.geojson."
    )
    ward_meta = {}

    if os.path.exists(ward_geojson_path):
        try:
            with open(ward_geojson_path, 'r', encoding='utf-8') as f:
                gj = json.load(f)
            val = validate_66_ward_geojson(gj)
            if val['valid']:
                ward_loaded = True
                ward_reason = val['reason']
                ward_meta = val.get('metadata', {})
            else:
                ward_reason = f"Found {os.path.basename(ward_geojson_path)} but failed 66-ward validation: {val['reason']}"
        except Exception as e:
            ward_reason = f"Error reading {os.path.basename(ward_geojson_path)}: {e}"

    gazette_ref = load_gazette_reference()
    return {
        'municipalOuterBoundaryLoaded': outer is not None,
        'municipalOuterBoundarySource': outer['source'] if outer else None,
        'municipalOuterBoundaryAreaSqKm': (outer['properties'] or {}).get('ulb_area_sqkm') if outer else None,
        'gazetteReferenceLoaded': len(gazette_ref) == 66,
        'gazetteReferenceCount': len(gazette_ref),
        'gazetteReferenceSource': 'AP Gazette W.No.42 / G.673 (Roc.No.8100/2026/G1 dt. 18.10.2026)',
        'ward66BoundaryLoaded': ward_loaded,
        'ward66BoundaryPath': 'data/kakinada_66_wards.geojson',
        'ward66ValidationMessage': ward_reason,
        'ward66Metadata': ward_meta,
        'expectedSchema': {
            'type': 'FeatureCollection',
            'requiredProperty': 'ward_number (integer 1..66, or ward_no / WARD_NO)',
            'crs': 'EPSG:4326 (WGS84 longitude, latitude)',
            'geometryTypes': ['Polygon', 'MultiPolygon']
        }
    }


def load_validated_66_wards(ward_geojson_path: Optional[str] = None) -> Optional[List[Dict[str, Any]]]:
    global _CACHED_66_WARDS
    if ward_geojson_path is None:
        ward_geojson_path = WARD_66_BOUNDARY_PATH
    if ward_geojson_path == WARD_66_BOUNDARY_PATH and _CACHED_66_WARDS is not None:
        return _CACHED_66_WARDS.get('features')
    if not os.path.exists(ward_geojson_path):
        return None
    try:
        with open(ward_geojson_path, 'r', encoding='utf-8') as f:
            gj = json.load(f)
        val = validate_66_ward_geojson(gj)
        if not val['valid']:
            return None
        if ward_geojson_path == WARD_66_BOUNDARY_PATH:
            _CACHED_66_WARDS = val
        return val['features']
    except Exception:
        return None


def get_validated_66_wards_geojson(ward_geojson_path: Optional[str] = None, db_conn=None) -> Optional[Dict[str, Any]]:
    """Returns a Leaflet-ready GeoJSON FeatureCollection for all 66 validated wards when loaded."""
    if ward_geojson_path is None:
        ward_geojson_path = WARD_66_BOUNDARY_PATH
    features_meta = load_validated_66_wards(ward_geojson_path)
    if not features_meta:
        return None
    features = []
    for item in features_meta:
        w_no = item['ward_number']
        props = dict(item.get('properties') or {})
        props['ward_number'] = w_no
        props['corporator'] = get_corporator_for_ward(w_no, db_conn=db_conn)
        features.append({
            'type': 'Feature',
            'properties': props,
            'geometry': item['geometry']
        })
    return {
        'type': 'FeatureCollection',
        'features': features
    }


def reset_gis_caches():
    """Clears cached boundary files (used by tests or after uploading a boundary file)."""
    global _CACHED_MUNICIPAL_OUTER, _CACHED_66_WARDS
    _CACHED_MUNICIPAL_OUTER = None
    _CACHED_66_WARDS = None


# ------------------------------------------------------------------------------
# REPRESENTATIVE LOOKUP HELPERS
# ------------------------------------------------------------------------------
def get_corporator_for_ward(ward_number: Any, db_conn=None) -> Optional[str]:
    """Looks up corporator name for ward 1..66 from SQLite if available, else canonical map."""
    try:
        w = int(ward_number)
    except (TypeError, ValueError):
        return None
    if not (1 <= w <= 66):
        return None
    if db_conn is not None:
        try:
            cur = db_conn.cursor()
            cur.execute(
                "SELECT name FROM municipal_representatives WHERE city = 'Kakinada' AND role = 'Corporator' AND ward_number = ?",
                (w,)
            )
            row = cur.fetchone()
            if row:
                return row['name'] if isinstance(row, dict) or hasattr(row, 'keys') else row[0]
        except Exception:
            pass
    return KAKINADA_CORPORATORS.get(w)


def get_mayor_name(db_conn=None) -> str:
    if db_conn is not None:
        try:
            cur = db_conn.cursor()
            cur.execute("SELECT name FROM municipal_representatives WHERE city = 'Kakinada' AND role = 'Mayor' LIMIT 1")
            row = cur.fetchone()
            if row:
                return row['name'] if isinstance(row, dict) or hasattr(row, 'keys') else row[0]
        except Exception:
            pass
    return KAKINADA_MAYOR


def parse_ward_number_from_label(ward_label: Any) -> Optional[int]:
    if ward_label is None:
        return None
    raw = str(ward_label).strip()
    if raw.isdigit():
        num = int(raw)
        return num if 1 <= num <= 66 else None
    m = re.match(r'^ward\s*#?\s*(\d{1,2})\b', raw, re.IGNORECASE)
    if m:
        num = int(m.group(1))
        return num if 1 <= num <= 66 else None
    return None


# ------------------------------------------------------------------------------
# CORE GPS WARD IDENTIFICATION ENGINE
# ------------------------------------------------------------------------------
def identify_kakinada_ward(
    lat: Optional[float],
    lng: Optional[float],
    accuracy_meters: Optional[float] = None,
    ward_geojson_data: Optional[Dict[str, Any]] = None,
    ward_geojson_path: Optional[str] = None,
    municipal_boundary_path: Optional[str] = None,
    db_conn=None
) -> Dict[str, Any]:
    if ward_geojson_path is None:
        ward_geojson_path = WARD_66_BOUNDARY_PATH
    if municipal_boundary_path is None:
        municipal_boundary_path = MUNICIPAL_BOUNDARY_PATH
    """
    Identifies Kakinada Municipal Corporation ward from genuine WGS84 GPS coordinates.

    Handles:
    - Missing / denied GPS coordinates
    - Poor GPS accuracy (> 100m threshold)
    - Locations outside Kakinada Municipal Corporation limits (APSAC boundary polygon)
    - Point-in-Polygon ward detection against validated 66-ward GeoJSON
    - Boundary proximity uncertainty (edge distance <= max(accuracy, 20m))
    - Missing 66-ward GIS dataset (never fabricates or approximates wards)
    """
    mayor = get_mayor_name(db_conn)

    # 1. Missing coordinates (e.g., GPS denied or unavailable)
    if lat is None or lng is None:
        return {
            'success': True,
            'inKakinadaLimits': None,
            'wardNumber': None,
            'wardLabel': None,
            'corporatorName': None,
            'mayorName': mayor,
            'wardIdentificationStatus': 'GPS_UNAVAILABLE_MANUAL_REQUIRED',
            'requiresVerification': True,
            'gpsAccuracyMeters': accuracy_meters,
            'boundaryDistanceMeters': None,
            'boundaryDatasetAvailable': False,
            'candidateWards': [],
            'message': 'GPS location is unavailable or permission was denied. Please select your City and Ward manually.'
        }

    try:
        lat_f = float(lat)
        lng_f = float(lng)
    except (TypeError, ValueError):
        return {
            'success': False,
            'inKakinadaLimits': None,
            'wardNumber': None,
            'corporatorName': None,
            'mayorName': mayor,
            'wardIdentificationStatus': 'INVALID_COORDINATES',
            'requiresVerification': True,
            'message': 'Invalid latitude/longitude values supplied.'
        }

    if not (-90.0 <= lat_f <= 90.0 and -180.0 <= lng_f <= 180.0):
        return {
            'success': False,
            'inKakinadaLimits': False,
            'wardNumber': None,
            'corporatorName': None,
            'mayorName': mayor,
            'wardIdentificationStatus': 'INVALID_COORDINATES',
            'requiresVerification': True,
            'message': 'Coordinates out of valid WGS84 range.'
        }

    acc_f: Optional[float] = None
    if accuracy_meters is not None:
        try:
            acc_f = max(0.0, float(accuracy_meters))
        except (TypeError, ValueError):
            acc_f = None

    # 2. Check Kakinada Municipal Corporation Outer Limits (APSAC Official Boundary)
    outer = load_municipal_outer_boundary(municipal_boundary_path)
    if outer is None:
        return {
            'success': False,
            'inKakinadaLimits': None,
            'wardNumber': None,
            'corporatorName': None,
            'mayorName': mayor,
            'wardIdentificationStatus': 'OUTER_BOUNDARY_MISSING',
            'requiresVerification': True,
            'message': 'Kakinada Municipal Corporation outer boundary dataset is missing.'
        }

    min_lat, min_lng, max_lat, max_lng = outer['bbox']
    in_outer_bbox = (min_lat <= lat_f <= max_lat and min_lng <= lng_f <= max_lng)
    in_kmc_limits = in_outer_bbox and point_in_geometry(lat_f, lng_f, outer['geometry'])
    outer_edge_dist = round(min_distance_to_geometry_edges_meters(lat_f, lng_f, outer['geometry']), 2)

    # Guardrail: If outside municipal limits, DO NOT assign a Kakinada ward
    if not in_kmc_limits:
        # Check if within GPS accuracy uncertainty buffer of outer boundary
        if acc_f is not None and outer_edge_dist <= acc_f:
            return {
                'success': True,
                'inKakinadaLimits': False,
                'nearMunicipalBorder': True,
                'wardNumber': None,
                'wardLabel': None,
                'corporatorName': None,
                'mayorName': None,
                'wardIdentificationStatus': 'OUTSIDE_OR_BORDER_REQUIRES_VERIFICATION',
                'requiresVerification': True,
                'gpsAccuracyMeters': acc_f,
                'boundaryDistanceMeters': outer_edge_dist,
                'boundaryDatasetAvailable': load_validated_66_wards(ward_geojson_path) is not None,
                'candidateWards': [],
                'message': f'GPS reading (±{int(round(acc_f))}m) lies {outer_edge_dist}m outside Kakinada Municipal Corporation boundary. Do not auto-assign Kakinada ward; verify jurisdiction.'
            }
        return {
            'success': True,
            'inKakinadaLimits': False,
            'wardNumber': None,
            'wardLabel': None,
            'corporatorName': None,
            'mayorName': None,
            'wardIdentificationStatus': 'OUTSIDE_KAKINADA_LIMITS',
            'requiresVerification': False,
            'gpsAccuracyMeters': acc_f,
            'boundaryDistanceMeters': outer_edge_dist,
            'boundaryDatasetAvailable': load_validated_66_wards(ward_geojson_path) is not None,
            'candidateWards': [],
            'message': f'Coordinates ({lat_f:.5f}, {lng_f:.5f}) are outside Kakinada Municipal Corporation limits ({outer_edge_dist:.0f}m from KMC boundary). No Kakinada ward assigned.'
        }

    # 3. Inside KMC Limits -> Load Validated 66-Ward Polygon Dataset
    ward_features: Optional[List[Dict[str, Any]]] = None
    if ward_geojson_data is not None:
        val = validate_66_ward_geojson(ward_geojson_data)
        if val['valid']:
            ward_features = val['features']
        else:
            return {
                'success': True,
                'inKakinadaLimits': True,
                'wardNumber': None,
                'wardLabel': None,
                'corporatorName': None,
                'mayorName': mayor,
                'wardIdentificationStatus': 'INVALID_WARD_DATASET',
                'requiresVerification': True,
                'gpsAccuracyMeters': acc_f,
                'boundaryDistanceMeters': outer_edge_dist,
                'boundaryDatasetAvailable': False,
                'candidateWards': [],
                'message': val['reason']
            }
    else:
        ward_features = load_validated_66_wards(ward_geojson_path)

    # Check if 66-ward GIS dataset is missing
    if ward_features is None:
        poor_gps = (acc_f is not None and acc_f > POOR_GPS_ACCURACY_THRESHOLD_METERS)
        msg = (
            "Location verified inside Kakinada Municipal Corporation limits (APSAC boundary), "
            "but the validated 66-ward GIS polygon dataset (October 2026 delimitation) is not loaded at data/kakinada_66_wards.geojson."
        )
        if poor_gps:
            msg = (
                f"GPS accuracy is poor (±{int(round(acc_f))}m > {int(POOR_GPS_ACCURACY_THRESHOLD_METERS)}m) and the 66-ward polygon dataset is not loaded. "
                "Tap Re-center Live GPS outdoors or drag the marker on the map to refine your exact spot."
            )
        return {
            'success': True,
            'inKakinadaLimits': True,
            'wardNumber': None,
            'wardLabel': None,
            'corporatorName': None,
            'mayorName': mayor,
            'wardIdentificationStatus': 'BOUNDARY_DATASET_MISSING_MANUAL_WARD_REQUIRED',
            'requiresVerification': True,
            'gpsAccuracyMeters': acc_f,
            'boundaryDistanceMeters': outer_edge_dist,
            'boundaryDatasetAvailable': False,
            'candidateWards': [],
            'message': msg
        }

    # 4. Run Genuine Point-in-Polygon against all 66 Validated Ward Polygons
    containing_wards: List[Dict[str, Any]] = []
    near_wards: List[Dict[str, Any]] = []
    uncertainty_radius = max(acc_f if acc_f is not None else MIN_BOUNDARY_BUFFER_METERS, MIN_BOUNDARY_BUFFER_METERS)

    for wf in ward_features:
        w_min_lat, w_min_lng, w_max_lat, w_max_lng = wf['bbox']
        # Fast bounding-box expansion check (~0.002 deg ~ 220m) before exact segment math
        if not (w_min_lat - 0.003 <= lat_f <= w_max_lat + 0.003 and w_min_lng - 0.003 <= lng_f <= w_max_lng + 0.003):
            continue

        is_inside = point_in_geometry(lat_f, lng_f, wf['geometry'])
        edge_dist = round(min_distance_to_geometry_edges_meters(lat_f, lng_f, wf['geometry']), 2)
        w_num = wf['ward_number']
        corp_name = get_corporator_for_ward(w_num, db_conn=db_conn)

        entry = {
            'wardNumber': w_num,
            'wardLabel': f'Ward {w_num}',
            'corporatorName': corp_name,
            'edgeDistanceMeters': edge_dist,
            'inside': is_inside
        }
        if is_inside:
            containing_wards.append(entry)
        elif edge_dist <= uncertainty_radius:
            near_wards.append(entry)

    # 5. Evaluate GPS Accuracy & Boundary Proximity Safeguards
    if acc_f is not None and acc_f > POOR_GPS_ACCURACY_THRESHOLD_METERS:
        candidates = sorted(containing_wards + near_wards, key=lambda x: (0 if x['inside'] else 1, x['edgeDistanceMeters']))
        return {
            'success': True,
            'inKakinadaLimits': True,
            'wardNumber': None,  # Do NOT silently assign when GPS accuracy is poor
            'wardLabel': None,
            'corporatorName': None,
            'mayorName': mayor,
            'wardIdentificationStatus': 'POOR_GPS_ACCURACY_REQUIRES_VERIFICATION',
            'requiresVerification': True,
            'gpsAccuracyMeters': acc_f,
            'boundaryDistanceMeters': candidates[0]['edgeDistanceMeters'] if candidates else None,
            'boundaryDatasetAvailable': True,
            'candidateWards': candidates[:4],
            'message': f'GPS accuracy is poor (±{int(round(acc_f))}m exceeds {int(POOR_GPS_ACCURACY_THRESHOLD_METERS)}m threshold). Please acquire a better GPS reading outdoors or verify your ward manually.'
        }

    if len(containing_wards) == 1:
        matched = containing_wards[0]
        edge_d = matched['edgeDistanceMeters']
        if edge_d <= uncertainty_radius or len(near_wards) > 0:
            candidates = [matched] + sorted(near_wards, key=lambda x: x['edgeDistanceMeters'])
            return {
                'success': True,
                'inKakinadaLimits': True,
                'wardNumber': None,  # Flag for verification instead of silently confirming uncertain ward
                'wardLabel': None,
                'corporatorName': None,
                'mayorName': mayor,
                'suggestedWardNumber': matched['wardNumber'],
                'suggestedCorporatorName': matched['corporatorName'],
                'wardIdentificationStatus': 'NEAR_BOUNDARY_REQUIRES_VERIFICATION',
                'requiresVerification': True,
                'gpsAccuracyMeters': acc_f,
                'boundaryDistanceMeters': edge_d,
                'boundaryDatasetAvailable': True,
                'candidateWards': candidates[:4],
                'message': f'Location is {edge_d}m from the ward boundary (within ±{uncertainty_radius:.0f}m uncertainty buffer between Ward {matched["wardNumber"]} and adjacent ward). Please verify the exact ward before confirming.'
            }

        return {
            'success': True,
            'inKakinadaLimits': True,
            'wardNumber': matched['wardNumber'],
            'wardLabel': f"Ward {matched['wardNumber']}",
            'corporatorName': matched['corporatorName'],
            'mayorName': mayor,
            'wardIdentificationStatus': 'CONFIRMED',
            'requiresVerification': False,
            'gpsAccuracyMeters': acc_f,
            'boundaryDistanceMeters': edge_d,
            'boundaryDatasetAvailable': True,
            'candidateWards': [matched],
            'message': f"Confirmed inside Kakinada Ward {matched['wardNumber']} ({edge_d}m inside boundary). Corporator: {matched['corporatorName']}."
        }

    # Ambiguous overlap (multiple polygons contain point) or unmapped sliver gap inside KMC limits
    candidates = sorted(containing_wards + near_wards, key=lambda x: x['edgeDistanceMeters'])
    return {
        'success': True,
        'inKakinadaLimits': True,
        'wardNumber': None,
        'wardLabel': None,
        'corporatorName': None,
        'mayorName': mayor,
        'wardIdentificationStatus': 'AMBIGUOUS_BOUNDARY_REQUIRES_VERIFICATION',
        'requiresVerification': True,
        'gpsAccuracyMeters': acc_f,
        'boundaryDistanceMeters': candidates[0]['edgeDistanceMeters'] if candidates else None,
        'boundaryDatasetAvailable': True,
        'candidateWards': candidates[:4],
        'message': 'GPS point falls on an overlapping boundary or unmapped sliver between wards. Please verify and select the ward manually.'
    }
