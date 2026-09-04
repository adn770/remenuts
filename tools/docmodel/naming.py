"""Shared naming helpers (kept dependency-free so the LaTeX build script and the
DOCX renderer agree on file names)."""
import re
import unicodedata


def fitxa_slug(name):
    """A character name -> a filesystem-safe slug ("Aïda Setrill" -> aida-setrill)."""
    s = unicodedata.normalize("NFKD", name)
    s = "".join(c for c in s if not unicodedata.combining(c)).lower()
    return re.sub(r"[^a-z0-9]+", "-", s).strip("-")
