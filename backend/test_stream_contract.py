"""Exercise the local stream and validation paths without external calls."""
import asyncio
import json
import pytest
from pydantic import ValidationError
from app import ChatRequest, estimate_cost, stream
from workflow import is_emergency


@pytest.mark.parametrize("question", ["Chest pressure", "I can't breathe", "pain in my chest"])
def test_red_flag_phrases(question):
    assert is_emergency(question)


def test_validation_and_estimation():
    for message in [" ", "x" * 501]:
        with pytest.raises(ValidationError):
            ChatRequest(message=message)
    assert estimate_cost("unknown", 100, 100) is None
    assert estimate_cost("gpt-4o-mini", 1000, 1000) == pytest.approx(0.00075)


def test_offline_stream(monkeypatch):
    for key in ["OPENAI_API_KEY", "TAVILY_API_KEY"]:
        monkeypatch.delenv(key, raising=False)

    async def collect():
        return [json.loads(item["data"]) async for item in stream("I have chest pain")]

    events = asyncio.run(collect())
    assert events[0]["type"] == "run"
    assert events[-1]["type"] == "done"
    assert not any(e["type"] == "error" for e in events)
    assert any(e["type"] == "token" for e in events)
    assert events[-2]["total_latency_ms"] >= 0
