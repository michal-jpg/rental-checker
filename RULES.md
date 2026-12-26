# Legal rules

R1 to R6 are built.

- **Checked:** 2026-12-23 (R3 to R6: 2026-12-26)
- **Review status of every rule: NOT REVIEWED BY A LAWYER.** A review is required before any public launch.
- This is information, not legal advice.

## Sources

| Short name | Act | Text used | Official PDF |
|---|---|---|---|
| **UOPL** | Ustawa z 21.06.2001 o ochronie praw lokatorów | Consolidated text, Dz.U. 2023 poz. 725 | [Sejm ELI](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf) |
| **KC** | Kodeks cywilny | Consolidated text, Dz.U. 2026 poz. 795 | [Sejm ELI](https://api.sejm.gov.pl/eli/acts/DU/2026/795/text.pdf) |

**Is the 2023 UOPL text still current?** As far as I can tell, yes. The Sejm's register lists no later act amending UOPL. One 2025 act (Dz.U. 2025 poz. 413) has UOPL in its title, but it only changes budget limits.

**Bills to watch**, all still in the Sejm on the date checked:
- [Print 2447](https://api.sejm.gov.pl/sejm/term10/processes/2447): would make it easier to terminate for unpaid rent. If passed, it affects rule 4.
- [Print 3487](https://api.sejm.gov.pl/sejm/term10/processes/3487): evictions. Tabled 2026-12-11.
- [Print 3234](https://api.sejm.gov.pl/sejm/term10/processes/3234): replacement flats during renovation.

Links open the official PDF at the page with the cited provision, or where a longer article starts. The PDF has no per-article links.

## How findings are labelled

| Label in the app | Meaning | Who decides |
|---|---|---|
| Prawdopodobna sprzeczność z prawem | The clause conflicts with a clear rule | Code only |
| Warto sprawdzić | Vague clause, or the law is disputed | Code or AI |
| Nie znaleźliśmy w tym pliku | Something important was not found. It may still exist, for example as a separate attachment | Code |
| Dobra praktyka, nie wymóg prawa | Useful, but no law asks for it | Code |
| Nie udało się ustalić | A fact is missing or uncertain | Code |

## Which rules apply to which lease

| | Standard | Okazjonalny | Instytucjonalny |
|---|---|---|---|
| Deposit limit | **12×** monthly rent | **6×** | **6×** |
| Deposit return | 1 month | 1 month | 1 month |
| Rent increase | Statutory procedure | Only as the contract says | Only as the contract says |
| Landlord termination | Closed list of reasons | Shorter list, partly disputed | Shorter list, partly disputed |

Most of UOPL is switched off for okazjonalny ([art. 19e](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=12)) and instytucjonalny ([art. 19j](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=14)). That is why the lease type matters so much.

**Out of scope:** municipal and social housing, TBS/SIM, military and service flats, short tourist stays, and *najem instytucjonalny z dojściem do własności* (art. 19k and following).

---

## R1. Deposit limit

- **Law:** [UOPL art. 6 ust. 1](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=4) (standard, 12×), [art. 19a ust. 4](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=12) (okazjonalny, 6×), [art. 19f ust. 5](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=13) (instytucjonalny, 6×)
- **Common belief, "12 months' rent":** correct for a standard lease. The other two types have half that limit.
- **Facts needed:** deposit, monthly rent on the signing date, lease type
- **Logic:**

| Deposit ÷ rent | Standard | Okazjonalny / instytucjonalny | Not sure |
|---|---|---|---|
| Up to 6 | No finding | No finding | No finding |
| Over 6, up to 12 | No finding | Likely conflict | Worth checking |
| Over 12 | Likely conflict | Likely conflict | Likely conflict |

- **Added while building:** if the landlord does not fit the chosen type (for example okazjonalny with a rental business), the app treats the type as "not sure". See U7.
- **Exceptions:** exactly 6× or 12× is allowed. Compare with rent only, not rent plus utilities or building fees. If the contract gives one combined sum, the answer is "could not determine".

## R2. Deposit return

- **Law:** [UOPL art. 6 ust. 3 and 4](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=4), [art. 19a ust. 5](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=12), [art. 19f ust. 6](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=13). Art. 6 ust. 3 also applies to the other two types through art. 19e and 19j.
- **Facts needed:** return deadline, what starts the clock, permitted deductions, any clause on indexing the deposit (waloryzacja)
- **Likely conflict:** deadline longer than one month from vacating the flat, or a deposit that is never returned
- **Worth checking:** the clock starts at another event (such as the final utility bill), deductions are vague, or indexing is excluded
- **Missing:** no return deadline in the contract. The statutory month still applies.
- **How a month is compared (added while building):** a month has 28 to 31 days. Over 31 days, over 4 weeks or over 23 working days is a likely conflict. 29 to 31 days gives no finding, only a note that some months are shorter. See U8.
- **Long deadline from another event (added while building):** counted from the end of the contract, or with no event named, it is still a likely conflict. Counted from something else, such as the utility bills, it is worth checking.
- **Deposit lost in some cases (added while building):** worth checking.
- **Exceptions:** the landlord may deduct what the tenant owes. For okazjonalny and instytucjonalny this also covers eviction enforcement costs.

## R3. Rent increases

- **Law, standard:** [UOPL art. 8a](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=7), [art. 9 ust. 1b](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=8)
- **Law, other types:** [art. 19c ust. 2](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=12), [art. 19h ust. 2](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=13)
- **Facts needed:** none from the AI. Code reads the notice period, form, frequency and any index from the contract text.
- **Likely conflict (standard only):** less than 3 months' notice, no written form, or increases more often than every 6 months
- **Worth checking (standard):** automatic indexation, for example by the GUS inflation rate
- **Worth checking (other types):** the landlord may raise rent freely, with no stated conditions
- **How three months are compared (added while building):** three months have 89 to 92 days, so fewer than 89 days is a likely conflict and 90 days gives no finding.
- **No notice period found (added while building, standard):** worth checking, unless the clause refers to the act.
- **Form (added while building):** only a clause that names another form, such as e-mail or SMS, and no written one is a likely conflict. A clause that is silent on form gives no finding.
- **Lease type uncertain (added while building):** never a likely conflict, only worth checking.
- **No clause on increases:** no finding. The act applies anyway to a standard lease; in the other types the rent can then not be raised.
- **Exceptions:** charges outside the landlord's control (energy, gas, water, sewage, waste) follow different rules. A contract may set a notice period longer than 3 months.
- **Does not cover:** the size of the increase (art. 8a ust. 4 to 4e), and TBS leases, which have their own rules and may be flagged wrongly.

## R4. Termination by the landlord

- **Law, standard:** [UOPL art. 11](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=8). Only listed reasons, in writing, with the reason stated.
- **Law, other types:** art. 11 ust. 2 pkt 1–3 through art. 19e and 19j; for okazjonalny also [art. 19d ust. 5](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=12)
- **Law, all fixed terms:** [KC art. 673 § 3](https://api.sejm.gov.pl/eli/acts/DU/2026/795/text.pdf#page=71). Early termination only in cases named in the contract.
- **Facts needed:** none from the AI. Code reads the landlord's grounds, notice period and arrears threshold from the contract text.
- **Likely conflict (standard):**
  - the landlord may terminate without a reason, or for a reason outside the statutory list
  - termination for arrears of fewer than 3 full payment periods
  - ending the lease at once, or with less than a month's notice (added while building: art. 11 ust. 2 asks for at least a month, to the end of a calendar month)
- **Likely conflict (any fixed term):** the landlord may terminate freely, with no cases named
- **Arrears clause that leaves out the number of periods or the written warning (softened while building):** worth checking, not a conflict. A contract that is silent does not say the opposite of the act.
- **Any breach of the contract or house rules as a reason (added while building):** worth checking, because the act asks for a written warning first.
- **Lease type uncertain (added while building):** never a likely conflict, only worth checking.
- **Worth checking:** "important reasons" (*ważne przyczyny*) with no detail; in the other two types, any ground beyond art. 11 ust. 2 pkt 1–3
- **Not built:** a note about fixed-term contracts that give the tenant no way out early; written form and stated reason; whether a move-in by the owner has the longer notice.
- **Does not cover:** places for short stays, such as hotels and boarding houses, which the act excludes (art. 2 ust. 1 pkt 4; whether a university dorm counts is unclear), and TBS and municipal flats, which also have their own rules. They may be flagged wrongly.
- **Exceptions:** art. 11 has longer notice periods where the landlord or close family will move in, and special protection for tenants over 75.

## R5. Missing essentials

Two groups, kept apart in the app so that good advice never looks like a legal duty.

**Has a legal basis**

| Lease | Look for | Law |
|---|---|---|
| All | Parties, the flat, the rent | [KC art. 659](https://api.sejm.gov.pl/eli/acts/DU/2026/795/text.pdf#page=69) |
| Okazjonalny | Fixed term of up to 10 years; landlord is a natural person not running a rental business; three attachments: notarial statement, alternative flat, consent of that flat's owner | [UOPL art. 19a](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=11) |
| Instytucjonalny | Fixed term; landlord runs a rental business; notarial statement | [UOPL art. 19f](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=13) |
| Standard | Handover protocol | [UOPL art. 6c](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=5), but private contracts may opt out (art. 6f), so never shown as a conflict |

**Good practice, no legal claim:** payment date and account, meter readings, equipment list, who pays which bills.

- **Exceptions:** an attachment may exist as a separate file. The app says "not found in this file", never "does not exist".
- **Conflicts:** only two. Okazjonalny or instytucjonalny for an indefinite time (or okazjonalny for more than 10 years), and a contract whose own words about the landlord don't fit the lease type. If the user's answers don't fit together, the app only says "worth checking".
- **Rent without a sum:** a blank or a reference to another document is "worth checking", with the quote.
- **Added while building:** the protocol is looked for only in a standard lease, and one mentioned only for the end of the lease doesn't count.
- **What it can't tell:** whether an attachment is valid or signed, and whether names or addresses are filled in. "Najemca will deliver a notarial statement" counts as mentioned.

## R6. Charges set as a multiple of the rent

- **Checked:** 2026-12-26
- **Law, staying after the lease ends:** [UOPL art. 18 ust. 1 and 2](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=11): the person pays what the owner could get in rent, and more only if the owner's losses are higher. It also applies to okazjonalny ([art. 19e](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=12)) and instytucjonalny ([art. 19j](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=14)).
- **Law, other charges:** [KC art. 483 § 1 and 484 § 2](https://api.sejm.gov.pl/eli/acts/DU/2026/795/text.pdf#page=50): a contractual penalty is only for duties other than paying money, and one that is grossly excessive can be reduced.
- **Facts needed:** none from the AI. Code reads the contract text.
- **Worth checking (R6):** more than one monthly rent for staying, such as "300% czynszu", "dwukrotność czynszu", or a daily percentage that adds up to more than a month's rent
- **Worth checking (R6-penalty):** any other charge above one rent, such as 200% for smoking
- **Never a likely conflict**, although courts have gone further. See U11.
- **Not flagged:** exactly one rent, the deposit, interest, arrears that allow termination, the limit in a statement on enforcement (art. 777 KPC)
- **Does not cover:** fixed sums ("100 zł za każdy dzień"), a share of the yearly rent, and a charge whose purpose is explained only in another sentence (it is then shown as "R6-penalty")

---

## Sketchy clauses (S1 to S5): researched, not built

Checked 2026-12-24. **Not reviewed by a lawyer.** These are about wording, not numbers, so the app may only ever say "worth checking". Each type has fair lookalikes that must not be flagged.

| | Worth checking | Fair lookalike | Law to show |
|---|---|---|---|
| S1 | A set price for damage, whatever the repair costs | The real, documented repair cost | A contractual penalty is allowed, but a court may reduce one that is grossly excessive: [KC art. 483 and 484 § 2](https://api.sejm.gov.pl/eli/acts/DU/2026/795/text.pdf#page=50) |
| S2 | Painting paid by the tenant even if nothing is dirty | Painting because the tenant caused damage | Disputed, see U9: [KC art. 675 § 1](https://api.sejm.gov.pl/eli/acts/DU/2026/795/text.pdf#page=71), [UOPL art. 6e and 6f](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=5) |
| S3 | Entry without agreeing a time first | A time agreed with the tenant; emergencies | Inspections need a time agreed beforehand; emergencies do not: [UOPL art. 10 ust. 1 and 3](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=8). Applies to all three lease types |
| S4 | Limits on ordinary living, such as moving furniture or having guests | Protecting the flat, quiet hours, removing own decorations at the end | The contract may define how the flat is used, so this may be legal but unusual: [KC art. 666 and 667](https://api.sejm.gov.pl/eli/acts/DU/2026/795/text.pdf#page=70) |
| S5 | The whole deposit lost for any damage or a small breach | Deducting the real cost and returning the rest | Only what the tenant owes may be deducted: [UOPL art. 6 ust. 4](https://api.sejm.gov.pl/eli/acts/DU/2023/725/text.pdf#page=4), art. 19a ust. 5, art. 19f ust. 6. Courts differ on losing the deposit for ending the lease early: a regional court found it contrary to UOPL art. 19a ust. 5 ([XV Ca 217/14](https://www.saos.org.pl/judgments/125336)), a district court applied it as a flat-rate penalty ([I1 C 408/17](https://www.saos.org.pl/judgments/346878)). |

If the landlord runs a business and the tenant is a consumer, terms that were not individually negotiated and grossly harm the tenant are not binding: [KC art. 385¹](https://api.sejm.gov.pl/eli/acts/DU/2026/795/text.pdf#page=38). Art. 385³ point 17 names grossly excessive penalties.

---

## What is legally uncertain

These need a lawyer. Until then, the app uses the cautious option in the last column.

| # | Question | What I found | What the app does |
|---|---|---|---|
| U1 | Is automatic rent indexation allowed in a standard lease, or must art. 8a be followed each time? | No ruling found that settles it | Worth checking |
| U2 | Can a contract exclude indexing of the deposit? | A Toruń appeal court treated art. 6 as a minimum standard for tenants and allowed a contract term that was better for the tenant ([VIII Ca 453/13](https://orzeczenia.torun.so.gov.pl/content/$N/151025000004003_VIII_Ca_000453_2013_Uz_2013-10-23_001)). That suggests a worse term fails, but it is one court. | Worth checking |
| U3 | In okazjonalny and instytucjonalny, can the contract add its own termination grounds? | Art. 19e and 19j include art. 11 ust. 2 but not art. 11 ust. 1, the "only these reasons" rule. Secondary sources disagree. | Worth checking |
| U4 | In a standard fixed-term lease, must the statutory grounds also be written into the contract? | A Warsaw court read KC 673 § 3 together with art. 11 ([VI C 2427/22](https://www.saos.org.pl/judgments/510736)). A Gdańsk court accepted termination under art. 11 although the contract named no reasons ([I C 969/18](https://www.saos.org.pl/judgments/467846)). | Makes no claim |
| U5 | How specific must the grounds in a fixed-term lease be? | Free termination was rejected (I ACa 402/13), but "important reasons" was accepted by the Supreme Court (III CZP 92/06). I read both only as quoted in VI C 2427/22. | No cases at all: likely conflict. "Important reasons": worth checking |
| U6 | What if an okazjonalny lease is never reported to the tax office? | Art. 19e and art. 19b ust. 3 remove the landlord's special rights. Poznań courts say it still remains okazjonalny ([XV Ca 217/14](https://www.saos.org.pl/judgments/125336), [II Ca 606/25](https://www.saos.org.pl/judgments/545034)). Reporting happens after the lease starts, so it cannot be checked before signing. | Keeps the 6× limit and suggests asking for confirmation |
| U7 | What if the lease is called okazjonalny but does not meet the conditions? | It may be treated as a standard lease; the consequences need a lawyer. | Shows the mismatch, does not reclassify |
| U8 | Is "30 days" the same as the statutory month? | The act says "w ciągu miesiąca". 30 days can end up to 2 days later after a February move-out. I did not look for rulings on this. | No finding, with a note |
| U9 | Can the tenant be charged for painting after normal use? | In a standard lease, UOPL art. 6e says the tenant must renovate the flat ("odnowić lokal") after moving out, unless the contract says otherwise (art. 6f). KC art. 675 § 1 says the tenant is not responsible for normal wear. Secondary sources disagree on how these fit together. Art. 6e does not apply to okazjonalny or instytucjonalny (art. 19e, 19j). One district court upheld such clauses twice, even for walls without extra wear: [III C 224/22](https://www.saos.org.pl/judgments/505310) and [III C 520/22](https://www.saos.org.pl/judgments/505374), where it also halved a 7 500 zł penalty. Two rulings of one lower court do not settle it. | Worth checking, never "not allowed" |
| U10 | Can a contract let the landlord enter at short notice? | UOPL art. 10 ust. 3 speaks of a time agreed beforehand. I found no text saying whether a contract may loosen this. | Worth checking |
| U11 | Can a home lease set a multiple of the rent for staying after it ends? | The regional court in Łódź called such clauses invalid: [III Ca 1597/15](https://www.saos.org.pl/judgments/214395), [III Ca 209/16](https://www.saos.org.pl/judgments/240424), [III Ca 2014/18](https://www.saos.org.pl/judgments/388454); it also refused double rent in [III Ca 760/15](https://www.saos.org.pl/judgments/191921). A district court agreed ([I C 1227/17](https://www.saos.org.pl/judgments/356530)). That is mostly one court. The Warsaw appeal court accepted double rent as a penalty ([I ACa 2271/15](https://www.saos.org.pl/judgments/273491)), but that case appears to be about business premises, where art. 18 does not apply. | Worth checking, and says that some courts found such clauses invalid |
