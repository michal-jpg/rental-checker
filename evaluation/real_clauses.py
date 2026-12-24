"""Clauses from real public lease templates. Most are fair, as in a real lease, so they show the true false alarm rate.

    python evaluation/real_clauses.py      downloads the templates (once)

Their text belongs to their authors, so the project keeps only links and our labels (real_labels.json,
under a fingerprint of each clause). Whole leases are on one side: "learn" may be used for training, "check" never.
The two templates of the final lease test (public.py) are not here.
"""

import hashlib
import html
import json
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "src"))

from rental_checker.pdf_text import extract_text, tidy  # noqa: E402

FOLDER = HERE / "public" / "real"
SOURCES = {
    "learn": {
        "lublin": "https://pomocprawna.oic.lublin.pl/wp-content/uploads/2024/04/Umowa-najem-okazjonalny-do-druku-i-uzupelnienia-recznie.pdf",
        "forests": "https://www.gov.pl/attachment/f91b6425-9e23-41d6-a5f1-2b7d31085a3b",
        "uw_sokrates": "https://bssoc.uw.edu.pl/wp-content/uploads/sites/154/2023/03/Umowa-najmu.pdf",
        "uw_dpn": "https://www.uw.edu.pl/wp-content/uploads/2021/02/umowa-najmu-pomieszczen-w-dpn.pdf",
    },
    "check": {
        "inewi": "https://cdnblog.inewi.pl/payload-inewi-files/Umowa-Najmu-Okazjonalnego.pdf",
        "lawinsider": "https://lawinsider.com/pl/contracts/5lCkTfC9XlK",
        "municipal": "https://lawinsider.com/pl/contracts/1A0gP0u8EpZ",
        "amu_dorm": "https://amu.edu.pl/__data/assets/pdf_file/0020/22754/Zarzadzenie-90-zalacznik-1-umowa-najmu-DS.pdf",
        "rendin": "https://a.storyblok.com/f/103362/x/96e784d673/rendin-example-agreement-pl_watermark.pdf",
    },
}


def read(data: bytes) -> str:
    if data.startswith(b"%PDF-"):
        return extract_text(data)
    page = re.sub(r"(?s)<(script|style).*?</\1>", " ", data.decode("utf-8", "replace"))
    page = re.sub(r"<(?:br|/p|/li|/h\d|/div)[^>]*>", "\n", page)
    return tidy(html.unescape(re.sub(r"<[^>]+>", " ", page)))


def split(text: str) -> list[str]:
    """One item per numbered point, without its number. Blanks become ____."""
    text = re.sub(r"[.…_]{3,}(?:[\s.…_]*[.…_]{2,})*", " ____ ", text)
    points = re.split(r"\n\s*(?=(?:§\s*\d+|\d{1,2}(?:\.\d{1,2})*[.)]\s*\D|[a-z]\)\s|[-•–]\s))", text)
    found = []
    for point in points:
        point = re.sub(r"^§\s*\d+\.?\s*", "", re.sub(r"\s+", " ", point).strip())
        point = re.sub(r"^(?:\d{1,2}(?:\.\d{1,2})*[.)]|[a-z]\)|[-•–])\s*", "", point).strip()
        if 6 <= len(point.split()) <= 90:
            found.append(point)
    return found


def fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def downloaded() -> bool:
    return all((FOLDER / name).exists() for side in SOURCES.values() for name in side)


def raw(side: str) -> list[dict]:
    seen, found = set(), []
    for name in SOURCES[side]:
        for text in split(read((FOLDER / name).read_bytes())):
            if text not in seen:
                seen.add(text)
                found.append({"id": fingerprint(text), "lease": name, "text": text})
    return found


def load(side: str) -> list[dict]:
    """Same shape as the test clauses. A clause without a label (the page changed) is left out."""
    if not downloaded():
        raise SystemExit("Run this first: python evaluation/real_clauses.py")
    labels = json.loads((HERE / "real_labels.json").read_text())
    return [c | {"type": labels[c["id"]], "sketchy": labels[c["id"]] is not None} for c in raw(side) if c["id"] in labels]


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    for side in SOURCES.values():
        for name, url in side.items():
            if not (FOLDER / name).exists():
                request = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
                (FOLDER / name).write_bytes(urllib.request.urlopen(request, timeout=30).read())
    for side in SOURCES:
        print(f"{side}: {len(raw(side))} clauses from {len(SOURCES[side])} leases")
