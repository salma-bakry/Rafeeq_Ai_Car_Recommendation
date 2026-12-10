"""A safe wrapper around ``gemini_client.call_llm``.

``call_llm`` only retries on a rate-limit error (HTTP 429). A dropped
connection or a Google server error (503) would crash the caller. This
wrapper retries those too, and returns None when the API cannot be reached,
so the chatbot can answer politely instead of crashing.

It also keeps the chatbot under the free tier's 15 requests per minute:
before every API attempt the rate limiter waits if 12 calls were already
made during the last 60 seconds.
"""

import collections
import time
from typing import Callable, Optional

from app.llm import gemini_client


class RateLimiter:
    """Allows ``max_calls`` per ``window`` seconds.

    ``wait`` sleeps just long enough when the limit is reached. The clock
    and the sleep function can be replaced, which is how the tests run
    without really waiting.
    """

    def __init__(
        self,
        max_calls: int = 12,
        window: float = 60.0,
        clock: Callable[[], float] = time.monotonic,
        sleep: Callable[[float], None] = time.sleep,
    ):
        """Initializes the limiter.

        Args:
            max_calls: Calls allowed inside one window.
            window: Length of the window, in seconds.
            clock: Function that returns the current time in seconds.
            sleep: Function that pauses for a number of seconds.
        """
        self._max_calls = max_calls
        self._window = window
        self._clock = clock
        self._sleep = sleep
        self._calls = collections.deque()

    def _forget_old_calls(self, now: float) -> None:
        """Drops the calls that are older than the window."""
        while self._calls and now - self._calls[0] >= self._window:
            self._calls.popleft()

    def wait(self) -> None:
        """Blocks until one more call is allowed, then records it."""
        now = self._clock()
        self._forget_old_calls(now)
        if len(self._calls) >= self._max_calls:
            pause = self._window - (now - self._calls[0]) + 0.1
            self._sleep(pause)
            now = self._clock()
            self._forget_old_calls(now)
        self._calls.append(now)


LIMITER = RateLimiter()


def safe_call_llm(
    prompt: str, tries: int = 3, wait_seconds: float = 3
) -> Optional[str]:
    """Calls Gemini with retries and rate limiting.

    Args:
        prompt: The full prompt text.
        tries: Maximum number of attempts.
        wait_seconds: Pause between two failed attempts.

    Returns:
        The model's text, or None if every attempt failed.
    """
    for attempt in range(1, tries + 1):
        LIMITER.wait()
        try:
            return gemini_client.call_llm(prompt).text
        except Exception:  # pylint: disable=broad-except
            if attempt < tries:
                time.sleep(wait_seconds)
    return None
