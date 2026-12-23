"""Hides personal data on this computer, before anything goes to the AI.

Numbers have fixed formats, so patterns find them reliably. Names and addresses do not:
these patterns catch the usual contract wording and miss the rest. That is why the user
sees and can edit the masked text before it is sent.
"""

import re
from collections import Counter
from dataclasses import dataclass

LOWER, UPPER = "a-ząćęłńóśźż", "A-ZĄĆĘŁŃÓŚŹŻ"
WORD = f"[{UPPER}](?:[{LOWER}]+|[{UPPER}]+)"
NAME_PART = rf"{WORD}(?:-{WORD})?"
FULL_NAME = rf"{NAME_PART}(?:\s+{NAME_PART}){{1,3}}"

FIXED_FORMATS = [
    ("E-MAIL", r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+"),
    ("NUMER KONTA", r"\b(?:PL\s?)?\d{2}(?:\s?\d{4}){6}\b"),
    ("NUMER KSIĘGI", r"\b[A-Z]{2}\d[A-Z]/\d{8}/\d\b"),
    ("PESEL", r"\b\d{11}\b"),
    ("DOKUMENT", r"\b(?:[A-Z]{3}\s?\d{6}|[A-Z]{2}\s?\d{7})\b"),
    ("NIP", r"(?<=NIP)[:\s]*\d{3}-?\d{3}-?\d{2}-?\d{2}\b"),
    ("TELEFON", r"(?:\+48\s?)?\b\d{3}[ -]\d{3}[ -]\d{3}\b(?!\s*(?:zł|PLN|,\d))"),
    ("TELEFON", r"(?i:(?<=tel)|(?<=telefon)|(?<=kom))[.:\s]*(?:\+48\s?)?\d{9}\b"),
    ("ADRES", rf"(?:\b(?:ul|al|os|pl)\.|\b[Uu]lic[ayęąi]\b|\b[Aa]lej[aeięą]\b|\b[Oo]siedl[eua]\b)"
              rf"\s*(?:[{UPPER}\d][\w.-]*\s+){{1,5}}?\d+[A-Za-z]?\b"
              rf"(?:\s*/\s*\d+[A-Za-z]?)?(?:\s*(?:m|lok)\.?\s*\d+[A-Za-z]?)?"),
    ("KOD I MIASTO", rf"\b\d{{2}}-\d{{3}}\b(?:\s+{NAME_PART})?"),
]

NAME_CUES = [
    rf"\b(?:Pan(?:em|ią|i|u|a)?|PAN(?:EM|IĄ|I)?|Wynajmując\w+:|Najemc\w+:|[Ii]mię i nazwisko:?)\s+({FULL_NAME})",
    rf"\b({FULL_NAME})(?=,?\s*\(?(?:zam\.|zamieszka\w+|legitymując\w+|urodzon\w+|syn\w*\b|córk\w+|(?:nr )?PESEL))",
]
NOT_NAMES = re.compile(r"(?i)wynajmując|najemc|pan(?:em|ią|i|u|a)?$|umow|lokal|właściciel|strony?$")
ENDINGS = ("iego", "iemu", "owi", "ego", "emu", "iem", "em", "im", "ym", "ą", "ę", "y", "i", "a", "ej")


@dataclass(frozen=True)
class Masked:
    text: str
    counts: dict[str, int]


def _stem(word: str) -> str:
    """Polish names change endings ("Janem" / "Jan"), so match on the part that stays."""
    for ending in sorted(ENDINGS, key=len, reverse=True):
        if word.lower().endswith(ending) and len(word) - len(ending) >= 3:
            return word[: -len(ending)]
    return word


def _find_names(text: str) -> set[str]:
    words = set()
    for cue in NAME_CUES:
        for match in re.finditer(cue, text):
            words |= {w for w in re.split(r"[\s-]+", match[1]) if not NOT_NAMES.match(w)}
    return {_stem(w) for w in words if len(w) >= 3}


def mask(text: str) -> Masked:
    counts: Counter[str] = Counter()

    def hide(label: str, pattern: str, text: str) -> str:
        text, n = re.subn(pattern, lambda m: f" [{label}]" if m[0][0] in " .:" else f"[{label}]", text)
        counts[label] += n
        return text

    stems = _find_names(text)
    for label, pattern in FIXED_FORMATS:
        text = hide(label, pattern, text)
    if stems:
        forms = {s for stem in stems for s in (stem.capitalize(), stem.upper())}
        one = rf"(?:{'|'.join(re.escape(s) for s in sorted(forms, key=len, reverse=True))})[{LOWER}{UPPER}]{{0,4}}"
        text = hide("IMIĘ I NAZWISKO", rf"\b{one}\b(?:[\s-]+{one}\b)*", text)
    return Masked(text, {label: n for label, n in counts.items() if n})
