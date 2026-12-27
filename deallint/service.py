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

from deallint.checks import check_agreement
from deallint.extraction import extract_terms
from deallint.model import ModelError

HOST = "127.0.0.1"  # only this computer can connect
PORT = 8000

app = FastAPI(title="DealLint")
# Refuse requests addressed to any other name, so a website cannot pose as this service.
app.add_middleware(TrustedHostMiddleware, allowed_hosts=["127.0.0.1", "localhost"])

_sheet_terms = {}  # term sheet fingerprint -> its terms, so each one is read by the model once


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/check")
def check(agreement: UploadFile, term_sheet: UploadFile):
    """Check an agreement against a term sheet and return the findings."""
    agreement_document = _open(agreement.file.read(), "agreement")
    sheet_bytes = term_sheet.file.read()
    sheet_document = _open(sheet_bytes, "term sheet")
    try:
        fingerprint = hashlib.sha256(sheet_bytes).hexdigest()
        if fingerprint not in _sheet_terms:
            _sheet_terms[fingerprint] = extract_terms(sheet_document)
        findings = check_agreement(agreement_document, _sheet_terms[fingerprint])
    except ModelError as error:
        raise HTTPException(503, str(error)) from error
    except ValueError as error:  # a check could not run on this document
        raise HTTPException(422, str(error)) from error
    return {"findings": [asdict(finding) for finding in findings]}


def _open(content, name):
    try:
        return Document(io.BytesIO(content))
    except Exception as error:  # python-docx raises many kinds of error for a bad file
        raise HTTPException(400, f"The {name} is not a Word document that can be read.") from error


if __name__ == "__main__":
    uvicorn.run(app, host=HOST, port=PORT)
