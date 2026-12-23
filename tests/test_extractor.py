"""How we call Claude and handle bad replies. No network: the HTTP layer is replaced."""

import json

import anthropic
import httpx2
import pytest

from rental_checker import extractor
from rental_checker.errors import UserError
from rental_checker.extractor import ClaudeExtractor

REPLY = {"deposit": {"status": "stated", "amount_pln": 8000, "months_of_rent": None, "quote": "kaucja 8 000 zł"},
         "rent": {"status": "not_found", "amount_pln": None, "includes_other_charges": "unclear", "quote": None},
         "deposit_return": {"status": "not_found", "refund": "unclear", "deadline_number": None, "deadline_unit": None,
                            "starts_from": "not_stated", "quote": None},
         "deductions": {"status": "not_found", "scope": None, "quote": None},
         "indexation": {"status": "not_found", "excluded": None, "quote": None}}


@pytest.fixture
def api(monkeypatch):
    """Returns the captured request and lets a test choose the reply."""
    state = {"status": 200, "stop_reason": "end_turn", "text": json.dumps(REPLY), "request": None, "message": "x"}

    def handle(request):
        state["request"] = json.loads(request.content)
        body = {"id": "msg_1", "type": "message", "role": "assistant", "model": "m", "stop_reason": state["stop_reason"],
                "stop_sequence": None, "content": [{"type": "text", "text": state["text"]}],
                "usage": {"input_tokens": 1, "output_tokens": 1}}
        if state["status"] != 200:
            body = {"type": "error", "error": {"type": "x", "message": state["message"]}}
        return httpx2.Response(state["status"], json=body)

    real = anthropic.Anthropic
    monkeypatch.setattr(extractor.anthropic, "Anthropic", lambda **kw: real(
        api_key="test", max_retries=0, http_client=anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(handle)), **kw))
    return state


def test_contract_is_sent_as_a_document_and_no_tools_are_offered(api):
    facts = ClaudeExtractor().extract("TREŚĆ UMOWY")
    assert facts.deposit.amount_pln == 8000
    sent = api["request"]
    assert sent["messages"][0]["content"][0]["source"]["data"] == "TREŚĆ UMOWY"
    assert "TREŚĆ UMOWY" not in sent["system"]
    assert "tools" not in sent
    assert sent["output_config"]["format"]["type"] == "json_schema"
    assert sent["output_config"]["effort"] == "medium"


@pytest.mark.parametrize("change", [
    {"status": 401}, {"status": 429}, {"status": 500}, {"status": 400},
    {"stop_reason": "refusal"}, {"stop_reason": "max_tokens"}, {"stop_reason": "schema_enforcement_failed"},
    {"text": "{not json"}, {"text": '{"deposit": 1}'},
])
def test_every_failure_becomes_a_message_without_contract_text(api, caplog, change):
    api.update(change)
    with pytest.raises(UserError) as error:
        ClaudeExtractor().extract("TAJNA TREŚĆ")
    assert "TAJNA" not in str(error.value) + caplog.text and error.value.__cause__ is None


def test_no_credits_says_so_instead_of_try_again(api):
    api.update(status=400, message="Your credit balance is too low to access the Anthropic API.")
    with pytest.raises(UserError, match="środki"):
        ClaudeExtractor().extract("umowa")


def test_missing_credentials_give_a_message(monkeypatch, tmp_path):
    for name in ("ANTHROPIC_API_KEY", "ANTHROPIC_AUTH_TOKEN", "ANTHROPIC_PROFILE"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.setenv("HOME", str(tmp_path))
    with pytest.raises(UserError):
        ClaudeExtractor().extract("umowa")
