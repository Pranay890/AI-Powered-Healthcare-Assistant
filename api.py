"""Local clinic API and production Next.js export, served on the same origin."""

import os
from dataclasses import asdict
from datetime import date
from functools import lru_cache
from threading import RLock
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pypdf.errors import PyPdfError
from starlette.middleware.cors import CORSMiddleware
from starlette.middleware.trustedhost import TrustedHostMiddleware

import backend
import clinic
import labs
from rag.indexer import ROOT, fingerprint, load_store
from utils.pdf_utils import extract_text_from_pdf

app = FastAPI(title="DiagnoSense", version="3.0")
app.include_router(clinic.router)
app.add_middleware(
    TrustedHostMiddleware, allowed_hosts=["localhost", "127.0.0.1", "testserver"]
)
DEV = ["http://localhost:3000", "http://127.0.0.1:3000"]
app.add_middleware(
    CORSMiddleware,
    allow_origins=DEV,
    allow_methods=["GET", "POST"],
    allow_credentials=True,
    allow_headers=["X-Workspace"],
)
LIMIT = 5 * 1024 * 1024
lock = RLock()


@app.middleware("http")
async def local_only(request: Request, call_next):
    expected = request.headers.get("X-Workspace")
    public = {"/api/library", "/api/examples", "/api/me"}
    if (
        expected
        and request.url.path.startswith("/api/")
        and request.url.path not in public
    ):
        actual = clinic.current(request)
        if expected != (str(actual["id"]) if actual else "guest"):
            return JSONResponse(
                {"detail": "Account changed. Refresh the workspace."}, 409
            )
    if request.method == "POST":
        origin = request.headers.get("origin")
        if origin and origin not in [*DEV, str(request.base_url).rstrip("/")]:
            return JSONResponse({"detail": "Unrecognized origin"}, 403)
        length = request.headers.get("content-length", "")
        if not length.isdecimal() or int(length) > LIMIT + 131072:
            return JSONResponse({"detail": "Request exceeds the upload limit."}, 413)
    response = await call_next(request)
    if request.url.path.startswith("/api"):
        response.headers["Cache-Control"] = "no-store"
    return response


@app.exception_handler(RequestValidationError)
async def invalid_request(request, exc):
    return JSONResponse({"detail": "Check the input type and required fields."}, 422)


@lru_cache(maxsize=1)
def store(version):
    return load_store(version)


def library():
    with lock:
        try:
            return store(fingerprint())
        except (OSError, ValueError, RuntimeError, PyPdfError):
            raise HTTPException(
                503, "Reference library unavailable. Check the index."
            ) from None


@app.get("/api/library")
def catalog():
    return {
        "cloud": bool(os.getenv("GOOGLE_API_KEY")),
        "model": backend.MODEL,
        "sources": library().docs,
    }


def answer(text, kind, cloud=False, linked=False):
    with lock:
        version = fingerprint()
        result = backend.analyze(store(version), text, kind, linked=linked)
    # Do not hold the encoder lock during the network request.
    if cloud and result.hits:
        result = backend.write_notes(result.hits, text, kind, backend.generate)
    return {
        "status": result.status,
        "notes": result.notes,
        "indexVersion": version,
        "model": backend.MODEL if cloud else "local",
        "linked": linked,
        "sources": [asdict(h.passage) for h in result.hits],
    }


@app.post("/api/analyze")
def analyze(
    user: Annotated[dict | None, Depends(clinic.current)],
    kind: Literal["report", "symptoms"] = Form(...),
    text: str = Form(""),
    subject: str = Form("", max_length=32, pattern=r"^[a-zA-Z0-9_-]*$"),
    collected: Annotated[date | None, Form()] = None,
    linked: bool = Form(False),
    cloud: bool = Form(False),
    file: Annotated[UploadFile | None, File()] = None,
):
    if user and not subject:
        raise HTTPException(422, "Enter a fictional case code.")
    if subject and not user:
        raise HTTPException(401, "Sign in again before saving.")
    text = text.strip()
    if cloud and not os.getenv("GOOGLE_API_KEY"):
        raise HTTPException(503, "Gemini is unavailable. Try local search.")
    if file:
        if kind != "report" or text:
            raise HTTPException(422, "Choose one file or enter text.")
        data = file.file.read(LIMIT + 1)
        if len(data) > LIMIT:
            raise HTTPException(413, "Choose a file under 5 MB.")
        if data.startswith(b"%PDF-"):
            try:
                text = extract_text_from_pdf(data)
            except (PyPdfError, ValueError, OSError, KeyError, IndexError, TypeError):
                raise HTTPException(
                    422, "Use a text PDF with 1–20 readable pages or paste the report."
                ) from None
        elif data.startswith((b"\xff\xd8\xff", b"\x89PNG\r\n\x1a\n")):
            if not cloud:
                raise HTTPException(
                    422, "Enable Gemini for image transcription or paste text."
                )
            from google.genai.errors import APIError
            from httpx import HTTPError
            from PIL.Image import DecompressionBombError

            from utils.ocr import extract_text_from_image

            try:
                text = extract_text_from_image(data)
            except (
                OSError,
                ValueError,
                APIError,
                DecompressionBombError,
                HTTPError,
                TimeoutError,
                RuntimeError,
            ):
                raise HTTPException(
                    422, "Could not transcribe the image. Try pasting the text."
                ) from None
        else:
            raise HTTPException(415, "Use a PDF, JPG or PNG file.")
    limit = backend.MAX_TEXT if kind == "report" else 2250
    if not text.strip() or len(text) > limit:
        raise HTTPException(422, f"Enter readable text up to {limit:,} characters.")
    try:
        result = answer(text, kind, cloud, linked)
    except (ValueError, OSError, RuntimeError, PyPdfError):
        raise HTTPException(
            503, "Search failed. Check the local embedding model and index."
        ) from None
    if kind == "report":
        result.update(labs=labs.extract(text), collected=collected)
    if not user:
        return result
    title = "Report analysis" if kind == "report" else "Symptom review"
    if result.get("labs"):
        title = ", ".join(dict.fromkeys(x["name"] for x in result["labs"]))
    return clinic.save(user, subject.upper(), dict(result, kind=kind, title=title))


# Only public, synthetic queries are cached. No request data goes into this cache.
EXAMPLES = [
    ("Complete blood count", "report", "CBC and hemoglobin"),
    ("Headache and fatigue", "symptoms", "headache and fatigue"),
    ("Thyroid function panel", "report", "TSH and thyroid function"),
    ("Blood glucose and HbA1c", "report", "HbA1c glucose"),
    ("Fever and cough", "symptoms", "fever and cough"),
    ("Shortness of breath", "symptoms", "shortness of breath"),
    ("Electrocardiogram", "report", "ECG"),
    ("Abdominal pain", "symptoms", "abdominal pain"),
    ("Platelet count", "report", "CBC platelets and white cells"),
]


@lru_cache(maxsize=1)
def sample_results(version):
    return [
        dict(title=name, kind=kind, **answer(query, kind))
        for name, kind, query in EXAMPLES
    ]


@app.get("/api/examples")
def examples():
    return sample_results(fingerprint())


site = ROOT / "frontend" / "out"
if site.is_dir():
    app.mount("/", StaticFiles(directory=site, html=True), name="workspace")
