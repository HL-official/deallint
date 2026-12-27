"""Talk to the local model through Ollama. Nothing is sent outside this computer."""
import json

import requests

URL = "http://localhost:11434/api/chat"
MODEL = "qwen3:8b"
CONTEXT = 8192         # the most tokens the model reads and writes in one request
REPLY_TOKENS = 1024    # kept free for the reply
CHARS_PER_TOKEN = 4    # a cautious average for English contracts


class ModelError(Exception):
    """The model could not be reached, or did not give a usable reply."""


def ask_model(prompt, schema):
    """Send a prompt and return the reply as data in the shape of the schema."""
    # Ollama cuts off a prompt that is too long without saying so.
    if len(prompt) / CHARS_PER_TOKEN > CONTEXT - REPLY_TOKENS:
        raise ModelError("The document is too long for the model to read at once.")
    try:
        response = requests.post(URL, timeout=180, json={
            "model": MODEL,
            "messages": [{"role": "user", "content": prompt}],
            "format": schema,
            "think": False,
            "stream": False,
            "options": {"temperature": 0, "num_ctx": CONTEXT, "num_predict": REPLY_TOKENS},
        })
        response.raise_for_status()
        return json.loads(response.json()["message"]["content"])
    except requests.RequestException as error:
        raise ModelError(f"Could not get a reply from Ollama: {error}") from error
    except (KeyError, ValueError) as error:
        raise ModelError("The model's reply was not in the expected format.") from error
