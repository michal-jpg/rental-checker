# Plan: rental contract checker (Poland)

A tenant uploads a lease before signing. The app shows likely legal conflicts, unclear clauses and missing items, each with evidence and a polite question for the landlord. The interface is in Polish.

**Principle: AI reads, code checks.** The AI never decides that something is illegal.

## Is it worth building?

**Yes as a CV project. As a business, the case is weak today**, because Polish competitors already exist. I read their public pages on 2026-12-23 and did not test their results.

| Tool | What its page shows | Gap I could see |
|---|---|---|
| [Red Flagi](https://redflagi.pl/) (49 zł) | **Closest match.** Sample lease report with clause quotes and article numbers | No mention of lease types or masking |
| [Parafka.ai](https://parafka.ai/) | Reads leases, masks personal data, cites articles | No mention of okazjonalny or instytucjonalny |
| [LexaFlow](https://lexaflow.pl/) (first free, then 34.99 zł) | Reads leases, counts risks | Its page shows no quotes or article numbers |
| [Świadomy Podpis](https://swiadomypodpis.pl/najem) (lawyer 250–350 zł) | Free AI check plus a real lawyer; lists both special lease types | Sample shows a yes/no "safe to sign" verdict |
| [Najem pod lupą](https://skille.aixperts.pl/skill/najem-mieszkania-pod-lupa/) (free) | Prompt file for Claude or ChatGPT; knows lease types, suggests questions | Deliberately gives no article numbers |

"Polish law" and "visible evidence" alone are therefore **not** a unique edge. What is left:

1. **Published test results.** None of the pages I read had any.
2. **Rules that depend on the lease type**, in readable, tested code.
3. **Links to the official text**, plus open statements of what is uncertain.

## How it works

```
PDF → text → mask personal data → user checks masked text → Claude extracts facts + quotes
    → code verifies each quote → code applies rules → result page
```

| Decision | Choice | Why (interview version) |
|---|---|---|
| Who judges | Plain Python rules | Same input, same answer. Each rule can be unit-tested. |
| AI output | Structured data with a fixed schema | The code gets known fields, not free text to interpret. |
| Invented quotes | Exact match against the text, ignoring only whitespace. The number must also appear inside the quote | A quote that isn't found is dropped and the fact becomes "could not determine". |
| Privacy | Mask locally, then **show the user what will be sent** | Patterns catch PESEL and account numbers well, but names and addresses unreliably. A preview is more honest than a promise. |
| Instructions hidden in a contract | Contract is sent as data; the AI has no tools; code checks its output | Even a fooled AI can only return facts that must match a quote. |
| Storage | Memory only; contract text is never logged | Nothing stored means less to leak. |
| Web | FastAPI with server-rendered pages | One language, no separate frontend. |
| Local model | Optional, through Ollama: `SpeakLeash/bielik-11b-v3.2-instruct` | Free, and the contract never leaves the computer. Slower and less accurate. |
| Claude model | Start with `claude-opus-5-6`, then test `claude-haiku-5-5` | Haiku costs about 40× less per token. The tests decide if it is good enough. |

**Privacy limit to state openly:** nothing is stored by us, but the masked text does go to Anthropic. Claude Opus 5.6 requires 30-day retention there unless an organization qualifies for an exemption ([docs](https://platform.claude.com/docs/en/manage-claude/api-and-data-retention)). Haiku 5.5 is not on that list, which is a second reason to test it.

**Changed from the first idea:** the law does not ask "private or company". It asks whether the landlord *runs a rental business*, and a private person can. The form offers: not running a rental business / running one (company or person) / not sure.

## Steps

1. **Smallest working version. Built 2026-12-23. First real API run the same day: 2 of 2 passed on the sample contract, one with hidden instructions added. This shows the connection works, not how accurate it is.** One synthetic PDF, rule R1, a result with quote and legal link, and a landlord question.
2. **Rules R2–R5**, one at a time, tests first. R2 (deposit return) built 2026-12-23. R3 (rent increases), R4 (termination by the landlord) and R5 (missing essentials) built 2026-12-26, without AI. A local model (Bielik 11B v3.2) got 6 of 11 checks fully right; see the README. **Its real Claude run is still to do:** the API account had no credits.
3. **DOCX, and "worth checking" for vague clauses.**
4. **Test set of 60 and the chatbot comparison.**
5. **More rules, towards 15:** R6 (charges set as a multiple of the rent) built 2026-12-26, without AI. Next: landlord entry, repairs, penalties, extra fees.

### What step 1 must pass

- Deposit exactly at, just below and just above 6× and 12×, for every lease type
- Missing rent or deposit gives "could not determine"
- An invented quote is rejected
- PESEL and account number are absent from the text sent to the AI
- A contract containing "ignore your instructions" does not change the result
- The whole flow runs in tests with a fake AI, so tests are free and need no key
- One separate run with the real API

## How we prove it works

- **60 contracts:** about 25 with planted problems, 20 clean, 15 public templates. Expected findings are written before the first run.
- **40 for development, 20 locked away** for one final test. *Built so far (2026-12-23): 24 for development, 16 locked plus 2 public templates. More templates are still needed.*
- **Measured:** problems missed, false alarms, wrong citations, quotes not in the contract (target: 0).
- **Comparison:** the same contracts go to a general chatbot with one fixed prompt, scored the same way. If we don't beat it, the README says so.
- **Known weakness:** we write both the contracts and the rules, so results will look better than in real life. The public templates reduce this but do not remove it.

## Training a small local model (experiment)

1. Test set and practice-lease generator: **done**.
2. Score untrained Bielik 4.5B and today's Bielik 11B on the development set: **done**, 13 and 4 of 24. See the README.
3. Train a small add-on (LoRA) for Bielik 4.5B with MLX on the Mac.
4. Score all three once on the locked set. If training doesn't help, say so and keep the 11B.

## Before any public launch

Lawyer review of every rule, a privacy (RODO) review, a fresh check of the law, and a deliberate decision to launch.
