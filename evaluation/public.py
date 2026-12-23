"""Two real lease templates from the web, with the blanks filled in. Part of the final test.

    python evaluation/public.py      downloads them (once)

Their text belongs to their authors, so the project keeps only the links, a checksum and our answers.
"""

import hashlib
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE.parent / "src"))

from rental_checker.pdf_text import extract_text  # noqa: E402

FOLDER = HERE / "public"
BLANK = r"[.…]{3,}(?:\s*[.…]+)*"
TEMPLATES = [
    {
        "id": "pko", "url": "https://bankomania.pkobp.pl/media_files/89709983-ea73-47b0-9fa5-2866aa708b49.pdf",
        "sha256": "260fcc2af3a9d590acc3ad8f88980f37b3135c444a01523373af1e0968ccc409",
        "fill": [(rf"(czynszu w wysokości\s+){BLANK}", r"\g<1>2 400,00"), (rf"(kaucję zwrotną w wysokości\s+){BLANK}", r"\g<1>4 800,00")],
        "quotes": [r"Najemca zobowiązuje się do zapłaty.{0,120}?co miesiąc", r"Najemca zobowiązuje się wpłacić Wynajmującemu kaucję.{0,40}? zł",
                   r"Wynajmujący zobowiązuje się zwrócić kaucję.{0,60}?30\s+dni od dnia wygaśnięcia niniejszej umowy"],
        "facts": {"rent": {"amount_pln": 2400, "includes_other_charges": "no", "quote": 0},
                  "deposit": {"amount_pln": 4800, "months_of_rent": None, "quote": 1},
                  "deposit_return": {"deadline_number": 30, "deadline_unit": "days", "starts_from": "contract_end", "refund": "yes", "quote": 2}},
        "findings": {"R1": "no_problem", "R2": "check"},
    },
    {
        "id": "certum", "url": "https://files.certum.eu/documents/templates/Umowa-najmu-lokalu-mieszkalnego-wzor.pdf",
        "sha256": "c4af07f02664b021fc053243de83b16cd284790b337ca539f5862b9ffacb8743",
        "fill": [(rf"(za jeden miesiąc wynosi\s+){BLANK}", r"\g<1>1 800 "), (rf"(kaucję w wysokości\s+){BLANK}", r"\g<1>3 600 ")],
        "quotes": [r"Strony ustaliły, że czynsz najmu za jeden miesiąc wynosi.{0,250}?złotych miesięcznie",
                   r"Najemca wpłaca Wynajmującemu\s+kaucję w wysokości.{0,250}?złotych",
                   r"kaucję Wynajmujący ma obowiązek\s+zwrócić w kwocie pomniejszonej o niespłacone przez najemcę zobowiązania"],
        "facts": {"rent": {"amount_pln": 1800, "includes_other_charges": "no", "quote": 0},
                  "deposit": {"amount_pln": 3600, "months_of_rent": None, "quote": 1},
                  "deposit_return": {"deadline_number": None, "deadline_unit": None, "starts_from": "not_stated", "refund": "yes", "quote": 2},
                  "deductions": {"scope": "owed_by_tenant", "quote": 2}},
        "findings": {"R1": "no_problem", "R2": "missing"},
    },
]


def downloaded() -> bool:
    return all((FOLDER / f"{t['id']}.pdf").exists() for t in TEMPLATES)


def cases() -> list[dict]:
    """Same shape as the cases in locked.json, but with a whole text instead of clauses in a frame."""
    if not downloaded():
        raise SystemExit("Run this first: python evaluation/public.py")
    found = []
    for t in TEMPLATES:
        data = (FOLDER / f"{t['id']}.pdf").read_bytes()
        if hashlib.sha256(data).hexdigest() != t["sha256"]:
            raise SystemExit(f"{t['id']}.pdf is not the version the answers were written for.")
        text = extract_text(data)
        for pattern, value in t["fill"]:
            text, count = re.subn(pattern, value, text)
            assert count == 1, (t["id"], pattern, count)
        text = re.sub(BLANK, "____", text)
        quotes = [re.search(pattern, text, re.S)[0] for pattern in t["quotes"]]
        found.append({"id": t["id"], "lease": "standard", "landlord": "unsure", "text": text, "clauses": quotes,
                      "facts": t["facts"], "findings": t["findings"]})
    return found


if __name__ == "__main__":
    FOLDER.mkdir(exist_ok=True)
    for t in TEMPLATES:
        request = urllib.request.Request(t["url"], headers={"User-Agent": "Mozilla/5.0"})
        (FOLDER / f"{t['id']}.pdf").write_bytes(urllib.request.urlopen(request, timeout=30).read())
    print(f"{len(cases())} templates ready")
