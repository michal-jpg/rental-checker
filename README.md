# Rental contract checker (Poland)

[![Tests](https://github.com/michal-jpg/rental-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/michal-jpg/rental-checker/actions/workflows/tests.yml)

Upload a Polish lease before signing. The app checks it against the law and shows the exact clause, the legal article and a polite question for the landlord.

**Status:** first working version. It checks two rules: the deposit limit and the deposit return. Real Claude has read one synthetic contract correctly for the first rule and has not been tried on the second, so accuracy is not measured yet. Not legal advice, and no rule has been reviewed by a lawyer. See [RULES.md](RULES.md) and [PLAN.md](PLAN.md).

**The idea: AI reads, code checks.** Claude copies facts and quotes out of the contract. It never says whether something is legal. Ordinary tested code does that.

![Result page: the deposit is 8 times the rent, above the legal limit of 6, with the contract quote and the legal article](docs/result.png)

*Demo mode with a made-up contract. The interface is in Polish because its users are tenants in Poland.*

## Run it

Needs [uv](https://docs.astral.sh/uv/).

Demo with no AI and no key. It works only with the sample contract `contracts/synthetic/okazjonalny-kaucja-8x.pdf`:

```bash
RENTAL_CHECKER_DEMO=1 uv run uvicorn --app-dir src --factory rental_checker.web:from_environment --port 8765
```

With real AI, sign in once, then start the app without the demo setting:

```bash
ant auth login   # or set ANTHROPIC_API_KEY, ant CLI: https://platform.claude.com/docs/en/cli-sdks-libraries/cli/quickstart
```

```bash
uv run uvicorn --app-dir src --factory rental_checker.web:from_environment --port 8765
```

Then open http://127.0.0.1:8765. The model is `claude-opus-5-6`; set `RENTAL_CHECKER_MODEL` to try another.

## Test it

| Command | What it covers |
|---|---|
| `uv run pytest` | Rules, masking, quote checks and all pages, with a fake AI. Free. |
| `cd e2e && npm install && npx e2e run` | The full flow in a real browser, in demo mode. Free. |
| `uv run pytest -m live` | Eleven calls to the real Claude API: the synthetic contracts, two with hidden instructions, and five other wordings. Costs a little. |

## How a contract moves through the code

| Step | File |
|---|---|
| 1. Read text from the PDF | `pdf_text.py` |
| 2. Hide personal data on this computer | `masking.py` |
| 3. User reviews what will be sent | `web.py` |
| 4. Claude returns facts and quotes | `extractor.py`, `facts.py` |
| 5. Drop any fact whose quote or number doesn't check out | `verify.py` |
| 6. Compare with the law | `rules/deposit.py`, `rules/deposit_return.py` |

## Never commit real contracts

`.gitignore` blocks every PDF and DOCX outside `contracts/synthetic/`. Everything in that folder is invented.

## Known limits

- **Masking misses some names and addresses.** Patterns recognise usual contract wording only. That is why step 3 exists.
- **A real quote can still be the wrong one.** If Claude picked a parking deposit instead of the main one, the checks would pass. Only the planned 60-contract test can measure how often this happens.
- **Hidden instructions can cause a missed answer.** They can make Claude report nothing, or point to a different real sentence. They cannot add invented quotes or numbers.
- **Amounts written only in words** are reported as "could not determine".
- **Scans, photos and DOCX** are not supported yet.
- **Meant to run on your own computer.** It has no login or rate limit, so it is not ready to be put online.

## Licence

[MIT](LICENSE)
