import json
import re
import urllib.request
from datetime import datetime, timezone
from bs4 import BeautifulSoup

SOURCES = [
    ("2015 S1", "https://amfb.ro/competitii/campionat-minifotbal/2015-seria1/"),
    ("2014 S1", "https://amfb.ro/competitii/campionat-minifotbal/2014-seria1/"),
]

def fetch_html(url: str) -> str:
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return resp.read().decode("utf-8", errors="replace")

def parse_matches(cat: str, html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    matches = []
    for tr in soup.select("table tr"):
        cols = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.select("th, td")]
        line = " | ".join(cols)
        if "champion" in line.lower():
            matches.append({"cat": cat, "raw": line})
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
