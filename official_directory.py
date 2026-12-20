"""
Centralized Official Directory Loader for Smart Civic Connect.

Reads data/official_directory.json as the single source of truth so officer
names and supplied designations can be updated in one place when appointments
change. Entries are strictly reference listings — never added automatically
as signatories, approving authorities, or email recipients.
"""

import json
import os

_DATA_PATH = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'official_directory.json')


def load_official_directory():
    """Returns the full centralized official directory dict."""
    try:
        with open(_DATA_PATH, 'r', encoding='utf-8') as f:
            data = json.load(f)
            if isinstance(data, dict) and isinstance(data.get('officers'), dict):
                return data
    except Exception:
        pass
    return {'schemaVersion': '1.0', 'officers': {}}


def get_department_officer(dept_key: str):
    """Returns the officer entry dict for a single department key, or None."""
    key = str(dept_key or '').strip().lower()
    if not key:
        return None
    officers = load_official_directory().get('officers') or {}
    entry = officers.get(key)
    return dict(entry) if isinstance(entry, dict) else None


def format_officer_reference_line(dept_key: str, prefix: str = 'Department Reference') -> str:
    """Formats a single neutral government-document reference line without inventing data."""
    entry = get_department_officer(dept_key)
    if not entry or not entry.get('name'):
        return ''
    name = str(entry['name']).strip()
    designation = str(entry.get('designation') or '').strip()
    department = str(entry.get('department') or '').strip()
    if designation:
        return f"{prefix}: {name} - {designation}"
    if department:
        return f"{prefix}: {name} ({department})"
    return f"{prefix}: {name}"
