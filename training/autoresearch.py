"""Tries training ideas one at a time and keeps only those that raise a score fixed in advance.

    training/.venv/bin/python training/autoresearch.py "short note" epochs=8 word_loss=0.5

After Karpathy's autoresearch: change one thing, train, compare, keep or drop, repeat. Every try is added to
training/autoresearch_2.tsv, also the failures (autoresearch.tsv is the first round, with other checks). The rules:

- Score = 0.4 x court + 0.4 x leases + 0.1 x formal + 0.1 x new wordings. Each is average precision: 1.0 means every sketchy
  clause is ranked above every fair one. It needs no warning threshold, so it is steadier than counting hits.
- "Court" ranks the sketchy clauses of the validation rulings against their fair ones plus the fair clauses of the
  five "check" leases, because in a real lease most clauses are fair. "Leases" does the same for the 20 "check" documents of leases.py.
- Each try is trained with two seeds. An idea is kept only if the mean rises by at least 0.01.
  To save time, one that is over 0.03 behind the kept setup after its first seed is dropped there.
- "first=3" repeats a setup with other seeds, to see whether a gain was luck. Such a run never changes what is kept.
- Never used here: evaluation/court_clauses.json, the second sealed test (court_sealed_2.json) and the locked clauses.
- The goal is in evaluation/TARGET.md.
"""

import json
import random
import re
import sys
import time
from pathlib import Path

import torch
from safetensors.torch import save_file
from transformers import AutoModelForMaskedLM

import herbert as H  # also puts evaluation/ on the path

import clauses as exam
import generate_clauses
import leases
import real_clauses

HERE = Path(__file__).parent
LOG, KEPT = HERE / "autoresearch_2.tsv", HERE / "autoresearch_2_best.json"
START = {"speed": 3e-5, "epochs": 5, "batch": 16, "word_loss": 1.0, "head_speed": 1.0, "smoothing": 0.0, "pool": "first",
         "law": 1, "formal": 1, "bury": 0.0, "real_copies": 1, "fair_weight": 1.0, "layer_decay": 1.0, "adapted": 0, "rdrop": 0.0, "rank": 0.0, "average": 0.0, "extra": 1, "long": 0, "dry": 0, "lease_traps": 0, "lease_fair": 0, "half": 0, "seeds": 2, "first": 1}


class Spotter(H.Spotter):
    """The same model, with a choice of how the words are summed up into one judgement."""

    def __init__(self, pool="first", adapted=False):
        super().__init__()
        self.pool = pool
        if adapted:
            state = torch.load(HERE / "models" / "adapted.pt", weights_only=True)
            self.reader.load_state_dict(state, strict=False)

    def forward(self, ids, mask):
        read = self.drop(self.reader(input_ids=ids, attention_mask=mask).last_hidden_state)
        m = mask.unsqueeze(-1).to(read.dtype)
        if self.pool == "mean":
            whole = (read * m).sum(1) / m.sum(1)
        elif self.pool == "max":  # one bad phrase is enough
            whole = read.masked_fill(m == 0, -1e4).max(1).values
        else:
            whole = read[:, 0]
        return self.clause(whole), self.words(read)


TOPICAL = re.compile(r"malow|odnow|odśwież|kaucj|kar[ayęą] umown|ryczałt|opłat|za każd|kontrol|wstęp|wejści|udostępni|gości|odwiedz|zwierz|osób trzecich|zakaz|zabrania|mebl|konserwac", re.I)


def practice(c: dict) -> list[dict]:
    rows = generate_clauses.clauses("train", generate_clauses.COPIES["train"])
    if not c["law"]:
        rows = [r for r in rows if "-law-" not in r["wording"]]
    if not c["extra"]:
        rows = [r for r in rows if "-extra-" not in r["wording"]]
    if not c["long"]:
        rows = [r for r in rows if "-long-" not in r["wording"]]
    if not c["dry"]:
        rows = [r for r in rows if "-dry-" not in r["wording"]]
    if not c["formal"]:
        rows = [r for r in rows if "-formal-" not in r["wording"]]
    if c["lease_traps"]:  # real traps, each shown several times because they are rare
        rows += [r | {"wording": "lease"} for r in leases.load("learn") if r["sketchy"]] * c["lease_traps"]
    if c["lease_fair"]:  # fair clauses on the same topics first: those are the ones that fool the model
        fair = [r for r in leases.load("learn") if not r["sketchy"]]
        random.Random(1).shuffle(fair)
        fair.sort(key=lambda r: not TOPICAL.search(r["text"]))
        rows += [{"type": None, "text": r["text"], "wording": "lease"} for r in fair[:c["lease_fair"]]]
    ordinary = [r["text"] for r in real_clauses.load("learn") if not r["sketchy"]]
    rows += [{"type": None, "text": t} for t in ordinary] * c["real_copies"]
    return rows


