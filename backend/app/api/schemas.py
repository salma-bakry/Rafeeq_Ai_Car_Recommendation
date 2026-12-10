"""Request bodies accepted by the API (validated by Pydantic)."""

import pydantic


class ChatRequest(pydantic.BaseModel):
    """Body of ``POST /chat``."""

    session_id: str
    message: str


class RecommendRequest(pydantic.BaseModel):
    """Body of ``POST /recommend``."""

    requirements: dict = pydantic.Field(default_factory=dict)
    top_n: int = pydantic.Field(default=5, ge=1, le=50)


class CompareRequest(pydantic.BaseModel):
    """Body of ``POST /compare``: between 2 and 5 dataset car ids."""

    car_ids: list[int] = pydantic.Field(min_length=2, max_length=5)
