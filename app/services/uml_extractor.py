"""
UML extraction service – transforms NLP analysis into UML components.

Extraction strategies
─────────────────────
Classes       Proper/common nouns that appear as sentence subjects or objects.
Attributes    Tokens following "has/have/contains/includes" dependency arcs.
Inheritance   Patterns like "X is a type of Y", "X extends Y", "X inherits Y".
Associations  Verb-mediated links between two noun-class tokens.

Each component is assigned a *confidence score* (0–1) reflecting how strong
the linguistic evidence is.
"""

from __future__ import annotations

import logging
import re
from collections import Counter
from typing import TYPE_CHECKING

from app.models.schemas import (
    ExtractedAttribute,
    ExtractedClass,
    ExtractedRelationship,
)

if TYPE_CHECKING:
    from spacy.tokens import Doc, Token

logger = logging.getLogger(__name__)

# Words that should never become UML classes.
_STOPWORD_CLASSES = frozenset({
    "system", "user", "it", "they", "this", "that", "each", "all",
    "type", "kind", "data", "information", "thing", "way", "example",
})

# Verbs that imply possession / attribute ownership.
_HAS_VERBS = frozenset({"has", "have", "contains", "includes", "holds", "stores"})

# Patterns (lowered) that signal inheritance.
_INHERITANCE_PATTERNS: list[re.Pattern[str]] = [
    re.compile(r"(\w[\w\s]*?)\s+is\s+a\s+type\s+of\s+(\w[\w\s]*?)(?:\.|,|;|$)", re.I),
    re.compile(r"(\w[\w\s]*?)\s+(?:extends|inherits(?:\s+from)?)\s+(\w[\w\s]*?)(?:\.|,|;|$)", re.I),
    re.compile(r"(\w[\w\s]*?)\s+is\s+a(?:n)?\s+(\w[\w\s]*?)(?:\.|,|;|$)", re.I),
]


# ── Helpers ──────────────────────────────────────────────────────────────────

def _normalise(name: str) -> str:
    """PascalCase a multi-word name (e.g. 'shopping cart' → 'ShoppingCart')."""
    return "".join(w.capitalize() for w in name.split())


def _is_class_candidate(token: Token) -> bool:
    """Return True when *token* looks like a viable class name."""
    return (
        token.pos_ in ("NOUN", "PROPN")
        and token.dep_ in ("nsubj", "nsubjpass", "dobj", "pobj", "attr", "conj", "ROOT")
        and token.lemma_.lower() not in _STOPWORD_CLASSES
        and len(token.lemma_) > 1
        and not token.is_stop
    )


def _class_confidence(token: Token, freq: Counter[str]) -> float:
    """
    Score a candidate class token between 0 and 1.

    Factors:
      • POS tag certainty  – PROPN scores higher than NOUN.
      • Dependency role     – subjects score higher than objects.
      • Frequency           – more mentions → higher confidence.
    """
    score = 0.5

    # POS bonus
    if token.pos_ == "PROPN":
        score += 0.15
    elif token.pos_ == "NOUN":
        score += 0.05

    # Dependency role bonus
    if token.dep_ in ("nsubj", "nsubjpass", "ROOT"):
        score += 0.15
    elif token.dep_ in ("dobj", "attr"):
        score += 0.10

    # Frequency bonus (capped)
    mentions = freq.get(token.lemma_.lower(), 1)
    score += min(mentions * 0.05, 0.20)

    return round(min(score, 1.0), 2)


# ── Public API ───────────────────────────────────────────────────────────────

def extract_classes(doc: Doc) -> list[ExtractedClass]:
    """Identify candidate UML classes from the spaCy Doc."""
    freq: Counter[str] = Counter(
        t.lemma_.lower() for t in doc if t.pos_ in ("NOUN", "PROPN")
    )

    seen: set[str] = set()
    classes: list[ExtractedClass] = []

    for token in doc:
        lemma = token.lemma_.lower()
        if _is_class_candidate(token) and lemma not in seen:
            seen.add(lemma)
            classes.append(
                ExtractedClass(
                    name=_normalise(lemma),
                    confidence=_class_confidence(token, freq),
                )
            )

    logger.debug("Extracted %d classes", len(classes))
    return classes


