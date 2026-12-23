"""Rule R2: when and how does the tenant get the deposit back? See RULES.md.

The deadline is one month from vacating the flat, for every lease type. The contract may be kinder.
"""

from decimal import Decimal

from ..model import Finding, Landlord, Lease, Status
from ..verify import VerifiedFacts, VerifiedReturn
from .common import source, type_is_uncertain

TITLE = "Zwrot kaucji"
SOURCES = {
    Lease.STANDARD: source("art. 6 ust. 4", 4, "najem zwykły"),
    Lease.OKAZJONALNY: source("art. 19a ust. 5", 12, "najem okazjonalny"),
    Lease.INSTYTUCJONALNY: source("art. 19f ust. 6", 13, "najem instytucjonalny"),
}
INDEXATION = source("art. 6 ust. 3", 4, "wszystkie rodzaje najmu")
INDEXATION_APPLIES = {  # the articles that extend art. 6 ust. 3 to the other lease types
    Lease.OKAZJONALNY: source("art. 19e", 12, "najem okazjonalny"),
    Lease.INSTYTUCJONALNY: source("art. 19j", 14, "najem instytucjonalny"),
}
# A month has 28 to 31 days. First number: never longer than a month. Second: above it, always longer.
# 23 working days take at least 31 calendar days, 24 take at least 32. Public holidays can add a few.
LIMITS = {"days": (28, 31), "working_days": (15, 23), "weeks": (4, 4), "months": (1, 1)}
FORMS = {"days": ("dzień", "dni", "dni", "dnia"), "weeks": ("tydzień", "tygodnie", "tygodni", "tygodnia"),
         "months": ("miesiąc", "miesiące", "miesięcy", "miesiąca")}
ASK_FOR_MONTH = "Czy możemy zapisać, że kaucja zostanie zwrócona w ciągu miesiąca od dnia opróżnienia lokalu?"


def _duration(number: Decimal, unit: str) -> str:
    """(3, "months") -> "3 miesiące", with Polish plural forms."""
    if unit == "working_days":
        return f"{number.normalize():f} dni roboczych"
    one, few, many, fraction = FORMS[unit]
    if number != int(number):
        form = fraction
    elif number == 1:
        form = one
    else:
        form = few if number % 10 in (2, 3, 4) and number % 100 not in (12, 13, 14) else many
    return f"{number.normalize():f} {form}".replace(".", ",")


def _judge(ret: VerifiedReturn) -> tuple[Status, str, str | None]:
    """The status, the explanation and the question for the landlord."""
    if ret.state == "failed":
        return (Status.UNKNOWN, "Nie udało się potwierdzić w tekście umowy, kiedy i jak kaucja zostanie zwrócona.",
                "Kiedy i na jakich zasadach zwracają Państwo kaucję?")
    if ret.refund == "never":
        return (Status.CONFLICT, "Według umowy kaucja nie jest zwracana. Ustawa każe ją zwrócić w ciągu miesiąca od "
                "opróżnienia lokalu, po potrąceniu tego, co najemca jest winien.", ASK_FOR_MONTH)
    if ret.state == "not_found" or (ret.deadline is None and ret.refund == "yes"):
        return (Status.MISSING, "Nie znaleźliśmy w umowie terminu zwrotu kaucji. Ustawowy termin i tak obowiązuje: "
                "miesiąc od opróżnienia lokalu. Warto go wpisać, żeby uniknąć sporu.", ASK_FOR_MONTH)
    if ret.several_deadlines:
        return (Status.CHECK, "Ta część umowy podaje więcej niż jeden termin. Ustawa daje na zwrot kaucji miesiąc od "
                "opróżnienia lokalu.", "Który termin dotyczy zwrotu całej kaucji? " + ASK_FOR_MONTH)

    what = ""
    if ret.deadline:
        number, unit = ret.deadline
        always_fine, longest = LIMITS[unit]
        what = f"Umowa podaje termin zwrotu kaucji: {_duration(number, unit)}. "
        # For an unrelated event we can't know when the clock starts, so we can't call it a conflict.
        if number > longest and ret.starts_from != "other":
            return Status.CONFLICT, f"{what}Ustawa wymaga zwrotu w ciągu miesiąca od opróżnienia lokalu.", ASK_FOR_MONTH
    if ret.refund == "sometimes":
        return (Status.CHECK, "Według umowy najemca może w pewnych sytuacjach stracić kaucję. Według ustawy "
                "wynajmujący może potrącić z niej tylko to, co najemca jest mu winien.",
                "W jakich sytuacjach kaucja nie zostanie zwrócona i z czego to wynika?")
    if ret.starts_from != "vacating":
        start = {"contract_end": "Liczy się on od końca umowy", "other": "Liczy się on od innego zdarzenia",
                 "not_stated": "Umowa nie mówi, od kiedy go liczyć"}[ret.starts_from]
        return (Status.CHECK, f"{what}{start}, a według ustawy miesiąc biegnie od opróżnienia lokalu. "
                "Może to opóźnić zwrot.", ASK_FOR_MONTH)
    note = " Miesiąc ma od 28 do 31 dni, więc czasem ten termin może minąć trochę później." if number > always_fine else ""
    return Status.NO_PROBLEM, f"{what}Mieści się to w ustawowym terminie miesiąca od opróżnienia lokalu.{note}", None


