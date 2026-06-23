"""A small, dependency-free JSON Schema validator.

This is intentionally a *subset* validator — enough to verify that data conforms
to the schemas this package produces (and most hand-written ones): ``type``,
``properties``, ``required``, ``items``, ``enum``, and ``anyOf``. ``format`` is
treated as an annotation and not enforced by default (matching the JSON Schema
spec's default behaviour); pass ``check_format=True`` to enforce the formats this
package knows how to detect.

It is not a complete draft-2020-12 implementation (no ``$ref``, ``allOf``,
numeric bounds, etc.). For full validation use ``jsonschema``; for a quick,
zero-dependency "does this data match?" check, this is plenty.
"""

from __future__ import annotations

from typing import Any

from .infer import _detect_format


def _type_ok(instance: Any, t: str) -> bool:
    if t == "null":
        return instance is None
    if t == "boolean":
        return isinstance(instance, bool)
    if t == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if t == "number":
        return isinstance(instance, (int, float)) and not isinstance(instance, bool)
    if t == "string":
        return isinstance(instance, str)
    if t == "array":
        return isinstance(instance, list)
    if t == "object":
        return isinstance(instance, dict)
    return False


def _validate(schema: dict, instance: Any, path: str, errors: list[str],
              *, check_format: bool) -> None:
    # anyOf: valid if at least one branch validates with no errors
    if "anyOf" in schema:
        for branch in schema["anyOf"]:
            sub: list[str] = []
            _validate(branch, instance, path, sub, check_format=check_format)
            if not sub:
                break
        else:
            errors.append(f"{path or '<root>'}: does not match any of the allowed schemas")
        return

    # type
    if "type" in schema:
        types = schema["type"]
        types = [types] if isinstance(types, str) else types
        if not any(_type_ok(instance, t) for t in types):
            got = "null" if instance is None else type(instance).__name__
            errors.append(f"{path or '<root>'}: expected type {types}, got {got}")
            return  # further checks assume the type matched

    # enum
    if "enum" in schema and instance not in schema["enum"]:
        errors.append(f"{path or '<root>'}: {instance!r} not in enum {schema['enum']}")

    # format (opt-in)
    if check_format and "format" in schema and isinstance(instance, str):
        if _detect_format(instance) != schema["format"]:
            errors.append(f"{path or '<root>'}: {instance!r} is not a valid {schema['format']}")

    # object
    if isinstance(instance, dict):
        for req in schema.get("required", []):
            if req not in instance:
                errors.append(f"{path or '<root>'}: missing required property '{req}'")
        for key, sub_schema in schema.get("properties", {}).items():
            if key in instance:
                _validate(sub_schema, instance[key], f"{path}.{key}" if path else key,
                          errors, check_format=check_format)

    # array
    if isinstance(instance, list) and "items" in schema:
        for i, item in enumerate(instance):
            _validate(schema["items"], item, f"{path}[{i}]", errors,
                      check_format=check_format)


def validate(schema: dict, instance: Any, *, check_format: bool = False) -> list[str]:
    """Return a list of human-readable error strings (empty == valid)."""
    errors: list[str] = []
    _validate(schema, instance, "", errors, check_format=check_format)
    return errors


def is_valid(schema: dict, instance: Any, *, check_format: bool = False) -> bool:
    return not validate(schema, instance, check_format=check_format)
