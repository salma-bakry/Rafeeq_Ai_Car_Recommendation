"""Checks that the Gemini API key in backend/.env works.

Run from the ``backend/`` folder::

    python -m scripts.check_gemini
"""

from app import config
from app.llm import gemini_client


def main() -> None:
    """Asks Gemini to say hello in Arabic and prints the answer."""
    try:
        client = gemini_client.get_client()
    except ValueError as error:
        print(f"API key not found! Check backend/.env. ({error})")
        return

    response = client.models.generate_content(
        model=config.GEMINI_MODEL, contents="Say hello in Arabic."
    )
    print("Gemini response:")
    print(response.text)


if __name__ == "__main__":
    main()
