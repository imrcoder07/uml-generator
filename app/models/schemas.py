"""
Pydantic models for API request/response serialisation.
"""

from __future__ import annotations

from pydantic import BaseModel, Field, field_validator


# ── Request ──────────────────────────────────────────────────────────────────

class GenerateRequest(BaseModel):
    """Payload sent by the client to trigger UML generation."""

    text: str = Field(
        ...,
        min_length=10,
        max_length=10_000,
        description="Plain-English system requirements.",
    )

    @field_validator("text")
    @classmethod
    def text_must_contain_words(cls, v: str) -> str:
        if len(v.split()) < 3:
            raise ValueError("Input must contain at least 3 words.")
        return v.strip()


# ── Extracted components ─────────────────────────────────────────────────────

class ExtractedAttribute(BaseModel):
    name: str
    confidence: float = Field(ge=0.0, le=1.0)


class ExtractedClass(BaseModel):
    name: str
    confidence: float = Field(ge=0.0, le=1.0)
    attributes: list[ExtractedAttribute] = []


class ExtractedRelationship(BaseModel):
    source: str
    target: str
    relation_type: str = Field(description="inheritance | association | composition")
    label: str = ""
    confidence: float = Field(ge=0.0, le=1.0)


# ── Response ─────────────────────────────────────────────────────────────────

class GenerateResponse(BaseModel):
    """Full response returned after NLP processing."""

    plantuml_code: str
    diagram_url: str
    classes: list[ExtractedClass]
    relationships: list[ExtractedRelationship]
    highlighted_text: str = Field(
        description="Original text with <mark> tags around detected class names."
    )