def extract_attributes(doc: Doc, class_names: set[str]) -> dict[str, list[ExtractedAttribute]]:
    """
    Detect attributes by finding 'has/have/contains/includes …' patterns.

    Returns a mapping of class name → list of attributes.
    """
    attrs: dict[str, list[ExtractedAttribute]] = {c: [] for c in class_names}

    for token in doc:
        if token.lemma_.lower() not in _HAS_VERBS:
            continue

        # Find the subject (the class that "has" something).
        subject = None
        for child in token.children:
            if child.dep_ in ("nsubj", "nsubjpass"):
                normalised = _normalise(child.lemma_.lower())
                if normalised in class_names:
                    subject = normalised
                    break

        if subject is None:
            continue

        # Collect direct objects as attributes.
        for child in token.children:
            if child.dep_ in ("dobj", "attr", "pobj"):
                attr_name = child.lemma_.lower()
                if attr_name not in _STOPWORD_CLASSES and len(attr_name) > 1:
                    confidence = 0.75 if child.dep_ == "dobj" else 0.60
                    attrs[subject].append(
                        ExtractedAttribute(name=attr_name, confidence=round(confidence, 2))
                    )
            # Also pick up conjuncts of the direct object.
            for conj in child.conjuncts:
                if conj.pos_ in ("NOUN", "PROPN"):
                    attrs.setdefault(subject, []).append(
                        ExtractedAttribute(name=conj.lemma_.lower(), confidence=0.55)
                    )

    logger.debug("Extracted attributes for %d classes", sum(1 for v in attrs.values() if v))
    return attrs


def extract_inheritance(text: str, class_names: set[str]) -> list[ExtractedRelationship]:
    """
    Detect inheritance relationships via regex patterns on the raw text.

    Only emits relationships where both sides map to a known class.
    """
    relationships: list[ExtractedRelationship] = []
    seen: set[tuple[str, str]] = set()

    for pattern in _INHERITANCE_PATTERNS:
        for match in pattern.finditer(text):
            child_raw = _normalise(match.group(1).strip().split()[-1])
            parent_raw = _normalise(match.group(2).strip().split()[-1])

            if child_raw in class_names and parent_raw in class_names and (child_raw, parent_raw) not in seen:
                seen.add((child_raw, parent_raw))
                # Stricter patterns get higher confidence.
                conf = 0.90 if "type of" in match.group(0).lower() else 0.75
                relationships.append(
                    ExtractedRelationship(
                        source=child_raw,
                        target=parent_raw,
                        relation_type="inheritance",
                        label="extends",
                        confidence=conf,
                    )
                )

    logger.debug("Extracted %d inheritance relationships", len(relationships))
    return relationships


def extract_associations(doc: Doc, class_names: set[str]) -> list[ExtractedRelationship]:
    """
    Detect verb-mediated associations between two classes.

    E.g. "A Student enrolls in a Course" → Student --enrolls--> Course.
    """
    relationships: list[ExtractedRelationship] = []
    seen: set[tuple[str, str, str]] = set()

    for token in doc:
        if token.pos_ != "VERB" or token.lemma_.lower() in _HAS_VERBS:
            continue

        subjects: list[str] = []
        objects: list[str] = []

        for child in token.children:
            normalised = _normalise(child.lemma_.lower())
            if child.dep_ in ("nsubj", "nsubjpass") and normalised in class_names:
                subjects.append(normalised)
            elif child.dep_ in ("dobj", "pobj", "attr") and normalised in class_names:
                objects.append(normalised)

            # Follow prepositional objects  ("enrolls in Course").
            if child.dep_ == "prep":
                for grandchild in child.children:
                    gc_norm = _normalise(grandchild.lemma_.lower())
                    if grandchild.dep_ == "pobj" and gc_norm in class_names:
                        objects.append(gc_norm)

        for subj in subjects:
            for obj in objects:
                key = (subj, obj, token.lemma_)
                if key not in seen and subj != obj:
                    seen.add(key)
                    relationships.append(
                        ExtractedRelationship(
                            source=subj,
                            target=obj,
                            relation_type="association",
                            label=token.lemma_,
                            confidence=0.70,
                        )
                    )

    logger.debug("Extracted %d association relationships", len(relationships))
    return relationships


def highlight_classes_in_text(text: str, class_names: set[str]) -> str:
    """
    Wrap every occurrence of a class name in the original text with
    ``<mark>`` tags so the UI can visually highlight them.
    """
    highlighted = text
    for name in sorted(class_names, key=len, reverse=True):
        # Match the original (un-normalised) lowercase form in the text.
        pattern = re.compile(rf"\b({re.escape(name)})\b", re.IGNORECASE)
        highlighted = pattern.sub(r"<mark>\1</mark>", highlighted)
    return highlighted
