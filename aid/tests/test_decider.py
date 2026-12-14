"""Tests of the decider (aid/decider.py). The model is a fake client; no test calls a model."""
import json
import re
from decimal import Decimal

import pytest

from aid.decider import PICTURES_TEXT, PROMPT, Decision, LlmDecider, NoDecider, decision_request
from aid.readers.llm_client import LlmResponse, ReaderError

LINE = {"line_id": "2", "item_code": "KM-0302", "quantity": "4", "unit_price": "22.10", "delivery_date": "2026-11-16"}
DECISION = Decision(kind="version", options=["1", "2"], context={
    "document": {"date": "2026-10-14", "lines": [LINE]},
    "versions": [{"version": 1, "date": "2026-10-12", "lines": [LINE]}, {"version": 2, "date": "2026-10-26", "lines": [LINE | {"quantity": "6"}]}]})
KIND = Decision(kind="document_type", options=["confirmation", "invoice"], context={"first_page": "S03 Orderbevestiging Uw inkooporder 250103"})


USAGE = {"input_tokens": 1200, "output_tokens": 85, "seconds": 2.5, "cost_eur": Decimal("0.0123"), "request_id": "req_fake"}


def response(text: str) -> LlmResponse:
    """The fake model's answer, with the tokens, seconds, cost and request id of the call."""
    return LlmResponse(text=text, model="fake-model", **USAGE)


def usage(result) -> dict:
    return {name: getattr(result, name) for name in USAGE}


class FakeClient:
    """Gives the answers it holds, one per request, and keeps the requests. An exception in place of an answer is raised."""
    name = "fake-client"
    def __init__(self, *answers): self.answers = list(answers); self.requests = []
    def complete(self, req):
        self.requests.append(req)
        answer = self.answers.pop(0)
        if isinstance(answer, Exception):
            raise answer
        return response(answer)


def answer(choice, confidence, rationale='Line 2 confirms "4 st", the quantity of version 1.') -> str:
    return json.dumps({"choice": choice, "confidence": confidence, "rationale": rationale})


def test_no_decider_never_chooses():
    result = NoDecider().decide(DECISION)
    assert (result.choice, result.confidence, result.source) == (None, 0.0, "none") and set(usage(result).values()) == {None}


@pytest.mark.parametrize("decision", [DECISION, KIND], ids=["version", "document_type"])
def test_one_request_holds_the_prompt_the_decision_and_a_strict_schema(decision):
    client = FakeClient(answer(decision.options[0], 0.9))
    LlmDecider(client).decide(decision)
    [request] = client.requests
    marker = PROMPT.read_text(encoding="utf-8").partition("\n")[0]
    assert re.fullmatch(r"<!-- decide v\d+ -->", marker) and request.system.startswith(marker)
    schema = request.schema
    assert schema["properties"]["choice"]["enum"] == [*decision.options, "none"]
    assert (schema["properties"]["confidence"]["type"], schema["properties"]["rationale"]["type"]) == ("number", "string")
    assert schema["additionalProperties"] is False and schema["required"] == ["choice", "confidence", "rationale"]
    assert decision.kind in request.user_text and json.dumps(decision.options) in request.user_text
    assert json.dumps(decision.context, indent=2) in request.user_text and (request.pdf, request.images) == (None, [])


def test_a_usable_answer_is_the_models_choice():
    decider = LlmDecider(FakeClient(answer("1", 0.9)))
    result = decider.decide(DECISION)
    assert (result.choice, result.confidence, result.rationale) == ("1", 0.9, 'Line 2 confirms "4 st", the quantity of version 1.')
    assert (decider.name, result.source) == ("model:fake-client", "model:fake-model")       # the source names the model that answered
    assert usage(result) == USAGE                                                           # what the call took, for the audit record


def test_none_is_no_choice_with_the_models_confidence():
    result = LlmDecider(FakeClient(answer("none", 0.7, "Both versions order 4 of KM-0302."))).decide(DECISION)
    assert (result.choice, result.confidence, result.rationale, result.source) == (None, 0.7, "Both versions order 4 of KM-0302.", "model:fake-model")


@pytest.mark.parametrize("text,problem", [
    ("not json", "JSON"),
    (answer("3", 0.9), "'3'"),                                                     # a choice outside the options
    (answer("1", 1.5), "1.5"),                                                     # a confidence outside 0 to 1
    (answer("1", -0.1), "-0.1"),
    (json.dumps({"choice": "1", "confidence": 0.9}), "rationale"),                 # a field left out
])
def test_an_unusable_answer_is_no_choice_and_is_not_asked_again(text, problem):
    client = FakeClient(text)
    result = LlmDecider(client).decide(DECISION)
    assert (result.choice, result.confidence, result.source) == (None, 0.0, "model:fake-model") and problem in result.rationale
    assert len(client.requests) == 1 and usage(result) == USAGE                             # the call was made and is counted


