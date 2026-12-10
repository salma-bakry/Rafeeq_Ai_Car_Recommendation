"""The single place that talks to the Gemini API."""

import functools
import time

from google import genai
from google.genai import errors

from app import config

RATE_LIMIT_WAIT_SECONDS = 20


@functools.lru_cache(maxsize=1)
def get_client() -> genai.Client:
    """Creates the Gemini client on first use and reuses it afterwards.

    Returns:
        The shared Gemini client.

    Raises:
        ValueError: If GEMINI_API_KEY is not configured.
    """
    return genai.Client(api_key=config.get_gemini_api_key())


def call_llm(prompt: str, tries: int = 4):
    """Calls Gemini and asks for a JSON answer.

    On a rate-limit error (HTTP 429) it waits and tries again. Any other
    error is raised to the caller.

    Args:
        prompt: The full prompt text.
        tries: Maximum number of attempts.

    Returns:
        The Gemini response object. Its ``text`` attribute holds the answer.
    """
    for attempt in range(tries):
        try:
            return get_client().models.generate_content(
                model=config.GEMINI_MODEL,
                contents=prompt,
                config={"response_mime_type": "application/json"},
            )
        except errors.ClientError as error:
            is_rate_limit = getattr(error, "code", None) == 429
            if is_rate_limit and attempt < tries - 1:
                time.sleep(RATE_LIMIT_WAIT_SECONDS)
                continue
            raise
    return None
