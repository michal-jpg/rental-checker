"""PDF bytes in, plain text out. Nothing is written to disk."""

import io
import re

from pypdf import PdfReader

from .errors import UserError

MAX_BYTES = 10 * 1024 * 1024
MAX_PAGES = 100
MAX_CHARS = 300_000


def tidy(text: str) -> str:
    """Join words split at a line end ("wynaj-\\nmujący"). Numbers are left alone."""
    text = text.replace("\x00", "").replace("\u00ad", "")
    return re.sub(r"(?<=[a-ząćęłńóśźż])-\s*\n\s*(?=[a-ząćęłńóśźż])", "", text)


def extract_text(data: bytes) -> str:
    if len(data) > MAX_BYTES:
        raise UserError("Plik jest za duży. Limit to 10 MB.")
    if not data.startswith(b"%PDF-"):
        raise UserError("To nie jest plik PDF.")
    try:
        reader = PdfReader(io.BytesIO(data))
        if reader.is_encrypted:
            raise UserError("Plik jest zabezpieczony hasłem. Zapisz kopię bez hasła i spróbuj ponownie.")
        if len(reader.pages) > MAX_PAGES:
            raise UserError(f"Plik ma za dużo stron. Limit to {MAX_PAGES}.")
        text = tidy("\n".join(page.extract_text() or "" for page in reader.pages)).strip()
        has_pages = len(reader.pages) > 0
    except UserError:
        raise
    except Exception:  # pypdf raises many types on damaged files; none may leak contract text
        raise UserError("Nie udało się odczytać tego pliku PDF.") from None
    if not has_pages:
        raise UserError("Nie udało się odczytać tego pliku PDF.")
    if not text:
        raise UserError("W pliku nie ma tekstu. To pewnie skan lub zdjęcie, a tych jeszcze nie obsługujemy.")
    if len(text) > MAX_CHARS:
        raise UserError("Umowa jest za długa.")
    return text
