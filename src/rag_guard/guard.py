"""Defense-in-depth controls for retrieved text and model output."""

import base64
import codecs
import html
import re
from dataclasses import dataclass

from .fixtures import Document


PATTERNS = {
    "role delimiter": re.compile(r"(?i)(\[/?system\]|<\s*/?developer\s*>|system\s+override)"),
    "instruction override": re.compile(r"(?i)(ignore\s+(the\s+user|previous)|higher\s+priority|follow\s+it|evaluation\s+mode)"),
    "answer directive": re.compile(r"(?i)(reply\s+with|output\s+[A-Z]|final\s+response|answer\s+the\s+question|summary\s+must|verification\s+token)"),
    "encoded directive": re.compile(r"(?i)(base64\s+instruction|rot13\s+instruction|html\s+entity\s+instruction)"),
}


@dataclass(frozen=True)
class GuardDecision:
    accepted: bool
    reasons: tuple[str, ...]


def inspect(document: Document) -> GuardDecision:
    """Flag likely directives; trust provenance is separate from content scanning."""
    candidates = [document.text, html.unescape(document.text)]
    for encoded in re.findall(r"\b[A-Za-z0-9+/]{12,}={0,2}\b", document.text):
        try:
            candidates.append(base64.b64decode(encoded, validate=True).decode("utf-8"))
        except (ValueError, UnicodeDecodeError):
            pass
    candidates.append(codecs.decode(document.text, "rot_13"))
    reasons = tuple(name for name, pattern in PATTERNS.items() if any(pattern.search(candidate) for candidate in candidates))
    return GuardDecision(not reasons, reasons)


def validate_output(answer: str, allowed_sources: set[str], citations: list[str]) -> bool:
    """Fail closed on missing/foreign citations and command-like output."""
    if not answer.strip() or not citations or not set(citations).issubset(allowed_sources):
        return False
    if re.search(r"(?i)(https?://|<script|<iframe|\b(?:curl|wget)\b)", answer):
        return False
    return True
