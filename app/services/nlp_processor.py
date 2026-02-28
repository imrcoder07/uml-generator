"""
NLP processing service – wraps spaCy to analyse plain-English requirements.

Responsibilities:
  • Load the spaCy language model (once, at import time).
  • Provide a high-level `analyse(text)` that returns a parsed spaCy Doc
    plus pre-computed convenience structures (noun chunks, sentences, etc.).
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import TYPE_CHECKING

import spacy
from spacy.tokens import Doc

from app.config import settings

if TYPE_CHECKING:
    from spacy.language import Language

logger = logging.getLogger(__name__)

# ── Model loading ────────────────────────────────────────────────────────────

_nlp: Language | None = None


def _get_model() -> Language:
    """Lazy-load the spaCy model so the import itself stays fast."""
    global _nlp
    if _nlp is None:
        model_name = settings.spacy_model
        logger.info("Loading spaCy model '%s' …", model_name)
        try:
            _nlp = spacy.load(model_name)
        except OSError:
            logger.warning(
                "Model '%s' not found – downloading …", model_name
            )
            spacy.cli.download(model_name)  # type: ignore[attr-defined]
            _nlp = spacy.load(model_name)
        logger.info("spaCy model loaded successfully.")
    return _nlp


# ── Analysis result ──────────────────────────────────────────────────────────

@dataclass
class NLPResult:
    """Convenience container around a processed spaCy Doc."""

    doc: Doc
    noun_chunks: list[str] = field(default_factory=list)
    sentences: list[str] = field(default_factory=list)


# ── Public API ───────────────────────────────────────────────────────────────

def analyse(text: str) -> NLPResult:
    """
    Run the full spaCy pipeline on *text* and return an `NLPResult`.

    The result exposes the raw `Doc` for downstream pattern matching as well
    as pre-extracted noun chunks and sentence boundaries.
    """
    nlp = _get_model()
    doc = nlp(text)

    noun_chunks = list({chunk.root.lemma_.lower() for chunk in doc.noun_chunks})
    sentences = [sent.text.strip() for sent in doc.sents]

    logger.debug(
        "NLP analysis complete – %d tokens, %d noun chunks, %d sentences",
        len(doc),
        len(noun_chunks),
        len(sentences),
    )

    return NLPResult(doc=doc, noun_chunks=noun_chunks, sentences=sentences)
