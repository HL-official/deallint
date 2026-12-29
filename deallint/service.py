"""A local web service that checks an agreement for the Word sidebar.

Run it with: python -m deallint.service
"""
import hashlib
import io
from dataclasses import asdict

import uvicorn
from docx import Document
from fastapi import FastAPI, HTTPException, UploadFile
from starlette.middleware.trustedhost import TrustedHostMiddleware

from deallint.checks import check_rules, check_terms
from deallint.extraction import extract_terms
from deallint.model import ModelError, ask_model

HOST = "127.0.0.1"  # only this computer can connect
PORT = 8000

app = FastAPI(title="DealLint")
# Refuse requests addressed to any other name, so a website cannot pose as this service.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

_sheet_terms = {}  # term sheet fingerprint -> its terms, so each one is read by the model once
_answers = {}  # prompt fingerprint -> the model's reply, so a second check rereads only the parts that changed


def ask_once(prompt, schema):
    """Ask the model, or give the same answer as last time for the same text. Kept in memory only."""
    fingerprint = hashlib.sha256(prompt.encode()).hexdigest()
    if fingerprint not in _answers:
        _answers[fingerprint] = ask_model(prompt, schema)
    return _answers[fingerprint]


@app.get("/health")
def health():
    return {"status": "ok"}


# The sidebar calls these two at the same time, so quick issues show while the model still reads.
@app.post("/check/rules")
def rules(agreement: UploadFile):
    """Return the issues that code finds in the agreement alone."""
    return _reply(lambda: {"findings": check_rules(_open(agreement, "agreement"))})


@app.post("/check/terms")
def terms(agreement: UploadFile, term_sheet: UploadFile):
    """Return the places where the agreement differs from the term sheet, and how each term compares."""
    def compare():
        findings, results = check_terms(_open(agreement, "agreement"), _read_sheet(term_sheet), ask_once)
        return {"findings": findings, "terms": results}
    return _reply(compare)


def _reply(check):
    """Run a check and turn its results, or its error, into a reply."""
    try:
        return {name: [asdict(item) for item in items] for name, items in check().items()}
    except ModelError as error:
        raise HTTPException(503, str(error)) from error
    except ValueError as error:  # a check could not run on this document
        raise HTTPException(422, str(error)) from error


def _read_sheet(upload):
    document = _open(upload, "term sheet")
    upload.file.seek(0)
    fingerprint = hashlib.sha256(upload.file.read()).hexdigest()
    if fingerprint not in _sheet_terms:
        _sheet_terms[fingerprint] = extract_terms(document)
    return _sheet_terms[fingerprint]


def _open(upload, name):
    try:
        return Document(io.BytesIO(upload.file.read()))
    except Exception as error:  # python-docx raises many kinds of error for a bad file
        raise HTTPException(400, f"The {name} is not a Word document that can be read.") from error


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT)
