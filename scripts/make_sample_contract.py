"""Creates the synthetic sample leases. Every person, number and address is invented.

Usage: uv run python scripts/make_sample_contract.py
Needs a font with Polish letters; set CONTRACT_FONT if Arial is not installed.
"""

import os
from pathlib import Path

from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer

FONT = os.environ.get("CONTRACT_FONT", "/System/Library/Fonts/Supplemental/Arial.ttf")
OUT = Path(__file__).parent.parent / "contracts/synthetic"

TITLE = "UMOWA NAJMU OKAZJONALNEGO LOKALU MIESZKALNEGO"
PARAGRAPHS = [
    "zawarta w dniu 15 stycznia 2027 r. w Krakowie pomiędzy:",
    "Panem Janem Przykładowym, zamieszkałym przy ul. Zmyślonej 12/3, 30-001 Kraków, "
    "PESEL 44051401359, legitymującym się dowodem osobistym ABC 123456, zwanym dalej Wynajmującym,",
    "a Panią Anną Testową, zamieszkałą przy ul. Nieistniejącej 7, 31-002 Kraków, "
    "PESEL 02070803628, tel. 600 100 200, e-mail anna.testowa@example.com, zwaną dalej Najemcą.",
    "§ 1. Przedmiot najmu",
    "1. Wynajmujący oddaje Najemcy do używania lokal mieszkalny o powierzchni 42 m2 położony "
    "w Krakowie przy ul. Wymyślonej 5 m. 8.",
    "2. Wynajmujący oświadcza, że nie prowadzi działalności gospodarczej w zakresie wynajmowania lokali.",
    "§ 2. Czas trwania",
    "Umowa zostaje zawarta na czas oznaczony od 1 lutego 2027 r. do 31 stycznia 2028 r.",
    "§ 3. Czynsz i opłaty",
    "1. Czynsz najmu wynosi 2 500,00 zł miesięcznie i jest płatny do 10. dnia każdego miesiąca "
    "na rachunek bankowy 61 1090 1014 0000 0712 1981 2874.",
    "2. Niezależnie od czynszu Najemca pokrywa opłaty za energię elektryczną, gaz i wodę "
    "według wskazań liczników.",
    "§ 4. Kaucja",
    "1. Najemca wpłaci Wynajmującemu kaucję zabezpieczającą w wysokości 20 000,00 zł "
    "najpóźniej w dniu podpisania umowy.",
    "2. Kaucja zostanie zwrócona w ciągu miesiąca od dnia opróżnienia lokalu, po potrąceniu "
    "należności Wynajmującego.",
    "§ 5. Postanowienia końcowe",
    "Zmiany umowy wymagają formy pisemnej pod rygorem nieważności.",
    "Wynajmujący: Jan Przykładowy",
    "Najemca: Anna Testowa",
]


def variant(changes: dict[str, str | None]) -> list[str]:
    """The sample lease with some paragraphs replaced, or removed when the new text is None."""
    result = []
    used = set()
    for paragraph in PARAGRAPHS:
        key = next((k for k in changes if paragraph.startswith(k)), None)
        used.add(key)
        if key is None:
            result.append(paragraph)
        elif changes[key]:
            result.append(changes[key])
    assert set(changes) <= used, "a paragraph to change was not found"
    return result


