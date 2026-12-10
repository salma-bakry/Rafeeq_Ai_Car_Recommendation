"""Creates the FastAPI application.

Run from the ``backend/`` folder::

    python -m uvicorn app.main:app --reload --port 8000

Interactive API docs: http://localhost:8000/docs
"""

import contextlib

import fastapi
from fastapi.middleware import cors

from app import config
from app.api import routes
from app.llm import gemini_client


@contextlib.asynccontextmanager
async def lifespan(_: fastapi.FastAPI):
    """Fails fast, with a clear message, if the Gemini key is missing."""
    gemini_client.get_client()
    yield


app = fastapi.FastAPI(
    title="Car Advisor API",
    description="Backend API for the Car Advisor project",
    version="1.0.0",
    lifespan=lifespan,
)

app.add_middleware(
    cors.CORSMiddleware,
    allow_origins=config.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(routes.router)
