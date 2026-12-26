"""For rules that read the contract text themselves, without AI."""

import re

from ..verify import MAX_QUOTE

HEADING = re.compile(r"^(\s*§[^\n]{0,60}[^.;,\s])[ \t]*\n(?=\s*(?:\d{1,2}[.)]|[A-ZĄĆĘŁŃÓŚŹŻ]))", re.M)
SENTENCE_END = re.compile(r"(?<=[.;])\s+(?=§|\d{1,2}[.)]\s|[a-z]\)\s|[A-ZĄĆĘŁŃÓŚŹŻ])|\n\s*(?=§|\d{1,2}[.)]\s|[a-z]\)\s|[-•–]\s)")
NUMBERING = re.compile(r"^(?:§\s*\d+\.?\s*|\d{1,2}[.)]\s+|[a-z]\)\s+|[-•–]\s+)+")


def sentences(text: str) -> list[str]:
    parts = SENTENCE_END.split(HEADING.sub(r"\1.\n", text))
    return [NUMBERING.sub("", " ".join(part.split())) for part in parts]


def quote_around(sentence: str, match: re.Match) -> str:
    """The whole sentence, or whole words around the match if the sentence is too long to quote."""
    if len(sentence) <= MAX_QUOTE:
        return sentence
    start, end = max(0, match.start() - 250), min(len(sentence), match.end() + 250)
    start = sentence.index(" ", start) + 1 if start else 0
    end = sentence.rindex(" ", 0, end) if end < len(sentence) else end
    return sentence[start:end]
