"""Check that the local Ollama model answers a short prompt."""
import sys
import time

import requests

URL = "http://localhost:11434/api/chat"
MODEL = "qwen3:8b"


def main() -> int:
    start = time.time()
    try:
        response = requests.post(
            URL,
            json={
                "model": MODEL,
                "messages": [{"role": "user", "content": "Reply with exactly one word: ready"}],
                "think": False,
                "stream": False,
                "options": {"temperature": 0},
            },
            timeout=180,
        )
        response.raise_for_status()
    except requests.RequestException as error:
        print(f"Ollama check failed: {error}", file=sys.stderr)
        return 1
    answer = response.json()["message"]["content"].strip()
    print(f"{MODEL} answered {answer!r} in {time.time() - start:.1f}s")
    return 0 if answer else 1


if __name__ == "__main__":
    sys.exit(main())
