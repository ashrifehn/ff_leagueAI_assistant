"""Runs the real SDK tool loop against scripted replies, so no API call is made."""

import json

import anthropic
import httpx2
import pytest

from askjulio.assistant import ask

pytestmark = pytest.mark.usefixtures("league")


def reply(stop_reason, *content):
    return {
        "id": "msg_test", "type": "message", "role": "assistant", "model": "claude-opus-5-6",
        "content": list(content), "stop_reason": stop_reason, "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }  # fmt: skip


def scripted_client(replies, requests):
    def handle(request):
        requests.append(json.loads(request.content))
        return httpx2.Response(200, json=replies[len(requests) - 1])

    http_client = httpx2.Client(transport=httpx2.MockTransport(handle))
    return anthropic.Anthropic(api_key="test", http_client=http_client)


def test_answers_from_what_the_function_returns():
    call = {
        "type": "tool_use", "id": "toolu_1", "name": "season_standings", "input": {"season": 2024},
    }  # fmt: skip
    text = {"type": "text", "text": "Ana Reyes leads."}
    requests = []
    client = scripted_client([reply("tool_use", call), reply("end_turn", text)], requests)

    answer = ask("Who leads 2024?", client)

    assert answer.text == "Ana Reyes leads."
    assert answer.lookups == ["season_standings(season=2024)"]
    assert "Ana Reyes, Ben Cole, Cy Dunn" in requests[0]["system"]
    assert "140.5" in json.dumps(requests[1]["messages"][-1])


def test_a_declined_question_is_reported():
    answer = ask("?", scripted_client([reply("refusal")], []))
    assert "did not finish" in answer.text
