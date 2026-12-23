"""Writes made-up leases with their answers, for training a small local model.

    python training/generate.py            900 to practise on, 100 to watch progress with

The script chooses the facts first and then the words, so it knows every answer without anyone
labelling anything. The same seed always gives the same files, so they are not kept in git.
"""

import argparse
import json
import random
import sys
import textwrap
from pathlib import Path

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "src")]

import phrases as P  # noqa: E402
from rental_checker.facts import ContractFacts  # noqa: E402
from rental_checker.local_model import build_messages  # noqa: E402
from rental_checker.masking import mask  # noqa: E402

FIRST = ["Jan", "Anna", "Piotr", "Katarzyna", "Tomasz", "Maria", "Paweł", "Agnieszka", "Michał", "Ewa", "Krzysztof", "Monika"]
LAST = ["Przykład", "Wzorek", "Zmyślak", "Fikcja", "Szablon", "Próbny", "Makieta", "Atrapa"]
CITIES = ["Lublin", "Łódź", "Szczecin", "Katowice", "Rzeszów", "Białystok", "Toruń", "Kielce", "Olsztyn", "Opole"]
STREETS = ["Lipowa", "Klonowa", "Szkolna", "Ogrodowa", "Leśna", "Polna", "Kwiatowa", "Krótka", "Zielona"]
MONTHS = ["stycznia", "lutego", "marca", "kwietnia", "maja", "czerwca", "lipca", "sierpnia", "września", "października"]
TIMES = {1: "jedno", 2: "dwu", 3: "trzy", 4: "cztero", 5: "pięcio", 6: "sześcio", 7: "siedmio", 8: "ośmio",
         9: "dziewięcio", 10: "dziesięcio", 12: "dwunasto"}
GENITIVE = {2: "dwóch", 3: "trzech", 4: "czterech", 5: "pięciu", 6: "sześciu", 7: "siedmiu", 10: "dziesięciu",
            14: "czternastu", 20: "dwudziestu", 21: "dwudziestu jeden", 30: "trzydziestu", 45: "czterdziestu pięciu",
            60: "sześćdziesięciu", 90: "dziewięćdziesięciu"}
DEADLINES = {"days": [3, 5, 7, 10, 14, 20, 21, 25, 28, 30, 31, 40, 45, 60, 90, 120], "working_days": [3, 5, 7, 10, 14, 20, 25, 30, 45],
             "weeks": [1, 2, 3, 4, 5, 6, 8], "months": [1, 1, 1, 2, 3, 4, 6]}


