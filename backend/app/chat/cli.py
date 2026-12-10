"""Try the chatbot by hand in the terminal.

Run from the ``backend/`` folder::

    python -m app.chat.cli            # normal chat
    python -m app.chat.cli --debug    # also shows action, LLM calls, errors

Type "exit" to stop. Each message uses the real Gemini API (free tier: 15
requests per minute).
"""

import sys

from app.chat import respond


def main() -> None:
    """Runs the interactive chat loop."""
    debug = "--debug" in sys.argv
    state = {}
    print(
        "Car advisor chat. Type your message in English or Arabic "
        "(exit to stop).\n"
    )
    while True:
        try:
            message = input("You: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if message.lower() in {"exit", "quit", "q"}:
            break
        out = respond.respond(state, message)
        state = out["state"]
        print(f"\nBot: {out['reply']}\n")
        if debug:
            print(f"[debug] {out['meta']} | cars shown: {len(out['cars'])}\n")


if __name__ == "__main__":
    main()
