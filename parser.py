import json
import re
import os
from datetime import datetime, timezone

import requests

# --- НАСТРОЙКИ ---
# Имя телеграм-канала с алертами (без @). Проверьте, что совпадает с вашим!
CHANNEL = "radar_rossii"

DATA_FILE = "data.json"


def fetch_channel():
    """Забирает страницу канала t.me/s/<CHANNEL> (публичный веб-просмотр)."""
    url = f"https://t.me/s/{CHANNEL}"
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
                      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36"
    }
    resp = requests.get(url, headers=headers, timeout=30)
    resp.raise_for_status()
    return resp.text


def parse_messages(html):
    """Вытаскивает из страницы канала время и текст постов."""
    messages = []
    # Время поста: <time datetime="2026-12-08T01:30:00+00:00">
    times = re.findall(r'<time[^>]+datetime="([^"]+)"', html)
    # Текст поста: блоки с классом tgme_widget_message_text
    texts = re.findall(
        r'<div class="tgme_widget_message_text[^"]*"[^>]*>(.*?)</div>',
        html, re.DOTALL
    )
    for i, text in enumerate(texts):
        # Чистим html-теги
        clean = re.sub(r"<br\s*/?>", "\n", text)
        clean = re.sub(r"<[^>]+>", "", clean)
        clean = clean.replace("&nbsp;", " ").replace("&amp;", "&")
        clean = clean.replace("&lt;", "<").replace("&gt;", ">")
        clean = clean.replace("&quot;", '"').replace("#39;", "'")
        clean = clean.strip()
        if not clean:
            continue
        ts = times[i] if i < len(times) else None
        messages.append({"time": ts, "text": clean})
    return messages


ALERT_KEYWORDS = ("алерт", "внимание", "сирена", "бпла", "дрон", "шахед",
                  "атака", "ракет", "угроза", "пкт")


def is_alert(text):
    low = text.lower()
    return any(k in low for k in ALERT_KEYWORDS)


COORD_RE = re.compile(r"(\d{1,2}[.,]\d{3,})\s*[,\s]\s*(\d{1,3}[.,]\d{3,})")


def extract_coords(text):
    m = COORD_RE.search(text)
    if not m:
        return None
    try:
        lat = float(m.group(1).replace(",", "."))
        lon = float(m.group(2).replace(",", "."))
        return {"lat": lat, "lon": lon}
    except ValueError:
        return None


def main():
    html = fetch_channel()
    messages = parse_messages(html)
    alerts = [m for m in messages if is_alert(m["text"])]
    print(f"[tg] алертов распознано: {len(alerts)}")

    # Готовим маркеры радара: координаты из текстов алертов
    new_markers = []
    for a in alerts:
        coords = extract_coords(a["text"])
        if coords:
            new_markers.append({
                "lat": coords["lat"],
                "lon": coords["lon"],
                "text": a["text"][:200],
                "time": a["time"],
            })
    print(f"маркеров радара: {len(new_markers)}")

    # Подгружаем прежние данные и объединяем
    existing_markers = []
    if os.path.exists(DATA_FILE):
        try:
            with open(DATA_FILE, "r", encoding="utf-8") as f:
                old = json.load(f)
            existing_markers = old.get("markers", [])
        except (json.JSONDecodeError, KeyError):
            pass

    # Не дублируем старые маркеры
    seen = {(m.get("lat"), m.get("lon"), m.get("time")) for m in existing_markers}
    for m in new_markers:
        key = (m["lat"], m["lon"], m["time"])
        if key not in seen:
            existing_markers.append(m)
            seen.add(key)
    print(f"всего в хранилище: {len(existing_markers)}")

    data = {
        "updated": datetime.now(timezone.utc).isoformat(),
        "channel": CHANNEL,
        "alerts": alerts[:50],
        "markers": existing_markers[-200:],
    }
    with open(DATA_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
    print(f"[ok] {DATA_FILE} записан, время: {data['updated']}")


if __name__ == "__main__":
    main()
