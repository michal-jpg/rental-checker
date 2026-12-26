# Rental contract checker (Poland)

[![Tests](https://github.com/michal-jpg/rental-checker/actions/workflows/tests.yml/badge.svg)](https://github.com/michal-jpg/rental-checker/actions/workflows/tests.yml)

Upload a Polish lease before signing. The app checks it against the law and shows the exact clause, the legal article and a polite question for the landlord.

**Status:** first working version. It checks six rules: the deposit limit, the deposit return, rent increases, when the landlord may end the lease, missing essentials, and charges set as a multiple of the rent. A local model has been tried on 11 small checks (results below). That is far too few to call it accurate. Not legal advice, and no rule has been reviewed by a lawyer. See [RULES.md](RULES.md) and [PLAN.md](PLAN.md).

**The idea: AI reads, code checks.** The AI copies facts and quotes out of the contract. It never says whether something is legal. Ordinary tested code does that. Where the wording is regular enough, code does the reading too.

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
| `uv run pytest -m live` | The same 14 checks with Claude. Costs a little. |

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

### When the landlord may end the lease: a third rule without AI

Rule R4 finds the clauses that let the landlord end the lease and checks four things: is a reason needed, how many unpaid periods are enough, how much notice there is, and whether the reasons are the ones in art. 11.

| Tested on | Result |
|---|---|
| 79 public leases and house rules | 19 get at least one likely conflict, for example no reason needed, or two unpaid periods instead of three (used while building) |
| 6,813 practice clauses, about other topics | 3 copies of one clause flagged, as "worth checking" |
| 90 unseen court rulings, first frozen version | **3 of 15** problem clauses caught, no false alarms |
| 90 more unseen rulings, second frozen version | **9 of 10** caught, 1 false alarm |

The first version knew "może wypowiedzieć" (may terminate) but not "prawo do wypowiedzenia" (the right to terminate). Its own tests all passed, because they never used that wording. The second batch was downloaded only after the fix and shares no ruling with any earlier one.

Read these numbers with care. The batches are small, came from different searches, retell clauses instead of quoting them, and only an AI judged them. The answer depends on which sentences a separate search picked out as clauses, so wordings that search missed are not counted. The errors from the second batch are fixed too, but not measured again. Some of the 79 are university or social housing documents, where other rules may apply.

## Missing essentials: a rule about what isn't there

Rule R5 looks for what a lease should contain: the parties, the flat and the rent; the fixed term and attachments of najem okazjonalny and instytucjonalny; the handover protocol of a standard lease. Useful extras no law asks for, such as opening meter readings, are shown apart as good practice.

The rule was built on half of the public leases. The other half was set aside, labelled by two AI agents that read each lease without seeing the rule, and scored once with a frozen version:

| 22 set-aside leases, first frozen version | Result |
|---|---|
| Something is there | recognised 173 of 175 times (2 false alarms) |
| Something is missing | reported 24 of 33 times |
| The three okazjonalny attachments, in 18 ordinary leases that have none | all 54 reported missing |
| How long the lease lasts, in the same 18 | read correctly 14 times |

- **Most of the 33 are good practice**, mainly opening meter readings (17). Only three concern the law: two handover protocols and a rent. One of those three was reported.
- **Only 3 of the 22 are najem okazjonalny**, so its attachments were seen present in few leases. The 54 come from leases that never needed them, which is easier than a lease that mentions them badly.
- **These are blank templates.** They show whether a clause exists, not how filled-in leases look.
- Most mistakes are fixed, each with a test, but not measured again on fresh leases.

## Rent increases: a second rule without AI

Rule R3 reads the notice period, frequency, form and indexation straight from the text. In a standard lease, less than three months' notice is a likely conflict with art. 8a. In the other two lease types the contract decides, so the rule only asks whether it states any conditions.

| Tested on | Result |
|---|---|
| 79 public leases and house rules | about 30 have a clause on increases; two-week, one-month and two-month notice, changes every two months and notice by e-mail alone were found |
| 90 unseen court rulings, one run with the version frozen beforehand | 12 clauses let the rent rise without proper notice or by an index; 8 were flagged, 4 missed |
| 6,813 practice clauses, about other topics | 35 flagged, nearly all wrongly: the rule mistook indexing the deposit for indexing the rent |

The last two rows describe the frozen version. The mistakes are now fixed with a test each, so neither set can serve as a fresh test again. Twelve clauses is a small number, most of them came from commercial or municipal leases, and only an AI judged what counted. One of the 79 leases, from a social housing company (TBS), is flagged although a special rule may allow its one-month notice.

## Charges above the rent: a rule without AI

The trained model below missed two charges of 200% and 300% of the rent. These follow a pattern, so ordinary code finds them (rule R6). It reads the text itself, so text hidden in a contract to fool the AI can't switch it off.

| Text | Result |
|---|---|
| Separate clauses from our test sets (386) | 14 flagged, none of them fair. All 11 charges of this kind in the second sealed set were found, but we had already read that set |
| Fair practice clauses (1,871) | 0 flagged |
| Whole public leases and house rules (79) | 14 contain such a charge |
| **99 court rulings it had never seen, one run** | **Charge found in 62 of 63 rulings that have one. 2 of the 64 rulings it flagged were wrong** |

- **The last row is flattering.** We found the rulings by searching for phrases the rule knows, and most are about business premises. We judged each one ourselves. A charge in unusual words would be missed by both the search and the rule.
- **The mistakes were then fixed**, so those rulings can't be used as a fresh test again. The main one was "up to 3 times the rent".
- **It covers one kind of clause.** It does not make the trained model better at the others.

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
- **Two checks were then added to our code,** and the same saved answers were scored again. A deduction quote must now be about deductions, not just be real. Costs charged whatever the tenant did ("niezależnie od", "po każdym najmie") are always worth checking, even if the model calls them ordinary. Both ideas came from studying these mistakes, so the new scores are development results, not proof:

  | After the two checks | Bielik 4.5B | Bielik 11B |
  |---|---|---|
  | Every finding right, nothing extra | **14 of 24** | **15 of 24** |
  | Planted problems called fine | 0 of 19 | 0 of 19 |
  | False alarms | 1 | 1 |

- **The price of the first check:** it knows a fixed list of words. A deduction clause that uses none of them would be dropped without a warning.
- **24 leases is a small sample,** and these scores are for development only. The locked set has not been used.

## Sketchy clauses (experiment)

The next idea is a small model that finds vague or one-sided clauses. Code would still decide what the user is told. `evaluation/clauses_dev.json` and `clauses_locked.json` hold 40 clauses each, for five types described in [RULES.md](RULES.md). Half are sketchy and half are fair lookalikes.

| Keyword rules only | Development clauses | Locked clauses |
|---|---|---|
| Sketchy clauses found | 20 of 20 | **0 of 20** |
| Fair clauses wrongly flagged | 0 of 20 | 0 of 20 |

The rules were written while looking at the development clauses, so the first column means little. The second shows how badly word lists handle new wording. It is a harsh test: the locked clauses were deliberately worded differently. A trained model has to beat it without flagging the fair ones.

### Practice clauses

The first version of `training/generate_clauses.py` wrote 1,445 practice clauses and 165 for checking progress; later sections add more. They came from **892 separate wordings** (796 and 96); the rest is variation in names, amounts and typing style, so 892 is the honest size. About half are fair. The 96 wordings in the progress set are never practised on. The wordings were written by AI, a limit that only real leases can fix.

The first 502 wordings are in `clause_phrases.py`. The next 390, in `clause_pairs.py`, aim at the first model's mistakes: pairs where a few words flip the meaning, politely worded traps, and friendly clauses that really are fair. "Nie", "bez", "zawsze" and "tylko" appear about equally on both sides.

Tests check that no practice clause shares five words in a row with a test clause or uses mostly the same words, that every highlight is exact, and that length doesn't give the answer away. A second AI labelled the 80 test clauses without seeing the answers and agreed on all 80, but it may share the first one's blind spots.

`training/word_counts.py` is the simplest model that learns (naive Bayes, which counts words):

| | Sketchy found | Fair wrongly flagged |
|---|---|---|
| New practice wordings, after 406 wordings | 41 of 46 | **37 of 50** |
| New practice wordings, after 796 wordings | 45 of 46 | **42 of 50** |
| Development clauses, after 796 wordings | 20 of 20 | **18 of 20** |

It learns the topic, not the unfairness: "paint" sounds suspicious whoever pays. A bigger model is only worth using if it fixes that. The locked clauses were not used here.

### A trained model: HerBERT

[HerBERT](https://huggingface.co/allegro/herbert-base-cased) by Allegro (CC BY 4.0) reads Polish words in context. `training/herbert.py` trains it on the practice clauses to name the type and mark the words. It is **not used in the app**: it isn't good enough yet.

Three runs for each row, all scored on the same clauses:

| | Sketchy found | Fair wrongly flagged | Highlight overlap |
|---|---|---|---|
| New practice wordings, after 406 wordings | 25, 25, 27 of 46 | 10, 9, 12 of 50 | |
| New practice wordings, after 796 wordings | **32, 30, 31 of 46** | 13, 12, 9 of 50 | |
| Development clauses, after 406 wordings | 18, 18, 19 of 20 | 4, 2, 2 of 20 | |
| Development clauses, after 796 wordings | 20, 17, 20 of 20 | 5, 2, 3 of 20 | 72%, 56%, 66% |

- The added wordings help it find more sketchy clauses, with about the same number of practice steps. **They did not reduce false alarms**, although the contrasting pairs were written for that.
- About one fair clause in five is flagged here, but these are lookalikes written to be confusing. Real leases are measured below.
- It tells sketchy from fair far better than word counting, but misses politely worded clauses.
- The development clauses use more obvious wording, so the new wordings are the more honest number.
- Earlier learning curve, one run each: 102, 203 and 406 wordings found 16, 17 and 25 of 46. False alarms did not fall (8, 12 and 9 of 50). The smallest run also had half the practice steps.
- Highlights are weak. In new wordings it flags, they share about 74% of their words with the right ones; marking the entire clause would score about 65%.

#### Real leases

`evaluation/real_clauses.py` downloads nine public lease templates and splits them into clauses. Their text is not in this project. Four leases may be used for practice and five only for checking. One AI labelled the clauses without seeing any model's answers. **Nobody has checked those labels**, and the 14 it was unsure about are left out.

| Five checking leases | Fair wrongly flagged | Sketchy found |
|---|---|---|
| Before, one run | 10 of 190 | 0 of 3 |
| After adding 209 ordinary clauses from the other four leases, three runs | **1, 1, 1 of 190** | **0, 0, 0 of 3** |

On the practice wordings, the retrained model found 32, 38 and 31 of 46 and wrongly flagged 9, 17 and 8 of 50. Without the 24 checking clauses that share seven words in a row with a practice lease, false alarms still fell, from 9 to 1 of 166.

**Part of this gain is a shortcut.** Every formal clause it practised on from a real lease was fair, so it partly learned that formal language means fair. Five sketchy rules, each written in plain and in formal style:

| | Before | After |
|---|---|---|
| Plain and sketchy, flagged | 5 of 5 | 5 of 5 |
| Formal and sketchy, flagged | 4 of 5 | **2 of 5** |
| Formal and fair, wrongly flagged | 2 of 5 | 0 of 5 |

Five is a small test, but it fits the three missed clauses.

#### Formal style

`training/clause_formal.py` adds 168 pairs of long, formal clauses for practice. Each sketchy one has a fair partner in the same style, so style gives nothing away. `evaluation/clauses_formal.json` checks the result with 77 other formal clauses (38 sketchy), written by an agent that never saw the practice data.

| | Saved model before | With the pairs, three runs |
|---|---|---|
| Formal: sketchy found | 3 of 38 | **34, 36, 35 of 38** |
| Formal: fair wrongly flagged | 1 of 39 | 1, 2, 2 of 39 |
| Real leases: fair wrongly flagged | 1 of 190 | 2, 2, 2 of 190 |
| Real leases: sketchy found | 0 of 3 | **0, 0, 0 of 3** |
| New practice wordings: sketchy found | 32 of 46 | 36, 37, 36 of 46 |
| New practice wordings: fair wrongly flagged | 9 of 50 | 6, 13, 9 of 50 |

The practice pairs and this check were both written by AI from the same definitions, so the score is probably better than on real contracts. The three real sketchy clauses are still missed, even when the model warns from 10% certainty.

#### Real clauses from court rulings

`evaluation/court_clauses.json` has 27 clauses copied from 15 public rulings in [SAOS](https://www.saos.org.pl), for testing only. They were chosen from 400 rulings that matched searches about leases, and each was checked word for word against its ruling. The project's owner labelled them without seeing any model's answers. A second label follows our written definitions of the five types. It was given by an AI after seeing the owner's labels, but before seeing the model's answers. Clauses marked "unsure" are not counted.

| Model at that time | Sketchy found | Fair wrongly flagged |
|---|---|---|
| By the owner's labels | 2 of 7 | 2 of 16 |
| By our definitions | 4 of 15 | 0 of 8 |

**So on real sketchy clauses the model finds about a quarter, not the nine in ten it finds on our own formal clauses.** The two labels disagree on 7 clauses, so the definitions are not obvious to a tenant either. One cause is known: the law's own phrase "odnowić lokal" (renovate the flat) never appeared in the practice clauses. The next section adds it.

#### Settings

Changed one at a time on the same data, two runs each (three for the current settings):

| | Formal found, of 38 | Formal false alarms, of 39 | New wordings found, of 46 | New wordings false alarms, of 50 | Real false alarms, of 190 |
|---|---|---|---|---|---|
| Current: learning rate 3e-5, 5 rounds | 34, 36, 35 | 1, 2, 2 | 36, 37, 36 | 6, 13, 9 | 2, 2, 2 |
| Learning rate 1.5e-5 | 31, 30 | 1, 1 | 30, 32 | 7, 10 | 0, 2 |
| Learning rate 6e-5 | 36, 36 | 2, 2 | 39, 35 | 8, 9 | 3, 3 |
| 3 rounds | 32, 35 | 3, 3 | 32, 31 | 8, 11 | 1, 2 |
| 8 rounds | 33, 36 | 2, 2 | 37, 37 | 6, 8 | 2, 2 |

A lower learning rate and fewer rounds are worse. The other two are no better than luck could explain, so the settings stay. Better practice data changed far more than any setting.

#### Automatic search, and the final test

`training/autoresearch.py` follows Andrej Karpathy's autoresearch idea: change one thing, train twice, keep it only if a score fixed in advance rises by at least 0.01. Every try is in `training/autoresearch.tsv`, also the failures. The score is mostly how well the model ranks the 43 sketchy clauses of `evaluation/court_valid.json` (103 clauses from other court rulings, labelled by two AIs that agreed) above fair ones.

| Kept change | Score |
|---|---|
| Starting point | 0.673 |
| 276 pairs in the wording of the law (`clause_law.py`) | 0.800 |
| Two readings of a clause must agree (R-Drop) | 0.814 |
| 228 pairs about penalties and renovation (`clause_extra.py`) | 0.841 |

Thirteen other changes to settings and methods were dropped. Repeated with two more random starts, the means of all four runs are 0.787, 0.796 and 0.831, so the two sets of practice clauses are real gains and R-Drop may be luck. One dropped idea, reading court rulings first, was not tested fairly: part of the model it needs is missing from the download.

The final setup is four models that vote and warn above 50%, fixed before the final test. `evaluation/court_sealed.json` holds 42 clauses from rulings used nowhere else, and was scored once:

| | Old model: found | Old: false alarms | New model: found | New: false alarms |
|---|---|---|---|---|
| Validation rulings and leases (used to choose) | 7 of 43 | 3 of 250 | 28 of 43 | 11 of 250 |
| 27 court clauses, by definition | 4 of 15 | 0 of 8 | 12 of 15 | 0 of 8 |
| 27 court clauses, by the owner's labels | 2 of 7 | 2 of 16 | 5 of 7 | 5 of 16 |
| Locked clauses, written by AI | 19 of 20 | 1 of 20 | 19 of 20 | 1 of 20 |
| **Sealed rulings (the honest number)** | **0 of 10** | 0 of 32 | **2 of 10** | 3 of 32 |

**So the model is better, but still not good enough for the app.** Why the sealed score is so much lower:

- Four of the eight misses are long lists of repairs, copied from old municipal leases, with "painting" buried near the end. The longest validation clause has 82 word pieces; these have up to 254. The validation set could not show this weakness.
- The 27 court clauses led to the idea of practising the law's wording, so their score is not a clean test either.
- Ten sketchy clauses is a small test. The true rate could be anywhere from about 3% to 56%.
- The three false alarms are ordinary clauses about bills and painting, for example the *landlord* paying for painting.

The sealed clauses have now been read, so they can't be used as a final test again. About ten of the added practice wordings share a stock phrase of 6 to 8 words with a check. Leaving out every clause affected changes no result by more than one clause.

#### Second round: real leases, and a new sealed test

The target was written down first, in `evaluation/TARGET.md`: on unseen court rulings, find at least 95% of the sketchy clauses and flag at most 5% of the fair ones. This round uses 68 real lease documents for practice and checking (links and labels only, no lease text in the repo). The score now also counts real leases, so it can't be compared with the first table. Every try is in `training/autoresearch_2.tsv`.

| Kept change | Score |
|---|---|
| Starting point: the data of the first round | 0.557 |
| Real leases: their traps three times, 1,500 fair clauses | 0.789 |
| Long clauses with the bad part buried (`clause_long.py`) | 0.802 |
| All 3,400 fair clauses of the real leases | 0.820 |
| Two readings must agree (R-Drop) | 0.832 |
| 399 pairs aimed at the remaining mistakes (`clause_dry.py`) | 0.875 |

Judging by the most suspicious word, more copies of real traps, and 7 rounds instead of 5 were tried and dropped. Four models vote and warn above 15%. That limit was chosen on validation and committed before the sealed test, `evaluation/court_sealed_2.json`: 97 clauses that both AI labellers agreed on. It was scored once:

| | Found | False alarms |
|---|---|---|
| Target | at least 22 of 23 | at most 3 of 74 |
| **New model** | **19 of 23 (83%)** | **3 of 74 (4%)** |
| First-round model, scored afterwards for comparison | 17 of 23 (74%) | 3 of 74 (4%) |

**The target is missed: false alarms pass, finding traps does not.** What to know about these numbers:

- Plain accuracy is 90 of 97 (93%). It doesn't decide, because most clauses are fair.
- With 23 traps, the true share found could be anywhere from about 61% to 95%.
- **The proven gain over the first round is small**, two more traps, which could be luck. The validation gain is larger, but the last pairs were written after reading validation mistakes, so that score flatters the model.
- The misses: two charges of 200% and 300% of the rent (one for staying after the lease ends), immediate access that covers routine inspections as well as emergencies, and a total smoking ban. One of the practice pairs calls a smoking ban fair, while the sealed labels call one sketchy. That definition has to be settled.
- The false alarms: a rent discount for wallpapering, double statutory interest, and a deposit returned without interest.
- On the real leases kept for checking, it finds 46 of 60 traps and flags 30 of 1,321 fair clauses. In a real lease most clauses are fair, so even then about four warnings in ten are wrong.
- All labels were made by AI. No lawyer has checked them.

It is still **not used in the app**. These sealed clauses have now been read too, so the next final test needs new rulings.

To repeat it (about 3.7 GB of disk for the models and library, and roughly four hours on an M4 Mac):

```bash
uv venv training/.venv && uv pip install --python training/.venv/bin/python -r training/requirements.txt
```

```bash
python evaluation/real_clauses.py && training/.venv/bin/python training/get_herbert.py && training/.venv/bin/python training/herbert.py
```

Model files that may contain code are read by a loader that accepts only tables of numbers.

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
