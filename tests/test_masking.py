import pytest

from rental_checker.masking import mask
from rental_checker.pdf_text import extract_text


@pytest.mark.parametrize("secret, text", [
    ("44051401359", "PESEL 44051401359,"),
    ("ABC 123456", "dowodem osobistym ABC 123456"),
    ("1090 1014", "rachunek 61 1090 1014 0000 0712 1981 2874."),
    ("1090 1014", "rachunek PL61 1090 1014 0000\n0712 1981 2874."),
    ("61109010140000071219812874", "konto: 61109010140000071219812874"),
    ("600 100 200", "tel. 600 100 200"),
    ("600100200", "tel.: 600100200"),
    ("@example.com", "e-mail anna.testowa@example.com"),
    ("Zmyślonej 12", "przy ul. Zmyślonej 12/3, 30-001 Kraków"),
    ("30-001", "przy ul. Zmyślonej 12/3, 30-001 Kraków"),
    ("Kowalsk", "Panem Janem Kowalskim, zwanym dalej. Podpis: Jan Kowalski"),
    ("Nowak", "a Anną Nowak-Testową, zamieszkałą w Łodzi. Anna Nowak-Testowa"),
    ("KR1P/00012345/6", "księga wieczysta KR1P/00012345/6"),
])
def test_personal_data_is_removed(secret, text):
    assert secret not in mask(text).text


def test_money_dates_and_roles_survive():
    text = ("Czynsz najmu wynosi 2 500,00 zł. Kaucja 20 000,00 zł. Od 1 lutego 2027 r. "
            "Wynajmujący zwróci Najemcy kaucję. Kwota 100 200 300 zł.")
    assert mask(text).text == text


def test_sample_contract_has_no_personal_data_left(sample_pdf):
    masked = mask(extract_text(sample_pdf))
    for secret in ["44051401359", "02070803628", "ABC 123456", "1090 1014", "600 100 200", "example.com",
                   "Przykładow", "Testow", "Zmyślon", "Nieistnie", "Wymyślon", "30-001"]:
        assert secret not in masked.text, secret
    assert "2 500,00 zł" in masked.text and "20 000,00 zł" in masked.text
    assert masked.counts["PESEL"] == 2


def test_known_gap_a_bare_name_is_missed():
    """Documents a limit: this is why the user reviews the text before it is sent."""
    assert "Zenon" in mask("Klucze odbierze Zenon Wzorcowy.").text
