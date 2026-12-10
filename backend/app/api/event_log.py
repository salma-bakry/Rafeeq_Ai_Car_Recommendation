"""Request logging and the usage statistics built from it.

Every request appends one JSON line to ``backend/logs/api_events.jsonl``.
``GET /analytics`` reads that file back and summarizes it.
"""

import collections
import datetime
import json
from typing import Any, Optional

from app import config

LOG_FILE = config.EVENT_LOG_FILE


def log_event(
    endpoint: str,
    response_time_ms: float,
    meta: Optional[dict] = None,
    status: str = "success",
) -> None:
    """Saves information about one API request as one JSON line.

    Args:
        endpoint: The route, for example ``"/chat"``.
        response_time_ms: How long the request took.
        meta: The ``meta`` dict of the answer (action, LLM calls, source and
            error), if any.
        status: ``"success"`` or ``"error"``.
    """
    meta = meta or {}
    event = {
        "timestamp": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "endpoint": endpoint,
        "response_time_ms": round(response_time_ms, 2),
        "status": status,
        "action": meta.get("action"),
        "llm_calls": meta.get("llm_calls"),
        "source": meta.get("source"),
        "error": meta.get("error"),
    }
    LOG_FILE.parent.mkdir(parents=True, exist_ok=True)
    with LOG_FILE.open("a", encoding="utf-8") as file:
        file.write(json.dumps(event, ensure_ascii=False) + "\n")


def read_events() -> list[dict]:
    """Reads every valid event from the log file.

    Returns:
        The events, oldest first. Lines that are not valid JSON are skipped.
    """
    events = []
    if LOG_FILE.exists():
        with LOG_FILE.open("r", encoding="utf-8") as file:
            for line in file:
                if not line.strip():
                    continue
                try:
                    events.append(json.loads(line))
                except json.JSONDecodeError:
                    continue
    return events


def summarize_events(events: list[dict]) -> dict[str, Any]:
    """Computes the usage statistics shown by ``GET /analytics``.

    Args:
        events: Events as returned by ``read_events``.

    Returns:
        A dict with the total, successful and failed requests, the average
        response time, the number of LLM calls, and per-endpoint and
        per-action breakdowns.
    """
    total_requests = len(events)
    if total_requests == 0:
        return {
            "total_requests": 0,
            "successful_requests": 0,
            "failed_requests": 0,
            "average_response_time_ms": 0,
            "total_llm_calls": 0,
            "endpoints": {},
            "actions": {},
        }

    successful = sum(1 for e in events if e.get("status") == "success")
    failed = sum(1 for e in events if e.get("status") == "error")
    total_time = sum(e.get("response_time_ms", 0) for e in events)
    total_llm_calls = sum(e.get("llm_calls") or 0 for e in events)

    times_by_endpoint = collections.defaultdict(list)
    action_counts = collections.Counter()
    for event in events:
        endpoint = event.get("endpoint", "unknown")
        times_by_endpoint[endpoint].append(event.get("response_time_ms", 0))
        if event.get("action"):
            action_counts[event["action"]] += 1

    endpoints = {
        endpoint: {
            "requests": len(times),
            "average_response_time_ms": round(sum(times) / len(times), 2),
        }
        for endpoint, times in times_by_endpoint.items()
    }
    return {
        "total_requests": total_requests,
        "successful_requests": successful,
        "failed_requests": failed,
        "average_response_time_ms": round(total_time / total_requests, 2),
        "total_llm_calls": total_llm_calls,
        "endpoints": endpoints,
        "actions": dict(action_counts),
    }
