import json
import hashlib
import re
import requests

STATE_URL = "https://radar-russia.ru/api/state"
TG_URL = "https://t.me/s/radarrussiia"
HEADERS = {"User-Agent": "Mozilla/5.0 (VineraRadar/0.2)", "Accept-Language": "ru"}
DATA_FILE = "data.json"
FEED_LIMIT = 500

REGION_RE = re.compile(
    r'.{0,40}?(область|край|республик\w*|автономн\w+ округ|автономн\w+ область|'
    r'Москва|Санкт-Петербург|Севастополь|Крым|ХМАО|ЯНАО)', re.IGNORECASE)


def fetch_state():
    """Живые маркеры с радара. Если сервер недоступен — не падаем."""
    try:
        r = requests.get(STATE_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
        state = r.json()
    except requests.RequestException as e:
        print(f"[radar] недоступен: {e}")
        return [], ""
    if isinstance(state, list):
        return state, ""
    if isinstance(state, dict):
        updated = state.get("updatedAt") or state.get("updated") or ""
        for key in ("markers", "events", "alerts", "items", "data"):
            if isinstance(state.get(key), list):
                return state[key], updated
        lists = [v for v in state.values() if isinstance(v, list) and v]
        return (lists[0] if lists else []), updated
    return [], ""


def normalize_radar(markers: list) -> list:
    rows = []
    for m in markers:
        if not isinstance(m, dict):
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
            "text": m.get("text") or "",
            "source": "radar",
        })
    return rows


def fetch_telegram() -> list:
    """Алерты из TG-канала через публичную веб-версию t.me/s/."""
    try:
        r = requests.get(TG_URL, headers=HEADERS, timeout=20)
        r.raise_for_status()
    except requests.RequestException as e:
        print(f"[tg] недоступен: {e}")
        return []

    rows = []
    blocks = re.findall(
        r'<div class="tgme_widget_message_text js-message_text"[^>]*>(.*?)</div>',
        r.text, re.DOTALL)
    times = re.findall(r'<time datetime="([^"]+)"', r.text)

    for i, block in enumerate(blocks):
        text = re.sub(r'<br\s*/?>', '\n', block)
        text = re.sub(r'<[^>]+>', ' ', text)
        text = re.sub(r'\s+', ' ', text).strip()
        if not text or len(text) > 400:
            continue

        low = text.lower()
        if "отбой" in low:
            status, kind = "clear", "uav"
            if "ракетн" in low:
                kind = "missile"
        elif "ракетн" in low:
            status, kind = "danger", "missile"
        elif "пво" in low:
            status, kind = "danger", "pvo"
        elif "артилл" in low:
            status, kind = "danger", "artillery"
        elif "бпла" in low or "дрон" in low:
            status, kind = "danger", "uav"
        else:
            continue  # не алерт — пропускаем

        regions = sorted(set(m.group(0).strip() for m in REGION_RE.finditer(text)))
        at = times[i] if i < len(times) else ""
        eid = hashlib.md5(f"{text}|{at}".encode()).hexdigest()[:12]
        rows.append({
            "id": f"tg_{eid}", "kind": kind, "status": status,
            "region": ", ".join(regions) or "Россия",
            "lat": None, "lon": None, "at": at, "text": text, "source": "tg",
        })
    print(f"[tg] алертов распознано: {len(rows)}")
    return rows


def load_old() -> dict:
    try:
        with open(DATA_FILE, encoding="utf-8") as f:
            return json.load(f)
    except (FileNotFoundError, json.JSONDecodeError):
        return {"updated": "", "events": []}


def main():
    markers, updated = fetch_state()
    radar_rows = normalize_radar(markers)
    tg_rows = fetch_telegram()

    old = load_old()
    by_id = {e["id"] + e["kind"]: e for e in old.get("events", [])}
    for e in radar_rows + tg_rows:
        by_id[e["id"] + e["kind"]] = e

    events = sorted(by_id.values(), key=lambda e: e["at"] or "", reverse=True)[:FEED_LIMIT]

    data = {
        "updated": updated,
        "active": len(radar_rows),
        "events": events,
    }
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print(f"маркеров радара: {len(radar_rows)}, всего в хранилище: {len(events)}")


if __name__ == "__main__":
    main()
