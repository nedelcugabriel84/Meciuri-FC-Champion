import json
import re
import urllib.request
from datetime import datetime, timezone
from bs4 import BeautifulSoup

SOURCES = [
    ("2015 S1", "https://amfb.ro/competitii/campionat-minifotbal/2015-seria1/"),
    ("2014 S1", "https://amfb.ro/competitii/campionat-minifotbal/2014-seria1/"),
]

DATE_RE = re.compile(r"\b(\d{1,2}[./-]\d{1,2}(?:[./-]\d{2,4})?)\b")
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")


def fetch_html(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")


def parse_date_parts(raw_date: str | None) -> tuple[str | None, str | None, str | None, str | None]:
    if not raw_date:
        return None, None, None, None
    norm = raw_date.replace("-", ".").replace("/", ".")
    parts = norm.split(".")
    if len(parts) < 2:
        return None, None, None, None
    day = parts[0].zfill(2)
    month = parts[1].zfill(2)
    year = parts[2] if len(parts) >= 3 and parts[2] else str(datetime.now().year)
    if len(year) == 2:
        year = "20" + year
    return f"{year}-{month}-{day}", day, month, year


def parse_matches(cat: str, html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    matches = []
    for tr in soup.select("table tr"):
        cols = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.select("th, td")]
        if not cols:
            continue
        line = " | ".join(cols)
        if "champion" in line.lower():
            date_match = DATE_RE.search(line)
            time_match = TIME_RE.search(line)
            raw_date = date_match.group(1) if date_match else None
            date_iso, day, month, year = parse_date_parts(raw_date)
            time_str = f"{int(time_match.group(1)):02d}:{time_match.group(2)}" if time_match else None
            matches.append({
                "cat": cat,
                "raw": line,
                "cols": cols,
                "date_raw": raw_date,
                "date": date_iso or raw_date or "",
                "date_iso": date_iso,
                "day": day,
                "month": month,
                "year": year,
                "time": time_str,
            })

    return matches


def main() -> None:
    all_matches = []
    for cat, url in SOURCES:
        try:
            all_matches.extend(parse_matches(cat, fetch_html(url)))
        except Exception as exc:
            all_matches.append({"cat": cat, "raw": f"Eroare la citire: {exc}"})

    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "matches": all_matches,
    }
    with open("matches.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()