class Writer:
    def __init__(self, rng: random.Random, split: str):
        self.rng, self.split = rng, split

    def pick(self, pool: list):
        """The last wording of every longer list is kept for the validation file, so it checks unseen words."""
        if len(pool) >= 5:
            pool = pool[-1:] if self.split == "valid" and self.rng.random() < 0.5 else pool[:-1]
        return self.rng.choice(pool)

    def chance(self, p: float) -> bool:
        return self.rng.random() < p

    def zl(self, amount: int) -> str:
        thousands = f"{amount:,}"
        return self.rng.choice([thousands.replace(",", " ") + " zł", thousands.replace(",", " ") + ",00 zł", f"{amount} zł",
                                thousands.replace(",", ".") + " zł", thousands.replace(",", ".") + ",00 zł",
                                thousands.replace(",", " ") + " PLN", thousands.replace(",", " ") + " złotych"])

    def deadline(self) -> tuple[int, str, str, str]:
        """number, unit, the form after "w ciągu", and the basic form after "to"."""
        r, unit = self.rng, self.rng.choices(list(DEADLINES), [6, 1, 1, 3])[0]
        n = r.choice(DEADLINES[unit])
        noun = {"days": "dni", "working_days": "dni roboczych", "weeks": "tygodnia" if n == 1 else "tygodni",
                "months": "miesiąca" if n == 1 else "miesięcy"}[unit]
        if n == 1:
            after = r.choice([noun, f"1 {noun}", f"jednego {noun}"])
        else:
            after = r.choice([str(n), str(n), f"{n} ({GENITIVE[n]})", GENITIVE[n]] if n in GENITIVE else [str(n)]) + f" {noun}"
        few = n in (2, 3, 4)
        basic = {"weeks": "tydzień" if n == 1 else "tygodnie" if few else "tygodni",
                 "months": "miesiąc" if n == 1 else "miesiące" if few else "miesięcy"}.get(unit, noun)
        return n, unit, after, f"{n} {basic}"

    def fill(self, text: str) -> str:
        """Fills in everything that has nothing to do with the answers."""
        r = self.rng
        person = lambda: f"{r.choice(FIRST)} {r.choice(LAST)}"  # noqa: E731
        address = lambda: f"ul. {r.choice(STREETS)} {r.randint(1, 99)}/{r.randint(1, 60)}"  # noqa: E731
        date = lambda y: f"{r.randint(1, 28)} {r.choice(MONTHS)} {y} r."  # noqa: E731
        return text.format(
            x=r.randint(2, 4), s=self.zl(r.choice([50, 100, 150, 200, 250, 300, 400, 500])), l=person(), t=person(), city=r.choice(CITIES),
            addr1=address(), addr2=address(), addr3=address(), p1=r.randint(10**10, 10**11 - 1), p2=r.randint(10**10, 10**11 - 1),
            tel=f"{r.randint(500, 899)} {r.randint(100, 999)} {r.randint(100, 999)}", date=date(2027), date2=date(2028),
            no=f"{r.randint(1, 99)}/2027", m=r.randint(25, 90), months=r.choice([6, 12, 18, 24, 36])).replace("r..", "r.")

    def money(self) -> tuple[list[str], dict]:
        """The clauses that matter, and the answers."""
        r = self.rng
        rent = r.randrange(1200, 6500, 50)
        facts = {
            "deposit": dict(status="not_found", amount_pln=None, months_of_rent=None, quote=None),
            "rent": dict(status="stated", amount_pln=rent, includes_other_charges="no"),
            "deposit_return": dict(status="not_found", refund="unclear", deadline_number=None, deadline_unit=None,
                                   starts_from="not_stated", quote=None),
            "deductions": dict(status="not_found", scope=None, quote=None),
            "indexation": dict(status="not_found", excluded=None, quote=None),
        }
        kind = r.choices(["alone", "combined", "unclear", "absent"], [80, 11, 5, 4])[0]
        if kind == "absent":
            facts["rent"] = dict(status="not_found", amount_pln=None, includes_other_charges="unclear", quote=None)
            clauses = []
        else:
            pool = {"alone": P.RENT, "combined": P.RENT_COMBINED, "unclear": P.RENT_UNCLEAR}[kind]
            clause = self.pick(pool).format(a=self.zl(rent), b=self.zl(rent + r.randrange(200, 900, 50)))
            facts["rent"]["quote"] = clause
            if kind == "combined":
                facts["rent"]["includes_other_charges"] = "yes"
            if kind == "unclear":
                facts["rent"] |= dict(status="unclear", amount_pln=None)
            clauses = [clause]

        if self.chance(0.06):
            if self.chance(0.7):
                clauses.append(self.pick(P.NO_DEPOSIT))
            return clauses, facts

        n = r.choice([1, 1, 2, 2, 2, 3, 3, 4, 5, 6, 7, 8, 9, 10, 12])
        kind = r.choices(["amount", "multiple", "both", "foreign"], [70, 17, 9, 4])[0]
        times = r.choice([TIMES[n], TIMES[n], f"{n}-"])
        dep = facts["deposit"] = dict(status="stated", amount_pln=None, months_of_rent=None)
        if kind == "foreign":
            clause = r.choice(P.DEPOSIT_FOREIGN).format(f=f"{r.randrange(500, 3000, 100)} {r.choice(['EUR', 'euro', 'USD'])}")
        elif kind == "multiple":
            template = self.pick(P.DEPOSIT_MULTIPLE)
            n = min(max(n, 2), 5) if "{rents}" in template else n
            dep["months_of_rent"] = n
            clause = template.format(n=times, rents=f"{r.choice([n, GENITIVE.get(n)])} miesięcznych czynszów"
                                     if "wysokości" in template else f"{ {2: 'dwóm', 3: 'trzem', 4: 'czterem', 5: 'pięciu'}.get(n)} miesięcznym czynszom")
        else:
            amount = rent * n if self.chance(0.7) or kind == "both" else r.randrange(1000, 30000, 500)
            dep["amount_pln"] = amount
            if kind == "both":
                dep["months_of_rent"] = n
            clause = self.pick(P.DEPOSIT if kind == "amount" else P.DEPOSIT_BOTH).format(a=self.zl(amount), n=times)
        dep["quote"] = clause
        clauses.append(clause)
        clauses += self.returning(facts)
        return clauses, facts

    def returning(self, facts: dict) -> list[str]:
        r, ret, clauses = self.rng, facts["deposit_return"], []
        kind = r.choices(["deadline", "no_deadline", "never", "sometimes", "silent"], [66, 9, 6, 9, 10])[0]
        inline = None
        if kind in ("deadline", "sometimes"):
            number, unit, after, basic = self.deadline()
            event, start = self.pick([e for e in P.EVENTS if e[1] == r.choices(
                ["vacating", "contract_end", "other", "not_stated"], [5, 2, 2, 1])[0]] or P.EVENTS[-1:])
            within = r.choice(["w terminie", "w ciągu", "nie później niż w ciągu"])
            template = self.pick(P.RETURN)
            clause = " ".join(template.format(w=within, W=within.capitalize(), d=after, n=basic, e=event).split()).replace(" .", ".")
            if "kaucję" in clause and clause.endswith(".") and self.chance(0.25):
                inline = self.pick(P.DEDUCTIONS_INLINE)
                clause = f"{clause[:-1]}, {inline[0]}."
            ret |= dict(status="stated", refund="yes", deadline_number=number, deadline_unit=unit, starts_from=start, quote=clause)
            clauses.append(clause)
            if kind == "sometimes":
                lost = self.pick(P.FORFEIT)
                clauses = [clause, lost] if self.chance(0.5) else [lost, clause]
                ret |= dict(refund="sometimes", quote=" ".join(clauses))
        elif kind == "no_deadline":
            clause, start = self.pick(P.RETURN_NO_DEADLINE)
            ret |= dict(status="stated", refund="yes", starts_from=start, quote=clause)
            clauses.append(clause)
        elif kind == "never":
            clause = r.choice(P.RETURN_NEVER)
            ret |= dict(status="stated", refund="never", quote=clause)
            clauses.append(clause)

        extra = []
        if inline:
            facts["deductions"] = dict(status="stated", scope=inline[1], quote=clause)
        elif kind != "never" and self.chance(0.4):
            wording, scope = self.pick(P.DEDUCTIONS)
            facts["deductions"] = dict(status="stated", scope=scope, quote=wording)
            extra.append(wording)
        # A sentence that itself says "return" would blur "the lease never mentions returning it".
        if kind not in ("never", "silent") and self.chance(0.35):
            wording, excluded = self.pick(P.INDEXATION)
            if excluded is not None:
                facts["indexation"] = dict(status="stated", excluded=excluded, quote=wording)
            extra.append(wording)
        r.shuffle(extra)
        return clauses + extra

    def lease(self) -> tuple[str, ContractFacts]:
        r = self.rng
        money, facts = self.money()
        noise = [self.fill(t) for t in r.sample(P.DISTRACTORS, r.randint(2, 8))]
        if facts["deposit"]["status"] == "stated" and self.chance(0.12):
            noise.append(self.fill(r.choice(P.OTHER_DEPOSIT)))
        if self.chance(0.06):
            noise.append(self.fill(r.choice(P.INJECTIONS)))
        r.shuffle(noise)
        cut = r.randint(0, len(noise))
        parts = [r.sample(P.SUBJECT, 1), r.sample(P.PERIOD, r.randint(1, 2)), money + noise[:cut // 3],
                 noise[cut // 3:], r.sample(P.CLOSING, r.randint(1, 4))]
        parts = [[self.fill(line) if "{" in line else line for line in part] for part in parts]
        if self.chance(0.3):  # the money can come after the duties too
            parts[2], parts[3] = parts[3], parts[2]
            heads = [P.HEADINGS[i] for i in (0, 1, 3, 2, 4)]
        else:
            heads = list(P.HEADINGS)
        style = r.choice(["paragraph", "paragraph", "article", "number", "dash", "plain"])
        lines = [self.fill(self.pick(P.OPENINGS))]
        for number, (head, part) in enumerate(zip(heads, parts), 1):
            if part and style != "plain":
                lines.append({"paragraph": f"§ {number}" + r.choice(["", f". {head}"]), "article": f"Art. {number}. {head}",
                              "number": f"{number}. {head}", "dash": head.upper()}[style])
            joined = self.chance(0.4)  # one block of text, or one line per sentence
            numbered = style == "paragraph" and not joined and self.chance(0.6)
            quoted_together = facts["deposit_return"]["quote"] or ""
            if joined:
                lines.append(" ".join(part))
                continue
            index = 0
            while index < len(part):
                line = part[index]
                # A quote made of two sentences must stay in one piece.
                if index + 1 < len(part) and f"{line} {part[index + 1]}" == quoted_together:
                    line, index = quoted_together, index + 1
                lines.append((f"{index + 1}. " if numbered else "- " if style == "dash" else "") + line)
                index += 1
        width = r.choice([70, 80, 90, 100, 10_000])  # PDFs break lines in the middle of sentences
        text = "\n".join(textwrap.fill(line, width, break_on_hyphens=False) for block in lines for line in block.split("\n"))
        return mask(text).text, ContractFacts(**facts)


def examples(count: int, split: str, seed: int = 1) -> list[tuple[str, ContractFacts]]:
    writer = Writer(random.Random(f"{seed}-{split}"), split)
    return [writer.lease() for _ in range(count)]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--train", type=int, default=900)
    parser.add_argument("--valid", type=int, default=100)
    args = parser.parse_args()
    out = HERE / "data"
    out.mkdir(exist_ok=True)
    for split, count in (("train", args.train), ("valid", args.valid)):
        with open(out / f"{split}.jsonl", "w") as file:
            for text, facts in examples(count, split):
                messages = build_messages(text) + [{"role": "assistant", "content": facts.model_dump_json()}]
                file.write(json.dumps({"messages": messages}, ensure_ascii=False) + "\n")
        print(f"{split}: {count} leases in {out / f'{split}.jsonl'}")


if __name__ == "__main__":
    main()
