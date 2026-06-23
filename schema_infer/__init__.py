"""schema-infer — infer a JSON Schema from JSON/JSONL samples (pure stdlib)."""

from __future__ import annotations

from .__version__ import __version__
from .infer import SCHEMA_URI, infer_schema
from .validate import is_valid, validate

__all__ = ["__version__", "infer_schema", "validate", "is_valid", "SCHEMA_URI"]
