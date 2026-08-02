from __future__ import annotations

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.responses import JSONResponse

from app.classifier import ClassifierError, classify_text
from app.config import Settings, load_routing_config, settings as default_settings
from app.models import CategoryOut, ClassificationResult, RoutingResult
from app.parsers import EmptyDocumentError, UnsupportedFileTypeError, extract_text
from app.router import notify_webhook, route_file

app = FastAPI(
    title="Document Router",
    description="Local AI-powered document classification and routing service.",
    version="1.0.0",
)


def get_settings() -> Settings:
    return default_settings


def get_routing_config():
    settings = get_settings()
    return load_routing_config(settings.routing_rules_path)


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.get("/categories", response_model=list[CategoryOut])
def list_categories() -> list[CategoryOut]:
    config = get_routing_config()
    return [
        CategoryOut(name=c.name, description=c.description, destination=c.destination)
        for c in config.categories
    ]


async def _read_and_extract(file: UploadFile) -> tuple[str, bytes, str]:
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")
    try:
        text = extract_text(file.filename, content)
    except UnsupportedFileTypeError as e:
        raise HTTPException(status_code=415, detail=str(e)) from e
    except EmptyDocumentError as e:
        raise HTTPException(status_code=422, detail=str(e)) from e
    return file.filename, content, text


@app.post("/documents/classify", response_model=ClassificationResult)
async def classify_document(file: UploadFile = File(...)) -> ClassificationResult:
    settings = get_settings()
    config = get_routing_config()
    _, _, text = await _read_and_extract(file)

    try:
        return classify_text(text, config, settings)
    except ClassifierError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e


@app.post("/documents/route", response_model=RoutingResult)
async def classify_and_route_document(file: UploadFile = File(...)) -> RoutingResult:
    settings = get_settings()
    config = get_routing_config()
    filename, content, text = await _read_and_extract(file)

    try:
        classification = classify_text(text, config, settings)
    except ClassifierError as e:
        raise HTTPException(status_code=502, detail=str(e)) from e

    result = route_file(filename, content, classification, config, settings)

    if config.webhook_url:
        notify_webhook(config.webhook_url, result)

    return result


@app.exception_handler(FileNotFoundError)
async def routing_config_missing_handler(request, exc: FileNotFoundError):
    return JSONResponse(status_code=500, content={"detail": str(exc)})
