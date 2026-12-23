# Rental contract checker (Poland)

[![Tests](https://github.com/michal-jpg/rental-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/michal-jpg/rental-checker/actions/workflows/tests.yml)

Upload a Polish lease before signing. The app checks it against the law and shows the exact clause, the legal article and a polite question for the landlord.

**Status:** first working version. It checks two rules: the deposit limit and the deposit return. A local model has been tried on 11 small checks (results below). That is far too few to call it accurate. Not legal advice, and no rule has been reviewed by a lawyer. See [RULES.md](RULES.md) and [PLAN.md](PLAN.md).

**The idea: AI reads, code checks.** The AI copies facts and quotes out of the contract. It never says whether something is legal. Ordinary tested code does that.

![Result page: the deposit is 8 times the rent, above the legal limit of 6, with the contract quote and the legal article](docs/result.png)

*Demo mode with a made-up contract. The interface is in Polish because its users are tenants in Poland.*

## Run it

Needs [uv](https://docs.astral.sh/uv/).

Demo with no AI and no key. It works only with the sample contract `contracts/synthetic/okazjonalny-kaucja-8x.pdf`:

```bash
RENTAL_CHECKER_AI=demo uv run uvicorn --app-dir src --factory rental_checker.web:from_environment --port 8765
```

**With a free local model.** The contract never leaves your computer. Install [Ollama](https://ollama.com), then download [Bielik](https://ollama.com/SpeakLeash/bielik-11b-v3.2-instruct), a Polish model (6.7 GB, needs about 16 GB of memory):

```bash
ollama pull SpeakLeash/bielik-11b-v3.2-instruct
```

```bash
RENTAL_CHECKER_AI=local uv run uvicorn --app-dir src --factory rental_checker.web:from_environment --port 8765
```

**With Claude.** The masked text is sent to Anthropic and each check costs a little. Sign in once, then start the app:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

```bash
uv run uvicorn --app-dir src --factory rental_checker.web:from_environment --port 8765
```

Then open http://127.0.0.1:8765. Set `RENTAL_CHECKER_MODEL` to try another model (Claude's default is `claude-opus-5-6`).

## Test it

| Command | What it covers |
|---|---|
| `uv run pytest` | Rules, masking, quote checks and all pages, with a fake AI. Free. |
| `cd e2e && npm install && npx e2e run` | The full flow in a real browser, in demo mode. Free. |
| `RENTAL_CHECKER_AI=local uv run pytest -m live` | A real local model reads the synthetic contracts, two of them again with hidden instructions, and five other wordings. Free. |
| `uv run pytest -m live` | The same 11 checks with Claude. Costs a little. |

## Results so far

2026-12-23, Bielik 11B v3.2 on an Apple M4 with 16 GB. The checks are four made-up contracts, two of them repeated with instructions hidden in the text, and five short wordings.

| Measure | Result |
|---|---|
| Every expected finding right, nothing extra (the short wordings check only the two main findings) | **6 of 11** |
| Planted problem reported as fine | 0 |
| Planted problem reported as "could not determine" | 2 |
| Checks with a false alarm ("worth checking") | 2 |
| Invented or misplaced quotes shown to the user | 0 |
| Time per check | 26 to 47 seconds, 87 for the first one |

- **How the score came about.** The first run scored 1 of 11 by this same measure. Most misses came from our code rejecting harmless extras, such as a multiple of the rent that the model had worked out itself. After fixing that, the model's saved answers were scored again. The prompt was not tuned to these cases.
- **The checks were needed.** Bielik claimed a one-month return deadline in a contract that gives none, and twice backed the deposit amount with the wrong sentence. The code caught all three.
- **What it can't show.** We wrote both the contracts and the rules, and used these cases to fix the code. The planned 60-contract test, with some kept aside, is the real measurement.
- **Claude:** read one contract correctly for the first rule. Not yet tried on the second.

## Test leases and practice leases

A small local model could be trained for the reading step. No public set of labelled Polish leases turned up, so both parts are made here and kept strictly apart, like an exam and its practice questions.

| | What | Used for |
|---|---|---|
| `evaluation/dev.json` | 24 short made-up leases | Finding and fixing mistakes |
| `evaluation/locked.json` | 16 more, plus 2 real public templates (`python evaluation/public.py` downloads them) | The final score only |
| `training/generate.py` | Writes 900 practice leases and 100 for watching progress | Training. **No model has been trained yet** |

```bash
uv run python evaluation/score.py --ai local            # development set
uv run python evaluation/score.py --ai local --locked   # final test, logged each time
uv run python training/generate.py                      # writes training/data/
```

- **Answers come first.** Each test lease had its expected findings written before any AI read it. A test feeds the perfect answers through the app and expects exactly those findings.
- **That test found gaps in our own code.** Perfect answers failed on 5 of the 40 made-up leases, because the app didn't understand wordings such as "sześć tygodni". The fixes came before any model was scored. One of the five was a locked lease with the same cause as a development one.
- **The locked set stays honest.** Its checksum is tested, every run is logged, and only totals are printed, so nobody tunes on its details.
- **No leakage.** A test fails if any practice lease shares 7 words in a row with a test lease (numbers and dates count as equal).
- **Every practice label is proven.** All 1,000 pass the same quote and number checks as a real AI answer.
- **What this can't show.** One author wrote the test leases, the practice phrases and the rules, so scores will look better than on real leases. Only the two templates come from outside.

### Starting scores, before any training

2026-12-23, one run each on the 24 development leases, on an Apple M4 with 16 GB.

| | Bielik 4.5B v3.0 (8-bit, 5.1 GB) | Bielik 11B v3.2 (6.7 GB) |
|---|---|---|
| Every finding right, nothing extra | **13 of 24** | 4 of 24 |
| Both main findings right, ignoring extras | 14 of 24 | 15 of 24 |
| Planted problems called fine | **1 of 19** | 0 of 19 |
| Planted problems "could not determine" | 7 of 19 | 7 of 19 |
| False alarms | 1 | 17 |
| Quotes not in the lease (all rejected) | 2 | 0 |
| Typical time per lease | about 27 seconds | about 34 seconds |

- **The 11B's low score is mostly one habit.** In 16 leases it reported a vague deduction clause that wasn't there, usually with a real but unrelated quote. On the two main findings the models are about equal.
- **The 4.5B's most serious mistake:** it called "repainting the whole flat regardless of its condition" an ordinary deduction, so the app raised no warning.
- **Both struggle with when the deadline starts.** They often answer "moving out" when the lease says something else or nothing. The code catches most of these, which is why they show as "could not determine".
- **24 leases is a small sample,** and these scores are for development only. The locked set has not been used.

## How a contract moves through the code

| Step | File |
|---|---|
| 1. Read text from the PDF | `pdf_text.py` |
| 2. Hide personal data on this computer | `masking.py` |
| 3. User reviews what will be sent | `web.py` |
| 4. The AI returns facts and quotes | `extractor.py` (Claude), `local_model.py`, `facts.py` |
| 5. Drop any fact whose quote or number doesn't check out | `verify.py` |
| 6. Compare with the law | `rules/deposit.py`, `rules/deposit_return.py` |

## Never commit real contracts

`.gitignore` blocks every PDF and DOCX outside `contracts/synthetic/`. Everything in that folder is invented.

## Known limits

- **Masking misses some names and addresses.** Patterns recognise usual contract wording only. That is why step 3 exists.
- **A real quote can still be the wrong one.** If the AI picked a parking deposit instead of the main one, the checks would pass. Only the planned 60-contract test can measure how often this happens.
- **Hidden instructions can cause a missed answer.** They can make the AI report nothing, or point to a different real sentence. They cannot add invented quotes or numbers.
- **Amounts written only in words** are reported as "could not determine".
- **Scans, photos and DOCX** are not supported yet.
- **Meant to run on your own computer.** It has no login or rate limit, so it is not ready to be put online.

## Licence

[MIT](LICENSE)
