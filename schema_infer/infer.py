"""Infer a JSON Schema (draft 2020-12) from one or more JSON samples.

The algorithm is deterministic and derives everything from the inputs — it never
invents constraints that the samples don't support:

- **Types** are unioned across samples. `null` is folded into the type list so a
  field that is sometimes missing-valued becomes e.g. ``"type": ["string", "null"]``.
  When both ``integer`` and ``number`` appear, they collapse to ``number``.
- **Objects** merge property-by-property. A property is ``required`` only if it is
  present in *every* object instance at that position; otherwise it is optional.
- **Arrays** get an ``items`` schema that is the merge of every element seen across
  all sampled arrays.
- **Formats** (``date-time``/``date``/``email``/``uri``) are detected conservatively:
  a format is only emitted if *every* string at that position matches it.
- **Enums** are off by default; when enabled, a string position becomes an ``enum``
  if it has at least two and at most ``enum_max`` distinct short values.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Any

SCHEMA_URI = "https://json-schema.org/draft/2020-12/schema"

# Conservative format detectors (anchored, no network, no calendar validation
# beyond simple range checks).
_RE_DATE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
_RE_DATE_TIME = re.compile(
    r"^\d{4}-\d{2}-\d{2}[Tt]\d{2}:\d{2}:\d{2}(\.\d+)?([Zz]|[+-]\d{2}:\d{2})?$"
)
_RE_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_RE_URI = re.compile(r"^[a-zA-Z][a-zA-Z0-9+.\-]*://[^\s]+$")

# Private bookkeeping keys used during merging; stripped before output.
_PRIVATE = ("_count", "_propcount", "_values")


def _detect_format(value: str) -> str | None:
    if _RE_DATE_TIME.match(value):
        return "date-time"
    if _RE_DATE.match(value):
        return "date"
    if _RE_EMAIL.match(value):
        return "email"
    if _RE_URI.match(value):
        return "uri"
    return None


def _infer_value(value: Any) -> dict:
    """Infer a schema node for a single JSON value (with private bookkeeping)."""
    if value is None:
        return {"type": "null"}
    if isinstance(value, bool):            # before int — bool is an int subclass
        return {"type": "boolean"}
    if isinstance(value, int):
        return {"type": "integer"}
    if isinstance(value, float):
        return {"type": "number"}
    if isinstance(value, str):
        node: dict = {"type": "string", "_values": [value]}
        fmt = _detect_format(value)
        if fmt:
            node["format"] = fmt
        return node
    if isinstance(value, list):
        node = {"type": "array", "_count": 1}
        items = _merge([_infer_value(v) for v in value]) if value else None
        if items is not None:
            node["items"] = items
        return node
    if isinstance(value, dict):
        props = {k: _infer_value(v) for k, v in value.items()}
        return {
            "type": "object",
            "properties": props,
            "required": sorted(props),
            "_count": 1,
            "_propcount": {k: 1 for k in props},
        }
    raise TypeError(f"unsupported JSON value: {type(value).__name__}")


_SCALARS = {"null", "boolean", "integer", "number", "string"}


def _merge_objects(nodes: list[dict]) -> dict:
    total = sum(n.get("_count", 1) for n in nodes)
    prop_nodes: dict[str, list[dict]] = defaultdict(list)
    prop_count: dict[str, int] = defaultdict(int)
    for n in nodes:
        pc = n.get("_propcount", {k: 1 for k in n["properties"]})
        for k, sub in n["properties"].items():
            prop_nodes[k].append(sub)
            prop_count[k] += pc.get(k, 1)
    merged_props = {k: _merge(v) for k, v in prop_nodes.items()}
    required = sorted(k for k in prop_nodes if prop_count[k] == total)
    return {
        "type": "object",
        "properties": merged_props,
        "required": required,
        "_count": total,
        "_propcount": dict(prop_count),
    }


def _merge_arrays(nodes: list[dict]) -> dict:
    total = sum(n.get("_count", 1) for n in nodes)
    item_nodes = [n["items"] for n in nodes if "items" in n]
    out: dict = {"type": "array", "_count": total}
    if item_nodes:
        out["items"] = _merge(item_nodes)
    return out


def _merge_scalars(nodes: list[dict]) -> dict:
    types = {n["type"] for n in nodes}
    if "number" in types and "integer" in types:
        types.discard("integer")

    out: dict = {}
    type_list = sorted(types)
    out["type"] = type_list[0] if len(type_list) == 1 else type_list

    # format: keep only if every string node agrees on one format
    string_nodes = [n for n in nodes if n["type"] == "string"]
    if string_nodes:
        formats = {n.get("format") for n in string_nodes}
        if len(formats) == 1 and None not in formats:
            out["format"] = next(iter(formats))

    # carry string values forward for optional enum inference upstream
    values: list[str] = []
    for n in string_nodes:
        values.extend(n.get("_values", []))
    if values:
        out["_values"] = values
    return out


def _explode(node: dict) -> list[dict]:
    """Decompose a (possibly already-merged) node into atomic single-type nodes.

    A node fed back into ``_merge`` may itself be a prior merge result — a scalar
    node with a list ``type``, or an ``anyOf`` of candidates. Exploding it back
    into atoms lets merging stay associative (merge(merge(a), b) == merge(a, b)).
    """
    if "anyOf" in node:
        out: list[dict] = []
        for branch in node["anyOf"]:
            out.extend(_explode(branch))
        return out
    t = node.get("type")
    if t is None:
        return []
    if isinstance(t, list):
        atoms: list[dict] = []
        for tt in t:
            if tt == "string":
                sn: dict = {"type": "string"}
                if "format" in node:
                    sn["format"] = node["format"]
                if "_values" in node:
                    sn["_values"] = node["_values"]
                atoms.append(sn)
            else:
                atoms.append({"type": tt})
        return atoms
    return [node]


def _merge(nodes: list[dict]) -> dict:
    """Merge a list of schema nodes into one (private bookkeeping preserved)."""
    if not nodes:
        return {}
    atoms: list[dict] = []
    for n in nodes:
        atoms.extend(_explode(n))
    scalars = [n for n in atoms if n["type"] in _SCALARS]
    objects = [n for n in atoms if n["type"] == "object"]
    arrays = [n for n in atoms if n["type"] == "array"]

    candidates: list[dict] = []
    if scalars:
        candidates.append(_merge_scalars(scalars))
    if objects:
        candidates.append(_merge_objects(objects))
    if arrays:
        candidates.append(_merge_arrays(arrays))

    if len(candidates) == 1:
        return candidates[0]
    return {"anyOf": candidates}


def _apply_enums(node: dict, *, enum_max: int) -> None:
    """In place: turn eligible string positions into enums, then drop _values."""
    if "_values" in node:
        vals = node["_values"]
        distinct = sorted(set(vals))
        eligible = (
            node.get("type") == "string"
            and 2 <= len(distinct) <= enum_max
            and all(len(v) <= 80 for v in distinct)
        )
        if eligible:
            node["enum"] = distinct
            node.pop("format", None)  # an enum already pins the allowed values
    for key in ("items",):
        if key in node and isinstance(node[key], dict):
            _apply_enums(node[key], enum_max=enum_max)
    for sub in node.get("properties", {}).values():
        _apply_enums(sub, enum_max=enum_max)
    for sub in node.get("anyOf", []):
        _apply_enums(sub, enum_max=enum_max)


def _strip_private(node: Any) -> Any:
    if isinstance(node, dict):
        return {k: _strip_private(v) for k, v in node.items() if k not in _PRIVATE}
    if isinstance(node, list):
        return [_strip_private(v) for v in node]
    return node


def infer_schema(
    samples: list[Any],
    *,
    title: str | None = None,
    detect_format: bool = True,
    infer_enums: bool = False,
    enum_max: int = 12,
    add_schema_uri: bool = True,
) -> dict:
    """Infer a JSON Schema (draft 2020-12) from a list of parsed JSON samples."""
    if not samples:
        raise ValueError("need at least one sample to infer a schema")
    merged = _merge([_infer_value(s) for s in samples])
    if not detect_format:
        _drop_formats(merged)
    if infer_enums:
        _apply_enums(merged, enum_max=enum_max)
    merged = _strip_private(merged)

    out: dict = {}
    if add_schema_uri:
        out["$schema"] = SCHEMA_URI
    if title:
        out["title"] = title
    out.update(merged)
    return out


def _drop_formats(node: Any) -> None:
    if isinstance(node, dict):
        node.pop("format", None)
        for v in node.values():
            _drop_formats(v)
    elif isinstance(node, list):
        for v in node:
            _drop_formats(v)
