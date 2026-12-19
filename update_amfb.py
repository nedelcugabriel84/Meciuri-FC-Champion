import json
import re
import urllib.request
from datetime import datetime, timezone
from bs4 import BeautifulSoup

SOURCES = [
    ("2015 S1", "https://amfb.ro/competitii/campionat-minifotbal/2015-seria1/"),
    ("2014 S1", "https://amfb.ro/competitii/campionat-minifotbal/2014-seria1/"),
]

DATE_RE = re.compile(r"\b(\d{1,2}[./-]\d{1,2}[./-]\d{2,4})\b")
ISO_DATE_RE = re.compile(r"\b(\d{4}-\d{2}-\d{2})\b")
TIME_RE = re.compile(r"\b([01]?\d|2[0-3]):([0-5]\d)\b")

RO_MONTHS = {
    "ian": "01", "ianuarie": "01",
    "feb": "02", "februarie": "02",
    "mar": "03", "martie": "03",
    "apr": "04", "aprilie": "04",
    "mai": "05",
    "iun": "06", "iunie": "06",
    "iul": "07", "iulie": "07",
    "aug": "08", "august": "08",
    "sep": "09", "sept": "09", "septembrie": "09",
    "oct": "10", "octombrie": "10",
    "noi": "11", "nov": "11", "noiembrie": "11",
    "dec": "12", "decembrie": "12",
}
RO_DATE_WORD_RE = re.compile(
    r"\b(\d{1,2})\s+(ian(?:uarie)?|feb(?:ruarie)?|mar(?:tie)?|apr(?:ilie)?|mai|iun(?:ie)?|iul(?:ie)?|aug(?:ust)?|sep(?:t|tembrie)?|oct(?:ombrie)?|noi(?:embrie)?|nov|dec(?:embrie)?)\s+(\d{4})\b",
    re.IGNORECASE,
)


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


def parse_date_parts(raw_date: str | None) -> tuple[str | None, str | None, str | None, str | None]:
    if not raw_date:
        return None, None, None, None

    iso_m = ISO_DATE_RE.search(raw_date.strip())
    if iso_m:
        y, m, d = iso_m.group(1).split("-")
        return f"{y}-{m}-{d}", d, m, y

    word_m = RO_DATE_WORD_RE.search(raw_date)
    if word_m:
        d = word_m.group(1).zfill(2)
        m = RO_MONTHS[word_m.group(2).lower()]
        y = word_m.group(3)
        return f"{y}-{m}-{d}", d, m, y

    norm = raw_date.strip().replace("-", ".").replace("/", ".")
    parts = norm.split(".")
    if len(parts) != 3:
        return None, None, None, None

    day = parts[0].zfill(2)
    month = parts[1].zfill(2)
    year = parts[2]
    if len(year) == 2:
        year = "20" + year
    return f"{year}-{month}-{day}", day, month, year


def find_date_in_text(text: str) -> str | None:
    if not text:
        return None
    for rx in (ISO_DATE_RE, DATE_RE, RO_DATE_WORD_RE):
        m = rx.search(text)
        if m:
            return m.group(1) if rx is not RO_DATE_WORD_RE else m.group(0)
    return None


def parse_matches(cat: str, html: str) -> list[dict]:
    soup = BeautifulSoup(html, "html.parser")
    matches = []

    for table in soup.select("table"):
        caption = table.find("caption")
        table_date = find_date_in_text(caption.get_text(" ", strip=True)) if caption else None

        # Verifică doar un titlu imediat înaintea tabelului (nu tot documentul)
        if not table_date:
            prev = table.find_previous_sibling(["h2", "h3", "h4", "p"])
            if prev:
                table_date = find_date_in_text(prev.get_text(" ", strip=True))

        current_row_date = table_date

        for tr in table.select("tr"):
            cols = [re.sub(r"\s+", " ", td.get_text(" ", strip=True)) for td in tr.select("th, td")]
            if not cols:
                continue

            line = " | ".join(cols)
            row_date = find_date_in_text(line)
            if row_date:
                current_row_date = row_date

            if "champion" in line.lower():
                raw_date = row_date or current_row_date
                time_match = TIME_RE.search(line)
                date_iso, day, month, year = parse_date_parts(raw_date)
                time_str = f"{int(time_match.group(1)):02d}:{time_match.group(2)}" if time_match else None

                matches.append({
                    "cat": cat,
                    "raw": line,
                    "cols": cols,
                    "date_raw": raw_date,
                    "date": date_iso or "",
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
            all_matches.append({
                "cat": cat,
                "raw": f"Eroare la citire: {exc}",
                "date": "",
                "date_iso": None,
                "time": None,
            })

    payload = {
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "matches": all_matches,
    }
    with open("matches.json", "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)


if __name__ == "__main__":
    main()