def test_a_refused_answer_is_no_choice():
    refused = ReaderError("the model refused to answer", response(""), attempts=1)
    result = LlmDecider(FakeClient(refused)).decide(DECISION)
    assert (result.choice, result.confidence, result.source) == (None, 0.0, "model:fake-model") and "refused" in result.rationale
    assert usage(result) == USAGE                                                           # the refused call is counted as well


def test_an_answer_refused_before_any_response_names_the_decider():
    result = LlmDecider(FakeClient(ReaderError("no answer came"))).decide(DECISION)
    assert (result.choice, result.confidence, result.source) == (None, 0.0, "model:fake-client") and "no answer came" in result.rationale
    assert set(usage(result).values()) == {None}


# --- a question that carries a picture (package P31: the intake asks about a scan) ---

PICTURE = b"\x89PNG\r\n\x1a\nmade-up picture"          # stands for a PNG, which no client here reads
# The digests of the requests of DECISION and KIND as they were before a decision could carry a picture.
TODAY = {"version": "4a6aea049fcc7a2d9f9b143b2a0b08a197f07904e97986ad6de841d32bffe8c5",
         "document_type": "75d9274bb6f070919236bfd2cac70b2e05df7f86fa4fefb5c2e3876c5fea217d"}


class TextClient(FakeClient):
    """A client whose route takes text only, as Copilot's does (its client says takes_images = False)."""
    takes_images = False


def test_a_request_without_a_picture_is_byte_for_byte_what_it_was():
    """A decision that carries no picture is put to the model as it always was: the same system prompt, the same user text and the
    same schema, so that the digest of its request, by which a recorded answer is found, is the one it had before decisions could
    carry a picture, also when the route takes pictures and the request is made for them."""
    assert [decision_request(d).digest() for d in (DECISION, KIND)] == [TODAY["version"], TODAY["document_type"]]
    assert [decision_request(d, pictures=True).digest() for d in (DECISION, KIND)] == [TODAY["version"], TODAY["document_type"]]
    assert KIND.images == [] and decision_request(KIND).images == [] and PICTURES_TEXT not in decision_request(KIND).user_text


def test_a_picture_goes_with_the_question_only_over_a_route_that_takes_pictures():
    """The Decision of the intake about a scan carries the picture of its first page (Decision.images). A decider sends it as the
    images of its request (LlmRequest.images, one image block each) over a route that takes pictures, which is any client that does not
    say otherwise, and says in the user text that it is attached. Over a route that takes text only, Copilot's, whose client says
    takes_images = False and refuses a request with an image, the question is the question without the picture, the request it would
    be for a Decision with none."""
    asking = Decision(kind="document_type", options=KIND.options, context=KIND.context, images=[PICTURE])
    sees, blind = FakeClient(answer("confirmation", 0.9)), TextClient(answer("confirmation", 0.9))
    assert LlmDecider(sees).decide(asking).choice == LlmDecider(blind).decide(asking).choice == "confirmation"
    [with_picture], [without_picture] = sees.requests, blind.requests
    plain = decision_request(KIND)
    assert with_picture.images == [PICTURE] and with_picture.pdf is None and with_picture.user_text == plain.user_text + PICTURES_TEXT
    assert (with_picture.system, with_picture.schema) == (plain.system, plain.schema) and with_picture.digest() != plain.digest()
    assert without_picture == plain and without_picture.digest() == TODAY["document_type"] and without_picture.images == []


def test_the_clients_say_whether_their_route_takes_pictures(tmp_path):
    """The Copilot client says that its route takes text only, takes_images = False, since it refuses a request with an image; every
    other client takes pictures unless it says so, the Anthropic client, the Foundry client over it, the Azure OpenAI client, a
    recorded client and a fake; what the client of a decider says is what the decider does."""
    from aid.readers.azure_client import AzureOpenAIClient
    from aid.readers.copilot_client import CopilotClient
    from aid.readers.foundry_client import FoundryClient
    from aid.readers.llm_client import AnthropicClient, RecordedClient, takes_images

    assert CopilotClient.takes_images is False
    assert [takes_images(client) for client in (CopilotClient, AnthropicClient, FoundryClient, AzureOpenAIClient)] == [False, True, True, True]
    assert [takes_images(client) for client in (AnthropicClient("a-model"), RecordedClient(tmp_path), FakeClient(), TextClient(), object())] == [
        True, True, True, False, True]
