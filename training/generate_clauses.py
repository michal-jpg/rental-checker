"""Writes practice clauses with their labels, for training a model to spot sketchy wording.

    python training/generate_clauses.py

Each line has the text, its type (or null if fair) and where the sketchy words start and end.
Every fifth wording goes only to the validation file, so it shows whether the model has learned the
idea or just the sentences.
"""

import json
import random
import re
import sys
from pathlib import Path

HERE = Path(__file__).parent
sys.path.insert(0, str(HERE))

import clause_dry  # noqa: E402
import clause_extra  # noqa: E402
import clause_formal  # noqa: E402
import clause_law  # noqa: E402
import clause_long  # noqa: E402
import clause_pairs  # noqa: E402
import clause_phrases as C  # noqa: E402

COPIES = {"train": 2, "valid": 2}  # versions of each wording, with other names, amounts and typing
ITEMS = [("krzesło", "krzesła", "krzesło"), ("lampa", "lampy", "lampę"), ("lodówka", "lodówki", "lodówkę"), ("regał", "regału", "regał"),
         ("stół", "stołu", "stół"), ("materac", "materaca", "materac"), ("zmywarka", "zmywarki", "zmywarkę"), ("biurko", "biurka", "biurko")]
TENANT = [{"N": "Najemca", "Ng": "Najemcy", "Na": "Najemcę", "Ni": "Najemcą"},
          {"N": "Lokator", "Ng": "Lokatora", "Na": "Lokatora", "Ni": "Lokatorem"}]
LANDLORD = [{"W": "Wynajmujący", "Wg": "Wynajmującego", "Wd": "Wynajmującemu", "Wi": "Wynajmującym"},
            {"W": "Właściciel", "Wg": "Właściciela", "Wd": "Właścicielowi", "Wi": "Właścicielem"}]
HOURS = [("godzinę", "godziny"), ("dwie godziny", "dwóch godzin"), ("30 minut", "30 minut"), ("pół godziny", "pół godziny")]
PLAIN = str.maketrans("ąćęłńóśźżĄĆĘŁŃÓŚŹŻ", "acelnoszzACELNOSZZ")


def write(template: str, rng: random.Random) -> dict:
    item, hours = rng.choice(ITEMS), rng.choice(HOURS)
    money = lambda: f"{rng.randrange(200, 6000, 50):,}".replace(",", rng.choice([" ", ""])) + rng.choice([" zł", " zł", " PLN", " złotych"])  # noqa: E731
    text = template.format(i=item[0], ig=item[1], ia=item[2], h=hours[0], hg=hours[1], a=money(), b=money(), d=rng.choice([5, 7, 10, 14]),
                           **rng.choice(TENANT), **rng.choice(LANDLORD))
    text = text[0].upper() + text[1:] if text[0] != "«" else "«" + text[1].upper() + text[2:]
    if rng.random() < 0.15:  # people often type without Polish letters
        text = text.translate(PLAIN)
    if rng.random() < 0.15:  # and without a capital or a full stop
        text = re.sub(r"^«?\w", lambda m: m[0].lower(), text).removesuffix(".")
    if rng.random() < 0.2:
        text = f"{rng.randint(1, 9)}. {text}"
    start, end = text.find("«"), text.find("»") - 1
    return {"text": text.replace("«", "").replace("»", ""), "start": start if start >= 0 else None, "end": end if start >= 0 else None}


def clauses(split: str, copies: int, seed: int = 1) -> list[dict]:
    rng, found = random.Random(f"{seed}-{split}"), {}
    groups = [(kind, True, block) for kind, block in C.SKETCHY.items()] + [(kind, False, block) for kind, block in C.FAIR.items()]
    for topic, sketchy, block in [*groups, ("other", False, C.OTHER)]:
        for number, template in enumerate(C.lines(block)):
            if (number % 5 == 4) != (split == "valid"):
                continue
            for _ in range(copies):
                clause = write(template, rng)
                found[clause["text"]] = clause | {"type": topic if sketchy else None, "topic": topic, "wording": f"{topic}-{sketchy}-{number}"}
    if split == "train":  # never in the validation file, so old and new scores can be compared
        for source, sketchy, blocks in (("more", True, clause_pairs.SKETCHY), ("more", False, clause_pairs.FAIR),
                                        ("formal", True, clause_formal.SKETCHY), ("formal", False, clause_formal.FAIR),
                                        ("law", True, clause_law.SKETCHY), ("law", False, clause_law.FAIR),
                                        ("extra", True, clause_extra.SKETCHY), ("extra", False, clause_extra.FAIR),
                                        ("long", True, clause_long.SKETCHY), ("long", False, clause_long.FAIR),
                                        ("dry", True, clause_dry.SKETCHY), ("dry", False, clause_dry.FAIR)):
            for topic, block in blocks.items():
                for number, template in enumerate(C.lines(block)):
                    for _ in range(copies):
                        clause = write(template, rng)
                        found[clause["text"]] = clause | {"type": topic if sketchy else None, "topic": topic, "wording": f"{topic}-{sketchy}-{source}-{number}"}
    result = list(found.values())  # a dict drops exact repeats
    rng.shuffle(result)
    return result


def main() -> None:
    (HERE / "data").mkdir(exist_ok=True)
    for split, copies in COPIES.items():
        rows = clauses(split, copies)
        with open(HERE / "data" / f"clauses_{split}.jsonl", "w") as file:
            file.writelines(json.dumps(row, ensure_ascii=False) + "\n" for row in rows)
        sketchy = sum(r["type"] is not None for r in rows)
        print(f"{split}: {len(rows)} clauses from {len({r['wording'] for r in rows})} wordings, {sketchy} sketchy and {len(rows) - sketchy} fair")


if __name__ == "__main__":
    main()
