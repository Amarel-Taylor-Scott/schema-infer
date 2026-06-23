"""Offline tests for schema inference + the subset validator."""

from __future__ import annotations

import json
from pathlib import Path

from schema_infer import infer_schema, is_valid, validate
from schema_infer.infer import _detect_format


def _props(schema):
    return schema["properties"]


def test_scalar_types():
    s = infer_schema([{"i": 1, "f": 1.5, "b": True, "s": "x", "n": None}])
    p = _props(s)
    assert p["i"]["type"] == "integer"
    assert p["f"]["type"] == "number"
    assert p["b"]["type"] == "boolean"
    assert p["s"]["type"] == "string"
    assert p["n"]["type"] == "null"


def test_required_vs_optional():
    s = infer_schema([{"a": 1, "b": 2}, {"a": 9}])
    # 'a' present in both → required; 'b' only in one → optional
    assert s["required"] == ["a"]
    assert set(_props(s)) == {"a", "b"}


def test_type_union_and_nullable():
    s = infer_schema([{"x": 1}, {"x": "str"}, {"x": None}])
    assert _props(s)["x"]["type"] == ["integer", "null", "string"]


def test_integer_and_number_collapse_to_number():
    s = infer_schema([{"x": 1}, {"x": 2.5}])
    assert _props(s)["x"]["type"] == "number"


def test_nested_objects():
    s = infer_schema([
        {"user": {"id": 1, "name": "A"}},
        {"user": {"id": 2}},
    ])
    user = _props(s)["user"]
    assert user["type"] == "object"
    assert user["required"] == ["id"]              # name missing in 2nd sample
    assert set(user["properties"]) == {"id", "name"}


def test_array_items_merged():
    s = infer_schema([{"xs": [1, 2]}, {"xs": [3, "four"]}])
    xs = _props(s)["xs"]
    assert xs["type"] == "array"
    assert xs["items"]["type"] == ["integer", "string"]


def test_empty_array_has_no_items():
    s = infer_schema([{"xs": []}])
    assert _props(s)["xs"]["type"] == "array"
    assert "items" not in _props(s)["xs"]


def test_format_detection_conservative():
    # every value matches → format emitted
    s = infer_schema([{"e": "a@b.com"}, {"e": "c@d.org"}])
    assert _props(s)["e"].get("format") == "email"
    # one value is not an email → no format
    s2 = infer_schema([{"e": "a@b.com"}, {"e": "not-an-email"}])
    assert "format" not in _props(s2)["e"]


def test_format_datetime_and_date():
    assert _detect_format("2026-06-23T12:00:00Z") == "date-time"
    assert _detect_format("2026-06-23") == "date"
    assert _detect_format("https://example.com/x") == "uri"
    assert _detect_format("plain") is None


def test_enum_opt_in():
    samples = [{"role": r} for r in ["admin", "user", "user", "admin", "user"]]
    off = infer_schema(samples)
    assert "enum" not in off["properties"]["role"]
    on = infer_schema(samples, infer_enums=True)
    assert on["properties"]["role"]["enum"] == ["admin", "user"]


def test_top_level_schema_uri_and_title():
    s = infer_schema([{"a": 1}], title="Thing")
    assert s["$schema"].startswith("https://json-schema.org/")
    assert s["title"] == "Thing"
    s2 = infer_schema([{"a": 1}], add_schema_uri=False)
    assert "$schema" not in s2


def test_validator_accepts_inferred_schema():
    samples = [json.loads(l) for l in
               Path(__file__).resolve().parent.parent.joinpath("examples/users.jsonl")
               .read_text(encoding="utf-8").splitlines() if l.strip()]
    schema = infer_schema(samples)
    for s in samples:
        assert is_valid(schema, s), validate(schema, s)


def test_validator_reports_errors():
    schema = infer_schema([{"id": 1, "name": "A"}])
    errs = validate(schema, {"id": "not-int"})  # wrong type + missing required
    assert any("expected type" in e for e in errs)
    assert any("missing required property 'name'" in e for e in errs)


def test_validator_enum_and_anyof():
    schema = infer_schema([{"x": 1}, {"x": "a"}])  # anyOf-ish union type
    assert is_valid(schema, {"x": 1})
    assert is_valid(schema, {"x": "a"})
    assert not is_valid(schema, {"x": 1.5})

    enum_schema = infer_schema([{"r": "a"}, {"r": "b"}], infer_enums=True)
    assert is_valid(enum_schema, {"r": "a"})
    assert not is_valid(enum_schema, {"r": "z"})
