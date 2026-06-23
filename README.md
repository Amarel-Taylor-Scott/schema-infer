# schema-infer

Infer a **JSON Schema** (draft 2020-12) from one or more JSON / JSONL samples — then
validate data against it. Pure standard library, no dependencies.

You already have the data. `schema-infer` reverse-engineers the contract:

```bash
$ schema-infer infer examples/users.jsonl --jsonl --title User
```
```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "User",
  "type": "object",
  "properties": {
    "id":     { "type": "integer" },
    "name":   { "type": "string" },
    "email":  { "type": "string", "format": "email" },
    "role":   { "type": "string" },
    "active": { "type": "boolean" },
    "tags":   { "type": "array", "items": { "type": "string" } },
    "manager":{ "type": "string" }
  },
  "required": ["active", "email", "id", "name", "role", "tags"]
}
```

`manager` appears in only one record, so it's **optional**; everything present in every
record is **required**. No external services, no guesswork — the schema is derived
purely from what's in the samples.

## Why

- **LLM structured outputs / function-calling.** Capture a few good model responses,
  infer the schema, and use it to constrain or validate future calls.
- **Data contracts.** Pin down the shape of an API payload, event stream, or CSV→JSON
  export so a breaking change shows up as a validation error, not a 2 a.m. page.
- **Docs & onboarding.** Turn "here's an example response" into a precise, reviewable
  schema.
- **Migrations.** Diff inferred schemas across two data dumps to see what changed.

## Install

```bash
pip install -e .
```

(Or copy the `schema_infer/` package — it has no dependencies.)

## What it infers

| Aspect | Behaviour |
|--------|-----------|
| **Types** | Unioned across samples. `null` folds into the type list (`["string","null"]`). `integer`+`number` collapse to `number`. |
| **Required vs optional** | A property is `required` only if present in **every** object at that position. |
| **Nested objects** | Merged recursively, with their own `required` lists. |
| **Arrays** | `items` is the merge of every element seen across all sampled arrays. |
| **Mixed structures** | A position that is sometimes a scalar and sometimes an object becomes `anyOf`. |
| **Formats** | `date-time` / `date` / `email` / `uri`, emitted only if **every** string matches (conservative). |
| **Enums** | Off by default. With `--enum`, a string position with 2–`N` distinct short values becomes an `enum`. |

## CLI

### infer

```bash
schema-infer infer data.json                  # one JSON value, or a top-level array of samples
schema-infer infer data.jsonl --jsonl         # one sample per line
cat data.json | schema-infer infer -          # stdin
schema-infer infer data.json --title Order --enum --sort-keys
schema-infer infer data.json --no-format      # don't emit format keywords
schema-infer infer arr.json --wrap            # treat a top-level array as ONE sample (an array)
```

A top-level JSON **array** is treated as *a list of samples* by default (the common
case: `[{...}, {...}]`). Use `--wrap` when the array itself is the thing you want a
schema for.

### check

A small built-in validator — handy for a zero-dependency "does this still match?" gate
in CI:

```bash
schema-infer infer data.jsonl --jsonl > schema.json
schema-infer check schema.json new-data.jsonl --jsonl
# OK — 120 sample(s) valid.

schema-infer check schema.json bad.json --check-format
# id: expected type ['integer'], got str
# <root>: missing required property 'email'
```

Exit code is non-zero when any sample fails, so it drops straight into a pipeline.

## Library

```python
from schema_infer import infer_schema, validate, is_valid

samples = [
    {"id": 1, "name": "Alice", "tags": ["a"]},
    {"id": 2, "name": "Bob", "tags": []},
]
schema = infer_schema(samples, title="User")

is_valid(schema, {"id": 3, "name": "Carol", "tags": ["x"]})   # True
validate(schema, {"id": "x"})   # ["id: expected type ['integer'], got str", "<root>: missing required property 'name'", ...]
```

## Notes & limits

- **`--enum` is opt-in for a reason.** On a handful of samples it will happily turn a
  `name` field into an enum of the three names it saw. Use it for genuinely categorical
  fields (status, role, currency) with enough samples to be representative.
- The built-in `check` validator is a **subset** of JSON Schema (`type`, `properties`,
  `required`, `items`, `enum`, `anyOf`; `format` is opt-in). It's meant to validate the
  schemas this tool emits and most hand-written ones — for full draft-2020-12 coverage
  (`$ref`, numeric bounds, `allOf`, …) use the [`jsonschema`](https://pypi.org/project/jsonschema/)
  library; the schema this tool prints is standard and works there unchanged.
- Inference is **conservative**: it never adds a constraint the samples don't justify.
  More samples → a tighter, more trustworthy schema.

## License

[MIT](LICENSE) © 2026 Amarel Taylor Scott
