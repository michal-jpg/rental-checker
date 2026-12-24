"""Trains HerBERT to spot, sort and highlight sketchy clauses.

    training/.venv/bin/python training/herbert.py            train and compare on the development clauses
    training/.venv/bin/python training/herbert.py --speed 5e-5 --epochs 8 --seeds 1 --try-only   compare a setting
    training/.venv/bin/python training/herbert.py --locked   final test of the saved model: totals only, logged

One reader, two small outputs: the type of the whole clause, and a label for every piece of a word.
The labels give the highlight, so it is always real text from the clause.
"""

import argparse
import random
import re
import sys
from pathlib import Path

import torch
from safetensors.torch import load_file, save_file
from transformers import AutoModel, AutoTokenizer

HERE = Path(__file__).parent
sys.path[:0] = [str(HERE), str(HERE.parent / "evaluation")]

import clauses as exam  # noqa: E402
import generate_clauses  # noqa: E402
import real_clauses  # noqa: E402

BASE, SAVED = HERE / "models" / "herbert", HERE / "models" / "sketchy.safetensors"
LABELS = [None, *exam.TYPES]  # 0 means fair
DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"
EPOCHS, BATCH, SPEED = 5, 16, 3e-5
MARK_ABOVE = 0.1  # chosen on the new practice wordings, not on the test


class Spotter(torch.nn.Module):
    def __init__(self):
        super().__init__()
        self.reader = AutoModel.from_pretrained(BASE)
        self.clause = torch.nn.Linear(self.reader.config.hidden_size, len(LABELS))
        self.words = torch.nn.Linear(self.reader.config.hidden_size, len(LABELS))
        self.drop = torch.nn.Dropout(0.1)

    def forward(self, ids, mask):
        read = self.drop(self.reader(input_ids=ids, attention_mask=mask).last_hidden_state)
        return self.clause(read[:, 0]), self.words(read)


class Checker:
    def __init__(self, model):
        self.model, self.pieces = model.to(DEVICE), AutoTokenizer.from_pretrained(BASE)

    def encode(self, texts):
        return self.pieces(texts, return_offsets_mapping=True, padding=True, pad_to_multiple_of=16,  # fewer different sizes: faster
                           truncation=True, max_length=256, return_tensors="pt")

    def learn(self, rows, epochs=EPOCHS, speed=SPEED, seed=1, after_epoch=lambda epoch: None):
        torch.manual_seed(seed)
        rng, rows = random.Random(seed), list(rows)
        steps = epochs * (len(rows) // BATCH + 1)
        optimizer = torch.optim.AdamW(self.model.parameters(), lr=speed, weight_decay=0.01)
        slower = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda s: min((s + 1) / (steps / 10), max(0.0, (steps - s) / (steps * 0.9))))
        for epoch in range(1, epochs + 1):
            self.model.train()
            rng.shuffle(rows)
            for i in range(0, len(rows), BATCH):
                batch = rows[i:i + BATCH]
                e = self.encode([r["text"] for r in batch])
                kinds = torch.tensor([LABELS.index(r["type"]) for r in batch])
                marks = torch.full(e["input_ids"].shape, -100)  # -100: not a real piece of text, ignore
                for n, row in enumerate(batch):
                    for t, (a, b) in enumerate(e["offset_mapping"][n].tolist()):
                        if b > a:
                            inside = row["type"] is not None and a < row["end"] and b > row["start"]
                            marks[n, t] = kinds[n] if inside else 0
                clause, words = self.model(e["input_ids"].to(DEVICE), e["attention_mask"].to(DEVICE))
                loss = (torch.nn.functional.cross_entropy(clause, kinds.to(DEVICE))
                        + torch.nn.functional.cross_entropy(words.flatten(0, 1), marks.flatten().to(DEVICE)))
                loss.backward()
                torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
                optimizer.step()
                slower.step()
                optimizer.zero_grad()
            after_epoch(epoch)

    @torch.no_grad()
    def read(self, text: str) -> tuple[str | None, str | None]:
        """The type and the exact words to highlight, or (None, None) for a fair clause."""
        self.model.eval()
        e = self.encode([text])
        clause, words = self.model(e["input_ids"].to(DEVICE), e["attention_mask"].to(DEVICE))
        kind = int(clause[0].argmax())
        if not kind:
            return None, None
        chance = (1 - words[0].softmax(-1)[:, 0]).tolist()  # that this piece belongs to any sketchy part
        inside = [(a, b) for (a, b), p in zip(e["offset_mapping"][0].tolist(), chance) if b > a and p > MARK_ABOVE]
        if not inside:
            return LABELS[kind], None
        start, end = inside[0][0], inside[-1][1]
        while start and text[start - 1].isalnum():  # never cut a word in half
            start -= 1
        while end < len(text) and text[end].isalnum():
            end += 1
        return LABELS[kind], text[start:end]

    @torch.no_grad()
    def chances(self, texts: list[str]) -> list[float]:
        """How likely each clause is to be sketchy, from 0 to 1. For choosing when to warn."""
        self.model.eval()
        result = []
        for i in range(0, len(texts), BATCH):
            e = self.encode(texts[i:i + BATCH])
            clause, _ = self.model(e["input_ids"].to(DEVICE), e["attention_mask"].to(DEVICE))
            result += (1 - clause.softmax(-1)[:, 0]).tolist()
        return result

    def classify(self, text: str) -> str | None:
        return self.read(text)[0]