def check_deposit_return(facts: VerifiedFacts, lease: Lease, landlord: Landlord) -> list[Finding]:
    uncertain = type_is_uncertain(lease, landlord)
    sources = tuple(SOURCES.values()) if uncertain else (SOURCES[lease],)
    ret = facts.deposit_return

    if ret.state == "not_found" and not facts.names_deposit:
        return [Finding("R2", TITLE, Status.UNKNOWN, "Nie znaleźliśmy w umowie kaucji.", sources,
                        question="Czy pobierają Państwo kaucję, a jeśli tak, to na jakich zasadach?")]
    status, explanation, question = _judge(ret)
    found = [Finding("R2", TITLE, status, explanation, sources, (ret.quote,) if ret.quote else (), question)]

    def extra(rule_id, title, clause, why, sources, question):
        """Vague or disputed clauses: at most "worth checking", never a conflict."""
        if clause.state == "failed":
            found.append(Finding(rule_id, title, Status.UNKNOWN, "Umowa może o tym mówić, ale nie udało się "
                                 "potwierdzić treści tego zapisu.", sources, question=question))
        elif clause.worth_checking:
            found.append(Finding(rule_id, title, Status.CHECK, why, sources, (clause.quote,), question))

    enforcement = "" if lease is Lease.STANDARD else " W najmie okazjonalnym i instytucjonalnym także koszty egzekucji opróżnienia lokalu."
    extra("R2-deductions", "Potrącenia z kaucji", facts.deductions,
          "Ten zapis może pozwalać na potrącenia szersze niż w ustawie. Z kaucji można potrącić to, co najemca jest "
          f"winien z tytułu najmu, na przykład zaległy czynsz.{enforcement}", sources,
          "Jakie konkretnie koszty mogą Państwo potrącić z kaucji? Czy możemy je wymienić w umowie?")
    applies = INDEXATION_APPLIES.values() if uncertain else [INDEXATION_APPLIES[lease]] if lease in INDEXATION_APPLIES else []
    extra("R2-indexation", "Waloryzacja kaucji", facts.indexation,
          "Umowa wyłącza waloryzację kaucji. Według ustawy, jeśli czynsz wzrośnie, zwracana kaucja też rośnie: to "
          "aktualny czynsz razy krotność z dnia wpłaty, ale nie mniej niż wpłacona kwota. Nie jest pewne, czy umowa "
          "może to wyłączyć.", (INDEXATION, *applies),
          "Czy możemy usunąć zapis wyłączający waloryzację kaucji?")
    return found
