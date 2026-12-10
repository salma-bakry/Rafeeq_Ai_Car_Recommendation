"""The API endpoints.

    GET  /           health check
    POST /chat       one chat message in, reply + car cards out
    POST /recommend  structured requirements in, ranked cars out (no LLM)
    POST /compare    2-5 car ids in, comparison facts out (no LLM)
    GET  /analytics  usage statistics from the request log

The routes contain no business logic. They validate the request, call the
right function in ``app.chat`` / ``app.recommendation`` / ``app.catalog``,
attach the photo fields and log the request.
"""

import time

import fastapi
import pandas as pd

from app.answering import facts as facts_lib
from app.api import event_log
from app.api import schemas
from app.catalog import images
from app.catalog import retrieval
from app.chat import respond as chat_respond
from app.nlu import requirements as requirements_lib
from app.recommendation import recommender

router = fastapi.APIRouter()

# Conversation states by session id. They live in this process's memory, so
# run a single Uvicorn worker and expect them to reset on restart.
SESSIONS: dict[str, dict] = {}


def _elapsed_ms(start_time: float) -> float:
    """Returns the milliseconds since ``start_time`` (perf_counter)."""
    return (time.perf_counter() - start_time) * 1000


@router.get("/")
def home() -> dict:
    """Health check."""
    return {"message": "Car Advisor API is running!"}


@router.post("/chat")
def chat(request: schemas.ChatRequest) -> dict:
    """Handles one chat message.

    Args:
        request: The session id and the user's message.

    Returns:
        ``reply`` (text), ``cars`` (rows with photo fields), ``requirements``
        and ``meta``.
    """
    start_time = time.perf_counter()
    meta = {}
    try:
        state = SESSIONS.get(request.session_id)
        result = chat_respond.respond(state, request.message)
        SESSIONS[request.session_id] = result["state"]
        meta = result.get("meta", {})
        return {
            "reply": result["reply"],
            "cars": [images.attach_images(car) for car in result["cars"]],
            "requirements": result["requirements"],
            "meta": meta,
        }
    except Exception as error:
        meta = {"error": type(error).__name__}
        raise
    finally:
        event_log.log_event(
            endpoint="/chat",
            response_time_ms=_elapsed_ms(start_time),
            meta=meta,
            status="error" if meta.get("error") else "success",
        )


@router.post("/recommend")
def get_recommendations(request: schemas.RecommendRequest) -> dict:
    """Ranks cars for structured requirements, without any LLM call.

    Args:
        request: The requirements and how many cars to return.

    Returns:
        ``cars`` (full rows with score and photo fields), the normalized
        ``requirements`` and ``count``.

    Raises:
        HTTPException: With status 500 if the ranking fails.
    """
    start_time = time.perf_counter()
    meta = {
        "action": "recommend",
        "llm_calls": 0,
        "source": "recommender",
        "error": None,
    }
    try:
        requirements = requirements_lib.normalize_requirements(
            request.requirements
        )
        ranked = recommender.recommend(requirements, top_n=request.top_n)
        ranked_records = ranked.to_dict(orient="records")

        full_rows = retrieval.get_rows(
            [car["car_id"] for car in ranked_records]
        )
        full_rows_by_id = {car["car_id"]: car for car in full_rows}

        cars = []
        for recommendation in ranked_records:
            car = full_rows_by_id.get(recommendation["car_id"])
            if car:
                car.update(
                    {
                        "score": float(recommendation["score"]),
                        "over_budget_pct": float(
                            recommendation["over_budget_pct"]
                        ),
                    }
                )
                cars.append(images.attach_images(car))

        return {"cars": cars, "requirements": requirements, "count": len(cars)}
    except Exception as error:
        meta["error"] = type(error).__name__
        raise fastapi.HTTPException(
            status_code=500, detail="Recommendation failed"
        ) from error
    finally:
        event_log.log_event(
            endpoint="/recommend",
            response_time_ms=_elapsed_ms(start_time),
            meta=meta,
            status="error" if meta["error"] else "success",
        )


@router.post("/compare")
def compare_cars(request: schemas.CompareRequest) -> dict:
    """Compares 2 to 5 cars by their dataset ids, without any LLM call.

    Args:
        request: The car ids to compare.

    Returns:
        The facts dictionary of ``facts.build_facts``, including highlights.

    Raises:
        HTTPException: 400 for duplicate ids, 404 for unknown ids, 500 for
            any other failure.
    """
    start_time = time.perf_counter()
    meta = {
        "action": "compare",
        "llm_calls": 0,
        "source": "facts",
        "error": None,
    }
    try:
        if len(set(request.car_ids)) != len(request.car_ids):
            raise fastapi.HTTPException(
                status_code=400, detail="Duplicate car IDs are not allowed"
            )

        existing_ids = {
            car["car_id"] for car in retrieval.get_rows(request.car_ids)
        }
        missing_ids = [
            car_id for car_id in request.car_ids if car_id not in existing_ids
        ]
        if missing_ids:
            raise fastapi.HTTPException(
                status_code=404,
                detail={
                    "message": "Some cars were not found",
                    "missing_car_ids": missing_ids,
                },
            )

        # build_facts expects the DataFrame that recommend() returns.
        results = pd.DataFrame(
            {
                "car_id": request.car_ids,
                "over_budget_pct": [0] * len(request.car_ids),
            }
        )
        return facts_lib.build_facts(requirements={}, results=results)
    except fastapi.HTTPException as error:
        meta["error"] = f"HTTP_{error.status_code}"
        raise
    except Exception as error:
        meta["error"] = type(error).__name__
        raise fastapi.HTTPException(
            status_code=500, detail="Comparison failed"
        ) from error
    finally:
        event_log.log_event(
            endpoint="/compare",
            response_time_ms=_elapsed_ms(start_time),
            meta=meta,
            status="error" if meta["error"] else "success",
        )


@router.get("/analytics")
def get_analytics() -> dict:
    """Returns usage statistics calculated from the request log.

    Raises:
        HTTPException: With status 500 if the statistics cannot be computed.
    """
    try:
        return event_log.summarize_events(event_log.read_events())
    except Exception as error:
        raise fastapi.HTTPException(
            status_code=500, detail="Analytics calculation failed"
        ) from error