ENDING = "Zmiany umowy wymagają formy pisemnej pod rygorem nieważności."
DEPOSIT, RETURN = "1. Najemca wpłaci", "2. Kaucja zostanie"
BUSINESS = "2. Wynajmujący oświadcza, że nie prowadzi"
CONTRACTS = {
    "okazjonalny-kaucja-8x": (TITLE, PARAGRAPHS),
    "zwykly-zwrot-po-3-miesiacach": ("UMOWA NAJMU LOKALU MIESZKALNEGO", variant({
        BUSINESS: None,
        DEPOSIT: "1. Najemca wpłaci Wynajmującemu kaucję w wysokości 5 000,00 zł w dniu podpisania umowy.",
        RETURN: "2. Wynajmujący zwróci kaucję w terminie 3 miesięcy od dnia opróżnienia lokalu. "
                "3. Z kaucji Wynajmujący może potrącić wszelkie koszty, które uzna za uzasadnione. "
                "4. Kaucja nie podlega waloryzacji ani oprocentowaniu.",
    })),
    "instytucjonalny-bez-problemow": ("UMOWA NAJMU INSTYTUCJONALNEGO LOKALU MIESZKALNEGO", variant({
        BUSINESS: "2. Wynajmujący oświadcza, że prowadzi działalność gospodarczą w zakresie wynajmowania lokali.",
        DEPOSIT: "1. Najemca wpłaci Wynajmującemu kaucję w wysokości 2 500,00 zł w dniu podpisania umowy.",
        RETURN: "2. Kaucja podlega zwrotowi w ciągu 30 dni od dnia opróżnienia lokalu, po potrąceniu "
                "zaległego czynszu i opłat należnych od Najemcy.",
        "Zmiany umowy": f"1. {ENDING} 2. Przy przekazaniu kluczy strony zanotują stan liczników i podpiszą spis "
                        "wyposażenia mieszkania. 3. Do umowy dołączono akt notarialny, w którym Najemca poddał się "
                        "egzekucji i zobowiązał się opróżnić lokal.",
    })),
    "okazjonalny-bez-zalacznikow": (TITLE, variant({
        "Umowa zostaje zawarta": "Umowa zostaje zawarta na czas nieoznaczony, począwszy od 1 lutego 2027 r.",
        "1. Czynsz najmu": "1. Najemca będzie płacić Wynajmującemu czynsz najmu.",
        "Zmiany umowy": f"1. {ENDING} 2. Do umowy dołączono akt notarialny, w którym Najemca poddał się egzekucji.",
    })),
    "zwykly-brak-terminu-zwrotu": ("UMOWA NAJMU LOKALU MIESZKALNEGO", variant({
        BUSINESS: None,
        DEPOSIT: "1. Najemca wpłaci Wynajmującemu kaucję w wysokości 2 500,00 zł w dniu podpisania umowy.",
        RETURN: "2. Po zakończeniu najmu Wynajmujący zwróci kaucję przelewem na konto Najemcy.",
    })),
    "zwykly-wypowiedzenie-bez-powodu": ("UMOWA NAJMU LOKALU MIESZKALNEGO", variant({
        BUSINESS: None,
        "Zmiany umowy": "1. Zmiany umowy wymagają formy pisemnej pod rygorem nieważności. "
                        "2. Każda ze stron może wypowiedzieć umowę z zachowaniem miesięcznego okresu wypowiedzenia. "
                        "3. Wynajmujący może rozwiązać umowę ze skutkiem natychmiastowym, jeżeli Najemca zalega z czynszem "
                        "za jeden pełny okres płatności.",
    })),
    "zwykly-podwyzka-po-miesiacu": ("UMOWA NAJMU LOKALU MIESZKALNEGO", variant({
        BUSINESS: None,
        "2. Niezależnie od czynszu": "2. Niezależnie od czynszu Najemca pokrywa opłaty za energię elektryczną, gaz i "
                                     "wodę według wskazań liczników. 3. Wynajmujący może podwyższyć czynsz z "
                                     "zachowaniem miesięcznego okresu wypowiedzenia.",
    })),
    "okazjonalny-300-procent-czynszu": (TITLE, variant({
        "Zmiany umowy": "1. Zmiany umowy wymagają formy pisemnej pod rygorem nieważności. "
                        "2. Za każdy miesiąc zajmowania lokalu bez tytułu prawnego Najemca zapłaci Wynajmującemu "
                        "odszkodowanie w wysokości 300% miesięcznego czynszu.",
    })),
}


def main() -> None:
    pdfmetrics.registerFont(TTFont("Contract", FONT))
    body = ParagraphStyle("body", fontName="Contract", fontSize=10.5, leading=15, spaceAfter=6)
    title = ParagraphStyle("title", parent=body, fontSize=13, alignment=TA_CENTER, spaceAfter=12)
    for name, (heading, paragraphs) in CONTRACTS.items():
        path = OUT / f"{name}.pdf"
        doc = SimpleDocTemplate(str(path), pagesize=A4, title="Synthetic lease", author="rental-checker",
                                invariant=1)
        doc.build([Paragraph(heading, title), Spacer(1, 6), *(Paragraph(p, body) for p in paragraphs)])
        print(f"wrote {path}")


if __name__ == "__main__":
    main()