def bury(row: dict, ordinary: list[str], rng: random.Random) -> dict:
    """The same clause between ordinary sentences, as in a long paragraph."""
    before, after = (rng.choice(ordinary).strip() + " " if rng.random() < 0.6 else "" for _ in range(2))
    if len(before) + len(after) > 500:
        return row
    moved = dict(row, text=before + row["text"] + " " + after.strip())
    if row["type"]:
        moved |= {"start": row["start"] + len(before), "end": row["end"] + len(before)}
    return moved


def groups(checker, c):
    """Practice groups: pretrained layers may learn more slowly than the new outputs, deep ones slowest."""
    model, result = checker.model, []
    layers = len(model.reader.encoder.layer)
    for name, p in model.named_parameters():
        if name.startswith("reader."):
            depth = layers if ".layer." not in name else int(name.split(".layer.")[1].split(".")[0])
            depth = -1 if "embeddings" in name else depth
            speed = c["speed"] * c["layer_decay"] ** (layers - depth)
        else:
            speed = c["speed"] * c["head_speed"]
        result.append({"params": [p], "lr": speed})
    return result


def pieces(batch: list[dict], letters: int = 6000) -> list[list[dict]]:
    """Long clauses are read a few at a time, because a whole batch does not fit in memory. The update waits for all of them."""
    size = max(1, min(len(batch), letters // max(len(r["text"]) for r in batch)))
    return [batch[i:i + size] for i in range(0, len(batch), size)]


def learn(checker, rows, c, seed):
    torch.manual_seed(seed)
    rng, rows, ordinary = random.Random(seed), list(rows), [r["text"] for r in rows if r["type"] is None and "wording" not in r]
    steps = c["epochs"] * (len(rows) // c["batch"] + 1)
    optimizer = torch.optim.AdamW(groups(checker, c), weight_decay=0.01)
    slower = torch.optim.lr_scheduler.LambdaLR(optimizer, lambda s: min((s + 1) / (steps / 10), max(0.0, (steps - s) / (steps * 0.9))))
    weight = torch.ones(len(H.LABELS), device=H.DEVICE)
    weight[0] = c["fair_weight"]
    ce = torch.nn.functional.cross_entropy
    done, mean, taken = 0, None, 0
    for _ in range(c["epochs"]):
        checker.model.train()
        now = [bury(r, ordinary, rng) if rng.random() < c["bury"] else r for r in rows]
        rng.shuffle(now)
        # Clauses of similar length together, within groups of 8 batches: less padding, so faster.
        pool = c["batch"] * 8
        batches = [b for i in range(0, len(now), pool) for part in [sorted(now[i:i + pool], key=lambda r: len(r["text"]))]
                   for b in (part[j:j + c["batch"]] for j in range(0, len(part), c["batch"]))]
        rng.shuffle(batches)
        for batch in batches:
            for part in pieces(batch):
                e = checker.encode([r["text"] for r in part])
                kinds = torch.tensor([H.LABELS.index(r["type"]) for r in part])
                marks = torch.full(e["input_ids"].shape, -100)
                for n, row in enumerate(part):
                    for t, (a, b) in enumerate(e["offset_mapping"][n].tolist()):
                        if b > a:
                            marks[n, t] = kinds[n] if row["type"] is not None and a < row["end"] and b > row["start"] else 0
                ids, mask, kinds, marks = (x.to(H.DEVICE) for x in (e["input_ids"], e["attention_mask"], kinds, marks.flatten()))
                with torch.autocast(H.DEVICE, torch.bfloat16, enabled=bool(c["half"])):  # half the precision: faster, less memory
                    clause, words = checker.model(ids, mask)
                    loss = ce(clause, kinds, weight=weight, label_smoothing=c["smoothing"])
                    if c["word_loss"]:
                        loss = loss + c["word_loss"] * ce(words.flatten(0, 1), marks)
                    if c["rdrop"]:  # two readings with different random gaps should agree
                        again, _ = checker.model(ids, mask)
                        p, q = clause.log_softmax(-1), again.log_softmax(-1)
                        kl = torch.nn.functional.kl_div
                        loss = loss + ce(again, kinds, weight=weight) + c["rdrop"] * (kl(p, q, log_target=True, reduction="batchmean") + kl(q, p, log_target=True, reduction="batchmean")) / 2
                    if c["rank"] and 0 < int((kinds == 0).sum()) < len(kinds):  # every sketchy clause above every fair one
                        suspicion = clause[:, 1:].logsumexp(-1) - clause[:, 0]
                        gaps = suspicion[kinds == 0][None, :] - suspicion[kinds > 0][:, None]
                        loss = loss + c["rank"] * torch.nn.functional.softplus(gaps).mean()
                (loss * len(part) / len(batch)).backward()
            torch.nn.utils.clip_grad_norm_(checker.model.parameters(), 1.0)
            optimizer.step()
            slower.step()
            optimizer.zero_grad()
            done += 1
            if done % 20 == 0:  # memory kept for sizes seen earlier; without this it fills the Mac
                torch.mps.empty_cache()
            if c["average"] and done >= steps * (1 - c["average"]) and done % 20 == 0:  # the mean of many late versions
                now_ = {k: v.detach().float().cpu() for k, v in checker.model.state_dict().items() if v.is_floating_point()}
                taken += 1
                mean = now_ if mean is None else {k: mean[k] + (now_[k] - mean[k]) / taken for k in mean}
    if mean:
        checker.model.load_state_dict(mean, strict=False)


def precision(sketchy: list[bool], chances: list[float]) -> float:
    """Average precision: going down the list from the most suspicious clause, how pure is it at each sketchy one?"""
    found, total = 0, 0.0
    for rank, (_, bad) in enumerate(sorted(zip(chances, sketchy), key=lambda x: (-x[0], x[1])), 1):
        if bad:
            found += 1
            total += found / rank
    return total / max(1, sum(sketchy))


def exams() -> dict[str, list[dict]]:
    fresh = [{"id": r["wording"], "type": r["type"], "sketchy": r["type"] is not None, "text": r["text"]} for r in generate_clauses.clauses("valid", 1)]
    # The first sealed set has been used for a final test, so it is validation now.
    court = [c for name in ("court_valid", "court_sealed") for c in json.loads((exam.HERE / f"{name}.json").read_text())]
    return {"court": court + [c for c in real_clauses.load("check") if not c["sketchy"]], "leases": leases.load("check"), "formal": exam.load("formal"), "fresh": fresh}


def measure(chances: dict[str, list[float]], groups: dict[str, list[dict]]) -> dict[str, float]:
    ap = {name: precision([c["sketchy"] for c in rows], chances[name]) for name, rows in groups.items()}
    ap["score"] = 0.4 * ap["court"] + 0.4 * ap["leases"] + 0.1 * ap["formal"] + 0.1 * ap["fresh"]
    # Also shown, not used to decide: hits at the stricter of two limits that leave at most 5% of fair clauses flagged.
    court = groups["court"]
    fair = sorted((p for p, c in zip(chances["court"], court) if not c["sketchy"]), reverse=True)
    limit = fair[len(fair) // 20]
    ap["found_at_5pct"] = sum(p > limit for p, c in zip(chances["court"], court) if c["sketchy"]) / sum(c["sketchy"] for c in court)
    return ap


def adapt(minutes: float = 6) -> None:
    """Domain adaptation: HerBERT first practises guessing hidden words in legal Polish, without any labels."""
    corpus = [line for line in (HERE / "data" / "legal_text.txt").read_text().split("\n") if line.strip()]
    torch.manual_seed(1)
    rng = random.Random(1)
    model = AutoModelForMaskedLM.from_pretrained(H.BASE).to(H.DEVICE).train()
    pieces = H.AutoTokenizer.from_pretrained(H.BASE)
    optimizer = torch.optim.AdamW(model.parameters(), lr=3e-5, weight_decay=0.01)
    start, n, losses = time.time(), 0, []
    while time.time() - start < minutes * 60:
        part = sorted(rng.sample(corpus, 128), key=len)
        for i in range(0, 128, 16):
            e = pieces(part[i:i + 16], padding=True, truncation=True, max_length=160, return_tensors="pt", return_special_tokens_mask=True)
            ids, special = e["input_ids"], e["special_tokens_mask"].bool()
            hidden = (torch.rand(ids.shape) < 0.15) & ~special
            target = ids.masked_fill(~hidden, -100)
            out = model(input_ids=ids.masked_fill(hidden, pieces.mask_token_id).to(H.DEVICE), attention_mask=e["attention_mask"].to(H.DEVICE)).logits
            loss = torch.nn.functional.cross_entropy(out.flatten(0, 1), target.flatten().to(H.DEVICE))
            loss.backward()
            optimizer.step()
            optimizer.zero_grad()
            n += 1
            losses.append(loss.item())
    print(f"adapted on {len(corpus)} sentences, {n} steps, loss {sum(losses[:50]) / 50:.2f} -> {sum(losses[-50:]) / 50:.2f}")
    torch.save({k: v.cpu() for k, v in model.base_model.state_dict().items()}, HERE / "models" / "adapted.pt")


def main() -> None:
    if sys.argv[1] == "adapt":
        return adapt(float(sys.argv[2]) if len(sys.argv) > 2 else 6)
    note, changes = sys.argv[1], dict(a.split("=") for a in sys.argv[2:])
    best = json.loads(KEPT.read_text()) if KEPT.exists() else {"config": START, "score": 0.0}
    c = START | best["config"]
    for key, value in changes.items():
        c[key] = type(START[key])(value)
    groups, rows, results, start = exams(), practice(c), [], time.time()
    total = {name: [0.0] * len(g) for name, g in groups.items()}
    for seed in range(c["first"], c["first"] + c["seeds"]):
        torch.manual_seed(seed)
        checker = H.Checker(Spotter(c["pool"], bool(c["adapted"])))
        learn(checker, rows, c, seed)
        chances = {name: checker.chances([r["text"] for r in g]) for name, g in groups.items()}
        total = {name: [a + b for a, b in zip(total[name], chances[name])] for name in total}
        results.append(measure(chances, groups))
        save_file({k: v.contiguous().cpu() for k, v in checker.model.state_dict().items()}, HERE / "models" / f"try-{seed}.safetensors")
        print(f"  seed {seed}: " + ", ".join(f"{k} {v:.3f}" for k, v in results[-1].items()), flush=True)
        del checker
        torch.mps.empty_cache()
        if seed == 1 and best["score"] and results[0]["score"] < best["seeds"][0] - 0.03:
            break
    mean = {k: sum(r[k] for r in results) / len(results) for k in results[0]}
    together = measure(total, groups)  # the seeds' models voting together, for information
    keep = c["first"] == 1 and len(results) == c["seeds"] and mean["score"] >= best["score"] + 0.01
    if keep:
        KEPT.write_text(json.dumps({"config": c, "score": mean["score"], "seeds": [r["score"] for r in results], "note": note}, indent=1) + "\n")
        for seed in range(1, c["seeds"] + 1):
            (HERE / "models" / f"try-{seed}.safetensors").replace(HERE / "models" / f"kept-{seed}.safetensors")
    new = not LOG.exists()
    with open(LOG, "a") as log:
        if new:
            log.write("score\tseeds\tcourt\tleases\tformal\tnew wordings\tfound at 5% false\ttogether\tminutes\tkept\tchange\tnote\n")
        log.write(f"{mean['score']:.3f}\t{'/'.join(f'{r['score']:.3f}' for r in results)}\t{mean['court']:.3f}\t{mean['leases']:.3f}\t{mean['formal']:.3f}\t{mean['fresh']:.3f}\t"
                  f"{mean['found_at_5pct']:.0%}\t{together['score']:.3f}\t{(time.time() - start) / 60:.1f}\t{'yes' if keep else 'no'}\t{' '.join(sys.argv[2:]) or '-'}\t{note}\n")
    print(LOG.read_text().splitlines()[-1], flush=True)


if __name__ == "__main__":
    main()
