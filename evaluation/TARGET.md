# Target for the sketchy-clause model

Written before the second round of experiments, and not changed afterwards.

**95% means both of these, on clauses from court rulings the model has never seen:**
- at least 95% of the sketchy clauses found
- at most 5% of the fair clauses flagged

Plain accuracy is reported too, but it doesn't decide: most clauses are fair, so a model that never warns
can still have high accuracy.

Rules:
- New rulings are split by ruling into practice, validation and sealed. No ruling, and no near-copy of a clause, is on two sides.
- Two labellers work separately and without seeing any model's answers. In the sealed set only clauses they agree on count.
- The sealed clauses are scored once, after the model and the warning limit are fixed. No wording or setting is chosen from them.
- The first sealed set (`court_sealed.json`) has been used, so it is now validation.
- If the target is missed, the README says so.
