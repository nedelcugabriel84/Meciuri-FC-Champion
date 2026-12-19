import json
import re
import urllib.request
from datetime import datetime, timezone
from bs4 import BeautifulSoup

SOURCES = [
    ("2015 S1", "https://amfb.ro/competitii/campionat-minifotbal/2015-seria1/"),
    ("2014 S1", "https://amfb.ro/competitii/campionat-minifotbal/2014-seria1/"),
]

DATE_DDMMYYYY_RE = re.compile(r"\b(\d{1,2}[./-]\d{1,2}[./-]\d{2,4})\b")
STAGE_RE = re.compile(r"\bETAPA\s*(\d+)\b", re.IGNORECASE)
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")


def fetch_html(url: str) -> str:
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36",
            "Accept-Language": "ro-RO,ro;q=0.9,en;q=0.8",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        return resp.read().decode("utf-8", errors="replace")


def normalize_ro_date(raw_date: str | None) -> tuple[str | None, str | None, str | None, str | None, str | None]:
    if not raw_date:
        return None, None, None, None, None
    norm = raw_date.strip().replace("-", ".").replace("/", ".")
    parts = norm.split(".")
    if len(parts) != 3:
        return None, None, None, None, None
    day = parts[0].zfill(2)
    month = parts[1].zfill(2)
    year = parts[2]
    if len(year) == 2:
        year = "20" + year
    ro_fmt = f"{day}.{month}.{year}"
    iso_fmt = f"{year}-{month}-{day}"
    return ro_fmt, iso_fmt, day, month, year


def extract_stage_and_date(text: str) -> tuple[str | None, str | None]:
    stage_m = STAGE_RE.search(text)
    stage = f"Etapa {stage_m.group(1)}" if stage_m else None

    date_m = DATE_DDMMYYYY_RE.search(text)
    raw_date = date_m.group(1) if date_m else None
    return stage, raw_date


def parse_matches(cat: str, html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    matches = []

    current_date_raw = None
    current_stage = None

    for el in soup.find_all(["h1", "h2", "h3", "h4", "p", "div", "table"]):
        if el.name != "table":
            if el.find("table"):
                continue
            txt = re.sub(r"\s+", " ", el.get_text(" ", strip=True))
            if 0 < len(txt) <= 140 and ("data" in txt.lower() or "etapa" in txt.lower()):
                stage, raw_date = extract_stage_and_date(txt)
                if stage:
                    current_stage = stage
                if raw_date:
                    current_date_raw = raw_date
            continue

        table_date_raw = current_date_raw
        table_stage = current_stage

        for tr in el.select("tr"):
            cols = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.select("th, td")]
            if not cols:
                continue

            line = " | ".join(cols)
            stage, raw_date = extract_stage_and_date(line)
            if stage:
                table_stage = stage
                current_stage = stage
            if raw_date:
                table_date_raw = raw_date
                current_date_raw = raw_date

            if "champion" in line.lower() and TIME_RE.search(line):
                time_m = TIME_RE.search(line)
                time_str = f"{int(time_m.group(1)):02d}:{time_m.group(2)}"
                date_ro, date_iso, day, month, year = normalize_ro_date(table_date_raw)

                teams_line = re.sub(r"^\d{1,2}:\d{2}\s*\|\s*", "", line)
                display_line = f"{time_str} | {teams_line}" if not line.startswith(time_str) else line

                matches.append({
                    "cat": cat,
                    "half": "Tur",
                    "stage": table_stage,
                    "raw": display_line,
                    "cols": cols,
                    "venue": "Coresi",
                    "date_raw": date_ro or table_date_raw,
                    "match_date": date_ro or "",
                    "date": date_iso or "",
                    "date_iso": date_iso,
                    "day": day,
                    "month": month,
                    "year": year,
                    "time": time_str,
                    "pending_return": False,
                })

    matches.append({
        "cat": cat,
        "half": "Retur",
        "stage": "Retur",
        "raw": "Retur neafisat inca!",
        "opponent": "Retur neafisat inca!",
        "cols": [],
        "venue": "Coresi",
        "date_raw": None,
        "match_date": "",
        "date": "",
        "date_iso": None,
        "day": None,
        "month": None,
        "year": None,
        "time": None,
        "pending_return": True,
    })

    return matches


def main() -> None:
    all_matches = []
    for cat, url in SOURCES:
        try:
            all_matches.extend(parse_matches(cat, fetch_html(url)))
        except Exception as exc:
            all_matches.append({
                "cat": cat,
                "half": "Tur",
                "stage": None,
                "raw": f"Eroare la citire: {exc}",
                "venue": "Coresi",
                "date_raw": None,
                "match_date": "",
                "date": "",
                "date_iso": None,
                "day": None,
                "month": None,
                "year": None,
                "time": None,
                "pending_return": False,
            })

    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "matches": all_matches,
    }
    with open("matches.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
