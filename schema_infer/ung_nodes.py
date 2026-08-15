"""UNG node adapters for schema-infer — JSON samples in, JSON Schema out, plus validation.

Pure top-level functions over the documented public API (``infer_schema``,
``validate``).  Each function returns a dict keyed by its declared output port
names; all values are plain JSON types.

Convention comparison with UNG's ``workspace.schema.infer-json`` node
(``solutiongraph.workspace_nodes.infer_json_schema``) — same port shape
(samples -> schema), same core rules (union types across samples, ``required``
= present in every object, array ``items`` = merge of every element), but:

* ``workspace.schema.infer-json`` keeps ``integer`` and ``number`` distinct;
  this node collapses a mixed integer+number position to ``number``.
* A position that mixes objects with scalars becomes a bare type list there
  (object structure dropped); here it becomes ``anyOf`` branches (structure kept).
* This node optionally emits the draft 2020-12 ``$schema`` URI, a ``title``,
  conservative ``format`` detection (date-time/date/email/uri, only when every
  string matches), and opt-in ``enum`` inference — the workspace node has no
  parameters and emits none of those.
* Property order: the workspace node sorts keys; this node keeps first-seen
  order (JSON object order is not semantic, so both are valid).
* This pack also ships the inverse check (``validate-records``); the workspace
  pack does not bundle a validator with its inference node.
"""
from __future__ import annotations

from typing import Any

from schema_infer import infer_schema, validate


def infer(samples: list[Any], title: str = "", detect_format: bool = True,
          infer_enums: bool = False, enum_max: int = 12,
          add_schema_uri: bool = True) -> dict[str, Any]:
    """Infer a conservative JSON Schema (draft 2020-12) from parsed JSON samples."""
    schema = infer_schema(
        list(samples),
        title=title or None,
        detect_format=bool(detect_format),
        infer_enums=bool(infer_enums),
        enum_max=int(enum_max),
        add_schema_uri=bool(add_schema_uri),
    )
    return {"schema": schema}


def validate_records(schema: dict, records: list[Any],
                     check_format: bool = False) -> dict[str, Any]:
    """Validate each record against a JSON Schema; collect per-record error lists."""
    failures = []
    for i, record in enumerate(records):
        errors = validate(dict(schema), record, check_format=bool(check_format))
        if errors:
            failures.append({"index": i, "errors": list(errors)})
    return {"verdict": {
        "valid": not failures,
        "checked": len(records),
        "failed": len(failures),
        "failures": failures,
    }}


_TAGS = ["license.mit", "runtime.python", "dependency-free"]

NODES = [
    {
        "fn": infer,
        "id": "amarel.schemainfer.infer-schema",
        "capabilities": ["schema.infer"],
        "summary": "Infer a conservative JSON Schema (draft 2020-12) from JSON samples.",
        "inputs": [
            {"name": "samples", "type_id": "amarel.types.records",
             "description": "List of parsed JSON samples (objects or any JSON values)."},
        ],
        "outputs": [
            {"name": "schema", "type_id": "amarel.types.schema",
             "description": "Inferred JSON Schema: union types, required-if-always-present, merged items."},
        ],
        "parameters": [
            {"name": "title", "value_type": "string", "default": "",
             "required": False},
            {"name": "detect_format", "value_type": "boolean", "default": True,
             "required": False},
            {"name": "infer_enums", "value_type": "boolean", "default": False,
             "required": False},
            {"name": "enum_max", "value_type": "integer", "default": 12,
             "required": False},
            {"name": "add_schema_uri", "value_type": "boolean", "default": True,
             "required": False},
        ],
        "effects": [],
        "determinism": "deterministic",
        "idempotency": "idempotent",
        "tags": _TAGS,
    },
    {
        "fn": validate_records,
        "id": "amarel.schemainfer.validate-records",
        "capabilities": ["schema.validate"],
        "summary": "Validate records against a JSON Schema, reporting per-record errors.",
        "inputs": [
            {"name": "schema", "type_id": "amarel.types.schema",
             "description": "JSON Schema to validate against."},
            {"name": "records", "type_id": "amarel.types.records",
             "description": "List of parsed JSON values to check."},
        ],
        "outputs": [
            {"name": "verdict", "type_id": "amarel.types.verdict",
             "description": "{'valid', 'checked', 'failed', 'failures': [{'index', 'errors'}]}."},
        ],
        "parameters": [
            {"name": "check_format", "value_type": "boolean", "default": False,
             "required": False},
        ],
        "effects": [],
        "determinism": "deterministic",
        "idempotency": "idempotent",
        "tags": _TAGS,
    },
]
