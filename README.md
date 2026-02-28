# AI-Based Automated UML Diagram Generator

Extracts UML class diagrams from plain-English system requirements using **spaCy NLP** and renders them via **PlantUML**.

## Features

- NLP-powered extraction of classes, attributes, inheritance, and associations
- Confidence scoring for every extracted component
- Editable PlantUML code with live re-rendering
- Highlighted detected classes in the original text
- Side panel showing all extracted components
- Copy-to-clipboard and download buttons

## Tech Stack

| Layer     | Technology              |
|-----------|-------------------------|
| Backend   | FastAPI + Jinja2        |
| NLP       | spaCy (en_core_web_sm)  |
| Frontend  | TailwindCSS + vanilla JS|
| Diagrams  | PlantUML server (SVG)   |

## Quick Start

```bash
# 1. Create and activate a virtual environment
python -m venv venv
venv\Scripts\activate        # Windows
# source venv/bin/activate   # macOS/Linux

# 2. Install dependencies
pip install -r requirements.txt

# 3. Download the spaCy language model
python -m spacy download en_core_web_sm

# 4. Run the application
uvicorn app.main:app --reload
```

Open **http://127.0.0.1:8000** in your browser.

## Configuration

All settings are loaded from the `.env` file (see `.env` for defaults):

| Variable          | Default                                   | Description                     |
|-------------------|-------------------------------------------|---------------------------------|
| `PLANTUML_SERVER` | `https://www.plantuml.com/plantuml`       | PlantUML rendering server URL   |
| `SPACY_MODEL`     | `en_core_web_sm`                          | spaCy model to load             |
| `APP_HOST`        | `127.0.0.1`                               | Server bind address             |
| `APP_PORT`        | `8000`                                    | Server port                     |
| `LOG_LEVEL`       | `INFO`                                    | Python logging level            |

## Project Structure

```
uml-generator/
├── app/
│   ├── main.py               # FastAPI app factory + logging setup
│   ├── config.py              # Pydantic Settings (env vars)
│   ├── models/
│   │   └── schemas.py         # Request/response Pydantic models
│   ├── routes/
│   │   └── api.py             # GET / and POST /api/generate, /api/render
│   ├── services/
│   │   ├── nlp_processor.py   # spaCy wrapper
│   │   ├── uml_extractor.py   # Class/attribute/relationship extraction
│   │   └── plantuml_generator.py  # PlantUML DSL builder + URL encoder
│   ├── templates/
│   │   └── index.html         # Jinja2 SPA template (Tailwind)
│   └── static/
│       └── js/
│           └── app.js         # Frontend logic
├── logs/                      # Auto-created log files
├── .env                       # Environment variables
├── .gitignore
├── requirements.txt
└── README.md
```

## License

MIT
