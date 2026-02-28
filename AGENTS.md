# AGENTS.md

This file provides guidance to WARP (warp.dev) when working with code in this repository.

## Build & Run Commands

```bash
# Install dependencies (inside a virtualenv)
pip install -r requirements.txt

# Download spaCy model (required once)
python -m spacy download en_core_web_sm

# Start dev server (auto-reload)
uvicorn app.main:app --reload

# Run from project root — the app expects cwd = project root because
# StaticFiles and Jinja2Templates use relative paths ("app/static", "app/templates").
```

There is no test suite, linter configuration, or build step at this time. The frontend uses the TailwindCSS CDN (`cdn.tailwindcss.com`), so no npm/node build is needed.

## Architecture

This is a stateless FastAPI web app (no database) that converts plain-English requirements into UML class diagrams.

### Request flow

1. **Frontend** (`app/static/js/app.js`) sends POST to `/api/generate` with `{ text: "..." }`.
2. **Route** (`app/routes/api.py`) orchestrates the pipeline:
   - `nlp_processor.analyse(text)` → spaCy `Doc` + noun chunks + sentences
   - `uml_extractor.extract_classes(doc)` → candidate classes with confidence scores
   - `uml_extractor.extract_attributes(doc, classes)` → attribute map per class
   - `uml_extractor.extract_inheritance(text, classes)` → regex-based inheritance detection
   - `uml_extractor.extract_associations(doc, classes)` → verb-mediated association detection
   - `plantuml_generator.generate_plantuml_code(classes, relationships)` → PlantUML DSL string
   - `plantuml_generator.get_diagram_url(code)` → deflate+custom-base64 encoded URL for the PlantUML server
3. **Response** includes: `plantuml_code`, `diagram_url` (SVG), extracted `classes`/`relationships`, and `highlighted_text`.
4. A second endpoint `POST /api/render` accepts edited PlantUML code and returns a fresh `diagram_url`.

### Service layer

- **`nlp_processor.py`** — Lazy-loads the spaCy model (auto-downloads if missing). Returns an `NLPResult` dataclass wrapping the spaCy `Doc`.
- **`uml_extractor.py`** — All extraction logic lives here. Confidence scoring is based on POS tags, dependency roles, and token frequency. Inheritance uses regex patterns against raw text; associations use dependency-tree traversal. A `_STOPWORD_CLASSES` set filters noise.
- **`plantuml_generator.py`** — Builds the `@startuml`/`@enduml` DSL with skinparam styling. The URL encoder implements PlantUML's deflate + custom Base64 alphabet (not standard base64).

### Configuration

`app/config.py` uses `pydantic-settings` to load from `.env`. The singleton `settings` object is imported wherever needed. Key vars: `PLANTUML_SERVER`, `SPACY_MODEL`, `LOG_LEVEL`.

### Frontend

Single Jinja2 template (`index.html`) with a three-panel layout: left sidebar (input + extracted components), centre-left (PlantUML code editor), centre-right (SVG preview). All interactivity is in `app.js` using vanilla JS fetch calls. No framework or build tool.

### Logging

Configured in `app/main.py` via `logging.basicConfig` — writes to both stdout and `logs/app.log`. Every service module uses its own `logger = logging.getLogger(__name__)`.

## Key Conventions

- All class names emitted by the extractor are PascalCased (see `_normalise()` in `uml_extractor.py`).
- The PlantUML URL encoding is **not** standard base64 — it uses a custom 64-char alphabet (`0-9A-Za-z-_`). Do not replace it with `base64` stdlib.
- The spaCy model is lazy-loaded on first request, not at import time, to keep startup fast.
- Input validation is handled by Pydantic (`GenerateRequest` enforces min 10 chars, min 3 words).
