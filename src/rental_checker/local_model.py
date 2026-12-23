"""Reads contracts with a model that runs on this computer, through Ollama (https://ollama.com).

Free, and the contract never leaves the computer. The rest of the app checks its answers exactly
like Claude's.
"""

import json
import logging
import os
import secrets
import urllib.error
import urllib.request

from .errors import UserError
from .extractor import SYSTEM
from .facts import ContractFacts

log = logging.getLogger("rental_checker")

DEFAULT_MODEL = "SpeakLeash/bielik-11b-v3.2-instruct"  # a Polish model, Apache 2.0, 6.7 GB
URL = "http://127.0.0.1:11434/api/chat"  # fixed on purpose: "local" must always mean this computer
CONTEXT = 16_384  # tokens for the contract and the answer together


def build_messages(text: str) -> list[dict]:
    """What the model is shown. Training data uses this too, so practice looks exactly like real use."""
    tag = f"umowa-{secrets.token_hex(4)}"
    schema = json.dumps(ContractFacts.model_json_schema())
    return [
        {"role": "system", "content": f"{SYSTEM}\n\nAnswer with JSON that follows this schema:\n{schema}"},
        {"role": "user", "content": f"<{tag}>\n{text}\n</{tag}>\n\nCopy out the monthly rent and everything "
                                    "about the deposit from this lease."},
    ]


class LocalExtractor:
    kind = "local"

    def __init__(self, model: str | None = None):
        self.model = model or os.environ.get("RENTAL_CHECKER_MODEL") or DEFAULT_MODEL
        if "cloud" in self.model.rpartition(":")[2].lower():
            raise ValueError(f"{self.model} runs in Ollama's cloud, not on this computer")

    def extract(self, text: str) -> ContractFacts:
        reply = self._ask({
            "model": self.model,
            "stream": False,
            "think": False,
            "format": ContractFacts.model_json_schema(),
            "truncate": False, "shift": False,  # fail if the contract is too long, never cut it silently
            "options": {"num_ctx": CONTEXT, "num_predict": 2_000, "temperature": 0, "seed": 1},
            "messages": build_messages(text),
        })
        if not reply.get("done") or reply.get("done_reason") != "stop" or reply.get("prompt_eval_count", 0) >= CONTEXT:
            log.warning("Local model stopped with %s", reply.get("done_reason"))
            raise UserError("Lokalny model nie dokończył analizy. Umowa może być dla niego za długa.")
        try:
            return ContractFacts.model_validate_json(reply["message"]["content"])
        except (ValueError, KeyError, TypeError):  # the reply may quote the contract, so don't log it
            log.warning("Local model reply did not match the schema")
            raise UserError("Lokalny model zwrócił nieczytelną odpowiedź. Spróbuj ponownie.") from None

    def _ask(self, body: dict) -> dict:
        request = urllib.request.Request(URL, json.dumps(body).encode(), {"Content-Type": "application/json"})
        # An empty ProxyHandler, because a proxy set on the computer would see the contract.
        opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        try:
            with opener.open(request, timeout=600) as response:
                return json.load(response)
        except urllib.error.HTTPError as error:
            log.warning("Ollama error, status %s", error.code)
            if error.code == 404:
                raise UserError(f"Brak modelu na tym komputerze. Pobierz go poleceniem: ollama pull {self.model}") from None
            if b"context length" in error.read():
                raise UserError("Umowa jest za długa dla lokalnego modelu.") from None
            raise UserError("Lokalny model zwrócił błąd. Spróbuj ponownie.") from None
        except (OSError, ValueError):
            raise UserError("Nie udało się połączyć z programem Ollama. Sprawdź, czy jest uruchomiony.") from None
