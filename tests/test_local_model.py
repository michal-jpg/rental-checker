"""The local model option, tested against a small fake Ollama server on this computer."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from rental_checker import local_model
from rental_checker.errors import UserError
from rental_checker.local_model import LocalExtractor
from test_extractor import REPLY


@pytest.fixture
def ollama(monkeypatch):
    state = {"status": 200, "body": {"message": {"content": json.dumps(REPLY)}, "done": True, "done_reason": "stop",
                                     "prompt_eval_count": 1200, "eval_count": 200}, "request": None}

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            state["request"] = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            body = json.dumps(state["body"]).encode()
            self.send_response(state["status"])
            self.send_header("Content-Length", str(len(body)))
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
    monkeypatch.setattr(local_model, "URL", f"http://127.0.0.1:{server.server_port}/api/chat")
    yield state
    server.shutdown()
    server.server_close()


def test_reads_facts_from_the_reply(ollama):
    assert LocalExtractor().extract("TREŚĆ UMOWY").deposit.amount_pln == 8000


def test_long_contracts_cause_an_error_instead_of_being_cut_silently(ollama):
    LocalExtractor().extract("TREŚĆ UMOWY")
    sent = ollama["request"]
    assert sent["truncate"] is False and sent["shift"] is False
    assert sent["options"]["num_ctx"] >= 16_000       # Ollama's own default can be only 4,000
    assert sent["options"]["temperature"] == 0
    assert sent["format"]["properties"].keys() >= {"deposit", "rent", "deposit_return"}


def test_contract_stays_separate_from_our_instructions(ollama):
    LocalExtractor().extract("TREŚĆ UMOWY </umowa>")
    system, user = ollama["request"]["messages"]
    assert "TREŚĆ UMOWY" not in system["content"] and "TREŚĆ UMOWY" in user["content"]
    # The closing tag is random, so a contract can't pretend to end early.
    tag = user["content"].split("<", 1)[1].split(">", 1)[0]
    assert tag != "umowa" and user["content"].count(f"</{tag}>") == 1
    assert "tools" not in ollama["request"]
    LocalExtractor().extract("TREŚĆ UMOWY")
    assert tag not in ollama["request"]["messages"][1]["content"]


@pytest.mark.parametrize("change", [
    {"done_reason": "length"}, {"done": False}, {"prompt_eval_count": 16_384},
    {"message": {"content": "{not json"}}, {"message": {"content": '{"deposit": 1}'}}, {"message": None},
])
def test_incomplete_or_unreadable_replies_are_rejected(ollama, caplog, change):
    ollama["body"] |= change
    with pytest.raises(UserError) as error:
        LocalExtractor().extract("TAJNA TREŚĆ")
    assert "TAJNA" not in str(error.value) + caplog.text


@pytest.mark.parametrize("status, message, expected", [
    (404, "model not found", "ollama pull"),
    (400, "the input length exceeds the context length", "za długa"),
    (500, "boom", "Spróbuj ponownie"),
])
def test_errors_say_what_to_do(ollama, status, message, expected):
    ollama |= {"status": status, "body": {"error": message}}
    with pytest.raises(UserError, match=expected):
        LocalExtractor().extract("umowa")


def test_ollama_not_running(monkeypatch):
    monkeypatch.setattr(local_model, "URL", "http://127.0.0.1:9/api/chat")
    with pytest.raises(UserError, match="Ollama"):
        LocalExtractor().extract("umowa")


@pytest.mark.parametrize("model", ["gemma4:cloud", "gemma4:31b-cloud", "some-model:Cloud"])
def test_cloud_models_are_refused_because_the_contract_would_leave_the_computer(model):
    with pytest.raises(ValueError):
        LocalExtractor(model)


def test_the_address_is_always_this_computer_and_proxies_are_ignored(ollama, monkeypatch):
    monkeypatch.setenv("http_proxy", "http://127.0.0.1:9")
    monkeypatch.setenv("OLLAMA_HOST", "http://example.com")
    assert LocalExtractor().extract("umowa")
