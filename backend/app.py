import asyncio
import json
import logging
import os
from contextlib import aclosing
from ipaddress import ip_address
from time import perf_counter

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from langchain_core.messages import AIMessageChunk
from pydantic import BaseModel, ConfigDict, Field, field_validator
from slowapi import Limiter
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address
from sse_starlette import EventSourceResponse

from workflow import elapsed, graph, live_enabled, make_run

logger = logging.getLogger(__name__)
app = FastAPI(title="HealthBot Glass-Box API")

# Set only when the platform guarantees these rightmost XFF hops.
forwarded_hops = int(os.getenv("TRUSTED_XFF_HOPS", "0"))
if forwarded_hops < 0:
    raise ValueError("TRUSTED_XFF_HOPS must be nonnegative")


def client_address(request: Request) -> str:
    if forwarded_hops:
        entries = ",".join(request.headers.getlist("x-forwarded-for")).split(",")
        if len(entries) >= forwarded_hops:
            try:
                return str(ip_address(entries[-forwarded_hops].strip()))
            except ValueError:
                pass
    return get_remote_address(request)


limiter = Limiter(key_func=client_address, storage_uri=os.getenv("RATE_LIMIT_STORAGE_URI") or "memory://")
app.state.limiter = limiter
app.add_middleware(
    CORSMiddleware,
    allow_origins=["https://shanu1110.github.io", "http://localhost:3000"],
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)


@app.exception_handler(RateLimitExceeded)
async def rate_limited(_request: Request, _exc: RateLimitExceeded):
    return JSONResponse({"detail": "Rate limit reached. Try again in a minute."}, status_code=429)


class ChatRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str = Field(min_length=1, max_length=500)

    @field_validator("message")
    @classmethod
    def strip_message(cls, message: str) -> str:
        if not message.strip():
            raise ValueError("Enter a question.")
        return message.strip()


@app.get("/health")
async def health():
    return JSONResponse({"status": "ok"}, headers={"Cache-Control": "no-store"})


def sse(data: dict):
    return {"event": data["type"], "data": json.dumps(data, allow_nan=False)}


def estimate_cost(model_name: str, prompt: int, completion: int) -> float | None:
    if model_name == "gpt-4o-mini" or model_name.startswith("gpt-4o-mini-2024-"):
        return round((prompt * 0.15 + completion * 0.60) / 1_000_000, 8)
    return None


async def stream(question: str):
    started = perf_counter()
    run = make_run(question, started)
    first_token = None
    model_name = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    yield sse({
        "type": "run", "mode": "starter_replay" if run.starter else "request",
        "model": model_name if live_enabled() else None,
    })
    try:
        async with asyncio.timeout(55), aclosing(graph.astream(
            {"question": question, "run": run}, stream_mode=["custom", "messages"],
        )) as events:
            async for mode, payload in events:
                if mode == "custom":
                    event = payload
                else:
                    chunk, metadata = payload
                    if metadata.get("langgraph_node") != "response_synthesizer":
                        continue
                    if "nostream" in metadata.get("tags", []) or not isinstance(chunk, AIMessageChunk):
                        continue
                    if not chunk.text:
                        continue
                    event = {"type": "token", "text": chunk.text}
                if event["type"] == "token" and first_token is None:
                    first_token = elapsed(started)
                    yield sse({"type": "metrics", "ttft_ms": first_token})
                yield sse(event)
    except Exception as exc:
        logger.warning("Chat stream ended early (%s)", type(exc).__name__)
        yield sse({"type": "error", "message": "The answer could not finish. Please try again."})
        return

    usage = run.usage
    cost = None
    if usage.complete:
        cost = estimate_cost(model_name, usage.prompt, usage.completion) if usage.calls else 0.0
    yield sse({
        "type": "metrics", "ttft_ms": first_token, "total_latency_ms": elapsed(started),
        "prompt_tokens": usage.prompt if usage.complete else None,
        "completion_tokens": usage.completion if usage.complete else None,
        "estimated_cost_usd": cost, "faithfulness_score": run.faithfulness,
    })
    yield sse({"type": "done"})


@app.post("/api/chat/stream", response_class=EventSourceResponse)
@limiter.limit("10/minute")
async def chat(request: Request, body: ChatRequest):
    return EventSourceResponse(
        stream(body.message), ping=10, send_timeout=15,
        headers={"Cache-Control": "no-cache", "Connection": "keep-alive", "X-Accel-Buffering": "no"},
    )

