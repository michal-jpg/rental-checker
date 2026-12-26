"""Trains HerBERT to spot, sort and highlight sketchy clauses.

    training/.venv/bin/python training/herbert.py            train the four voting models with the settings kept by
                                                             autoresearch.py, and compare on the development clauses
    training/.venv/bin/python training/final_test.py         final test of the saved models: totals only, logged

One reader, two small outputs: the type of the whole clause, and a label for every piece of a word.
The labels give the highlight, so it is always real text from the clause.
Four models, trained from different random starts, vote: the mean of their judgements depends less on luck than one model.
"""

import argparse
import json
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

BASE = HERE / "models" / "herbert"
VOTERS = 4
SAVED = [HERE / "models" / f"sketchy-{n}.safetensors" for n in range(1, VOTERS + 1)]
LABELS = [None, *exam.TYPES]  # 0 means fair
DEVICE = "mps" if torch.backends.mps.is_available() else "cpu"
BATCH = 16
WARN_ABOVE = 0.15  # the lowest of the limits tried that flags at most 5% of the fair clauses in the validation rulings (4 of 92)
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
    """One model, or several that vote."""

    def __init__(self, model, *others):
        self.model, self.pieces = model.to(DEVICE), AutoTokenizer.from_pretrained(BASE)
        self.voters = [self.model, *(m.to(DEVICE) for m in others)]

    def encode(self, texts):
        return self.pieces(texts, return_offsets_mapping=True, padding=True, pad_to_multiple_of=16,  # fewer different sizes: faster
                           truncation=True, max_length=384, return_tensors="pt")

    @torch.no_grad()
    def judge(self, e):
        """The mean chance of every type, for each clause and for each piece of a word."""
        clause = words = 0
        for model in self.voters:
            model.eval()
            c, w = model(e["input_ids"].to(DEVICE), e["attention_mask"].to(DEVICE))
            clause, words = clause + c.softmax(-1) / len(self.voters), words + w.softmax(-1) / len(self.voters)
        return clause, words

    def read(self, text: str) -> tuple[str | None, str | None]:
        """The type and the exact words to highlight, or (None, None) for a fair clause."""
        e = self.encode([text])
        clause, words = self.judge(e)
        if 1 - clause[0, 0] <= WARN_ABOVE:
            return None, None
        kind = int(clause[0, 1:].argmax()) + 1
        chance = (1 - words[0, :, 0]).tolist()  # that this piece belongs to any sketchy part
        inside = [(a, b) for (a, b), p in zip(e["offset_mapping"][0].tolist(), chance) if b > a and p > MARK_ABOVE]
        if not inside:
            return LABELS[kind], None
        start, end = inside[0][0], inside[-1][1]
        while start and text[start - 1].isalnum():  # never cut a word in half
            start -= 1
        while end < len(text) and text[end].isalnum():
            end += 1
        return LABELS[kind], text[start:end]

    def chances(self, texts: list[str]) -> list[float]:
        """How likely each clause is to be sketchy, from 0 to 1. For choosing when to warn."""
        result = []
        for i in range(0, len(texts), BATCH):
            clause, _ = self.judge(self.encode(texts[i:i + BATCH]))
            result += (1 - clause[:, 0]).tolist()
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


def load(paths) -> Checker:
    models = []
    for path in paths:
        models.append(Spotter())
        models[-1].load_state_dict(load_file(path))
    return Checker(*models)


def main() -> None:
    import autoresearch  # here, because it imports this file

    argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter).parse_args()
    config = autoresearch.START | json.loads(autoresearch.KEPT.read_text())["config"]
    practice = autoresearch.practice(config)
    print(f"{len(practice)} practice clauses", flush=True)
    for seed, path in enumerate(SAVED, 1):
        torch.manual_seed(seed)
        checker = Checker(autoresearch.Spotter(config["pool"]))
        autoresearch.learn(checker, practice, config, seed)
        save_file({k: v.contiguous().cpu() for k, v in checker.model.state_dict().items()}, path)
        print(f"model {seed} saved", flush=True)
        del checker
        torch.mps.empty_cache()
    checker, groups = load(SAVED), autoresearch.exams()
    for name, group in (groups | {"development": exam.load("dev")}).items():
        print(f"{name}: {summary(checker, group)}", flush=True)


if __name__ == "__main__":
    main()
