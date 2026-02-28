"""
PlantUML generation service – builds the DSL string and encodes it into
a URL suitable for the PlantUML rendering server.

Encoding follows the official PlantUML text encoding spec:
  1. UTF-8 → Deflate
  2. Re-encode with PlantUML's custom Base64 alphabet.
"""

from __future__ import annotations

import logging
import string
import zlib

from app.config import settings
from app.models.schemas import ExtractedClass, ExtractedRelationship

logger = logging.getLogger(__name__)

# PlantUML uses a custom 64-char alphabet for URL encoding.
_PLANTUML_ALPHABET = (
    string.digits
    + string.ascii_uppercase
    + string.ascii_lowercase
    + "-_"
)


# ── PlantUML text encoding ──────────────────────────────────────────────────

def _encode6bit(b: int) -> str:
    """Encode a 6-bit value to a PlantUML-alphabet character."""
    return _PLANTUML_ALPHABET[b & 0x3F]


def _append3bytes(b1: int, b2: int, b3: int) -> str:
    """Encode three bytes into four PlantUML-alphabet characters."""
    c1 = b1 >> 2
    c2 = ((b1 & 0x3) << 4) | (b2 >> 4)
    c3 = ((b2 & 0xF) << 2) | (b3 >> 6)
    c4 = b3 & 0x3F
    return _encode6bit(c1) + _encode6bit(c2) + _encode6bit(c3) + _encode6bit(c4)


def _encode_plantuml(text: str) -> str:
    """Deflate-compress *text* and encode it for a PlantUML server URL."""
    compressed = zlib.compress(text.encode("utf-8"))[2:-4]  # raw deflate (no zlib header/checksum)
    encoded = ""
    i = 0
    while i < len(compressed):
        if i + 2 < len(compressed):
            encoded += _append3bytes(compressed[i], compressed[i + 1], compressed[i + 2])
        elif i + 1 < len(compressed):
            encoded += _append3bytes(compressed[i], compressed[i + 1], 0)
        else:
            encoded += _append3bytes(compressed[i], 0, 0)
        i += 3
    return encoded


# ── DSL generation ───────────────────────────────────────────────────────────

def generate_plantuml_code(
    classes: list[ExtractedClass],
    relationships: list[ExtractedRelationship],
) -> str:
    """
    Build a complete PlantUML class-diagram source string.

    Includes skinparam styling for a clean, modern look.
    """
    lines: list[str] = [
        "@startuml",
        "",
        "' ── Styling ──────────────────────",
        "skinparam classAttributeIconSize 0",
        "skinparam classFontStyle bold",
        "skinparam shadowing false",
        "skinparam defaultFontName Arial",
        "skinparam backgroundColor #FEFEFE",
        "",
    ]

    # Classes + attributes
    for cls in classes:
        if cls.attributes:
            lines.append(f"class {cls.name} {{")
            for attr in cls.attributes:
                lines.append(f"  + {attr.name}")
            lines.append("}")
        else:
            lines.append(f"class {cls.name}")
        lines.append("")

    # Relationships
    for rel in relationships:
        if rel.relation_type == "inheritance":
            lines.append(f"{rel.source} --|> {rel.target}")
        elif rel.relation_type == "composition":
            lines.append(f"{rel.source} *-- {rel.target}")
        else:
            label = f' : "{rel.label}"' if rel.label else ""
            lines.append(f"{rel.source} --> {rel.target}{label}")

    lines.append("")
    lines.append("@enduml")

    code = "\n".join(lines)
    logger.debug("Generated PlantUML code (%d lines)", len(lines))
    return code


# ── URL generation ───────────────────────────────────────────────────────────

def get_diagram_url(plantuml_code: str) -> str:
    """Return a full URL pointing to the rendered SVG on the PlantUML server."""
    encoded = _encode_plantuml(plantuml_code)
    base = settings.plantuml_server.rstrip("/")
    return f"{base}/svg/{encoded}"