def summary(checker, clauses) -> str:
    r = exam.score(checker.classify, clauses)
    return f"found {r['found']}/{r['sketchy']} (right type {r['right_type']}), false alarms {r['false_alarms']}/{r['fair']}"


def highlight_overlap(checker, clauses) -> float:
    """Of the words in either highlight, the share in both. Averaged over sketchy clauses; a missed clause counts 0."""
    words = lambda text: set(re.findall(r"\w+", text.lower()))  # noqa: E731 - without punctuation, or "klucz." differs from "klucz"
    shares = []
    for c in clauses:
        if c["sketchy"]:
            expected, got = words(c["highlight"]), words(checker.read(c["text"])[1] or "")
            shares.append(len(expected & got) / len(expected | got))
    return sum(shares) / len(shares)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--locked", action="store_true")
    parser.add_argument("--seeds", type=int, default=3, help="how many times to train from scratch, to see how much is luck")
    parser.add_argument("--epochs", type=int, default=EPOCHS)
    parser.add_argument("--speed", type=float, default=SPEED)
    parser.add_argument("--try-only", action="store_true", help="only print the results, keep the saved model")
    args = parser.parse_args()
    if args.locked:
        model = Spotter()
        model.load_state_dict(load_file(SAVED))
        exam.log_locked_run("clauses", "HerBERT")
        locked, checker = exam.load("locked"), Checker(model)
        print("locked:", summary(checker, locked), f"highlight overlap {highlight_overlap(checker, locked):.0%}")
        return
    practice = generate_clauses.clauses("train", generate_clauses.COPIES["train"])
    fresh = [{"id": r["wording"], "type": r["type"], "sketchy": r["type"] is not None, "text": r["text"],
              "highlight": r["text"][r["start"]:r["end"]] if r["type"] else None} for r in generate_clauses.clauses("valid", 1)]
    real = []
    if real_clauses.downloaded():
        # Ordinary clauses only: the few sketchy ones have no highlight. The "check" leases are never practised on.
        practice += [{"type": None, "text": c["text"]} for c in real_clauses.load("learn") if not c["sketchy"]]
        real = real_clauses.load("check")
    print(f"{len(practice)} practice clauses", flush=True)
    formal = exam.load("formal")
    best = None
    for seed in range(1, args.seeds + 1):
        torch.manual_seed(seed)
        checker = Checker(Spotter())
        checker.learn(practice, epochs=args.epochs, speed=args.speed, seed=seed, after_epoch=lambda n: print(f"seed {seed} round {n}  new wordings: {summary(checker, fresh)}", flush=True))
        errors = sum(r["sketchy"] - r["found"] + r["false_alarms"] for r in (exam.score(checker.classify, c) for c in (fresh, formal)))
        print(f"seed {seed} formal style: {summary(checker, formal)}, highlight overlap {highlight_overlap(checker, formal):.0%}", flush=True)
        for limit in (0.1, 0.3, 0.5, 0.7, 0.9):
            parts = []
            for name, group in (("new wordings", fresh), ("formal", formal), ("real leases", real)):
                warned = [c["sketchy"] for c, p in zip(group, checker.chances([c["text"] for c in group])) if p >= limit]
                parts.append(f"{name} {sum(warned)} found, {len(warned) - sum(warned)} false")
            print(f"seed {seed} warn from {limit}: {'; '.join(parts)}", flush=True)
        print(f"seed {seed} development: {summary(checker, exam.load('dev'))}, highlight overlap {highlight_overlap(checker, exam.load('dev')):.0%}", flush=True)
        if real:
            print(f"seed {seed} real leases: {summary(checker, real)}", flush=True)
        if not args.try_only and (best is None or errors < best):  # chosen on the two practice checks, never on the test
            best = errors
            save_file({k: v.contiguous() for k, v in checker.model.state_dict().items()}, SAVED)
            print(f"seed {seed} saved ({errors} errors on new wordings and formal style)", flush=True)


if __name__ == "__main__":
    main()
