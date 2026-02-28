"""
API routes for the UML generator.

Endpoints
─────────
GET  /              Serve the main SPA page via Jinja2.
POST /api/generate  Accept requirements text, return extracted UML data.
POST /api/render    Accept raw PlantUML code (edited by user), return diagram URL.
"""

from __future__ import annotations

import logging

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel, Field

from app.models.schemas import GenerateRequest, GenerateResponse
from app.services import nlp_processor, uml_extractor
from app.services.plantuml_generator import generate_plantuml_code, get_diagram_url

logger = logging.getLogger(__name__)

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


# ── Pages ────────────────────────────────────────────────────────────────────

@router.get("/", response_class=HTMLResponse)
async def index(request: Request):
    """Render the single-page application."""
    return templates.TemplateResponse("index.html", {"request": request})


# ── API ──────────────────────────────────────────────────────────────────────

@router.post("/api/generate", response_model=GenerateResponse)
async def generate_uml(payload: GenerateRequest):
    """
    Full pipeline: NLP → extract classes/relationships → PlantUML code → URL.
    """
    try:
        # 1. NLP analysis
        nlp_result = nlp_processor.analyse(payload.text)

        # 2. Extract classes
        classes = uml_extractor.extract_classes(nlp_result.doc)
        class_names = {c.name for c in classes}

        # 3. Extract attributes and attach to classes
        attr_map = uml_extractor.extract_attributes(nlp_result.doc, class_names)
        for cls in classes:
            cls.attributes = attr_map.get(cls.name, [])

        # 4. Extract relationships
        inheritance = uml_extractor.extract_inheritance(payload.text, class_names)
        associations = uml_extractor.extract_associations(nlp_result.doc, class_names)
        relationships = inheritance + associations

        # 5. Generate PlantUML code & diagram URL
        plantuml_code = generate_plantuml_code(classes, relationships)
        diagram_url = get_diagram_url(plantuml_code)

        # 6. Highlighted text
        # Build a set of *original* (un-normalised) names for highlighting.
        original_names: set[str] = set()
        for token in nlp_result.doc:
            normalised = "".join(w.capitalize() for w in token.lemma_.lower().split())
            if normalised in class_names:
                original_names.add(token.text)
        highlighted = uml_extractor.highlight_classes_in_text(payload.text, original_names)

        logger.info(
            "Generated UML: %d classes, %d relationships",
            len(classes),
            len(relationships),
        )

        return GenerateResponse(
            plantuml_code=plantuml_code,
            diagram_url=diagram_url,
            classes=classes,
            relationships=relationships,
            highlighted_text=highlighted,
        )

    except Exception as exc:
        logger.exception("UML generation failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc


# ── Re-render endpoint (for edited code) ────────────────────────────────────

class RenderRequest(BaseModel):
    plantuml_code: str = Field(..., min_length=5)


class RenderResponse(BaseModel):
    diagram_url: str


@router.post("/api/render", response_model=RenderResponse)
async def render_uml(payload: RenderRequest):
    """Re-render a (possibly user-edited) PlantUML code string."""
    try:
        url = get_diagram_url(payload.plantuml_code)
        return RenderResponse(diagram_url=url)
    except Exception as exc:
        logger.exception("Render failed")
        raise HTTPException(status_code=500, detail=str(exc)) from exc
