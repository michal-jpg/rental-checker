"""About 4,800 clauses from 68 public leases, house rules and repair rules, with traps marked.

    python evaluation/leases.py      downloads the documents (once)

Like real_clauses.py: the text belongs to its authors, so the project keeps only links (leases_sources.json) and our
labels (leases_labels.json: null for fair, or the type and where the bad words start and end, under a fingerprint of the clause).
Every author is on one side: "learn" may be used for training, "check" only for choosing between ideas.
Labels: one AI reader per clause; a second one, who did not know the first answer, read all flagged clauses and 420 others.
Clauses they disagreed on are left out, and so is every clause that shares nine words in a row with a final test.
"""

import html
import io
import json
import re
import urllib.request
import zipfile

from real_clauses import HERE, fingerprint, read, split, tidy

FOLDER = HERE / "public" / "leases"
SOURCES = json.loads((HERE / "leases_sources.json").read_text())


def text(data: bytes) -> str:
    if not data.startswith(b"PK\x03\x04"):
        return read(data)
    page = zipfile.ZipFile(io.BytesIO(data)).read("word/document.xml").decode("utf8")
    page = re.sub(r"<w:tab/>|<w:br/>", " ", re.sub(r"</w:p>", "\n", page))
    return tidy(html.unescape(re.sub(r"<[^>]+>", "", page)))


def load(side: str) -> list[dict]:
    """Clauses with a label. Reading the files takes a while, so the result is kept next to them."""
    labels, kept = json.loads((HERE / "leases_labels.json").read_text()), FOLDER / "clauses.json"
    if not kept.exists():
        if missing := [n for group in SOURCES.values() for n in group if not (FOLDER / n).exists()]:
            raise SystemExit(f"Run this first: python evaluation/leases.py ({len(missing)} documents missing)")
        kept.write_text(json.dumps({n: split(text((FOLDER / n).read_bytes())) for group in SOURCES.values() for n in group}, ensure_ascii=False))
    seen, found = set(), []
    for name, clauses in json.loads(kept.read_text()).items():
        for clause in clauses:
            id_ = fingerprint(clause)
            if name in SOURCES[side] and id_ in labels and id_ not in seen:
                seen.add(id_)
                kind, start, end = labels[id_] or (None, None, None)
                found.append({"id": id_, "lease": name, "text": clause, "type": kind, "sketchy": kind is not None, "start": start, "end": end})
    return found


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    for group in SOURCES.values():
        for name, source in group.items():
            if not (FOLDER / name).exists():
                request = urllib.request.Request(source["url"], headers={"User-Agent": "Mozilla/5.0"})
                (FOLDER / name).write_bytes(urllib.request.urlopen(request, timeout=40).read())
    for side in SOURCES:
        rows = load(side)
        print(f"{side}: {len(rows)} clauses from {len(SOURCES[side])} documents, {sum(r['sketchy'] for r in rows)} sketchy")
