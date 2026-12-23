import io

import pytest
from pypdf import PdfWriter

from rental_checker.errors import UserError
from rental_checker.pdf_text import extract_text, tidy


def test_reads_polish_letters(sample_pdf, expected):
    text = " ".join(extract_text(sample_pdf).split())
    assert expected["facts"]["deposit_quote"] in text
    assert expected["facts"]["rent_quote"] in text


def test_joins_words_split_at_a_line_end():
    assert tidy("wynaj-\nmujący") == "wynajmujący"
    assert tidy("30-\n001") == "30-\n001"                     # numbers are left alone


def pdf(pages=1, password=None) -> bytes:
    w = PdfWriter()
    for _ in range(pages):
        w.add_blank_page(200, 200)
    if password:
        w.encrypt(password)
    out = io.BytesIO()
    w.write(out)
    return out.getvalue()


@pytest.mark.parametrize("data, message", [
    (b"", "nie jest plik PDF"), (b"hello", "nie jest plik PDF"), (b"%PDF-1.7 broken", "odczytać"),
    (pdf(), "skan"), (pdf(password="x"), "hasłem"), (pdf(pages=101), "stron"),
])
def test_unusable_files_give_a_clear_message(data, message):
    with pytest.raises(UserError, match=message):
        extract_text(data)
