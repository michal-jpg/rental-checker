"""The pages: upload -> check the masked text -> result. Contracts are kept in memory only."""

import os
import re
from pathlib import Path

from fastapi import FastAPI, Form, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from starlette.formparsers import MultiPartParser

from .errors import UserError
from .extractor import ClaudeExtractor, DemoExtractor, Extractor
from .local_model import LocalExtractor
from .masking import mask
from .model import Landlord, Lease
from .pdf_text import MAX_BYTES, MAX_CHARS, extract_text
from .rules import check_all
from .verify import verify

HERE = Path(__file__).parent
# By default uploads over 1 MB go to a temporary file on disk. Keep them in memory instead.
MultiPartParser.spool_max_size = MAX_BYTES + 1024 * 1024

LEASES = {
    Lease.STANDARD: ("Najem zwykły", "Najczęstszy, bez oświadczenia u notariusza."),
    Lease.OKAZJONALNY: ("Najem okazjonalny", "Wynajmujący nie prowadzi działalności w zakresie najmu. Potrzebne oświadczenie u notariusza."),
    Lease.INSTYTUCJONALNY: ("Najem instytucjonalny", "Wynajmujący prowadzi działalność w zakresie najmu. Potrzebne oświadczenie u notariusza."),
    Lease.UNSURE: ("Nie wiem", "Sprawdzimy umowę ostrożniej."),
}
LANDLORDS = {
    Landlord.NOT_BUSINESS: ("Nie prowadzi działalności w zakresie najmu", "Zwykle osoba prywatna."),
    Landlord.BUSINESS: ("Prowadzi działalność w zakresie najmu", "Firma albo osoba prywatna, która robi to zawodowo."),
    Landlord.UNSURE: ("Nie wiem", ""),
}


def keep_amounts_together(text: str) -> str:
    """Non-breaking spaces inside "20 000,00 zł", so a line never ends in the middle of an amount."""
    return re.sub(r"(?<=\d) (?=\d{3}(?!\d)|zł)", "\u00a0", text)


def _choices(lease: str, landlord: str) -> tuple[Lease, Landlord]:
    try:
        return Lease(lease), Landlord(landlord)
    except ValueError:
        raise UserError("Wybierz rodzaj najmu i wynajmującego.") from None


def create_app(extractor: Extractor) -> FastAPI:
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/static", StaticFiles(directory=HERE / "static"))
    templates = Jinja2Templates(HERE / "templates")
    templates.env.filters["amounts"] = keep_amounts_together

    def page(request: Request, name: str, status_code: int = 200, **values):
        shared = {"ai": extractor, "leases": LEASES, "landlords": LANDLORDS}
        return templates.TemplateResponse(request, name, shared | values, status_code=status_code)

    @app.middleware("http")
    async def private_headers(request: Request, call_next):
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Content-Security-Policy"] = "default-src 'self'; img-src 'self' data:; frame-ancestors 'none'; form-action 'self'"
        return response

    @app.exception_handler(UserError)
    async def user_error(request: Request, error: UserError):
        return page(request, "start.html", 400, error=str(error))

    @app.exception_handler(RequestValidationError)  # the default reply would echo the submitted text
    async def bad_form(request: Request, _):
        return page(request, "start.html", 400, error="Wybierz plik, rodzaj najmu i wynajmującego.")

    @app.get("/")
    def start(request: Request):
        return page(request, "start.html")

    @app.post("/podglad")
    def preview(request: Request, contract: UploadFile, lease: str = Form(), landlord: str = Form()):
        chosen = _choices(lease, landlord)
        masked = mask(extract_text(contract.file.read(MAX_BYTES + 1)))
        return page(request, "preview.html", masked=masked, lease=chosen[0], landlord=chosen[1])

    @app.post("/wynik")
    def result(request: Request, text: str = Form(), lease: str = Form(), landlord: str = Form()):
        chosen = _choices(lease, landlord)
        if len(text) > MAX_CHARS:
            raise UserError("Umowa jest za długa.")
        text = mask(text).text  # again, in case something was typed back in
        facts = verify(extractor.extract(text), text)
        return page(request, "result.html", findings=check_all(facts, text, *chosen),
                    lease=chosen[0], landlord=chosen[1])

    return app


EXTRACTORS = {"claude": ClaudeExtractor, "local": LocalExtractor, "demo": DemoExtractor}


def extractor_from_environment() -> Extractor:
    choice = os.environ.get("RENTAL_CHECKER_AI", "claude")
    if choice not in EXTRACTORS:  # never guess: the choice decides where contracts are sent
        raise ValueError(f"RENTAL_CHECKER_AI must be one of {', '.join(EXTRACTORS)}, not {choice!r}")
    return EXTRACTORS[choice]()


def from_environment() -> FastAPI:
    return create_app(extractor_from_environment())
