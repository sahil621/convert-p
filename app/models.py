from __future__ import annotations

from pydantic import BaseModel


class ClassificationResult(BaseModel):
    category: str
    confidence: float
    reasoning: str


class RoutingResult(BaseModel):
    filename: str
    classification: ClassificationResult
    destination_path: str
    moved: bool


class CategoryOut(BaseModel):
    name: str
    description: str
    destination: str


class ErrorResponse(BaseModel):
    detail: str
