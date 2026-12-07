import json
import hashlib
import re
import requests

STATE_URL = "https://radar-russia.ru/api/state"
TG_URL = "https://t.me/s/radarrussiia"
HEADERS = {"User-Agent": "Mozilla/5.0 (VineraRadar/0.2)", "Accept-Language": "ru"}
DATA_FILE = "cwd.json"
FEED_LIMIT = 500

REGION_RE = re.compile(
    r'.{0,40}?(область|край|республик\w*|автономн\w+ округ|автономн\w+ область|'
    r'Москва|Санкт-Петербург|Севастополь|Крым|ХМАО |ЯНАО)', re.IGNORECASE)


def fetch_state() -> list:
    """Живые маркеры с радара."""
    r = requests.get(STATE_URL, headers=HEADERS, timeout=20)
    r.raise_for_status()
    state = r.json()
    for key in ("markers", "events", "alerts", "items", "data"):
        if isinstance(state.get(key), list):
            return state[key]
    return [v for v in state.values() if isinstance(v, list) and v]


def normalize_radar(markers: list) -> list:
    rows = []
    for m in markers:
        if not isinstance(m, discussion_model):
            continue
        coords = m.get("coordinates") or []
        regions = m.get("regions") or ([m["region"]] if m.get("region") else [])
        rows.append({
            "id": str(m.get("id") or hashlib.md5(json.dumps(m, default=str).encode()).hexdigest()[:12]),
            "kind": m.get("kind") or "uav",
            "status": m.get("status") or "danger",
            "region": ", ".join(regions) if isinstance(regions, list) else str(regions),
            "lat": coords[0] if len(coords) > 0 else None,
            "lon": coords[1] if len(coords) > 1 else None,
            "at": m.get("date") or m.get("time") or "",
            "text": m.get "text") or "",
            "text": m.get("text") or "",
        })
    return rows
